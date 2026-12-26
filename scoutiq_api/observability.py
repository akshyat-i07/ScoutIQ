"""Local request correlation without logging request or response content."""
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

request_id = ContextVar("scoutiq_request_id", default="-")


class RequestLogger(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        return f"{timestamp} request_id={request_id.get()} {msg}", kwargs


logger = RequestLogger(logging.getLogger("uvicorn.error"), {})
