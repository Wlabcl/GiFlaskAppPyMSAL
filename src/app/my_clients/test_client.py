import pandas as pd
import base64
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime
import time
from urllib.parse import quote

from app.logs.logger import log_methods, logger
from .base_client import GraphBaseClient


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

    def get_messages_with_attachments(self, user_id: str, year: int = None, month: int = None, excluded_prefixes: tuple = (), sender: str = None, file_extension: str = None) -> pd.DataFrame:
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
            f"&$top=70"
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

            messages_list.append(
                Message(
                    client=self,
                    user_id=user_id,
                    message_id=msg_id,
                    subject=subject,
                    sender=sender_addr,
                    receivedDateTime=date,
                    attachments=attachments_list,
                )
            )

        return messages_to_dataframe(messages_list, with_body=False)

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

    def find_site_by_name(self, url_name: str) -> dict:
        self.set_resource("sites")

        url_name = url_name.strip().lower()
        resp = self.get(f"/{self.resource()}/sblgroupspzoo.sharepoint.com:/sites/{url_name}").json()

        return resp

    def find_drive_by_name(self, site_id: str, drive_name: str) -> dict:
        """Возвращает метаданные библиотеки документов (drive) по имени."""
        self.set_resource("sites")

        drive_name = drive_name.strip().lower()
        for drive in self._paginate(f"/{self.resource()}/{site_id}/drives"):
            if drive.get("name", "").lower() == drive_name:
                return drive
        return None

    def find_list_by_name(self, site_id: str, list_name: str) -> dict:
        """
        Возвращает объект списка SharePoint по его имени.

        Args:
            site_id (str): Идентификатор сайта.
            list_name (str): Отображаемое имя списка (displayName).

        Returns:
            dict: JSON-объект списка или {} если не найден.
        """
        self.set_resource("sites")
        lists = self.get_lists(site_id)

        for lst in lists:
            if lst.get("displayName", "").lower() == list_name.lower():
                return lst
        return {}

    # ─────────────────────────────────────────────────────
    # 🔹 Базовые методы работы со списками 
    # ─────────────────────────────────────────────────────
    def create_list(self, site_id: str, name: str, description: str = "", template: str = "genericList"):
        payload = {
            "displayName": name,
            "description": description,
            "list": {"template": template},
        }
        return self.post(f"/{self.resource()}/{site_id}/lists", json=payload).json()

    def update_list(self, site_id: str, list_id: str, updates: dict):
        return self.patch(f"/{self.resource()}/{site_id}/lists/{list_id}", json=updates).json()

    def delete_list(self, site_id: str, list_id: str):
        return self.delete(f"/{self.resource()}/{site_id}/lists/{list_id}")

    def get_lists(self, site_id: str):
        """Возвращает все списки на сайте."""
        return list(self._paginate(f"/{self.resource()}/{site_id}/lists"))

    def get_list_columns(self, site_id: str, list_id: str):
        return list(self._paginate(f"/{self.resource()}/{site_id}/lists/{list_id}/columns"))

    def add_list_items_old(self, site_id: str, list_id: str, items: list[dict]):
        def normalize_fields(rec: dict) -> dict:
            numeric_fields = [
                "quantity", "unit_price", "net_value",
                "gross_value", "vat_rate", "lp"
            ]
            date_fields = ["issue_date", "sale_date"]

            result = {}
            for k, v in rec.items():
                if k in numeric_fields:
                    if v is None:
                        result[k] = None
                    else:
                        # Убираем пробелы и заменяем запятые на точки
                        try:
                            result[k] = float(str(v).replace(" ", "").replace(",", "."))
                        except ValueError:
                            result[k] = None

                elif k in date_fields:
                    # Только дата в формате YYYY-MM-DD
                    if isinstance(v, str):
                        result[k] = v.split("T")[0] if "T" in v else v
                    else:
                        result[k] = v

                else:
                    result[k] = v

            # Поле Title обязательно
            result["Title"] = rec.get("invoice_number", "Без названия")
            return result

        for item in items:
            normalized = normalize_fields(item)
            self.post(
                f"/{self.resource()}/{site_id}/lists/{list_id}/items",
                json={"fields": normalized}
            )
            time.sleep(0.5)

        return {"status": "success", "added": len(items)}


    def add_list_items(self, site_id: str, list_id: str, items: list[dict], ctype_name="Pracownik"):
        for item in items:
            payload = {
                "fields@odata.type": f"SP.Data.{ctype_name}Item",
                "fields": item,
            }
            self.post(f"/sites/{site_id}/lists/{list_id}/items", json=payload)
            time.sleep(0.3)
        return {"status": "success", "added": len(items)}

    # ─────────────────────────────────────────────────────
    # 🔹 Базовые методы работы со контент-тайпы 
    # ─────────────────────────────────────────────────────

    def get_content_type_columns(self, site_id: str, content_type_id: str):
        return list(self._paginate(f"/{self.resource()}/{site_id}/contentTypes/{content_type_id}/columns"))

    def add_content_type_column(self, site_id: str, content_type_id: str, name: str, column_type: str = "text", **kwargs):
        payload = {"name": name, column_type: {**kwargs}}
        return self.post(f"/{self.resource()}/{site_id}/contentTypes/{content_type_id}/columns", json=payload).json()

    def attach_content_type_to_list(self, site_id: str, list_id: str, ctype_id: str):
        self.post(
            f"/sites/{site_id}/lists/{list_id}/contentTypes/addCopy",
            json={"contentType": ctype_id}
        )
        logger.info(f"📎 Content Type '{ctype_id}' подключён к списку {list_id}")

    # ─────────────────────────────────────────────────────
    # 🔹 Создание справочных списков для списка Pracownicy
    # ─────────────────────────────────────────────────────

    def create_reference_lists(self, site_id: str, lists_data: list[dict]):
        """Создаёт справочные списки и заполняет начальными данными."""
        created = {}
        for name, values in lists_data.items():
            lst = self.create_list(site_id, name, f"Lista {name.lower()}")
            self.add_list_items(site_id, lst["id"], [{"Title": v} for v in values])
            created[name] = lst["id"]
            logger.info(f"Createl list: {name} with id: {lst["id"]}")
        return created

    # ─────────────────────────────────────────────────────
    # 🔹 Создание списка Pracownicy 
    # ─────────────────────────────────────────────────────

    def create_employees_list(self, site_id: str, lookup_refs: dict):
        """Создаёт список 'Pracownicy' с полями текст, lookup и hyperlink."""
        employees = self.create_list(site_id, "Pracownicy", "Lista pracowników")
        list_id = employees["id"]

        # Простые поля
        for name in ["Nazwisko", "Imię"]:
            self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={"name": name, "text": {}})

        # Lookup поля
        # for field, ref in {
        #     "Firma": lookup_refs["Firmy"],
        #     "Stanowisko": lookup_refs["Stanowiska"],
        #     "Obywatelstwo": lookup_refs["Obywatelstwa"],
        # }.items():
        #     self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={
        #         "name": field,
        #         "lookup": {"listId": ref, "columnName": "Title"},
        #     })

        # # Поле "Dokument" как текст (с гиперссылкой)
        # self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={
        #     "name": "Dokument",
        #     "text": {"allowMultipleLines": False, "appendChangesToExistingText": False},
        #     "displayName": "Dokument"
        # })

        print("✅ Lista 'Pracownicy' została utworzona.")
        return list_id

    def add_employees_to_list_test(self, site_id: str, list_id: str, employees: list[dict]):
        """
        Добавляет элементы (сотрудников) в список SharePoint "Pracownicy".

        Args:
            site_id (str): ID сайта SharePoint.
            list_id (str): ID списка.
            employees (list[dict]): список данных сотрудников.
        """
        added = []
        for emp in employees:
            try:
                item_payload = {
                    "fields": {
                        "Title": f"{emp['surname']} {emp['given_name']}",
                        "Nazwisko": emp.get("surname"),
                        "Imię": emp.get("given_name"),
                        "tmpF": emp.get("hr_department"),
                        # "Stanowisko": emp.get("job_title"),
                        # "Obywatelstwo": emp.get("department"),
                        "tmpD": f"{emp.get('hr_documents_url')}",
                    }
                }

                endpoint = f"/sites/{site_id}/lists/{list_id}/items"
                response = self.post(endpoint, json=item_payload).json()
                added.append(response)

            except Exception as e:
                logger.error(f"❌ Ошибка при добавлении {emp['display_name']}: {e}")

        logger.info(f"✅ Добавлено {len(added)} сотрудников в список.")
        return added
