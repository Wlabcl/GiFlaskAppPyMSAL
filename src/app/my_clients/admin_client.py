import base64
import os
from datetime import datetime
import time
import hashlib

from logger.logger import log_methods, logger
from app.models import Message, MessageAttachment, MessageBody
from ._base_client import GraphBaseClient


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# @log_methods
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
# ContentTypes
    def create_site_content_type(self, internal_name: str, description: str, content_type_group: str, base: dict, site_id: str = "sblgroupspzoo.sharepoint.com,63f51c69-cacf-4e02-95c1-f3def670b616,d5cf2ba7-232f-4168-9de1-52c7690e381a"):
        payload = {
            "name": internal_name,
            "description": description,
            "base": {
                "name": base.get("content_name"),
                "id": base.get("content_id")
            },
            "group": content_type_group
        }
        
        resp = self.post(f"/sites/{site_id}/contentTypes", json=payload)
        if resp.status_code in (200, 201):
            time.sleep(0.3)
            logger.info(f"Создан contentType: {resp}")
            return resp.json()

        logger.error(f"❌ Ошибка при создании contentType '{internal_name}': {resp.status_code} {resp.text}")
        return {}
    # !?!?!?!?!?
    def add_site_columns_to_content_type(self, column_id: str, content_type_id: str, site_id: str = "sblgroupspzoo.sharepoint.com,63f51c69-cacf-4e02-95c1-f3def670b616,d5cf2ba7-232f-4168-9de1-52c7690e381a"):
        payload = {
            "sourceColumn@odata.bind": f"https://graph.microsoft.com/v1.0/sites/root/columns/{column_id}"
        }
        
        resp = self.post(f"/sites/{site_id}/contentTypes/{content_type_id}/columns", json=payload)
        if resp.status_code in (200, 201):
            time.sleep(0.3)
            logger.info(f"Добавлен columns: {resp}")
            return resp.json()

        logger.error(f"❌ Ошибка при добавлении columns '{column_id}': {resp.status_code} {resp.text}")
        return {}

    def get_site_content_types(self, site_id: str) -> list[dict]:
        return self.get(f"/sites/{site_id}/contentTypes").json().get("value", [])

    def get_content_type_columns(self, content_type_id: str, site_id: str = "sblgroupspzoo.sharepoint.com,63f51c69-cacf-4e02-95c1-f3def670b616,d5cf2ba7-232f-4168-9de1-52c7690e381a") -> list[dict]:
        return self.get(f"/sites/{site_id}/contentTypes/{content_type_id}/columns").json().get("value", [])

# --------------------------------
# Lists
    def get_lists(self, site_id: str):
        """Возвращает все списки на сайте."""
        return list(self._paginate(f"/sites/{site_id}/lists"))

    def get_list_columns(self, site_id: str, list_id: str):
        return list(self._paginate(f"/sites/{site_id}/lists/{list_id}/columns"))

    def get_list_items(self, site_id: str, list_id: str) -> list:
        return self.get_all(f"/sites/{site_id}/lists/{list_id}/items?expand=fields")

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
            "list": {
                "contentTypesEnabled": True,
                "hidden": False,
                "template": template
            }
        }

        resp = self.post(f"/{self.resource()}/{site_id}/lists", json=payload)
        if resp.status_code in (200, 201):
            time.sleep(0.3)
            logger.info(f"Создан список: {resp.json()}")
            return resp.json()

        logger.error(f"❌ Ошибка при создании списка '{name}': {resp.status_code} {resp.text}")
        return {}

    def add_columns_to_list(self, site_id: str, list_id: str, field_id: str, internal_name: str):
        """
        Добавляет site column в список, если он там отсутствует.

        :param site_id: ID сайта
        :param list_id: ID списка
        :param field_id: ID site column
        :return: JSON ответа API
        """

        check_url = (
            f"/{self.resource()}/{site_id}/lists/{list_id}/columns"
            f"?$filter=id eq '{internal_name}'"
        )

        check_resp = self.get(check_url)

        if check_resp.status_code != 200:
            logger.error(f"Ошибка при проверке наличия поля '{internal_name}': '{field_id}': {check_resp.text}")
            return {"error": check_resp.text}

        existing = check_resp.json().get("value", [])

        if existing:
            logger.info(f"Поле '{internal_name}': '{field_id}' уже существует в списке. Пропуск.")
            return existing

        url = f"/{self.resource()}/{site_id}/lists/{list_id}/columns/$ref"
        body = {"@odata.id": f"{self.base_url}/{self.resource()}/{site_id}/columns/{field_id}"}
        response = self.post(url, json=body)

        if response.status_code in (200, 201, 204):
            logger.info(f"Поле '{field_id}' успешно добавлено в список.")
            logger.debug(f"response: {response}")
            # после добавления Graph не возвращает объект столбца → читаем его снова
            get_added = self.get(check_url).json().get("value", [])
            return get_added[0] if get_added else {"result": "added"}
        else:
            logger.error(f"Ошибка при добавлении поля '{field_id}': {response.text}")
            return {"error": response.text}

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

    def add_list_items(self, site_id: str, list_id: str, items: list[dict]) -> list[dict]:
        resp = []
        for item in items:
            payload = {"fields": item}
            resp_item = self.post(f"/sites/{site_id}/lists/{list_id}/items", json=payload)
        
            if resp_item.status_code not in (200, 201):
                logger.error(f"Item: {item}")
                resp_col = self.get_list_columns(site_id, list_id)
                logger.error(f"resp_col: {resp_col}")
                continue

            resp.append(resp_item.json())
        logger.debug(f"Added item count: {len(resp)}")

        return resp

    def update_list_item(self, site_id: str, list_id: str, item_id: str, fields: dict) -> dict:
        """
        Обновляет поля элемента списка SharePoint.
        
        :param site_id: ID сайта
        :param list_id: ID списка
        :param item_id: ID элемента списка
        :param fields: словарь полей для обновления
        :param etag: @odata.etag элемента (для контроля версии, опционально)
        :return: JSON ответа Graph API
        """
        logger.debug(f"Updating list item {item_id} in list {list_id} with fields: {fields}")

        update_resp = self.patch(
            f"/sites/{site_id}/lists/{list_id}/items/{item_id}/fields",
            json=fields
        )

        return update_resp.json()

