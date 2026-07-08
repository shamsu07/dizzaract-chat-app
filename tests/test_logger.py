import logging

from app.core.logging import TokenRedactionFilter


def test_token_redaction_filter_redacts_query_token() -> None:
    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="WebSocket /ws/conversations/123?token=secret-token-value [accepted]",
        args=(),
        exc_info=None,
    )

    assert TokenRedactionFilter().filter(record)

    assert "secret-token-value" not in record.getMessage()
    assert "token=<redacted>" in record.getMessage()
