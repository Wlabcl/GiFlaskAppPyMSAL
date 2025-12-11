import time
import requests

from logger.logger import log_methods, logger
from ._base_client import GraphBaseClient





@log_methods
class CTHubAdminClient(GraphBaseClient):
    def __init__(self, auth, base_url):
        super().__init__(auth, base_url)
        self._resource = "sites"
        self.content_type_hub_site_id = "sblgroupspzoo.sharepoint.com,63f51c69-cacf-4e02-95c1-f3def670b616,d5cf2ba7-232f-4168-9de1-52c7690e381a"
        self.term_store_id = "42e8a674-fb39-41e5-8c40-1cc21734cf76"
        
        self.base_list_content_type_item = {
            "name": "myItem",
            "id": "0x01002D974AEE30727742AE4A673E13ED16E1"
        }
        self.base_drive_content_type_document_set = {
            "name": "Document Set",
            "id": "0x0120D520"
        }

        self.term_group_company = {
            "createdDateTime": "2025-12-04T08:49:31.267Z",
            "description": "",
            "displayName": "Kontrahenci",
            "id": "1108f15a-88a2-481b-91bc-a68e32f60ed0",
            "scope": "global"  #  microsoft.graph.termStore.groupScope: global | system | siteCollection
        }

    def resource(self):
        if not self._resource:
            raise ValueError("Resource not set. Use set_resource('sites').")
        return self._resource
