from dataclasses import dataclass
from typing import Optional


@dataclass
class DeliveryEntity:
    delivery_id: Optional[str] = None
    order_id: Optional[str] = None  # обратная связь
    
    delivery_address: Optional[str] = None
    delivery_date: Optional[str] = None
