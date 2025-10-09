from flask import jsonify
from app import clients

class BaseRoute:
    """Базовый класс для всех роутов. Содержит логику общих ответов и проверок."""

    def __init__(self, client_name: str):
        self.client_name = client_name

    # ---- Проверка клиента ----
    def get_client(self, client_type: str = None):
        if self.client_name not in clients:
            return None, self.error("unknown client", 404)
        client = clients[self.client_name]
        if client_type:
            if client_type not in client:
                return None, self.error(f"unknown client type '{client_type}'", 404)
            return client[client_type], None
        return client, None

    # ---- Стандартные ответы ----
    def success(self, data, code=200):
        return jsonify({"status": "success", "processed": data}), code

    def error(self, message, code=500):
        return jsonify({"status": "error", "errors": str(message)}), code