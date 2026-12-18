"""Privacy-safe structured logging: NEVER log injury details, worker PII, or PDF text."""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

SAFE_LOG_KEYS = frozenset({
    "case_id",
    "endpoint",
    "method",
    "model",
    "fallback_used",
    "latency_ms",
    "status",
    "status_code",
    "verdict",
    "verified_quotes",
    "unverified_quotes",
    "page_count",
    "store_backend",
    "error_type",
    "reason",
})


def _get_logger() -> logging.Logger:
    logger = logging.getLogger("claimsaathi")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


_LOGGER = _get_logger()


def log_event(event: str, **kwargs: Any) -> None:
    """Emit a single-line JSON log containing ONLY allowlisted operational metadata."""
    payload: dict[str, Any] = {"event": event}
    for k, v in kwargs.items():
        if k in SAFE_LOG_KEYS:
            payload[k] = v
    _LOGGER.info(json.dumps(payload, ensure_ascii=True))
