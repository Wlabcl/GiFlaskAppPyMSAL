# app/logs/logger.py
import os
import logging
from datetime import datetime
from pathlib import Path
from functools import wraps

# Путь к файлу логов — относительно проекта
date_now = datetime.now()
date_shtamp = str(date_now.date())

folder = "logs"
os.makedirs(folder, exist_ok=True)  # создаём папку, если её нет
filename = f"test_graph_{date_shtamp}.log"
log_path = os.path.join(folder, filename)

# log_path = Path(__file__).resolve().parent / f"test_graph_{date_shtamp}.log"

logger = logging.getLogger("GraphLogger")
logger.setLevel(logging.DEBUG)

# Проверяем, чтобы хендлер не добавлялся повторно
if not logger.hasHandlers():
    handler = logging.FileHandler(log_path, encoding="utf-8")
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