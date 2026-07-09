import logging
import re

_TOKEN_QUERY_RE = re.compile(r"([?&]token=)[^\s&\"]+")


class TokenRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool | logging.LogRecord:
        message = record.getMessage()
        redacted_message = _TOKEN_QUERY_RE.sub(r"\1<redacted>", message)

        if redacted_message != message:
            record.msg = redacted_message
            record.args = ()
        return True


def configure_logging() -> None:
    redaction_filter = TokenRedactionFilter()

    for logger_name in ("uvicorn.error", "uvicorn.access", "app"):
        logger = logging.getLogger(logger_name)
        logger.addFilter(redaction_filter)

        for handler in logger.handlers:
            handler.addFilter(redaction_filter)
