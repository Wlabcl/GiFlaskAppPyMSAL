from app.logs.logger import logger, log_methods
from abc import ABC, abstractmethod
import requests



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


@log_methods
class GraphBaseClient2(ABC):
    """
    Базовый абстрактный клиент для взаимодействия с Microsoft Graph API.

    Этот класс реализует общие методы для выполнения HTTP-запросов (GET, POST, PATCH, DELETE),
    обработки постраничных результатов, загрузки и выгрузки файлов, а также
    вспомогательные методы для безопасного извлечения данных и конвертации в DataFrame.

    Подклассы должны определить метод :meth:`resource`, который описывает
    основной ресурс Graph API для данного клиента.

    Атрибуты:
        auth (GraphAuth): объект аутентификации, предоставляющий токен доступа.
        base_url (str): базовый URL Graph API, например "https://graph.microsoft.com/v1.0".
    """

    def __init__(self, auth, base_url: str):
        """
        Инициализирует экземпляр GraphBaseClient.

        Args:
            auth (GraphAuth): объект, предоставляющий токен через метод get_token().
            base_url (str): базовый URL для Graph API.
        """
        self.auth = auth
        self.base_url = base_url

    # ─────────────────────────────────────────────────────
    # 🔹 Вспомогательные внутренние методы
    # ─────────────────────────────────────────────────────

    def _headers(self) -> dict:
        """Формирует заголовки запроса с токеном авторизации."""
        return {"Authorization": f"Bearer {self.auth.get_token()}"}

    def _url(self, endpoint: str) -> str:
        """Формирует абсолютный URL из базового и относительного пути."""
        return f"{self.base_url}/{endpoint.lstrip('/')}"

    def _check(self, resp: requests.Response):
        """Проверяет успешность HTTP-запроса и выбрасывает исключение при ошибке."""
        if not resp.ok:
            raise RuntimeError(f"Graph API error: {resp.status_code}: {resp.text}")

    # ─────────────────────────────────────────────────────
    # 🔹 Основные HTTP-методы
    # ─────────────────────────────────────────────────────

    def get(self, endpoint: str, **kw) -> requests.Response:
        """Отправляет GET-запрос к Graph API."""
        resp = requests.get(self._url(endpoint), headers=self._headers(), **kw)
        self._check(resp)
        return resp

    def post(self, endpoint: str, json=None, **kw) -> requests.Response:
        """Отправляет POST-запрос к Graph API."""
        resp = requests.post(self._url(endpoint), headers=self._headers(), json=json, **kw)
        self._check(resp)
        return resp

    def patch(self, endpoint: str, json=None, **kw) -> requests.Response:
        """Отправляет PATCH-запрос к Graph API."""
        resp = requests.patch(self._url(endpoint), headers=self._headers(), json=json, **kw)
        self._check(resp)
        return resp

    def delete(self, endpoint: str, **kw) -> requests.Response:
        """Отправляет DELETE-запрос к Graph API."""
        resp = requests.delete(self._url(endpoint), headers=self._headers(), **kw)
        self._check(resp)
        return resp

    # ─────────────────────────────────────────────────────
    # 🔹 Работа с коллекциями и постраничными данными
    # ─────────────────────────────────────────────────────

    def get_all(self, endpoint: str, **kw) -> list:
        """
        Возвращает все элементы коллекции Graph API (автоматическая пагинация).

        Args:
            endpoint (str): относительный путь Graph ресурса (например, '/users').
            **kw: дополнительные параметры для requests.get.

        Returns:
            list: список всех элементов JSON-коллекции.
        """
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

    def _paginate(self, endpoint: str, **kw):
        """
        Генератор, возвращающий постраничные данные Graph API.

        Позволяет обрабатывать результаты по мере их поступления, не загружая всё сразу в память.
        """
        next_url = endpoint
        while next_url:
            resp = self.get(next_url, **kw)
            data = resp.json()
            yield from data.get("value", [])
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith(self.base_url):
                next_url = next_url.replace(self.base_url, "")

    # ─────────────────────────────────────────────────────
    # 🔹 Работа с файлами
    # ─────────────────────────────────────────────────────

    def download_file(self, url: str, dest_path: str) -> str:
        """
        Скачивает файл по Graph URL (абсолютному или относительному пути).

        Args:
            url (str): полный или относительный URL Graph API.
            dest_path (str): путь для сохранения файла.

        Returns:
            str: путь к сохранённому файлу.
        """
        full_url = url if url.startswith("https") else f"{self.base_url}/{url.lstrip('/')}"
        with requests.get(full_url, headers=self._headers(), stream=True) as r:
            self._check(r)
            with open(dest_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return dest_path

    def upload_file(self, endpoint: str, content: bytes, content_type="application/octet-stream") -> dict:
        """
        Загружает файл в указанный Graph endpoint.

        Args:
            endpoint (str): путь ресурса для загрузки.
            content (bytes): содержимое файла.
            content_type (str): MIME-тип содержимого.

        Returns:
            dict: JSON-ответ Graph API.
        """
        url = self._url(endpoint)
        headers = self._headers()
        headers["Content-Type"] = content_type
        resp = requests.put(url, headers=headers, data=content)
        self._check(resp)
        return resp.json()

    # ─────────────────────────────────────────────────────
    # 🔹 Вспомогательные методы
    # ─────────────────────────────────────────────────────

    def to_dataframe(self, endpoint: str, select: str = None, **kw):
        """
        Загружает коллекцию Graph API и конвертирует её в pandas.DataFrame.

        Args:
            endpoint (str): Graph endpoint (например, '/users').
            select (str): строка параметра $select для фильтрации полей.
            **kw: дополнительные аргументы для запроса.

        Returns:
            pandas.DataFrame: таблица данных.
        """
        query = endpoint
        if select:
            query += f"?$select={select}"
        rows = list(self._paginate(query, **kw))
        import pandas as pd
        return pd.DataFrame(rows)

    def _safe_get(self, data: dict, *keys, default=None):
        """
        Безопасно достаёт вложенные значения из JSON-ответа.

        Args:
            data (dict): исходный JSON.
            *keys: цепочка ключей (например, 'user', 'displayName').
            default: значение по умолчанию, если путь не найден.

        Returns:
            Any: найденное значение или default.
        """
        for k in keys:
            if isinstance(data, dict):
                data = data.get(k)
            else:
                return default
        return data if data is not None else default

    # ─────────────────────────────────────────────────────
    # 🔹 Абстрактный метод
    # ─────────────────────────────────────────────────────

    @abstractmethod
    def resource(self) -> str:
        """
        Возвращает путь основного ресурса Graph API.

        Этот метод должен быть реализован в подклассах.
        Например:
            return "/users"
        """
        pass
