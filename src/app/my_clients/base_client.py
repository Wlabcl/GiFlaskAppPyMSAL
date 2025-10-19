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
            raise RuntimeError(f"Erorr: {resp.status_code}: {resp.text}")

    def get(self, endpoint, **kw):
        r = requests.get(self._url(endpoint), headers=self._headers(), **kw)
        self._check(r)
        return r

    def get_all(self, endpoint, **kw):
        all_data = []
        next_url = endpoint
        while next_url:
            resp = self.get(next_url, **kw)
            data = resp.json()
            all_data.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith(self.base_url):
                next_url = next_url.replace(self.base_url, "")
        return all_data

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

    def _paginate(self, endpoint, **kw):
        """Генератор постраничных данных Graph API."""
        next_url = endpoint
        while next_url:
            resp = self.get(next_url, **kw)
            data = resp.json()
            yield from data.get("value", [])
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith(self.base_url):
                next_url = next_url.replace(self.base_url, "")

    def download_file(self, url, dest_path):
        """Скачивает файл по Graph URL (абсолютному или относительному)."""
        full_url = url if url.startswith("https") else f"{self.base_url}/{url.lstrip('/')}"
        with requests.get(full_url, headers=self._headers(), stream=True) as r:
            self._check(r)
            with open(dest_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return dest_path

    def upload_file(self, endpoint, content: bytes, content_type="application/octet-stream"):
        """Загружает файл в Graph endpoint."""
        url = self._url(endpoint)
        headers = self._headers()
        headers["Content-Type"] = content_type
        resp = requests.put(url, headers=headers, data=content)
        self._check(resp)
        return resp.json()

    def to_dataframe(self, endpoint, select=None, **kw):
        """Загружает и конвертирует Graph коллекцию в pandas.DataFrame."""
        query = endpoint
        if select:
            query += f"?$select={select}"
        rows = list(self._paginate(query, **kw))
        import pandas as pd
        return pd.DataFrame(rows)

    def _safe_get(self, data, *keys, default=None):
        """Безопасно достаёт вложенные значения из JSON-ответа."""
        for k in keys:
            if isinstance(data, dict):
                data = data.get(k)
            else:
                return default
        return data if data is not None else default

    @abstractmethod
    def resource(self):
        pass
