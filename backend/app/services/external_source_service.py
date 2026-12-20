"""Optional trusted-government search adapter. Provider snippets are never used as evidence."""
import json
import logging
import os
import time
from html.parser import HTMLParser
from urllib.error import URLError, HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from datetime import datetime, timezone

logger = logging.getLogger(__name__)
OFFICIAL_SUFFIXES = (".gov.in", ".nic.in")
MAX_PAGE_BYTES = 1_000_000


def is_official_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        return parsed.scheme == "https" and (host in {"gov.in", "nic.in"} or host.endswith(OFFICIAL_SUFFIXES)) and not parsed.username and not parsed.password
    except (ValueError, TypeError):
        return False


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.title, self._in_title = [], "", False
    def handle_starttag(self, tag, attrs):
        self._in_title = tag.lower() == "title"
    def handle_endtag(self, tag):
        if tag.lower() == "title": self._in_title = False
        if tag.lower() in {"p", "div", "li", "br", "h1", "h2", "h3"}: self.parts.append(" ")
    def handle_data(self, data):
        if self._in_title: self.title += data
        self.parts.append(data)


def _get(url, headers=None):
    request = Request(url, headers={"User-Agent": "CivicBridge/1.0 (government information assistant)", **(headers or {})})
    with urlopen(request, timeout=float(os.getenv("GOVERNMENT_SEARCH_TIMEOUT", "5"))) as response:
        if response.status != 200: raise URLError(f"HTTP {response.status}")
        if is_official_url(url) and not is_official_url(response.geturl()):
            raise URLError("Redirect left the official government domain")
        return response.read(MAX_PAGE_BYTES + 1)


def search_official_sources(question: str, limit: int = 3) -> list[dict]:
    """Search via configured JSON search API, then fetch and validate official pages."""
    endpoint = os.getenv("GOVERNMENT_SEARCH_URL", "").strip()
    if not endpoint:
        return []
    if urlparse(endpoint).scheme != "https" and urlparse(endpoint).hostname not in {"localhost", "127.0.0.1"}:
        logger.warning("Government search endpoint must use HTTPS")
        return []
    params = urlencode({"q": question, "limit": min(max(limit, 1), 5), "domains": "gov.in,nic.in"})
    search_url = endpoint + ("&" if "?" in endpoint else "?") + params
    headers = {"Accept": "application/json"}
    key = os.getenv("GOVERNMENT_SEARCH_API_KEY")
    if key: headers["Authorization"] = f"Bearer {key}"
    for attempt in range(2):
        try:
            payload = json.loads(_get(search_url, headers).decode("utf-8"))
            results = []
            for item in payload.get("results", [])[:10]:
                url = item.get("url", "")
                if not is_official_url(url): continue
                try:
                    raw = _get(url)
                    if len(raw) > MAX_PAGE_BYTES: continue
                    parser = _TextExtractor()
                    parser.feed(raw.decode("utf-8", errors="replace"))
                    content = " ".join(" ".join(parser.parts).split())[:12000]
                    if not content: continue
                    results.append({"title": (parser.title.strip() or item.get("title") or url)[:300], "url": url,
                                    "content": content, "source_type": "external", "retrieved_at": datetime.now(timezone.utc).isoformat()})
                    if len(results) >= limit: break
                except Exception:
                    logger.info("Skipping unavailable official page", exc_info=True)
            return results
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError):
            logger.warning("Government search provider request failed", exc_info=True)
            if attempt == 0: time.sleep(0.2)
    return []
