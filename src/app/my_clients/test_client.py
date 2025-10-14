from .base_client import GraphBaseClient, log_methods
from datetime import datetime
import pandas as pd
import base64
import requests


from dataclasses import dataclass, field
from typing import List, Optional
import pandas as pd

@dataclass
class MessageAttachment:
    client: object  # Graph API клиент
    user_id: str
    message_id: str
    attachment_id: str
    name: str
    contentType: str
    size: int
    _contentBytes: Optional[str] = field(default=None, init=False, repr=False)

    @property
    def contentBytes(self) -> Optional[str]:
        """Ленивая загрузка контента вложения (PDF)."""
        if self._contentBytes is None:
            url = f"/users/{self.user_id}/messages/{self.message_id}/attachments/{self.attachment_id}"
            resp = self.client.get(url).json()
            self._contentBytes = resp.get("contentBytes")
        return self._contentBytes

    def to_dict(self) -> dict:
        """Метод для экспорта данных в DataFrame."""
        return {
            "attachment_name": self.name,
            "contentType": self.contentType,
            "size": self.size,
            "contentBytes": self.contentBytes
        }

@dataclass
class Message:
    client: object  # Graph API клиент
    user_id: str
    message_id: str
    subject: str
    sender: str
    receivedDateTime: str
    attachments: List[MessageAttachment] = field(default_factory=list)
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    invoice_value: Optional[str] = None

    def to_dict(self) -> dict:
        """Превращаем письмо и вложения в dict для DataFrame."""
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
                "invoice_number": self.invoice_number,
                "invoice_date": self.invoice_date,
                "invoice_value": self.invoice_value
            })
        else:
            for att in self.attachments:
                row = {
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **att.to_dict(),
                    "invoice_number": self.invoice_number,
                    "invoice_date": self.invoice_date,
                    "invoice_value": self.invoice_value
                }
                rows.append(row)
        return rows

def messages_to_dataframe(messages: List[Message]) -> pd.DataFrame:
    """Конвертируем список Message в pandas DataFrame."""
    all_rows = []
    for msg in messages:
        all_rows.extend(msg.to_dict())
    return pd.DataFrame(all_rows)




@log_methods
class TestClient(GraphBaseClient):
    def __init__(self, auth, base_url):
        super().__init__(auth, base_url)
        self._resource = None

    def resource(self):
        if not self._resource:
            raise ValueError("Resource not set. Use set_resource('users' | 'sites').")
        return self._resource

    def set_resource(self, resource_name: str):
        allowed = {"users", "sites"}
        if resource_name not in allowed:
            raise ValueError(f"Unknown resource: {resource_name}")
        self._resource = resource_name
        return self  # чтобы можно было чейнить

