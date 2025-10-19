from flask import jsonify
import logging

from app.my_clients.base_client import log_methods

logger = logging.getLogger("BaseRoute")

@log_methods
class BaseRoute:
    """Базовый класс для всех роутов. Содержит логику общих ответов и проверок."""

    def __init__(self, client_name: str):
        self.client_name = client_name

    def get_client(self, client_type: str = None):
        from app import clients

        if not self.client_name:
            return None, self.error("client_name not provided", 400)
        if self.client_name not in clients:
            logger.warning(f"Unknown client: {self.client_name}")
            return None, self.error(f"unknown client '{self.client_name}'", 404)

        client = clients[self.client_name]

        if client_type:
            if client_type not in client:
                logger.warning(f"Unknown client type '{client_type}' for {self.client_name}")
                return None, self.error(f"unknown client type '{client_type}'", 404)
            return client[client_type], None

        return client, None

    def success(self, data, code=200):
        return jsonify({"status": "success", "processed": data}), code

    def error(self, message, code=500):
        return jsonify({"status": "error", "errors": str(message)}), code
