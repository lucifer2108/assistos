"""
ASSIST OS v6.0 — Structured Logger (Claude Step 1f)
"""
import logging
import sys
from pathlib import Path
from src.core.config import settings

def _build_logger() -> logging.Logger:
    Path(settings.LOG_FILE).parent.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger = logging.getLogger("assist_os")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    if not logger.handlers:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(fmt)
        logger.addHandler(console)
        try:
            fh = logging.FileHandler(settings.LOG_FILE, encoding="utf-8")
            fh.setFormatter(fmt)
            logger.addHandler(fh)
        except OSError as e:
            logger.warning(f"Could not open log file {settings.LOG_FILE}: {e}")
    logger.propagate = False
    return logger

log = _build_logger()

def get_module_logger(module_name: str) -> logging.Logger:
    return logging.getLogger(f"assist_os.{module_name}")
