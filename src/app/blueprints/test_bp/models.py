from dataclasses import dataclass, asdict, field
from typing import Optional, Dict
from datetime import datetime

# {hostname},{site_collection_id},{site_id}
test_info = {
    "sites": {
        "sbl_gruop_hub_site_id": "sblgroupspzoo.sharepoint.com,c4961bf1-06ec-4bfc-8978-36d2e31fefc7,4df206ba-3cf7-4e02-8ffc-5ef199d8836f",
        "sbl_hr_site_id": "sblgroupspzoo.sharepoint.com,cc6a09e9-4f2f-476e-9ab7-7d87bd78f000,93327250-5859-4a4c-8602-790a2eeb3ae8",
        "sbl_inwestycji_id": "sblgroupspzoo.sharepoint.com,81c65e92-53c5-4a19-8afd-dd44e479aa41,93327250-5859-4a4c-8602-790a2eeb3ae",
        "sbl_site_id": "sblgroupspzoo.sharepoint.com,b5464c56-0025-4782-9f2b-6604cd428b3c,5e59d4e4-526a-4f0a-8ec4-da078284370c"
    },
    "drives": {
        "FinanceData_drive_id": "b!8RuWxOwG_EuJeDbS4x_vx7oG8k33PAJOj_xe8ZnYg299OOAJj_TtR6yQhhmXQn7W",
        "Dokumenty_Pracowników_HR_drive_id": "b!6QlqzC9Pbkeat32HvXjwAFByMpNZWExKhgJ5Ci7rOuiWvZ0wMHVPSYxrXH3gnY9o",
        "Documents_drive_id": "b!VkxGtSUAgkefK2YEzUKLPOTUWV5qUgpPjsTaB4KENwwu14eYwGSjR5leNma0GawI"
    },
    "lists": {
        "FinanceData_list_id": "09e0387d-f48f-47ed-ac90-861997427ed6",
        "Shared_Documents_list_id": "9887d72e-64c0-47a3-995e-3666b419ac08",
        "Lista Pracownikw": "60c55387-c082-409a-bd28-ac1f34953abb",
    },
    "items": {
        "folder_id": "5834"
    }
}

target_list_id = "60c55387-c082-409a-bd28-ac1f34953abb"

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