# ========
    # ---- PRIVATE CHECK METHODS FOR COLUMNS AND CONTENT TYPE
    def _get_site_column_by_name(self, internal_name: str) -> dict:
        internal_name = internal_name.strip().lower()
        columns = self.get_all(f"/{self.resource()}/{self.content_type_hub_site_id}/columns")
        for col in columns:
            internal = col.get("name", "").lower()
            if internal_name == internal:
                return col
        return {}

    def _get_site_content_type_by_name(self, internal_name: str) -> dict:
        internal_name = internal_name.strip().lower()
        content_types = self.get_all(f"/{self.resource()}/{self.content_type_hub_site_id}/contentTypes")
        for ct in content_types:
            internal = ct.get("name", "").lower()
            if internal_name == internal:
                return ct
        return {}

    def _get_content_type_column(self, content_type_id: str, column_id: str) -> requests.Response:
        return self.get(f"/{self.resource()}/{self.content_type_hub_site_id}/contentTypes/{content_type_id}/columns/{column_id}")

    # ---- MAIN METHODS FOR DEEPLY ON SITE COLUMNS AND CONTENT TYPE
    def create_site_content_type(self, internal_name: str, description: str, content_type_group: str, base: dict) -> dict:
        
        existing = self._get_site_content_type_by_name(internal_name)
        
        if existing:
            logger.debug(f"[{existing.get('id')}]_[{internal_name}] The content tupe already exists. Description: {existing.get("description")}")
            return existing

        if not base:
            base = self.base_list_content_type_item

        payload = {
            "name": internal_name,
            "description": description,
            "group": content_type_group,
            "base": {
                "name": base.get("name"),
                "id": base.get("id")
            }
        }

        resp = self.post(f"/{self.resource()}/{self.content_type_hub_site_id}/contentTypes", json=payload)
        if resp.status_code in (200, 201):
            logger.debug(f"Создан contentType: {resp.json()}")
            time.sleep(0.3)
            return resp.json()

        logger.error(f"ContentType '{internal_name}': {resp.status_code} {resp.text}")
        return {}

    def add_site_column_to_content_type(self, column_id: str, content_type_id: str):
        existing = self._get_content_type_column(content_type_id, column_id)
        if existing.status_code == 200:
            logger.debug(f"Столбец уже добавлен")
            return existing.json()

        payload = {
            "sourceColumn@odata.bind": f"https://graph.microsoft.com/v1.0/sites/{self.content_type_hub_site_id}/columns/{column_id}"
        }
        
        resp = self.post(f"/{self.resource()}/{self.content_type_hub_site_id}/contentTypes/{content_type_id}/columns", json=payload)
        if resp.status_code in (200, 201):
            logger.debug(f"Добавлен columns: {resp} (ID: {resp.get('id')}")
            time.sleep(0.8)
            return resp.json()

    def publish_content_type(self, content_type_id: str):
        resp = self.post(f"/{self.resource()}/{self.content_type_hub_site_id}/contentTypes/{content_type_id}/publish")
        if resp.status_code == 204:
            logger.debug(f"Статус пубоикации: {resp.status_code}")
            return resp.status_code

    # ---- PRIVATE BUILD METHODS FOR EACH TYPE SITE COLUMNS
    def _create_text(self, display, internal, desc, group, extra=None) -> dict:
        """
        allowMultipleLines: boolean - Логический	Указывает, разрешено ли отображать несколько строк текста.
        appendChangesToExistingText: boolean - Логический Указывает, что должно происходить при обновлении данного столбца: новый текст должен заменять существующий либо дополнять его.
        linesForEditing: int - Размер текстового поля.
        maxLength: int - Максимальное количество символов для значения.
        textType: str - Тип хранимого текста. Должно иметь тип plain или richText
        """
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "text": {
                "allowMultipleLines": extra.get("allowMultipleLines", False) if extra else False,
                "textType": extra.get("textType", "plain") if extra else "plain",  # "plain | richText"
                "linesForEditing": extra.get("linesForEditing", 1) if extra else 1,
                "maxLength": extra.get("maxLength", 255) if extra else 255
            }
        }
        return self._post_column(payload)

    def _create_multiline_text(self, display, internal, desc, group, extra=None) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "text": {
                "allowMultipleLines": True,
                "textType": extra.get("textType", "richText") if extra else "richText",
                "linesForEditing": extra.get("linesForEditing", 6) if extra else 6
            }
        }
        return self._post_column(payload)

    def _create_number(self, display, internal, desc, group, extra=None) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "number": {
                "decimalPlaces": extra.get("decimalPlaces", "automatic") if extra else "automatic",
                "displayAs": extra.get("displayAs", "number") if extra else "number",
                "minimum": extra.get("minimum", None) if extra else None,
                "maximum": extra.get("maximum", None) if extra else None
            }
        }
        return self._post_column(payload)

    def _create_boolean(self, display, internal, desc, group, extra=None) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "boolean": {}
        }
        return self._post_column(payload)

    def _create_datetime(self, display, internal, desc, group, extra=None) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "dateTime": {
                "displayAs": extra.get("displayAs", "default") if extra else "default",
                "format": extra.get("format", "dateOnly") if extra else "dateOnly"
            }
        }
        return self._post_column(payload)

    def _create_choice(self, display, internal, desc, group, extra) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "choice": {
                "choices": extra.get("choices", []) if extra else [],
                "displayAs": extra.get("displayAs", "dropDownMenu") if extra else "dropDownMenu",  # "checkBoxes | dropDownMenu | radioButtons"
                "allowTextEntry": extra.get("allowTextEntry", False) if extra else False
            }
        }
        if extra and extra.get("default"):
            payload["defaultValue"] = {"value": extra["default"], "formula": ""}
        return self._post_column(payload)

    def _create_calculated(self, display, internal, desc, group, extra) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "calculated": {
                "formula": extra.get("formula", "") if extra else "",
                "outputType": extra.get("outputType", "number") if extra else "number",
                # "format": extra.get("format", None) if extra else None
            }
        }
        if extra and extra.get("format"):
            payload["calculated"]["format"] = extra["format"]
        return self._post_column(payload)

    def _create_lookup(self, display, internal, desc, group, extra) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "lookup": {
                "listId": extra.get("listId") if extra else None,
                "columnName": extra.get("columnName") if extra else None,
                "allowMultipleValues": extra.get("allowMultipleValues", False) if extra else False,
                "allowUnlimitedLength": extra.get("allowUnlimitedLength", False) if extra else False
            }
        }
        return self._post_column(payload)

    def _create_person_or_group(self, display, internal, desc, group, extra) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "personOrGroup": {
                "allowMultipleSelection": extra.get("allowMultipleSelection", False) if extra else False,
                "chooseFromType": extra.get("chooseFromType", "peopleOnly") if extra else "peopleOnly"
            }
        }
        return self._post_column(payload)

    def _create_currency(self, display, internal, desc, group, extra) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "currency": {
                "locale": extra.get("locale", "pl-PL") if extra else "pl-PL"
            }
        }
        return self._post_column(payload)

    def _create_term(self, display, internal, desc, group, extra=None) -> dict:
        """
        allowMultipleValues: boolean - Указывает, допускает ли столбец несколько значений.
        showFullyQualifiedName: boolean - Указывает, будет ли отображаться весь путь к термину или только метка термина.
        parentTerm: - Указывает родительский термин, для которого можно выбрать дочерние термины в качестве значения столбца.
        termSet: - Набор терминов, дочерние элементы которого можно выбрать в качестве значения столбца.
        """
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "term": {
                "allowMultipleValues": extra.get("allowMultipleValues", False) if extra else False,
                "showFullyQualifiedName": extra.get("showFullyQualifiedName", False) if extra else False
            }
        }
        return self._post_column(payload)

    def _create_thumbnail(self, display, internal, desc, group, extra=None) -> dict:
        payload = {
            "displayName": display,
            "name": internal,
            "description": desc,
            "columnGroup": group,
            "thumbnail": {}
        }
        return self._post_column(payload)

    # ---- HELPER POST SITE COLUMNS METHOD
    def _post_column(self, payload) -> dict:
        endpoint = f"/{self.resource()}/{self.content_type_hub_site_id}/columns"
        resp = self.post(endpoint, json=payload)
        if resp.ok:
            time.sleep(0.8)
            return resp.json()

    # ---- MAIN POST METHOD SITE COLUMNS
    def create_site_column(self, column: tuple) -> dict:
        """
        Создаёт site column на сайте SharePoint.
        columnDefinition: {
            "enforceUniqueValues": "Boolean",  # Если задано значение true, ни один из двух элементов списка не может иметь одинаковое значение для этого столбца.
            "hidden": "Boolean",
            "indexed": "Boolean",  # Указывает, можно ли использовать значения столбцов для сортировки и поиска.
            "isDeletable": "Boolean",  # Указывает, можно ли удалить этот столбец.
            "isSealed": "Boolean",  # Указывает, можно ли изменить столбец.
            "readOnly": "Boolean",  # Указывает, можно ли менять значения в столбце.
            "required": "Boolean",  # Указывает, является ли значение столбца необязательным.
            "propagateChanges": "Boolean",  # Если значение true, изменения этого столбца будут распространяться в списки, реализующие столбец.
        }

        Формат tuple:
        (fieldType, internalName, displayName, description, column_group, extra)

        extra:
            - text/multiline_text: {"allowMultipleLines": bool, "linesForEditing": int, "textType": "plain|richText", "maxLength": int}
            - number: {"decimalPlaces": str, "displayAs": "number|percentage", "minimum": float, "maximum": float}
            - dateTime: {"displayAs": "default|friendly|standard", "format": "dateOnly|dateTime"}
            - choice: {"choices": [...], "displayAs": "checkBoxes|dropDownMenu|radioButtons", "allowTextEntry": bool, "default": "..."}
            - calculated: {"formula": str, "outputType": "boolean|currency|dateTime|number|text", "format": "dateOnly|dateTime"}
            - lookup: {"listId": str, "columnName": str, "allowMultipleValues": bool, "allowUnlimitedLength": bool}
            - personOrGroup: {"allowMultipleSelection": bool, "chooseFromType": "peopleOnly|peopleAndGroups"}
            - currency: {"locale": str}
            - term: {"allowMultipleValues": bool, "showFullyQualifiedName": bool}
            - boolean, term, thumbnail: extra=None
        """

        type_map = {
            "text": self._create_text,
            "multiline_text": self._create_multiline_text,
            "number": self._create_number,
            "boolean": self._create_boolean,
            "dateTime": self._create_datetime,
            "choice": self._create_choice,
            "calculated": self._create_calculated,
            "lookup": self._create_lookup,
            "personOrGroup": self._create_person_or_group,
            "currency": self._create_currency,
            "term": self._create_term,
            "thumbnail": self._create_thumbnail
        }

        ftype, internal, display, desc, column_group, extra = column

        existing = self._get_site_column_by_name(internal)
        if existing:
            logger.debug(f"Столбец уже существует: {internal} (ID: {existing.get('id')})")
            return existing

        creator = type_map.get(ftype)
        if not creator:
            raise ValueError(f"Unsupported field type: {ftype}")

        try:
            column: dict = creator(display, internal, desc, column_group, extra)
            logger.debug(f"Создан столбец {internal} - {ftype} (ID: {column.get('id')})")
        except requests.HTTPError as e:
            logger.error(f"Не удалось создать столбец {internal} - {ftype}: {str(e)}")
            logger.error(f"Столбец: {display}, {internal}, {desc}, {column_group}, {extra}")
        except Exception as e:
            logger.exception(f"Ошибка при создании столбца {internal} - {ftype}: {str(e)}")

        return column

# ========
    # ---- Taxonomy
    def get_term_repository(self):
        return self.get(f"/sites/{self.content_type_hub_site_id}/termStore")