from dataclasses import dataclass, field
from typing import List, Optional
from .order import OrderEntity
from .project import ProjectEntity


@dataclass
class PaymentEntity:
    payment_id: Optional[str] = None  #  allegro_payment_id
    message_id: Optional[str] = None  # обратная связь
    project_id: Optional[str] = None  # обратная связь
    # invoice_id: Optional[str] = None  # обратная связь

    payment_method: Optional[str] = None
    payment_option: Optional[int] = None
    payment_delays: Optional[int] = None
    payment_term: Optional[str] = None  #  iso

    payment_netto_summ: Optional[float] = None
    payment_vat_rate: Optional[float] = None
    payment_summ: Optional[float] = None
    payment_summ_with_delays: Optional[float] = None
    
    payment_link: Optional[str] = None

    sale_date: Optional[str] = None  #  iso
    sale_month: Optional[str] = None  #  datetime
    sale_month_int: Optional[int] = None  #  number_month

    has_invoice: bool = False
    # has_paid: bool = False

    orders: List[OrderEntity] = field(default_factory=list)
