from dataclasses import dataclass, field
from typing import Optional, List
from .seller import SellerEntity
from .delivery import DeliveryEntity
from .order_item import OrderItemEntity

@dataclass
class OrderEntity:
    order_id: Optional[str] = None
    payment_id: Optional[str] = None  # обратная связь

    seller: SellerEntity
    delivery: DeliveryEntity
    items: List[OrderItemEntity] = field(default_factory=list)
