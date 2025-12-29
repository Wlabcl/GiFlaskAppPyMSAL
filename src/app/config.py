import os
from dataclasses import dataclass


@dataclass
class PnPAppClientConfig:
    tenant_id: str = os.getenv("TENANT_ID", "be89eb18-45b5-42f4-9334-05ea5f870d64")

    client_name: str = "sblgroup"
    # client_display_name: str = "PnPApp"
    client_id: str = os.getenv("CLIENT_ID", "964439c7-5838-4139-9e99-5a1ccb03be5f")
    client_secret: str = os.getenv("CLIENT_SECRET", "slV8Q~76LZfgeykAfCNT7ZoZyk-Fv85eVzAyoaod")

    # site_url: str = os.getenv("SPO_SITE_URL")
    scope: str = "https://graph.microsoft.com/.default"

    base_url: str = "https://graph.microsoft.com/v1.0"