# TODO: sender >> sender_domain
    def get_messages_with_attachments(
        self,
        user_id: str,
        year: int = None,
        month: int = None,
        excluded_prefixes: tuple = None,
        sender: str = None,
        file_extension: str = None,
    ) -> pd.DataFrame:
        """
        Универсальный метод выборки писем с вложениями.
        Возвращает pandas.DataFrame.
        """

        self.set_resource("users")

        excluded_prefixes = excluded_prefixes or ()
        base_filter = ["hasAttachments eq true"]

        # ---- фильтр по дате ----
        if year and month:
            start = datetime(year, month, 1).isoformat() + "Z"
            if month == 12:
                end = datetime(year + 1, 1, 1).isoformat() + "Z"
            else:
                end = datetime(year, month + 1, 1).isoformat() + "Z"
            base_filter.append(f"receivedDateTime ge {start} and receivedDateTime lt {end}")

        # ---- фильтр по отправителю ----
        if sender:
            base_filter.append(f"sender/emailAddress/address eq '{sender}'")

        # ---- собрать запрос ----
        filter_query = " and ".join(base_filter)
        url = (
            f"/{self.resource()}/{user_id}/messages?"
            f"$filter={filter_query}"
            f"&$select=id,subject,receivedDateTime,sender,hasAttachments"
            f"&$expand=attachments($select=id,name,contentType,size,isInline,lastModifiedDateTime)"
            f"&$top=50"
        )

        all_messages = []
        next_url = url

        while next_url:
            resp = self.get(next_url)
            data = resp.json()
            all_messages.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")
            if next_url and next_url.startswith(self.base_url):
                next_url = next_url.replace(self.base_url, "")

        messages_list  = []
        for msg in all_messages:
            msg_id = msg.get("id")
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime")
            sender_addr = msg.get("sender", {}).get("emailAddress", {}).get("address", "")
            attachments = msg.get("attachments", [])

            attachments_list = []
            for a in attachments:
                if a.get("@odata.type") != "#microsoft.graph.fileAttachment":
                    continue
                name = a.get("name", "")

                # фильтр по расширению
                if file_extension and not name.lower().endswith(file_extension.lower()):
                    continue

                # фильтр по исключённым префиксам
                if name.lower().startswith(excluded_prefixes):
                    continue

                attachments_list.append(
                    MessageAttachment(
                        client=self,
                        user_id=user_id,
                        message_id=msg_id,
                        attachment_id=a.get("id"),
                        name=name,
                        contentType=a.get("contentType"),
                        size=a.get("size")
                    )
                )

            # если файл не начинается с "Faktura VAT nr" — invoice поля None
            invoice_number = invoice_date = invoice_value = None
            if attachments_list and all(att.name.startswith("F") for att in attachments_list):
                invoice_number = invoice_date = invoice_value = "to_parse"

            message_obj = Message(
                client=self,
                user_id=user_id,
                message_id=msg_id,
                subject=subject,
                sender=sender_addr,
                receivedDateTime=date,
                attachments=attachments_list,
                invoice_number=invoice_number,
                invoice_date=invoice_date,
                invoice_value=invoice_value
            )

            messages_list.append(message_obj)

        # Конвертация в DataFrame
        df = messages_to_dataframe(messages_list)
        return df#.to_dict(orient="records")

    def upload_attachment_to_sharepoint(
        self,
        site_id: str,
        drive_id: str,
        attachment: MessageAttachment,
        folder_path: str = "",
    ):
        """
        Загружает одно вложение (PDF и т.п.) в библиотеку SharePoint.
        :param site_id: ID сайта SharePoint
        :param drive_id: ID библиотеки документов
        :param attachment: объект MessageAttachment
        :param folder_path: путь внутри библиотеки, например "Invoices/2025-10"
        :return: JSON-ответ Graph API
        """
        
        self.set_resource("sites")
        
        # декодируем контент
        content = base64.b64decode(attachment.contentBytes)
        filename = attachment.name

        # путь в библиотеке
        if folder_path:
            folder_path = folder_path.strip("/")

        upload_url = (
            f"/{self.resource()}/{site_id}/drives/{drive_id}/root:/{folder_path}/{filename}:/content"
            if folder_path
            else f"/sites/{site_id}/drives/{drive_id}/root:/{filename}:/content"
        )

        # PUT запрос для загрузки
        resp = requests.put(
            f"{self.base_url}{upload_url}",
            headers={"Authorization": f"Bearer {self.auth.get_token()}"},
            data=content,
        )

        if not resp.ok:
            raise RuntimeError(f"Ошибка загрузки {filename}: {resp.status_code} {resp.text}")
        return resp.json()

    def upload_all_attachments(
        self,
        site_id: str,
        drive_id: str,
        messages_df: pd.DataFrame,
        folder_path: str = "",
    ):
        """
        Загружает все вложения из DataFrame (pdf и т.п.) в SharePoint.
        :param site_id: ID сайта
        :param drive_id: ID библиотеки
        :param messages_df: DataFrame, полученный из get_messages_with_attachments()
        :param folder_path: путь в библиотеке (например: "Invoices/2025-10")
        """
        uploaded = []
        for _, row in messages_df.iterrows():
            if not row.get("contentBytes"):
                continue
            attachment = MessageAttachment(
                client=self,
                user_id=row["message_id"],  # технически не используется здесь
                message_id=row["message_id"],
                attachment_id=None,
                name=row["attachment_name"],
                contentType=row["contentType"],
                size=row["size"],
            )
            attachment._contentBytes = row["contentBytes"]
            try:
                info = self.upload_attachment_to_sharepoint(site_id, drive_id, attachment, folder_path)
                uploaded.append({
                    "name": row["attachment_name"],
                    "status": "uploaded",
                    "url": info.get("webUrl", "")
                })
            except Exception as e:
                uploaded.append({
                    "name": row["attachment_name"],
                    "status": "error",
                    "error": str(e)
                })
        return uploaded