# --------------------------------
    def get_sites(self) -> pd.DataFrame:
        """Возвращает DataFrame со списком сайтов."""
        self.set_resource("sites")
        data = self.get(f"/{self.resource()}").json().get("value", [])
        return data

    def get_site_columns(self, site_id: str):
        data = self.get(f"/{self.resource()}/{site_id}/columns").json().get("value", [])
        return data

    def get_colunm_group_fields(self, url_name: str = "contentTypeHub", colunm_group: str = "ew_pr"):
        self.set_resource("sites")
        site_id = self.find_site_by_name(url_name).get("id")
        resp = self.get_site_columns(site_id)
        data = [
            {
                "columnGroup": col.get("columnGroup"),
                "defaultValue": col.get("defaultValue", {}).get("value"),
                "displayName": col.get("displayName"),
                "name": col.get("name"),
                "id": col.get("id"),
            }
            for col in resp
            if col.get("columnGroup") == colunm_group
        ]

        return data

    def add_site_column_choice(
        self,
        site_id: str,
        display_name: str,
        internal_name: str,
        description: str,
        column_group: str,
        choices: list[str],
        default_value: str = None,
    ):
        """
        Добавляет выпадающий список (Choice column) на сайт (site-level column).
        Эквивалент добавления поля в Content Type Hub.

        Args:
            site_id (str): ID сайта (например 'sblgroupspzoo.sharepoint.com,....')
            display_name (str): Отображаемое имя колонки в UI.
            internal_name (str): Внутреннее имя (без пробелов, можно с кодами типа '_x0030_1.MM').
            description (str): Описание поля.
            column_group (str): Группа колонок в интерфейсе (например 'ew_pr').
            choices (list[str]): Список допустимых значений.
            default_value (str): Значение по умолчанию (если есть).
        """

        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "required": False,
            "hidden": False,
            "enforceUniqueValues": False,
            "choice": {
                "allowTextEntry": False,
                "choices": choices,
                "displayAs": "dropDownMenu"
            }
        }

        if default_value:
            payload["defaultValue"] = {"value": default_value}

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)

        logger.info(f"✅ Добавлено новое поле '{resp.get("displayName")}' ({resp.get("name")}) с ид '{resp.get("id")}'")
        return resp

    def add_site_column_calculated(
        self,
        site_id: str,
        display_name: str,
        internal_name: str,
        description: str,
        column_group: str,
        formula: str,
        return_type: str = "number",
    ):
        """
        Добавляет вычисляемую колонку (calculated) на сайт SharePoint.

        Args:
            site_id (str): ID сайта
            display_name (str): Отображаемое имя
            internal_name (str): Внутреннее имя (без пробелов)
            description (str): Описание поля
            column_group (str): Группа
            formula (str): Формула SharePoint (в синтаксисе Excel)
            return_type (str): Тип результата ('text', 'number', 'dateTime', и т.д.)
        """

        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "calculated": {
                "formula": formula,
                "outputType": return_type,
            }
        }

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)

        logger.info(f"✅ Добавлена вычисляемая колонка '{display_name}'")
        return resp
