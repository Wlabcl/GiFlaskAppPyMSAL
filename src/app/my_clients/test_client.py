import json
import pandas as pd
import base64
from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
from urllib.parse import quote

from app.logs.logger import log_methods, logger
from .base_client import GraphBaseClient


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
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    invoice_value: Optional[str] = None

    def to_dict(self) -> list[dict]:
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
                rows.append({
                    "message_id": self.message_id,
                    "subject": self.subject,
                    "sender": self.sender,
                    "receivedDateTime": self.receivedDateTime,
                    **att.to_dict(),
                    "invoice_number": self.invoice_number,
                    "invoice_date": self.invoice_date,
                    "invoice_value": self.invoice_value
                })
        return rows

def messages_to_dataframe(messages: List[Message]) -> pd.DataFrame:
    all_rows = []
    for msg in messages:
        all_rows.extend(msg.to_dict())
    return pd.DataFrame(all_rows)



@log_methods
class TestClient(GraphBaseClient):
    def __init__(self, auth, base_url):
        super().__init__(auth, base_url)
        self._resource = None

    def set_resource(self, name: str):
        allowed = {"users", "sites"}
        if name not in allowed:
            raise ValueError(f"Unknown resource: {name}")
        self._resource = name
        return self

    def resource(self):
        if not self._resource:
            raise ValueError("Resource not set. Use set_resource('users' | 'sites').")
        return self._resource

    # ─────────────────────────────────────────────────────
    # 🔹 ForBuild
    # ─────────────────────────────────────────────────────

    def get_messages_with_attachments(
        self,
        user_id: str,
        year: int = None,
        month: int = None,
        excluded_prefixes: tuple = (),
        sender: str = None,
        file_extension: str = None,
    ) -> pd.DataFrame:
        """Выборка писем с вложениями и преобразование в DataFrame."""

        self.set_resource("users")

        base_filter = ["hasAttachments eq true"]

        if year and month:
            start = datetime(year, month, 1).isoformat() + "Z"
            end = datetime(year + (month == 12), (month % 12) + 1, 1).isoformat() + "Z"
            base_filter.append(f"receivedDateTime ge {start} and receivedDateTime lt {end}")

        if sender:
            base_filter.append(f"sender/emailAddress/address eq '{sender}'")

        filter_query = " and ".join(base_filter)
        url = (
            f"/{self.resource()}/{user_id}/messages?"
            f"$filter={filter_query}"
            f"&$select=id,subject,receivedDateTime,sender,hasAttachments"
            f"&$expand=attachments($select=id,name,contentType,size,isInline,lastModifiedDateTime)"
            f"&$top=999"
        )

        messages_list = []
        for msg in self._paginate(url):
            msg_id = msg.get("id")
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime")
            sender_addr = self._safe_get(msg, "sender", "emailAddress", "address", default="")
            attachments = msg.get("attachments", [])

            attachments_list = []
            for a in attachments:
                if a.get("@odata.type") != "#microsoft.graph.fileAttachment":
                    continue

                name = a.get("name", "").strip()
                if file_extension and not name.lower().endswith(file_extension.lower()):
                    continue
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
                        size=a.get("size"),
                    )
                )

            invoice_number = invoice_date = invoice_value = None
            if attachments_list and all(att.name.startswith("F") for att in attachments_list):
                invoice_number = invoice_date = invoice_value = "to_parse"

            messages_list.append(
                Message(
                    client=self,
                    user_id=user_id,
                    message_id=msg_id,
                    subject=subject,
                    sender=sender_addr,
                    receivedDateTime=date,
                    attachments=attachments_list,
                    invoice_number=invoice_number,
                    invoice_date=invoice_date,
                    invoice_value=invoice_value,
                )
            )

        return messages_to_dataframe(messages_list)

    def upload_attachment_to_sharepoint(self, site_id: str, drive_id: str, attachment: MessageAttachment, folder_path: str = ""):
        """Загружает одно вложение в SharePoint."""
        self.set_resource("sites")

        content = base64.b64decode(attachment.contentBytes)
        filename = attachment.name
        folder_path = folder_path.strip("/") if folder_path else ""
        endpoint = (
            f"/{self.resource()}/{site_id}/drives/{drive_id}/root:/{folder_path}/{filename}:/content"
            if folder_path
            else f"/sites/{site_id}/drives/{drive_id}/root:/{filename}:/content"
        )

        return self.upload_file(endpoint, content, content_type=attachment.contentType)

    def upload_all_attachments(self, site_id: str, drive_id: str, messages_df: pd.DataFrame, folder_path: str = ""):
        """Массовая загрузка вложений в SharePoint."""
        uploaded = []
        for _, row in messages_df.iterrows():
            if not row.get("contentBytes"):
                continue

            attachment = MessageAttachment(
                client=self,
                user_id=row.get("message_id", ""),
                message_id=row.get("message_id", ""),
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
        return pd.DataFrame(uploaded)

    # ─────────────────────────────────────────────────────
    # 🔹 Drivers
    # ─────────────────────────────────────────────────────

    def explore_drive_items(
        self,
        url_name: str,
        drive_name: str,
        folder_path: str = "",
        max_depth: int = None,
        current_depth: int = 0,
        include: str = "all",
        site_web_url: str = None,
    ) -> pd.DataFrame:
        """
        Рекурсивно исследует библиотеку документов SharePoint (Drive)
        и возвращает её содержимое в виде DataFrame, включая полный webUrl каждого элемента.

        Args:
            site_id (str): Идентификатор сайта SharePoint.
            drive_id (str): Идентификатор библиотеки документов (drive).
            folder_path (str, optional): Относительный путь внутри библиотеки.
            max_depth (int, optional): Максимальная глубина обхода (0 — только текущая папка).
            current_depth (int, internal): Текущая глубина рекурсии (служебный параметр).
            include (str, optional): Что включать в результат:
                - "all" (по умолчанию) — и файлы, и папки;
                - "folders" — только папки;
                - "files" — только файлы.
            site_web_url (str, optional): Полный URL сайта (например, "https://sblgroupspzoo.sharepoint.com/sites/aaa-group").
                Если не указан, будет получен автоматически по site_id.

        Returns:
            pandas.DataFrame: Таблица с элементами:
                id, name, path (относительный путь),
                fullUrl (полный webUrl),
                type, childCount, depth.
        """
        self.set_resource("sites")
        site_id = self.find_site_by_name(url_name=url_name).get("id")
        drive_id = self.find_drive_by_name(site_id=site_id, drive_name=drive_name).get("id")

        items = []

        if max_depth is not None and current_depth > max_depth:
            return pd.DataFrame(items)

        if site_web_url is None:
            site_info = self.get(f"/{self.resource()}/{site_id}").json()
            site_web_url = site_info.get("webUrl")

        endpoint = f"/{self.resource()}/{site_id}/drives/{drive_id}/root"
        endpoint += f":/{folder_path}:/children" if folder_path else "/children"

        for item in self._paginate(endpoint):
            name = item.get("name")
            rel_path = f"{folder_path}/{name}" if folder_path else name
            is_folder = "folder" in item
            is_file = "file" in item or not is_folder

            if include == "folders" and not is_folder:
                continue
            if include == "files" and not is_file:
                continue

            if "webUrl" in item:
                full_url = item["webUrl"]
            else:
                encoded_path = quote(rel_path.strip("/"))
                full_url = f"{site_web_url}/Shared%20Documents/{encoded_path}"

            record = {
                "id": item.get("id"),
                "item_name": name,
                "drive_path": rel_path,
                "url_path": full_url,
                "type": "folder" if is_folder else "file",
                "childCount": self._safe_get(item, "folder", "childCount"),
                "depth": current_depth,
            }
            items.append(record)

            if is_folder:
                sub_items_df = self.explore_drive_items(
                    url_name=url_name,
                    drive_name=drive_name,
                    folder_path=rel_path,
                    max_depth=max_depth,
                    current_depth=current_depth + 1,
                    include=include,
                    site_web_url=site_web_url,
                )
                items.extend(sub_items_df.to_dict("records"))

        return pd.DataFrame(items)

    # ─────────────────────────────────────────────────────
    # 🔹 Вспомогательные внутренние методы
    # ─────────────────────────────────────────────────────

    def find_site_by_name(self, url_name: str) -> json:
        self.set_resource("sites")

        url_name = url_name.strip().lower()
        resp = self.get(f"/{self.resource()}/sblgroupspzoo.sharepoint.com:/sites/{url_name}").json()

        return resp

    def find_drive_by_name(self, site_id: str, drive_name: str) -> json:
        """Возвращает метаданные библиотеки документов (drive) по имени."""
        self.set_resource("sites")

        drive_name = drive_name.strip().lower()
        for drive in self._paginate(f"/{self.resource()}/{site_id}/drives"):
            if drive.get("name", "").lower() == drive_name:
                return drive
        return None


