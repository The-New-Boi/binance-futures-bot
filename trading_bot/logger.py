"""
Logging configuration for the trading bot.

Sets up two handlers:
  - Console: INFO and above, coloured for readability.
  - File:    DEBUG and above, plain-text for full audit trail.
"""

import logging
import sys
from pathlib import Path

LOG_FILE = Path("trading_bot.log")

# ── ANSI colour codes (console only) ────────────────────────────────────────
_RESET  = "\033[0m"
_COLOURS = {
    logging.DEBUG:    "\033[36m",   # cyan
    logging.INFO:     "\033[32m",   # green
    logging.WARNING:  "\033[33m",   # yellow
    logging.ERROR:    "\033[31m",   # red
    logging.CRITICAL: "\033[35m",   # magenta
}


class _ColourFormatter(logging.Formatter):
    """Apply per-level colour to the levelname in console output."""

    _FMT = "%(asctime)s  %(levelname)-8s  %(name)s — %(message)s"
    _DATEFMT = "%H:%M:%S"

    def format(self, record: logging.LogRecord) -> str:
        colour = _COLOURS.get(record.levelno, _RESET)
        record.levelname = f"{colour}{record.levelname}{_RESET}"
        formatter = logging.Formatter(self._FMT, datefmt=self._DATEFMT)
        return formatter.format(record)


def get_logger(name: str) -> logging.Logger:
    """
    Return a logger configured with both console and file handlers.
    Calling this multiple times with the same *name* returns the same logger
    without adding duplicate handlers.
    """
    logger = logging.getLogger(name)

    if logger.handlers:
        # Already configured — nothing to do.
        return logger

    logger.setLevel(logging.DEBUG)

    # ── Console handler ──────────────────────────────────────────────────────
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(_ColourFormatter())

    # ── File handler ─────────────────────────────────────────────────────────
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(
        logging.Formatter(
            "%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    logger.addHandler(ch)
    logger.addHandler(fh)

    return logger
