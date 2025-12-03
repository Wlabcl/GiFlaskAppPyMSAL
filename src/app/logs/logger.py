# app/logs/logger.py
import logging
from logging.handlers import TimedRotatingFileHandler
from datetime import datetime
from pathlib import Path
from functools import wraps

# Путь к файлу логов — относительно проекта
# log_path = Path(__file__).resolve().parent / "test_graph.log"

BASE_LOG_DIR = Path(r"C:\Users\vlabc\OneDrive\Документы\vs_code_log\GiFlaskAppPyMSAL_logs")
BASE_LOG_DIR.mkdir(parents=True, exist_ok=True)

log_path = BASE_LOG_DIR / "GraphApp"

logger = logging.getLogger("GraphLogger")
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    handler = TimedRotatingFileHandler(
        filename=log_path,
        when="midnight",
        interval=1,
        backupCount=0,
        encoding="utf-8",
        utc=False
    )
    handler.suffix = "%Y-%m-%d.log"  # имя итогового файла
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)


def log_methods(cls):
    """
    Декоратор класса — логирует вызовы всех публичных методов.
    """
    for name, method in cls.__dict__.items():
        if callable(method) and not name.startswith("_"):
            @wraps(method)
            def wrapper(self, *args, __name=name, __method=method, **kwargs):
                start = datetime.now()
                logger.info(f"▶ {cls.__name__}.{__name} вызван")
                try:
                    result = __method(self, *args, **kwargs)
                    logger.info(f"✅ {cls.__name__}.{__name} завершён за {datetime.now() - start}")
                    return result
                except Exception as e:
                    logger.exception(f"❌ {cls.__name__}.{__name} ошибка: {e}")
                    raise
            setattr(cls, name, wrapper)
    return cls
