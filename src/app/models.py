import pandas as pd
from dataclasses import dataclass, asdict, field
from typing import Optional, Dict, List
from datetime import datetime


@dataclass
class OrderItemData:
    item_name: str
    item_id: Optional[str] = None
    item_quantity: Optional[int] = None
    item_price: Optional[float] = None
    # sum: Optional[float] = None
    seller_id: Optional[str] = None
    allegro_order_id: Optional[str] = None
    item_link: Optional[str] = None
    delivery_id: Optional[str] = None
    delivery_address: Optional[str] = None
    delivery_date: Optional[str] = None

@dataclass
class OrderData:
    message_id: Optional[str] = None
    sale_date: Optional[str] = None
    sale_month: Optional[str] = None

    payment_method: Optional[float] = None
    payment_summ: Optional[float] = None
    payment_term: Optional[str] = None
    allegro_payment_id: Optional[str] = None

    allegro_order_id: Optional[str] = None
    worker: Optional[str] = None
    project_address: Optional[str] = None
    project_name: Optional[str] = None
    worker_phone: Optional[str] = None

    seller_id: Optional[str] = None
    seller_phone: Optional[str] = None
    seller_email: Optional[str] = None

    allegro_order_link: Optional[str] = None
    seller_link: Optional[str] = None
    has_invoice: bool = False
    invoice_link: Optional[str] = None

@dataclass
class ForBuildInvoiceItem:
    """Одна строка из таблицы товаров"""
    lp: str
    index: str
    name: str
    quantity: str
    unit_price: str
    net_value: str
    vat_rate: str
    gross_value: str

@dataclass
class ForBuildInvoice:
    invoice_number: str
    seller: str
    buyer: str
    issue_date: str
    sale_date: str
    payment_term: str
    construction: str
    address: str
    responsible: str
    items: list  # список PdfInvoiceItem

    def to_records(self):
        """Разворачивает в список словарей для DataFrame."""
        base = asdict(self)
        items = base.pop("items", [])
        records = []
        for item in items:
            if hasattr(item, "__dataclass_fields__"):
                records.append({**base, **asdict(item)})
            elif isinstance(item, dict):
                records.append({**base, **item})
        if not records:
            records.append(base)
        return records

@dataclass
class UserInfo:
    """
    Универсальная модель пользователя, применимая для работы с Graph API,
    SharePoint, внутренними сервисами и базой данных.
    """
    id: Optional[str] = None                     # Уникальный идентификатор (Graph userId, AD Object ID)
    user_principal_name: Optional[str] = None    # UPN (например, "ivan.ivanov@sblgroup.pl")
    display_name: Optional[str] = None           # Отображаемое имя (ФИО)
    given_name: Optional[str] = None             # Имя
    surname: Optional[str] = None                # Фамилия
    mail: Optional[str] = None                   # Почтовый адрес (если отличается от UPN)
    job_title: Optional[str] = None              # Должность
    department: Optional[str] = None             # Отдел
    office_location: Optional[str] = None        # Офис/филиал
    phone: Optional[str] = None                  # Рабочий телефон
    mobile_phone: Optional[str] = None           # Мобильный телефон
    manager_id: Optional[str] = None             # Руководитель (ID)
    hr_documents_url: Optional[str] = None       # Путь к файлам документов HR
    hr_department: Optional[str] = None          # Отдел (Фирма трудоустройства)
    created_time: Optional[datetime] = field(default_factory=datetime.utcnow)
    extra: Dict[str, str] = field(default_factory=dict)  # Для произвольных полей

    # --------- Утилитарные методы ----------
    def to_dict(self) -> Dict:
        """Возвращает словарь всех данных пользователя."""
        data = asdict(self)
        # преобразуем datetime в ISO-строку
        if isinstance(data.get("created_time"), datetime):
            data["created_time"] = data["created_time"].isoformat()
        return data

    @classmethod
    def from_graph(cls, user_json: Dict):
        """
        Создаёт экземпляр UserInfo из Graph API user JSON.
        """
        return cls(
            id=user_json.get("id"),
            user_principal_name=user_json.get("userPrincipalName"),
            display_name=user_json.get("displayName"),
            given_name=user_json.get("givenName"),
            surname=user_json.get("surname"),
            mail=user_json.get("mail"),
            job_title=user_json.get("jobTitle"),
            department=user_json.get("department"),
            office_location=user_json.get("officeLocation"),
            phone=user_json.get("businessPhones", [None])[0] if user_json.get("businessPhones") else None,
            mobile_phone=user_json.get("mobilePhone"),
        )

    @classmethod
    def from_sharepoint(cls, sp_json: Dict):
        """
        Создаёт экземпляр UserInfo из SharePoint REST или Graph ответа.
        """
        return cls(
            id=str(sp_json.get("Id") or sp_json.get("id")),
            display_name=sp_json.get("Title") or sp_json.get("Name"),
            mail=sp_json.get("Email"),
            user_principal_name=sp_json.get("LoginName"),
            job_title=sp_json.get("JobTitle"),
            department=sp_json.get("Department"),
        )

    def __str__(self):
        return f"{self.display_name or self.user_principal_name or self.id}"

