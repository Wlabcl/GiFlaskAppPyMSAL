from dataclasses import dataclass
from typing import Optional


@dataclass
class OrderItemEntity:
    item_id: Optional[str] = None
    order_id: Optional[str] = None  # обратная связь
    
    item_name: Optional[str] = None
    item_quantity: Optional[int] = None
    item_price: Optional[float] = None
    # item_serial_number: Optional[str] = None
    # item_category: Optional[str] = None