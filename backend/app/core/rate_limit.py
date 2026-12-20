"""Small in-process fixed-window limiter for the local/single-process API."""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

_requests = defaultdict(deque)
_lock = threading.Lock()


def rate_limit(bucket: str, maximum: int, window_seconds: int):
    def check_limit(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        key = f"{bucket}:{client_ip}"
        now = time.monotonic()
        cutoff = now - window_seconds
        with _lock:
            requests = _requests[key]
            while requests and requests[0] <= cutoff:
                requests.popleft()
            if len(requests) >= maximum:
                retry_after = max(1, int(window_seconds - (now - requests[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait and try again.",
                    headers={"Retry-After": str(retry_after)}
                )
            requests.append(now)

            # Prevent old client IP keys from growing forever in a long-running process.
            if len(_requests) > 10000:
                for old_key in list(_requests):
                    if not _requests[old_key] or _requests[old_key][-1] <= cutoff:
                        _requests.pop(old_key, None)

    return check_limit