@dataclass
class MessageBody:
    client: object
    user_id: str
    message_id: str
    contentType: Optional[str] = field(default=None)
    _content: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def content(self) -> Optional[str]:
        """Ленивая загрузка содержимого письма."""
        if self._content is None:
            url = f"/users/{self.user_id}/messages/{self.message_id}?$select=body"
            data = self.client.get(url).json().get("body", {})
            self.contentType = data.get("contentType")
            self._content = data.get("content")
        return self._content

    def to_dict(self) -> dict:
        return {
            "body_contentType": self.contentType,
            "body_content": self.content
        }

@dataclass
class MessageAttachment:
    client: object
    user_id: str
    message_id: str
    attachment_id: str
    name: str
    contentType: str
    size: int
    _contentBytes: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def contentBytes(self) -> Optional[str]:
        """Ленивая загрузка контента вложения."""
        if self._contentBytes is None:
            url = f"/users/{self.user_id}/messages/{self.message_id}/attachments/{self.attachment_id}"
            self._contentBytes = self.client.get(url).json().get("contentBytes")
        return self._contentBytes

    def to_dict(self) -> dict:
        return {
            "attachment_name": self.name,
            "contentType": self.contentType,
            "size": self.size,
            "contentBytes": self.contentBytes
        }

@dataclass
class Message:
    client: object
    user_id: str
    message_id: str
    subject: str
    sender: str
    receivedDateTime: str
    attachments: List[MessageAttachment] = field(default_factory=list)
    body: Optional[object] = field(default=None, init=False, repr=False)

    @property
    def get_body(self):
        if self.body is None:
            self.body = MessageBody(client=self.client, user_id=self.user_id, message_id=self.message_id)
        return self.body

    @property
    def get_attr(self):
        pass

    def to_dict(self) -> list[dict]:
        """Сообщение с телом и вложениями."""
        rows = []
        body_data = self.get_body.to_dict()
        if not self.attachments:
            rows.append({
                "message_id": self.message_id,
                "subject": self.subject,
                "sender": self.sender,
                "receivedDateTime": self.receivedDateTime,
                **body_data,
                "attachment_name": None,
                "contentType": None,
                "size": None,
                "contentBytes": None,
            })
        else:
            for att in self.attachments:
                rows.append({
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **body_data,
                    **att.to_dict(),
                })
        return rows

    def to_dict_without_body(self) -> list[dict]:
        """Сообщение без тела (только метаданные и вложения)."""
        rows = []
        if not self.attachments:
            rows.append({
                "message_id": self.message_id,
                "subject": self.subject,
                "sender": self.sender,
                "receivedDateTime": self.receivedDateTime,
                "attachment_name": None,
                "contentType": None,
                "size": None,
                "contentBytes": None,
            })
        else:
            for att in self.attachments:
                rows.append({
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **att.to_dict(),
                })
        return rows

def messages_to_dataframe(messages: List[Message], with_body: bool = True) -> pd.DataFrame:
    rows = []
    for msg in messages:
        rows.extend(msg.to_dict() if with_body else msg.to_dict_without_body())
    return pd.DataFrame(rows)

