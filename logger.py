"""
logger.py — Logging to console + file

Log file is written to reports/ragas_eval.log so all run artefacts
(reports, history, logs) stay together in one place.
"""
import logging
import sys
from pathlib import Path


def get_logger(name: str = "ragas_eval") -> logging.Logger:
    """
    Returns a configured logger that:
      - Prints INFO+ to stdout (console)
      - Writes DEBUG+ to reports/ragas_eval.log (file)
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter(
        "%(asctime)s  [%(levelname)-8s]  %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )

    # Console handler (INFO and above)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler (DEBUG and above) — written into reports/ folder
    log_dir = Path(__file__).parent / "reports"
    log_dir.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(log_dir / "ragas_eval.log", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger
