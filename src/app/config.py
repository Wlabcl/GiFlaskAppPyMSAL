import os
from dataclasses import dataclass


@dataclass
class PnPAppClientConfig:
    tenant_id: str = os.getenv("TENANT_ID")

    client_name: str = "sblgroup"
    # client_display_name: str = "PnPApp"
    client_id: str = os.getenv("CLIENT_ID")
    client_secret: str = os.getenv("CLIENT_SECRET")

    # site_url: str = os.getenv("SPO_SITE_URL")
    scope: str = "https://graph.microsoft.com/.default"

    base_url: str = "https://graph.microsoft.com/v1.0"
