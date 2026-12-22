from functools import lru_cache
import sys
import loguru
import logging

from loguru import logger as _base_logger

from .settings import get_app_settings

# --- Intercept standard logging and redirect to Loguru ------------------------
class InterceptHandler(logging.Handler):
    """Redirect standard logging calls into Loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = _base_logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Forward to Loguru, preserving exception info
        _base_logger.opt(
            depth=6,
            exception=record.exc_info
        ).log(level, record.getMessage())


def intercept_stdlib_logging() -> None:
    """
    Route the stdlib `logging` module logs (used by many libraries) into Loguru.
    This avoids split outputs between two logging systems.
    """
    logging.basicConfig(handlers=[InterceptHandler()], level=0)
    for name in logging.root.manager.loggerDict.keys():
        logging.getLogger(name).handlers = [InterceptHandler()]


# --- Create Base logger from Loguru logger
logger = _base_logger


# --- Public configuration function -------------------------------------------
@lru_cache
def _configure_logging() -> loguru.Logger:
    """configure loguru logger

    Returns:
        loguru.Logger: set up loguru logger
    """

    app_settings = get_app_settings()

    # Remove all existing sinks
    logger.remove()

    # --- Console Sink (human-friendly) ---
    logger.add(
        sys.stdout,
        level=app_settings.logging.console.log_level.value,
        colorize=True,
        backtrace=True,
        diagnose=True,
        format=(
            app_settings.logging.console.format
        ),
    )

    # --- Rotating File Sink (text) ---
    logger.add(
        app_settings.logging.flat_file.file_path,
        level=app_settings.logging.flat_file.log_level.value,
        rotation="7 days",
        retention="30 days",
        compression="zip",
        encoding="utf-8",
        enqueue=True,  # safe for multiprocessing
        backtrace=True,
        diagnose=False,
    )

    # --- JSON Structured Logs (optional) ---

    logger.add(
        app_settings.logging.json_file.file_path,
        level=app_settings.logging.json_file.log_level.value,
        rotation="7 days",
        retention="30 days",
        encoding="utf-8",
        enqueue=True,
        serialize=True,  # output JSON
    )

    # Route stdlib logging (for libraries) into Loguru
    intercept_stdlib_logging()

    # Bind app_name globally (available in JSON extra) and return logger object
    return logger.bind(
        app_name=app_settings.app_name,
        run_guid=app_settings.logging.run_guid
    )
    
    
def get_logger() -> loguru.Logger:
    """Get the configured logger instance.

    Returns:
        loguru.Logger: configured logger instance
    """
    return _configure_logging()