# --------------------------------
# Columns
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

    def create_site_column_multiline_text(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "text": {
                "allowMultipleLines": True,
                "textType": "richText",
                "linesForEditing": 6,
            }
        }

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан многострочный текстовый столбец: {resp}")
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

    def create_site_column_boolean(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str):
        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "boolean": {}
        }
        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан булев столбец: {resp}")
        return resp
    # ???
    def create_site_column_choice(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str, choices: list[str], default_value: str = None):
        """
        Добавляет выпадающий список (Choice column) на сайт (site-level column).
        Эквивалент добавления поля в Content Type Hub.

        Args:
            site_id (str): ID сайта (например 'sblgroupspzoo.sharepoint.com,....')
            display_name (str): Отображаемое имя колонки в UI.
            internal_name (str): Внутреннее имя (без пробелов, можно с кодами типа '_x0030_1.MM').
            description (str): Описание поля.
            column_group (str): Группа колонок в интерфейсе (например 'ew_pr').

            allowTextEntry (bool) Если это свойство имеет значение true, то разрешено указывать значения, которых нет в списке заранее настроенных вариантов.
            choices (list[str]): Список допустимых значений.
            displayAs (str): "checkBoxes | dropDownMenu | radioButtons".

            defaultValue:
            formula (str): Формула, используемая для вычисления значения по умолчанию для столбца.
            value (str): Прямое значение, используемое в качестве значения по умолчанию для столбца.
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
            payload["defaultValue"] = {"formula": "", "value": default_value}

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан текстовый столбец: {resp}")
        return resp

    def create_site_column_calculated(self, site_id: str, display_name: str, internal_name: str, description: str, column_group: str, formula: str, return_type: str = "text"):
        """
        Добавляет вычисляемую колонку (calculated) на сайт SharePoint.

        Args:
            site_id (str): ID сайта
            display_name (str): Отображаемое имя
            internal_name (str): Внутреннее имя (без пробелов)
            description (str): Описание поля
            column_group (str): Группа

            format (str): Для типов выходных данных dateTime это свойство указывает формат значения. Возможные значения: dateOnly или dateTime.
            формула	(str): Формула, используемая для вычисления значения для данного столбца (https://support.microsoft.com/en-us/office/examples-of-common-formulas-in-lists-d81f5f21-2b4e-45ce-b170-bf7ebf6988b3).
            outputType (str): Возможные значения: boolean, currency, dateTime, number и text.
        """

        payload = {
            "description": description,
            "displayName": display_name,
            "name": internal_name,
            "columnGroup": column_group,
            "calculated": {
                # "format": "dateOnly | dateTime",
                "formula": formula,
                "outputType": return_type,
            }
        }

        endpoint = f"/{self.resource()}/{site_id}/columns"
        resp = self.post(endpoint, json=payload).json()
        time.sleep(0.3)
        logger.info(f"Создан текстовый столбец: {resp}")
        return resp
    # multi
    def create_site_columns(self, site_id: str, columns: list[tuple]) -> list[dict]:
        """
        Создаёт набор site columns на сайте.
        Формат tuple:
        (fieldType, internalName, displayName, description, column_group, extra)

        extra:
            - choice: {"choices": [...], "default": "..."}
            - calculated: {"formula": "...", "return_type": "..."}
            - others: None
        """

        type_map = {
            "text": self.create_site_column_text,
            "multiline_text": self.create_site_column_multiline_text,
            "number": self.create_site_column_number,
            "dateTime": self.create_site_column_datetime,
            "boolean": self.create_site_column_boolean,
            "choice": self.create_site_column_choice,
            "calculated": self.create_site_column_calculated,
        }

        created = []

        for ftype, internal, display, desc, column_group, extra in columns:

            # проверка существования
            existing = self.find_site_field_by_name(site_id, internal)
            if existing:
                logger.info(f"Field already exists: {internal}")
                created.append(existing)
                continue

            creator = type_map.get(ftype)
            if not creator:
                raise ValueError(f"Unsupported field type: {ftype}")

            # обработка доп. параметров
            if ftype == "choice":
                choices = extra.get("choices", [])
                default = extra.get("default")
                column = creator(site_id, display, internal, desc, column_group,
                                choices=choices,
                                default_value=default)

            elif ftype == "calculated":
                formula = extra.get("formula")
                return_type = extra.get("return_type", "number")
                column = creator(site_id, display, internal, desc, column_group,
                                formula=formula,
                                return_type=return_type)

            else:
                # обычные поля
                column = creator(site_id, display, internal, desc, column_group)

            created.append(column)

        time.sleep(0.5)
        logger.info("count: %s, %s", len(created), created)
        return created


# --------------------------------
# Drives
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

    def get_drive_items(self, drive_id: str) -> list:
        return self.get_all(f"/drives/{drive_id}/root/children")

    def get_drive_items_with_metadata(self, drive_id: str) -> list[dict]:
        url = (
            f"/drives/{drive_id}/root/children"
            "?$expand=listItem($expand=fields)"
        )
        return self.get_all(url)

    def find_drive_by_name(self, site_id: str, drive_name: str) -> dict:
        """Возвращает метаданные библиотеки документов (drive) по имени."""
        drive_name = drive_name.strip().lower()
        for drive in self._paginate(f"/sites/{site_id}/drives"):
            if drive.get("name", "").lower() == drive_name:
                return drive
        return None

    def update_drive_item(self, site_id: str, drive_id: str, item_id: str, fields: dict) -> dict:
        # try:
        logger.debug(f"fields to update: {fields}")

        update_resp = self.patch(
            f"/sites/{site_id}/drives/{drive_id}/items/{item_id}/listItem/fields",
            json=fields
        )
        return update_resp.json()

        # except Exception:
        #     return {}

# --------------------------------
# Sites
    def get_site_columns(self, site_id: str) -> list[dict]:
        return self.get(f"/sites/{site_id}/columns").json().get("value", [])

    def find_site_by_name(self, url_name: str) -> dict:
        url_name = url_name.strip().lower()
        resp = self.get(f"/sites/sblgroupspzoo.sharepoint.com:/sites/{url_name}").json()

        return resp

    def find_site_column_by_name(self, site_id: str, internal_name: str) -> dict:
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

        columns = self.get_all(f"/sites/{site_id}/columns")

        for col in columns:
            internal = col.get("name", "").lower()

            if internal_name == internal:
                return col

        return {}

# --------------------------------
# Mail
    def _get_messages(
        self,
        user_id: str,
        year: int = None,
        month: int = None,
        sender: str = None,
        has_attachments: bool = False,
        subject_startswith: str = None,
        excluded_prefixes: tuple = (),
        file_extension: str = None,
    ) -> list[Message]:

        base_filter = []
        if has_attachments:
            base_filter.append("hasAttachments eq true")

        if year and month:
            start = datetime(year, month, 1).isoformat() + "Z"
            end = datetime(year + (month == 12), (month % 12) + 1, 1).isoformat() + "Z"
            base_filter.append(f"receivedDateTime ge {start} and receivedDateTime lt {end}")

        if sender:
            base_filter.append(f"sender/emailAddress/address eq '{sender}'")

        if subject_startswith:
            base_filter.append(f"startswith(subject,'{subject_startswith}')")

        filter_query = " and ".join(base_filter)
        url = (
            f"/users/{user_id}/messages?"
            f"$filter={filter_query}"
            f"&$select=id,subject,receivedDateTime,sender,hasAttachments"
            f"{'&$expand=attachments($select=id,name,contentType,size,isInline,lastModifiedDateTime)' if has_attachments else ''}"
            f"&$top=70"
        )

        messages_list = []
        for msg in self._paginate(url):
            msg_id = msg.get("id")
            subject = msg.get("subject", "")
            date = msg.get("receivedDateTime")
            sender_addr = self._safe_get(msg, "sender", "emailAddress", "address", default="")

            attachments_list = []
            if has_attachments and msg.get("hasAttachments"):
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
                attachments=attachments_list if has_attachments else None,
            )
            message.body = MessageBody(self, user_id, msg_id)
            messages_list.append(message)

        return messages_list

    # Публичные методы теперь тонкие:
    def get_messages_with_body_and_attachments(self, **kwargs):
        return self._get_messages(has_attachments=True, **kwargs)

    def get_messages_with_body(self, **kwargs):
        return self._get_messages(**kwargs)

    def upload_message_attachment_to_library(self, site_id: str, drive_id: str, attachment: MessageAttachment, allegro_order_id: str, folder_path: str = "") -> dict:
        """
        Загружает файл в библиотеку SharePoint.
        Использует SHA-256 для защиты от повторной загрузки.
        Сохраняет file_hash и другие метаданные в listItem.fields.
        """

        content = base64.b64decode(attachment.contentBytes)
        messages_attachment_hash = sha256_bytes(content)

        # ----------------------------------------------------------------------
        # 2. Проверка: есть ли файл с таким SHA-256 в библиотеке?
        # ----------------------------------------------------------------------
        list_id = self.get(f"/sites/{site_id}/drives/{drive_id}?expand=list").json()["list"]["id"]

        filter_endpoint = (
            f"/sites/{site_id}/lists/{list_id}/items"
            f"?expand=fields&$filter=fields/messages_attachment_hash eq '{messages_attachment_hash}'"
        )

        resp = self.get(filter_endpoint)

        if resp.status_code == 200:
            hits = resp.json().get("value", [])

            if hits:
                item = hits[0]

                return {
                    # "drive_item": item.get("driveItem", item),
                    "drive_item": item,
                    "fields": item.get("fields", {}),
                    "is_duplicate": True
                }
        else:
            logger.error(f"Failed to search list items: {resp.text}")

        # ----------------------------------------------------------------------
        # 3. Формирование имени файла
        # ----------------------------------------------------------------------
        _, ext = os.path.splitext(attachment.name)
        file_name = f"{allegro_order_id}{ext}"

        folder_path = folder_path.strip("/") if folder_path else ""
        base_path = (
            f"/sites/{site_id}/drives/{drive_id}/root:/{folder_path}"
            if folder_path else
            f"/sites/{site_id}/drives/{drive_id}/root:"
        )

        upload_path = f"{base_path}/{file_name}:/content"

        # ----------------------------------------------------------------------
        # 4. Загрузка файла в библиотеку
        # ----------------------------------------------------------------------
        upload_resp = self.upload_file(
            upload_path,
            content,
            content_type=attachment.contentType
        )

        if "id" not in upload_resp:
            logger.error(f"Upload failed: {upload_resp}")
            return upload_resp

        drive_item_id = upload_resp["id"]
        logger.debug(f"Файл загружен: {file_name}")

        # ----------------------------------------------------------------------
        # 5. Проставление метаданных (listItem.fields)
        # ----------------------------------------------------------------------
        fields_payload = {
            "messages_attachment_id": attachment.attachment_id,
            "messages_attachment_hash": messages_attachment_hash,
            "allegro_order_id": allegro_order_id,
            "attachment_original_name": attachment.name
        }

        fields_resp = self.update_drive_item(site_id, drive_id, drive_item_id, fields_payload)

        logger.debug(f"Метаданные обновлены для файла {file_name}")

        return {
            "drive_item": upload_resp,
            "fields": fields_resp,
            "is_duplicate": False
        }
