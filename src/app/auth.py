from msal import ConfidentialClientApplication
from .config import PnPAppClientConfig
from logger import logger


class GraphAuth:
    def __init__(self, cfg: PnPAppClientConfig):
        self.cfg = cfg
        self.app = ConfidentialClientApplication(
            client_id=cfg.client_id,
            authority=f"https://login.microsoftonline.com/{cfg.tenant_id}",
            client_credential=cfg.client_secret,
        )
        self.token_cache = None

    def get_token(self) -> str:
        if not self.token_cache or "access_token" not in self.token_cache:
            self.token_cache = self.app.acquire_token_for_client(
                scopes=[self.cfg.scope]
            )
            if "access_token" not in self.token_cache:
                error = self.token_cache.get("error_description", "Unknown")
                logger.error(f"Ошибка получения токена: {error}")
                raise RuntimeError(error)
        return self.token_cache["access_token"]
