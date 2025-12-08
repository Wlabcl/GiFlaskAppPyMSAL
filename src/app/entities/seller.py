from dataclasses import dataclass
from typing import Optional


@dataclass
class SellerEntity:
    seller_id: Optional[str] = None
    order_id: Optional[str] = None  # обратная связь

    seller_phone: Optional[str] = None
    seller_email: Optional[str] = None
