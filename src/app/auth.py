from msal import ConfidentialClientApplication
import logging

logger = logging.getLogger("GraphAuth")

class GraphAuth:
    def __init__(self, client_id, client_secret, tenant_id):
        self.client_id = client_id
        self.client_secret = client_secret
        self.tenant_id = tenant_id
        self.authority = f"https://login.microsoftonline.com/{tenant_id}"
        self.scope = ["https://graph.microsoft.com/.default"]
        self.app = ConfidentialClientApplication(
            client_id=self.client_id,
            authority=self.authority,
            client_credential=self.client_secret
        )
        self.token_cache = None

    def get_token(self) -> str:
        if not self.token_cache or "access_token" not in self.token_cache:
            self.token_cache = self.app.acquire_token_for_client(scopes=self.scope)
            if "access_token" not in self.token_cache:
                error = self.token_cache.get("error_description", "Unknown")
                logger.error(f"Ошибка получения токена: {error}")
                raise RuntimeError(error)
        return self.token_cache["access_token"]
