from dataclasses import dataclass, field
from typing import Optional, List
from .seller import SellerEntity
from .delivery import DeliveryEntity
from .order_item import OrderItemEntity
from .project import ProjectEntity


@dataclass
class OrderEntity:
    seller: SellerEntity
    delivery: DeliveryEntity
    recipient: ProjectEntity
    
    order_id: Optional[str] = None
    payment_id: Optional[str] = None  # обратная связь

    # items: List[OrderItemEntity] = field(default_factory=list)
