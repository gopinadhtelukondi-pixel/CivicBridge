"""Guard against semantically-near but topically unrelated chunks being cited."""
import re

_TOKEN = re.compile(r"[a-z0-9]+", re.I)
_STOP_WORDS = {
    "what", "which", "who", "where", "when", "why", "how", "are", "is", "the", "a", "an", "and", "or",
    "for", "to", "of", "in", "on", "with", "about", "me", "my", "i", "do", "does", "can", "could",
    "please", "tell", "give", "need", "needed", "details", "detail", "required", "requirements", "updating",
    "update", "updated", "information", "info", "process", "procedure", "steps", "get", "use", "using",
    "government", "official", "department", "service", "services", "scheme", "policy", "rules", "rule", "current",
    "latest", "today", "fee", "fees", "cost", "costs", "apply", "application", "eligible", "eligibility", "benefit",
}
_ALIASES = {"aadhar": "aadhaar", "biometric": "biometrics", "biometrics": "biometrics"}
_FICTIONAL_MARKERS = (
    "fictional information", "fictional data", "for testing purposes", "sample data only", "illustrative example only",
    "not a real government", "not an official government document",
)


def _tokens(text: str) -> set[str]:
    result = set()
    for token in _TOKEN.findall((text or "").lower()):
        token = _ALIASES.get(token, token)
        if len(token) > 2 and token not in _STOP_WORDS:
            result.add(token)
    return result


def filter_relevant_documents(question: str, documents: list) -> list:
    """Keep chunks with at least one specific query term and remove explicit fake samples."""
    query_terms = _tokens(question)
    if not query_terms:
        return documents

    relevant = []
    for document in documents:
        content = document.page_content or ""
        metadata = document.metadata or {}
        searchable_text = " ".join((content, str(metadata.get("title", "")), str(metadata.get("file_name", ""))))
        lowered = searchable_text.lower()
        if any(marker in lowered for marker in _FICTIONAL_MARKERS):
            continue
        if query_terms.intersection(_tokens(searchable_text)):
            relevant.append(document)
    return relevant
