from flask import jsonify, request, Response
from typing import Optional, Tuple, Any
from app.logs.logger import log_methods, logger


@log_methods
class BaseRoute:
    """
    Базовый класс для всех маршрутов Flask-приложения.
    Предоставляет:
      - безопасное получение клиента Graph API из app.clients;
      - стандартные методы success() / error() для возврата ответов;
      - логирование действий и ошибок;
      - вспомогательные методы для валидации параметров.
    """

    def __init__(self, client_name: str):
        self.client_name = client_name

    # ────────────────────────────────────────────────
    # 🧩 Получение клиента
    # ────────────────────────────────────────────────
    def get_client(self, client_type: Optional[str] = None) -> Tuple[Optional[Any], Optional[Response]]:
        """
        Возвращает клиент Graph API по имени и типу (например: site, mail, user, test).

        Args:
            client_type: str — тип клиента (например "test", "site", "mail", "user").

        Returns:
            (client_instance, error_response)
        """
        from app import clients

        if not self.client_name:
            return None, self.error("Parameter 'client_name' not provided", 400)

        client_group = clients.get(self.client_name)
        if not client_group:
            logger.warning(f"Unknown client: {self.client_name}")
            return None, self.error(f"Unknown client '{self.client_name}'", 404)

        if client_type:
            client_obj = client_group.get(client_type)
            if not client_obj:
                logger.warning(f"Unknown client type '{client_type}' for {self.client_name}")
                return None, self.error(f"Unknown client type '{client_type}'", 404)

            logger.debug(f"Using client '{self.client_name}' of type '{client_type}'")
            return client_obj, None

        logger.debug(f"Using client group '{self.client_name}' (all clients)")
        return client_group, None

    # ────────────────────────────────────────────────
    # ✅ Унифицированные ответы API
    # ────────────────────────────────────────────────
    def success(self, data: Any = None, code: int = 200, message: str = "OK") -> Response:
        """
        Возвращает успешный JSON-ответ в едином формате.
        """
        payload = {
            "status": "success",
            "code": code,
            "message": message,
            "data": data,
        }
        return jsonify(payload), code

    def error(self, message: str, code: int = 500, details: Optional[Any] = None) -> Response:
        """
        Возвращает ошибку в стандартизированном JSON-формате.
        """
        logger.error(f"[BaseRoute] Error {code}: {message}")
        payload = {
            "status": "error",
            "code": code,
            "message": str(message),
        }
        if details:
            payload["details"] = details
        return jsonify(payload), code

    # ────────────────────────────────────────────────
    # 🔍 Проверка обязательных параметров запроса
    # ────────────────────────────────────────────────
    def validate_params(self, *required_fields: str) -> Optional[Response]:
        """
        Проверяет наличие обязательных параметров в request.args.
        Если хотя бы один отсутствует — возвращает error().
        """
        missing = [f for f in required_fields if not request.args.get(f)]
        if missing:
            return self.error(f"Missing required parameters: {', '.join(missing)}", 400)
        return None

