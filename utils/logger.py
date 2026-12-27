"""
Централізоване логування PhotoPrint: консоль (WARNING+) та rotating-файл.
Provides centralized logging setup for all modules.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Константи для логування
DEFAULT_LOG_LEVEL = logging.INFO
LOG_FORMAT_CONSOLE = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
LOG_FORMAT_FILE = '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
DATE_FORMAT = '%Y-%m-%d %H:%M:%S'


def setup_logger(name: str = "photoprint", log_file: str | None = None, level: int = DEFAULT_LOG_LEVEL) -> logging.Logger:
    """
    Setup a logger with console (WARNING+) and optional rotating file output.

    Args:
        name: Logger name ("" configures the ROOT logger — модулі логуються
            під власними іменами, тож саме root отримує їхні записи)
        log_file: Optional path to log file. If None, only console logging.
        level: Level for the file handler; console shows WARNING and above
            (GUI-додаток — консоль не засмічуємо INFO)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Avoid adding handlers multiple times
    if logger.handlers:
        return logger

    # Console handler — лише WARNING+, і лише якщо stderr взагалі є
    # (у віконному .exe його може не бути)
    if sys.stderr is not None:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(max(level, logging.WARNING))
        console_formatter = logging.Formatter(
            LOG_FORMAT_CONSOLE,
            datefmt=DATE_FORMAT
        )
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)

    # File handler (optional) — rotating, щоб лог не ріс нескінченно
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file, maxBytes=500_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_formatter = logging.Formatter(
            LOG_FORMAT_FILE,
            datefmt=DATE_FORMAT
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance. Creates it if it doesn't exist.
    
    Args:
        name: Logger name (usually __name__ from calling module)
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


# Default log file path: джерельна версія — logs/ у корені проєкту,
# .exe — %APPDATA%/PhotoPrint/logs (тимчасовий каталог розпакування не придатний)
def _default_log_file() -> str:
    if getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(appdata, "PhotoPrint", "logs")
    else:
        folder = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    return os.path.join(folder, "photoprint.log")


# Хендлери чіпляються на ROOT: модулі логуються під власними іменами
# (core.printer, gui.main_window, ...), і їхні записи йдуть у корінь.
# Стара версія налаштовувала logger на ім'я "photoprint" — туди не потрачав
# жоден запис модулів, і файл логу лишався порожнім.
_root_logger = setup_logger("", log_file=_default_log_file())
