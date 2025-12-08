from dataclasses import dataclass
from typing import Optional


@dataclass
class InvoiceEntity:
    invoice_id: Optional[str] = None
    message_id: Optional[str] = None  # обратная связь
    payment_id: Optional[str] = None  # обратная связь
