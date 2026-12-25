"""Custom request logs must not use uvicorn's access-log formatter."""

import logging

from app import main


def test_request_logger_formats_custom_message():
    assert main.logger.name != "uvicorn.access"
    assert main.logger.handlers

    record = logging.LogRecord(
        name=main.logger.name,
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="%s %s → %.2f ms | %s",
        args=("GET", "/v1/models", 1.23, 200),
        exc_info=None,
    )
    formatted = [handler.format(record) for handler in main.logger.handlers]

    assert formatted
    assert "GET /v1/models → 1.23 ms | 200" in formatted[0]
