"""Structured JSON Logging Configuration.

Architecture:
-------------
1. Structured Outputs:
   - In production, logs are output as single-line JSON with standard fields:
     `timestamp`, `level`, `logger`, `message`, `trace_id`, and arbitrary metadata `extra`.
   - In development, console formatting can be enabled via `LOG_FORMAT=console`.
2. Safe Logging:
   - Sensitive credentials, plaintext passwords, API keys, and JWT secrets are never logged.
"""

from __future__ import annotations

from app.logging import configure_logging, get_logger

__all__ = ["configure_logging", "get_logger"]
