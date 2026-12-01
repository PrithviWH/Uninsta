# src/utils/logger.py
import logging
import sys
from datetime import datetime
from pathlib import Path

from .paths import get_user_data_dir


def _cleanup_old_logs(logs_dir: Path, max_log_files: int):
    """Remove oldest uninsta_*.log files if count exceeds max_log_files."""
    if max_log_files <= 0:
        return
    log_files = sorted(
        logs_dir.glob('uninsta_*.log'),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old_file in log_files[max_log_files:]:
        try:
            old_file.unlink()
        except OSError:
            pass


def setup_logger(name='uninsta', log_level=logging.INFO, log_to_file=True, max_log_files=5):
    """
    Set up and configure a logger with both file and console handlers.
    """
    logger = logging.getLogger(name)
    logger.setLevel(log_level)

    if logger.hasHandlers():
        logger.handlers.clear()

    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    )
    console_formatter = logging.Formatter('%(levelname)s: %(message)s')

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    if log_to_file:
        logs_dir = get_user_data_dir() / 'logs'
        logs_dir.mkdir(parents=True, exist_ok=True)
        _cleanup_old_logs(logs_dir, max_log_files)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = logs_dir / f'uninsta_{timestamp}.log'

        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(detailed_formatter)
        logger.addHandler(file_handler)

    return logger
