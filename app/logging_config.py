import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = os.environ.get("LOG_DIR", "data")
LOG_PATH = os.path.join(LOG_DIR, "app.log")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()


def setup_logging() -> None:
    os.makedirs(LOG_DIR, exist_ok=True)

    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    file_handler = RotatingFileHandler(LOG_PATH, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.setLevel(LOG_LEVEL)

    root_logger = logging.getLogger()
    root_logger.setLevel(LOG_LEVEL)
    root_logger.addHandler(file_handler)

    # uvicorn configures its own loggers before importing the app; attach here
    # so request logs and unhandled-exception tracebacks land in the file too.
    # (Only the leaf loggers - "uvicorn" itself never emits directly, and
    # adding the handler there too would double up every line via propagation.)
    for name in ("uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).addHandler(file_handler)
