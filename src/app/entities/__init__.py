from .company import CompanyEntity
from .project import ProjectEntity
from .worker import WorkerEntity

from .message import MessageBodyEntity, MessageAttachmentEntity, MessageEntity
from .payment import PaymentEntity
from .order import OrderEntity
from .seller import SellerEntity
from .delivery import DeliveryEntity
from .order_item import OrderItemEntity

from .invoice import InvoiceEntity


__all__ = [
    CompanyEntity,
    ProjectEntity,
    WorkerEntity,

    MessageBodyEntity, MessageAttachmentEntity, MessageEntity,
    PaymentEntity,
    OrderEntity,
    SellerEntity,
    DeliveryEntity,
    OrderItemEntity,

    InvoiceEntity,
]


# Message (1) ──── (N) Invoice (MessageAttachmentEntity)
# 
# Message (1) ──── (1) Payment ──── (N) Order
#                                      ├─── (1) Seller
#                                      ├─── (1) Delivery
#                                      └─── (N) OrderItem
# 
# Payment (1) ──── (1) Invoice
# 
# Company (1)
#        ├─── (N) Worker
#        ├─── (N) Project
#        ├─── (N) Customer (Company)
#        ├─── (N) Subcontractors (Company)
#        └─── (N) Payment