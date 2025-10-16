import logging
from datetime import datetime
from functools import wraps
from abc import ABC, abstractmethod
import requests

logger = logging.getLogger("GraphLogger")
logger.setLevel(logging.INFO)
handler = logging.FileHandler("src/app/logs/graph.log", encoding="utf-8")
handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(handler)


def log_methods(cls):
    for name, method in cls.__dict__.items():
        if callable(method) and not name.startswith("_"):
            @wraps(method)
            def wrapper(self, *args, __name=name, __method=method, **kwargs):
                start = datetime.now()
                logger.info(f"{cls.__name__}.{__name__}.{__name} вызван")
                try:
                    result = __method(self, *args, **kwargs)
                    logger.info(f"{cls.__name__}.{__name__}.{__name} завершён за {datetime.now() - start}")
                    
                    return result
                except Exception as e:
                    logger.exception(f"{cls.__name__}.{__name__}.{__name} ошибка: {e}")
                    raise
            setattr(cls, name, wrapper)
    return cls


@log_methods
class GraphBaseClient(ABC):
    def __init__(self, auth, base_url):
        self.auth = auth
        self.base_url = base_url

    def _headers(self):
        return {"Authorization": f"Bearer {self.auth.get_token()}"}

    def _url(self, endpoint):
        return f"{self.base_url}/{endpoint.lstrip('/')}"

    def _check(self, resp):
        if not resp.ok:
            try:
                detail = resp.json()
            except Exception:
                detail = resp.text
            logger.error(
                f"[HTTP ERROR] {resp.status_code} for {resp.request.method} {resp.url}\n"
                # f"Request headers: {resp.request.headers}\n"
                f"Request body: {getattr(resp.request, 'body', None)}\n"
                f"Response: {detail}"
            )
            raise RuntimeError(f"Erorr: {resp.status_code}: {detail}")

    def get(self, endpoint, **kw):
        r = requests.get(self._url(endpoint), headers=self._headers(), **kw)
        self._check(r)
        return r

    def post(self, endpoint, json=None, **kw):
        r = requests.post(self._url(endpoint), headers=self._headers(), json=json, **kw)
        self._check(r)
        return r

    def patch(self, endpoint, json=None, **kw):
        r = requests.patch(self._url(endpoint), headers=self._headers(), json=json, **kw)
        self._check(r)
        return r

    def delete(self, endpoint, **kw):
        r = requests.delete(self._url(endpoint), headers=self._headers(), **kw)
        self._check(r)
        return r

    @abstractmethod
    def resource(self):
        pass