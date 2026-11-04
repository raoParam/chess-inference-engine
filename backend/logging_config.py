"""Logging configuration for the Chess Inference Engine backend.

Layer: Global Configuration / Cross-cutting
Responsibility: Sets up standardized structured logging to stdout with timestamps.
"""

import logging
import sys


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configures root and application logging to stdout with a standardized timestamped format."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    formatter = logging.Formatter(log_format)

    root_logger = logging.getLogger()

    # Configure stdout stream handler
    has_stdout_handler = False
    for handler in list(root_logger.handlers):
        if isinstance(handler, logging.StreamHandler):
            handler.setFormatter(formatter)
            handler.setLevel(level)
            has_stdout_handler = True

    if not has_stdout_handler:
        stdout_handler = logging.StreamHandler(sys.stdout)
        stdout_handler.setFormatter(formatter)
        stdout_handler.setLevel(level)
        root_logger.addHandler(stdout_handler)

    root_logger.setLevel(level)
    return logging.getLogger("backend")


# Initialize default logger on module import
logger = setup_logging()