# --------------------------------
    def add_site_column_text(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "text": {}  # обычное текстовое поле
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        logger.info(f"🧱 Создан текстовый столбец: {display_name}")
        return resp

    def add_site_column_number(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "number": {}
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        logger.info(f"🔢 Создан числовой столбец: {display_name}")
        return resp

    def add_site_column_datetime(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "dateTime": {"displayAs": "default", "format": "dateOnly"}
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        logger.info(f"📅 Создан столбец даты: {display_name}")
        return resp



@log_methods
class AdminClientSPO(GraphBaseClient):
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
            raise ValueError("Resource not set. Use set_resource('sites').")
        return self._resource

# --------------------------------
# Поиск по имени
    def find_site_by_name(self, url_name: str) -> dict:
        url_name = url_name.strip().lower()
        resp = self.get(f"/{self.resource()}/sblgroupspzoo.sharepoint.com:/sites/{url_name}").json()

        return resp

    def find_site_field_by_name(self, site_id: str, internal_name: str) -> dict:
        """
        Ищет поле (column) списка SharePoint по имени.

        Args:
            site_id (str): ID сайта.
            list_id (str): ID списка.
            field_name (str): Отображаемое имя или внутреннее имя поля.

        Returns:
            dict: JSON-объект поля или {} если ничего не найдено.
        """
        internal_name = internal_name.strip().lower()

        columns = self.get_all(f"/{self.resource()}/{site_id}/columns")

        for col in columns:
            internal = col.get("name", "").lower()

            if internal_name == internal:
                return col

        return {}

    def find_drive_by_name(self, site_id: str, drive_name: str) -> dict:
        """Возвращает метаданные библиотеки документов (drive) по имени."""
        drive_name = drive_name.strip().lower()
        for drive in self._paginate(f"/{self.resource()}/{site_id}/drives"):
            if drive.get("name", "").lower() == drive_name:
                return drive
        return None

    def find_list_by_name(self, site_id: str, list_name: str) -> dict:
        """
        Возвращает объект списка SharePoint по его имени.

        Args:
            site_id (str): Идентификатор сайта.
            list_name (str): Отображаемое имя списка (displayName).

        Returns:
            dict: JSON-объект списка или {} если не найден.
        """
        lists = self.get_lists(site_id)

        for lst in lists:
            if lst.get("displayName", "").lower() == list_name.lower():
                return lst
        return {}

# --------------------------------
# Создание
    def create_list(self, site_id: str, name: str, description: str = "default", template: str = "genericList"):
        """
        Создаёт список SharePoint, если он ещё не существует.

        Args:
            site_id (str): ID сайта.
            name (str): Имя списка (displayName).
            description (str, optional): Описание. По умолчанию 'default'.
            template (str, optional): Тип шаблона (genericList, documentLibrary и т.д.). По умолчанию 'genericList'.

        Returns:
            dict: Объект списка (существующий или созданный).
        """
        # Проверка существования списка
        existing_list = self.find_list_by_name(site_id, name)
        if existing_list:
            logger.info(f"⚠️ Список '{name}' уже существует (id={existing_list.get('id')}).")
            return existing_list

        # Создание нового списка
        payload = {
            "displayName": name,
            "description": description,
            "list": {"template": template},
            "contentTypesEnabled": True
        }

        resp = self.post(f"/{self.resource()}/{site_id}/lists", json=payload)
        if resp.status_code in (200, 201):
            time.sleep(0.3)
            logger.info(f"Создан текстовый столбец: {resp}")
            return resp.json()

        logger.error(f"❌ Ошибка при создании списка '{name}': {resp.status_code} {resp.text}")
        return {}
# Обновление
    def update_list_item(self, site_id: str, list_id: str, item_id: str, fields: dict) -> dict:
        """
        Обновляет метаданные (поля) элемента списка/библиотеки SharePoint.

        :param site_id: ID сайта SharePoint
        :param list_id: ID списка или библиотеки
        :param item_id: ID элемента списка (listItem)
        :param fields: Словарь полей для обновления, например:
                    {"AllegroOrderID": "12345", "SaleDate": "2025-11-14T12:00:00Z"}
        :return: Словарь с обновленным элементом
        """
        try:
            update_resp = self.patch(
                f"/sites/{site_id}/lists/{list_id}/items/{item_id}/fields",
                json=fields
            )
            return update_resp
        except Exception as e:
            print(f"Error updating list item: {e}")
            return {}
# Поля сайта
    def create_site_column_choice(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str, choices: list[str], default_value: str = None,):
        """
        Добавляет выпадающий список (Choice column) на сайт (site-level column).
        Эквивалент добавления поля в Content Type Hub.

        Args:
            site_id (str): ID сайта (например 'sblgroupspzoo.sharepoint.com,....')
            display_name (str): Отображаемое имя колонки в UI.
            internal_name (str): Внутреннее имя (без пробелов, можно с кодами типа '_x0030_1.MM').
            description (str): Описание поля.
            column_group (str): Группа колонок в интерфейсе (например 'ew_pr').
            choices (list[str]): Список допустимых значений.
            default_value (str): Значение по умолчанию (если есть).
        """

        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "required": False,
            "hidden": False,
            "enforceUniqueValues": False,
            "choice": {
                "allowTextEntry": False,
                "choices": choices,
                "displayAs": "dropDownMenu"
            }
        }

        if default_value:
            payload["defaultValue"] = {"value": default_value}

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан текстовый столбец: {resp}")
        return resp

    def create_site_column_calculated(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str, formula: str, return_type: str = "number",):
        """
        Добавляет вычисляемую колонку (calculated) на сайт SharePoint.

        Args:
            site_id (str): ID сайта
            display_name (str): Отображаемое имя
            internal_name (str): Внутреннее имя (без пробелов)
            description (str): Описание поля
            column_group (str): Группа
            formula (str): Формула SharePoint (в синтаксисе Excel)
            return_type (str): Тип результата ('text', 'number', 'dateTime', и т.д.)
        """

        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "calculated": {
                "formula": formula,
                "outputType": return_type,
            }
        }

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан текстовый столбец: {resp}")
        return resp

    def create_site_column_text(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "text": {}  # обычное текстовое поле
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан текстовый столбец: {resp}")
        return resp

    def create_site_column_number(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "number": {}
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан числовой столбец: {resp}")
        return resp

    def create_site_column_datetime(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "dateTime": {"displayAs": "default", "format": "dateOnly"}
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан столбец даты: {resp}")
        return resp
# ???
    def add_field_to_list(self, site_id: str, list_id: str, field_id: str):
        """
        Добавляет поле сайта в список по его internal_name.

        :param site_id: ID сайта
        :param list_id: ID списка
        :param field_internal_name: Internal name поля сайта
        :return: Ответ от API
        """
        url = f"/{self.resource()}/{site_id}/lists/{list_id}/columns/$ref"

        body = {
            "@odata.id": f"{self.base_url}/{self.resource()}/{site_id}/columns/{field_id}"
        }

        response = self.post(url, json=body)

        if response.status_code in (200, 201, 204):
            logger.info(f"Поле '{field_id}' успешно добавлено в список.")
        else:
            logger.error(f"Ошибка при добавлении поля '{field_id}': {response.text}")

        return response.json()

# Основные методы
    def create_invoice_base_site_columns(self, columns: list[tuple], site_id) -> list[dict]:
        """
        Создаёт набор site columns на сайте, предварительно проверяя, существует ли поле.

        Args:
            columns (list[tuple]): (displayName, internalName, fieldType, description)
            site_id (str)
            column_group (str)

        Returns:
            list[dict]: созданные или найденные ранее колонки
        """
        type_map = {
            "text": self.create_site_column_text,
            "number": self.create_site_column_number,
            "dateTime": self.create_site_column_datetime,
        }

        created = []

        for display, internal, ftype, desc, column_group in columns:
            existing = self.find_site_field_by_name(site_id, internal)
            if existing:
                logger.info(f"Field already exists: {internal}")
                created.append(existing)
                continue

            creator = type_map.get(ftype)
            if not creator:
                raise ValueError(f"Unsupported field type: {ftype}")

            column = creator(site_id, display, internal, desc, column_group)
            created.append(column)

        logger.info("count: %s, %s", len(created), created)
        return created

# --------------------------------
# Получить иформацию
    def get_lists(self, site_id: str):
        """Возвращает все списки на сайте."""
        return list(self._paginate(f"/{self.resource()}/{site_id}/lists"))

    def get_list_columns(self, site_id: str, list_id: str):
        return list(self._paginate(f"/{self.resource()}/{site_id}/lists/{list_id}/columns"))

    def get_drive_item(self, site_id: str, drive_id: str, file_id: str) -> dict:
        """
        Получает информацию о файле в библиотеке SharePoint.
        
        :param site_id: ID сайта SharePoint
        :param drive_id: ID библиотеки (drive)
        :param file_id: ID файла в библиотеке
        :return: dict с информацией о файле, включая listItem для метаданных
        """
        try:
            item = self.get(f"/sites/{site_id}/drives/{drive_id}/items/{file_id}?expand=listItem")
            return item
        except Exception as e:
            print(f"Error getting drive item: {e}")
            return {}

# --------------------------------
# Добавить иформацию
    def add_list_items(self, site_id: str, list_id: str, items: list[dict]):
        for item in items:
            payload = {
                "fields": item,
            }
            self.post(f"/sites/{site_id}/lists/{list_id}/items", json=payload)
            time.sleep(0.5)
        return {"status": "success", "added": len(items)}

# --------------------------------
# Mail
    def get_messages_with_attachments(
        self,
        user_id: str,
        year: int = None,
        month: int = None,
        excluded_prefixes: tuple = (),
        sender: str = None,
        file_extension: str = None
    ) -> list[Message]:
        """Выборка писем с вложениями и телом сообщения."""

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
            f"&$top=70"
        )

        messages_list = []
        for msg in self._paginate(url):
            msg_id = msg.get("id")
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime")
            sender_addr = self._safe_get(msg, "sender", "emailAddress", "address", default="")

            attachments_list = []
            if msg.get("hasAttachments"):
                # <<< ВАЖНО: загружаем вложения отдельным вызовом
                attach_url = f"/users/{user_id}/messages/{msg_id}/attachments"
                attach_resp = self.get(attach_url).json().get("value", [])
                for a in attach_resp:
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

            message = Message(
                client=self,
                user_id=user_id,
                message_id=msg_id,
                subject=subject,
                sender=sender_addr,
                receivedDateTime=date,
                attachments=attachments_list,
            )
            message.body = MessageBody(self, user_id, msg_id)
            messages_list.append(message)

        return messages_list

    def upload_attachment_to_sharepoint(self, site_id: str, drive_id: str, attachment: MessageAttachment, folder_path: str = ""):
        """Загружает вложение в SharePoint, если его ещё нет."""
        name, ext = os.path.splitext(attachment.name)
        filename = f"{name}_{attachment.attachment_id}{ext}"
        content = base64.b64decode(attachment.contentBytes)

        folder_path = folder_path.strip("/") if folder_path else ""
        base_endpoint = f"/{self.resource()}/{site_id}/drives/{drive_id}/root:/{folder_path}" if folder_path else f"/sites/{site_id}/drives/{drive_id}/root:"
        file_path = f"{base_endpoint}/{filename}"

        check_endpoint = f"{file_path}"
        try:
            resp = self.get(f"{check_endpoint}")
            if resp.status_code == 200:
                logger.debug(f"Файл '{filename}' уже существует.")
                return resp.json()
        except RuntimeError:
            # Ошибка 404 означает, что файл отсутствует — продолжаем загрузку
            pass

        upload_endpoint = f"{file_path}:/content"
        return self.upload_file(upload_endpoint, content, content_type=attachment.contentType)







# --------------------------------
# tmp
    def create_reference_lists(self, site_id: str, lookup_lists_data: dict[str, list[str]]) -> dict:
        """Создаёт справочные списки и заполняет начальными данными."""
        created = {}
        for name, values in lookup_lists_data.items():
            lst = self.create_list(site_id, name, f"Lista {name.lower()}")
            time.sleep(0.5)
            self.add_list_items(site_id, lst["id"], [{"Title": v} for v in values])
            created[name] = lst["id"]
            logger.info(f"Created list: {name} with id: {lst['id']}")
            time.sleep(0.3)
        return created

    def create_employees_list(self, url_name: str, lookup_lists_data: dict[str, list[str]], list_name: str, text_columns: list = None, list_description: str = "default" ) -> dict:
        """Создаёт список 'Pracownicy' с полями текст, lookup и hyperlink."""

        site_id = self.find_site_by_name(url_name=url_name).get("id")
        employees = self.create_list(site_id, list_name, list_description)
        time.sleep(0.5)
        list_id = employees["id"]
        lookup_refs = self.create_reference_lists(site_id, lookup_lists_data)

        if text_columns:
            for name in text_columns:
                self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns",
                        json={
                            "name": name.lower(),
                            "displayName": name,
                            "text": {}
                            }
                )

        for field_name, ref_id in lookup_refs.items():
            self.post(
                f"/{self.resource()}/{site_id}/lists/{list_id}/columns",
                json={
                    "name": field_name.lower(),
                    "displayName": field_name,
                    "lookup": {
                        "listId": ref_id,
                        "columnName": "Title",
                        "allowMultipleValues": False
                    }
                }
            )

        self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={
            "name": "DokumentPracownika",
            "hyperlinkOrPicture": {"isPicture": False},
            "displayName": "DokumentyPracownika"
        })

        logger.info(f"Created list: {list_name} with id: {list_id}")

        lookup_refs[list_name] = list_id
        return list_id

    def explore_drive_items(self, url_name: str, drive_name: str, folder_path: str = "", max_depth: int = None, current_depth: int = 0, include: str = "all", site_web_url: str = None, ) -> pd.DataFrame:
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

    def add_users_to_hr_list(self, url_name: str, list_id: str, employees: list[dict]) -> list[dict]:
        """
        Добавляет элементы (сотрудников) в список SharePoint "Pracownicy".

        Args:
            site_id (str): ID сайта SharePoint.
            list_id (str): ID списка.
            employees (list[dict]): список данных сотрудников.
        """
        site_id = self.find_site_by_name(url_name=url_name).get("id")
        added = []
        for emp in employees:
            try:
                item_payload = {
                    "fields": {
                        "Title": f"{emp['surname']} {emp['given_name']}",
                        "Nazwisko": emp.get("surname"),
                        "FirstName": emp.get("given_name"),
                        "tmpfirma": emp.get("hr_department"),
                        "tmpurl": f"{emp.get('hr_documents_url')}",
                    }
                }

                endpoint = f"/sites/{site_id}/lists/{list_id}/items"
                response = self.post(endpoint, json=item_payload).json()
                added.append(response)

            except Exception as e:
                logger.error(f"❌ Ошибка при добавлении {emp['display_name']}: {e}")

        logger.info(f"✅ Добавлено {len(added)} сотрудников в список.")
        return added
