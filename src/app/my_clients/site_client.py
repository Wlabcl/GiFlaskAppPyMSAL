import pandas as pd
from .base_client import GraphBaseClient
import time
from app.logs.logger import log_methods, logger


@log_methods
class SiteClient(GraphBaseClient):
    # def resource(self):
    #     return "sites"

    # # ---------- Временый метод для элементов диска ----------
    # def get_drive_items(self, site_id: str, drive_id: str, folder_path=""):
    #     items = []
    #     endpoint = f"/{self.resource()}/{site_id}/drives/{drive_id}/root"
    #     endpoint += f":/{folder_path}:/children" if folder_path else "/children"

    #     while endpoint:
    #         data = self.get(endpoint).json()
    #         for item in data.get("value", []):
    #             path = f"{folder_path}/{item['name']}" if folder_path else item["name"]
    #             record = {
    #                 "id": item.get("id"),
    #                 "name": item.get("name"),
    #                 "path": path,
    #                 "type": "folder" if "folder" in item else "file",
    #                 "childCount": item.get("folder", {}).get("childCount") if "folder" in item else None
    #             }
    #             items.append(record)

    #             if "folder" in item:
    #                 items.extend(self.get_drive_items(site_id, drive_id, path))

    #         endpoint = data.get("@odata.nextLink")
    #         if endpoint and endpoint.startswith(self.base_url):
    #             endpoint = endpoint.replace(self.base_url, "")

    #     return items

    # # ---------- Базовые методы работы со списками ----------
    # def create_list(self, site_id: str, name: str, description: str = "", template: str = "genericList"):
    #     payload = {
    #         "displayName": name,
    #         "description": description,
    #         "list": {"template": template},
    #     }
    #     resp = self.post(f"/sites/{site_id}/lists", json=payload)
    #     return resp.json()

    # def update_list(self, site_id: str, list_id: str, updates: dict):
    #     resp = self.patch(f"/sites/{site_id}/lists/{list_id}", json=updates)
    #     return resp.json()

    # def delete_list(self, site_id: str, list_id: str):
    #     return self.delete(f"/sites/{site_id}/lists/{list_id}")

    # def get_lists(self, site_id: str):
    #     return self.get(f"/sites/{site_id}/lists").json().get("value", [])

    # def get_list_columns(self, site_id: str, list_id: str):
    #     return self.get(f"/{self.resource()}/{site_id}/lists/{list_id}/columns").json().get("value", [])

    # def add_list_items(self, site_id: str, list_id: str, items: list[dict]):
    #     for item in items:
    #         r = self.post(f"/sites/{site_id}/lists/{list_id}/items", json={"fields": item})
    #         self._check(r)
    #         time.sleep(0.5)
    #     return {"status": "success", "added": len(items)}

    # # ---------- Методы для типов контента ----------
    # def get_content_types(self, site_id: str):
    #     return self.get(f"/sites/{site_id}/contentTypes").json().get("value", [])

    # def create_content_type(self, site_id: str, name: str, description: str, group: str = "Custom Content Types"):
    #     payload = {
    #         "name": name,
    #         "description": description,
    #         "group": group
    #     }
    #     resp = self.post(f"/sites/{site_id}/contentTypes", json=payload)
    #     return resp.json()

    # def get_content_type_columns(self, site_id: str, content_type_id: str):
    #     return self.get(f"/sites/{site_id}/contentTypes/{content_type_id}/columns").json().get("value", [])

    # def add_content_type_column(self, site_id: str, content_type_id: str, name: str, column_type: str = "text", **kwargs):
    #     payload = {"name": name, column_type: {**kwargs}}
    #     resp = self.post(f"/sites/{site_id}/contentTypes/{content_type_id}/columns", json=payload)
    #     return resp.json()

    # # ---------- Создание справочных списков ----------
    # def create_reference_lists(self, site_id: str):
    #     """
    #     Создаёт списки:
    #     - Firmy
    #     - Stanowiska
    #     - Obywatelstwa
    #     и заполняет начальными данными.
    #     """
    #     # --- Firmy ---
    #     firmy = self.create_list(site_id, "Firmy", "Lista firm współpracujących")
    #     firmy_id = firmy["id"]
    #     self.add_list_items(site_id, firmy_id, [
    #         {"Title": "SBL Group"},
    #         {"Title": "Forbuild S.A."},
    #         {"Title": "ADAMIETZ Sp. z o.o."},
    #         {"Title": "Mostostal Warszawa S.A."},
    #     ])

    #     # --- Stanowiska ---
    #     stanowiska = self.create_list(site_id, "Stanowiska", "Stanowiska pracowników")
    #     stanowiska_id = stanowiska["id"]
    #     self.add_list_items(site_id, stanowiska_id, [
    #         {"Title": "Inżynier"},
    #         {"Title": "Brygadzista"},
    #         {"Title": "Operator"},
    #         {"Title": "Kierownik Budowy"},
    #     ])

    #     # --- Obywatelstwa ---
    #     obywatelstwa = self.create_list(site_id, "Obywatelstwa", "Państwa pochodzenia pracowników")
    #     obywatelstwa_id = obywatelstwa["id"]
    #     self.add_list_items(site_id, obywatelstwa_id, [
    #         {"Title": "Polska"},
    #         {"Title": "Ukraina"},
    #         {"Title": "Białoruś"},
    #         {"Title": "Gruzja"},
    #     ])

    #     print("✅ Wszystkie listy referencyjne zostały utworzone.")

    #     return {
    #         "Firmy": firmy_id,
    #         "Stanowiska": stanowiska_id,
    #         "Obywatelstwa": obywatelstwa_id,
    #     }

    # # ---------- Создание списка Pracownicy ----------
    # def create_employees_list(self, site_id: str, lookup_refs: dict):
    #     """
    #     Создаёт список 'Pracownicy' с полями:
    #     - Nazwisko (text)
    #     - Imię (text)
    #     - Firma (lookup -> Firmy)
    #     - Stanowisko (lookup -> Stanowiska)
    #     - Obywatelstwo (lookup -> Obywatelstwa)
    #     - Dokument (hyperlink)
    #     """

    #     employees = self.create_list(site_id, "Pracownicy", "Lista pracowników")
    #     list_id = employees["id"]

    #     # Простые текстовые поля
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Nazwisko",
    #         "text": {}
    #     })
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Imię",
    #         "text": {}
    #     })

    #     # Lookup поля
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Firma",
    #         "lookup": {"listId": lookup_refs["Firmy"], "columnName": "Title"}
    #     })
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Stanowisko",
    #         "lookup": {"listId": lookup_refs["Stanowiska"], "columnName": "Title"}
    #     })
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Obywatelstwo",
    #         "lookup": {"listId": lookup_refs["Obywatelstwa"], "columnName": "Title"}
    #     })

    #     # ✅ Исправленный вариант для поля "Dokument"
    #     # Graph API требует указать type: "text" и annotation для отображения гиперссылки
    #     self.post(f"/sites/{site_id}/lists/{list_id}/columns", json={
    #         "name": "Dokument",
    #         "text": {"allowMultipleLines": False, "appendChangesToExistingText": False},
    #         "displayName": "Dokument"
    #     })

    #     print("✅ Lista 'Pracownicy' została utworzona.")
    #     return list_id


    def resource(self):
        return "sites"
    
    def get_worker_drives(self, url_name: str, drive_name: str, folder_name: str) -> pd.DataFrame:
        site_resp = self.get(f"/sites/sblgroupspzoo.sharepoint.com:/sites/{url_name}").json()
        site_resp_id = site_resp["id"]

        drive_resp = self.find_drive_by_name(site_resp_id, f"{drive_name}")
        drive_resp_id = drive_resp["id"]

        logger.info(f"{site_resp_id, drive_resp_id}")
        df_data = self.get_drive_items(site_resp_id, drive_resp_id, folder_name)
        return df_data
        

    def find_drive_by_name(self, site_id: str, name: str):
        """Возвращает метаданные библиотеки документов (drive) по имени."""
        name = name.strip().lower()
        for drive in self._paginate(f"/{self.resource()}/{site_id}/drives"):
            if drive.get("name", "").lower() == name:
                return drive
        return None


    # ---------- Элементы диска ----------
    def get_drive_items(self, site_id: str, drive_id: str, folder_path="") -> pd.DataFrame:
        """Рекурсивно возвращает все элементы библиотеки документов в виде DataFrame."""
        items = []
        endpoint = f"/{self.resource()}/{site_id}/drives/{drive_id}/root"
        endpoint += f":/{folder_path}:/children" if folder_path else "/children"

        for item in self._paginate(endpoint):
            path = f"{folder_path}/{item['name']}" if folder_path else item["name"]
            record = {
                "id": item.get("id"),
                "name": item.get("name"),
                "path": path,
                "type": "folder" if "folder" in item else "file",
                "childCount": self._safe_get(item, "folder", "childCount"),
            }
            items.append(record)

            if "folder" in item:
                sub_items = self.get_drive_items(site_id, drive_id, path)  # <-- вернёт DataFrame
                items.extend(sub_items.to_dict("records"))  # <-- добавляем как список словарей

        return pd.DataFrame(items)



    # ---------- Базовые методы работы со списками ----------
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

    def add_list_items(self, site_id: str, list_id: str, items: list[dict]):
        for item in items:
            self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/items", json={"fields": item})
            time.sleep(0.5)
        return {"status": "success", "added": len(items)}

    # ---------- Контент-тайпы ----------
    def get_content_types(self, site_id: str):
        return list(self._paginate(f"/{self.resource()}/{site_id}/contentTypes"))

    def create_content_type(self, site_id: str, name: str, description: str, group: str = "Custom Content Types"):
        payload = {"name": name, "description": description, "group": group}
        return self.post(f"/{self.resource()}/{site_id}/contentTypes", json=payload).json()

    def get_content_type_columns(self, site_id: str, content_type_id: str):
        return list(self._paginate(f"/{self.resource()}/{site_id}/contentTypes/{content_type_id}/columns"))

    def add_content_type_column(self, site_id: str, content_type_id: str, name: str, column_type: str = "text", **kwargs):
        payload = {"name": name, column_type: {**kwargs}}
        return self.post(f"/{self.resource()}/{site_id}/contentTypes/{content_type_id}/columns", json=payload).json()

    # ---------- Создание справочных списков ----------
    def create_reference_lists(self, site_id: str):
        """Создаёт справочные списки и заполняет начальными данными."""
        lists_data = {
            "Firmy": ["SBL Group", "Forbuild S.A.", "ADAMIETZ Sp. z o.o.", "Mostostal Warszawa S.A."],
            "Stanowiska": ["Inżynier", "Brygadzista", "Operator", "Kierownik Budowy"],
            "Obywatelstwa": ["Polska", "Ukraina", "Białoruś", "Gruzja"],
        }

        created = {}
        for name, values in lists_data.items():
            lst = self.create_list(site_id, name, f"Lista {name.lower()}")
            self.add_list_items(site_id, lst["id"], [{"Title": v} for v in values])
            created[name] = lst["id"]

        print("✅ Wszystkie listy referencyjne zostały utworzone.")
        return created

    # ---------- Создание списка Pracownicy ----------
    def create_employees_list(self, site_id: str, lookup_refs: dict):
        """Создаёт список 'Pracownicy' с полями текст, lookup и hyperlink."""
        employees = self.create_list(site_id, "Pracownicy", "Lista pracowników")
        list_id = employees["id"]

        # Простые поля
        for name in ["Nazwisko", "Imię"]:
            self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={"name": name, "text": {}})

        # Lookup поля
        for field, ref in {
            "Firma": lookup_refs["Firmy"],
            "Stanowisko": lookup_refs["Stanowiska"],
            "Obywatelstwo": lookup_refs["Obywatelstwa"],
        }.items():
            self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={
                "name": field,
                "lookup": {"listId": ref, "columnName": "Title"},
            })

        # Поле "Dokument" как текст (с гиперссылкой)
        self.post(f"/{self.resource()}/{site_id}/lists/{list_id}/columns", json={
            "name": "Dokument",
            "text": {"allowMultipleLines": False, "appendChangesToExistingText": False},
            "displayName": "Dokument"
        })

        print("✅ Lista 'Pracownicy' została utworzona.")
        return list_id




    def get_sites(self, as_dataframe: bool = True) -> pd.DataFrame:
        """Возвращает DataFrame со списком сайтов."""
        resp = self.get(f"/{self.resource()}")
        data = resp.json().get("value", [])
        if not as_dataframe:
            return data

        rows = [{
            "id": s.get("id", ""),
            "name": s.get("name") or s.get("displayName") or "",
            "displayName": s.get("displayName", ""),
            "webUrl": s.get("webUrl", ""),
            "createdDateTime": s.get("createdDateTime", ""),
            "isPersonalSite": bool(s.get("isPersonalSite", False)),
            "siteCollection_hostname": s.get("siteCollection", {}).get("hostname", ""),
        } for s in data]

        df = pd.DataFrame(rows)
        df = df.astype({
            "id": "string",
            "name": "string",
            "displayName": "string",
            "webUrl": "string",
            "isPersonalSite": "bool",
            "siteCollection_hostname": "string",
        })
        df["createdDateTime"] = pd.to_datetime(df["createdDateTime"], errors="coerce", utc=True)
        return df

    def get_site(self, site_id: str, as_dataframe: bool = True) -> pd.DataFrame:
        """Возвращает DataFrame с информацией о конкретном сайте."""
        data = self.get(f"/{self.resource()}/{site_id}").json()
        if not as_dataframe:
            return data

        row = {
            "id": data.get("id", ""),
            "name": data.get("name") or data.get("displayName") or "",
            "displayName": data.get("displayName", ""),
            "description": data.get("description", ""),
            "webUrl": data.get("webUrl", ""),
            "createdDateTime": data.get("createdDateTime", ""),
            "isPersonalSite": bool(data.get("isPersonalSite", False)),
            "siteCollection_hostname": data.get("siteCollection", {}).get("hostname", ""),
        }
        df = pd.DataFrame([row])
        df["createdDateTime"] = pd.to_datetime(df["createdDateTime"], errors="coerce", utc=True)
        return df

    def get_site_drives(self, site_id: str, as_dataframe: bool = False):
        """Получить библиотеки документов сайта"""
        data = self.get(f"/{self.resource()}/{site_id}/drives").json().get("value", [])
        if not as_dataframe:
            return data
        return pd.DataFrame.from_records([
            {
                "createdDateTime": d.get("createdDateTime"),
                "description": d.get("description"),
                "id": d.get("id"),
                "lastModifiedDateTime": d.get("lastModifiedDateTime"),
                "name": d.get("name"),
                "webUrl": d.get("webUrl"),
                "driveType": d.get("driveType"),
                "createdBy.user.email": d.get("createdBy", {}).get("user", {}).get("email"),
                "createdBy.user.id": d.get("createdBy", {}).get("user", {}).get("id"),
                "createdBy.user.displayName": d.get("createdBy", {}).get("user", {}).get("displayName"),
                "lastModifiedBy.user.email": d.get("lastModifiedBy", {}).get("user", {}).get("email"),
                "lastModifiedBy.user.id": d.get("lastModifiedBy", {}).get("user", {}).get("id"),
                "lastModifiedBy.user.displayName": d.get("lastModifiedBy", {}).get("user", {}).get("displayName"),
                "owner.user.email": d.get("owner", {}).get("user", {}).get("email"),
                "owner.user.id": d.get("owner", {}).get("user", {}).get("id"),
                "owner.user.displayName": d.get("owner", {}).get("user", {}).get("displayName"),
                "quota.deleted": d.get("quota", {}).get("deleted"),
                "quota.remaining": d.get("quota", {}).get("remaining"),
                "quota.state": d.get("quota", {}).get("state"),
                "quota.total": d.get("quota", {}).get("total"),
                "quota.used": d.get("quota", {}).get("used"),
            } for d in data
        ])

    def get_site_lists(self, site_id: str, as_dataframe: bool = True) -> pd.DataFrame:
        """Возвращает DataFrame со списками сайта."""
        data = self.get(f"/{self.resource()}/{site_id}/lists").json().get("value", [])
        if not as_dataframe:
            return data
        rows = []
        for l in data:
            createdBy = l.get("createdBy", {}).get("user", {})
            lastModifiedBy = l.get("lastModifiedBy", {}).get("user", {})
            parentRef = l.get("parentReference", {}).get("siteId", "")
            list_cfg = l.get("list", {})

            rows.append({
                "@odata.etag": l.get("@odata.etag", ""),
                "createdDateTime": l.get("createdDateTime", ""),
                "description": l.get("description", ""),
                "eTag": l.get("eTag", ""),
                "id": l.get("id", ""),
                "lastModifiedDateTime": l.get("lastModifiedDateTime", ""),
                "name": l.get("name", ""),
                "webUrl": l.get("webUrl", ""),
                "displayName": l.get("displayName", ""),
                "createdBy.user.email": createdBy.get("email", ""),
                "createdBy.user.id": createdBy.get("id", ""),
                "createdBy.user.displayName": createdBy.get("displayName", ""),
                "lastModifiedBy.user.email": lastModifiedBy.get("email", ""),
                "lastModifiedBy.user.id": lastModifiedBy.get("id", ""),
                "lastModifiedBy.user.displayName": lastModifiedBy.get("displayName", ""),
                "parentReference.siteId": parentRef,
                "list.contentTypesEnabled": list_cfg.get("contentTypesEnabled", False),
                "list.hidden": list_cfg.get("hidden", False),
                "list.template": list_cfg.get("template", ""),
            })

        df = pd.DataFrame(rows)
        df["createdDateTime"] = pd.to_datetime(df["createdDateTime"], errors="coerce", utc=True)
        df["lastModifiedDateTime"] = pd.to_datetime(df["lastModifiedDateTime"], errors="coerce", utc=True)
        df = df.astype({
            "list.contentTypesEnabled": "bool",
            "list.hidden": "bool",
        })
        return df

    def get_site_columns(self, site_id: str, as_dataframe: bool = True):
        """
        Получить все колонки (поля) сайта SharePoint.
        :param site_id: ID сайта.
        :param as_dataframe: Возвращать DataFrame (True) или JSON (False).
        """
        data = self.get(f"/{self.resource()}/{site_id}/columns").json().get("value", [])

        if not as_dataframe:
            return data

        rows = []
        for c in data:
            rows.append({
                "id": c.get("id"),
                "name": c.get("name"),
                "displayName": c.get("displayName"),
                "description": c.get("description", ""),
                "columnGroup": c.get("columnGroup", ""),
                "readOnly": bool(c.get("readOnly", False)),
                "required": bool(c.get("required", False)),
                "hidden": bool(c.get("hidden", False)),
                "indexed": bool(c.get("indexed", False)),
                "enforceUniqueValues": bool(c.get("enforceUniqueValues", False)),

                # --- text ---
                "text.allowMultipleLines": c.get("text", {}).get("allowMultipleLines"),
                "text.appendChangesToExistingText": c.get("text", {}).get("appendChangesToExistingText"),
                "text.linesForEditing": c.get("text", {}).get("linesForEditing"),
                "text.maxLength": c.get("text", {}).get("maxLength"),
                "text.textType": c.get("text", {}).get("textType"),

                # --- choice ---
                "choice.allowTextEntry": c.get("choice", {}).get("allowTextEntry"),
                "choice.displayAs": c.get("choice", {}).get("displayAs"),
                "choice.choices": ", ".join(c.get("choice", {}).get("choices", [])) if c.get("choice") else None,

                # --- dateTime ---
                "dateTime.displayAs": c.get("dateTime", {}).get("displayAs"),
                "dateTime.format": c.get("dateTime", {}).get("format"),

                # --- number ---
                "number.decimalPlaces": c.get("number", {}).get("decimalPlaces"),
                "number.displayAs": c.get("number", {}).get("displayAs"),
                "number.maximum": c.get("number", {}).get("maximum"),
                "number.minimum": c.get("number", {}).get("minimum"),

                # --- lookup ---
                "lookup.allowMultipleValues": c.get("lookup", {}).get("allowMultipleValues"),
                "lookup.allowUnlimitedLength": c.get("lookup", {}).get("allowUnlimitedLength"),
                "lookup.columnName": c.get("lookup", {}).get("columnName"),
                "lookup.listId": c.get("lookup", {}).get("listId"),
                "lookup.primaryLookupColumnId": c.get("lookup", {}).get("primaryLookupColumnId"),
            })

        df = pd.DataFrame(rows)

        # Приведение типов
        df = df.astype({
            "id": "string",
            "name": "string",
            "displayName": "string",
            "description": "string",
            "columnGroup": "string",
            "readOnly": "bool",
            "required": "bool",
            "hidden": "bool",
            "indexed": "bool",
            "enforceUniqueValues": "bool",
        }, errors="ignore")

        return df

    def get_site_content_types(self, site_id: str, as_dataframe: bool = True):
        """Получить список content types сайта"""
        data = self.get(f"/{self.resource()}/{site_id}/contentTypes").json().get("value", [])
        if not as_dataframe:
            return data

        df = pd.DataFrame.from_records([
            {
                "id": c.get("id"),
                "name": c.get("name"),
                "description": c.get("description"),
                "group": c.get("group"),
                "hidden": c.get("hidden"),
                "readOnly": c.get("readOnly"),
                "sealed": c.get("sealed"),
                "base": c.get("base"),
            } for c in data
        ])

        df = df.astype({
            "id": "string",
            "name": "string",
            "description": "string",
            "group": "string",
            "hidden": "bool",
            "readOnly": "bool",
            "sealed": "bool",
            "base": "string",
        }, errors="ignore")

        return df

    def get_site_list_columns(self, site_id: str, list_id: str, as_dataframe: bool = True) -> pd.DataFrame:
        """Возвращает DataFrame с метаданными колонок списка."""
        data = self.get(f"/{self.resource()}/{site_id}/lists/{list_id}/columns").json().get("value", [])
        if not as_dataframe:
            return data
        rows = []
        for c in data:
            rows.append({
                "columnGroup": c.get("columnGroup", ""),
                "description": c.get("description", ""),
                "displayName": c.get("displayName", ""),
                "enforceUniqueValues": c.get("enforceUniqueValues", False),
                "hidden": c.get("hidden", False),
                "id": c.get("id", ""),
                "indexed": c.get("indexed", False),
                "name": c.get("name", ""),
                "readOnly": c.get("readOnly", False),
                "required": c.get("required", False),
                "text.allowMultipleLines": c.get("text", {}).get("allowMultipleLines", False),
                "text.appendChangesToExistingText": c.get("text", {}).get("appendChangesToExistingText", False),
                "text.linesForEditing": c.get("text", {}).get("linesForEditing", 0),
                "text.maxLength": c.get("text", {}).get("maxLength", 0),
                "text.textType": c.get("text", {}).get("textType", ""),
                "dateTime.displayAs": c.get("dateTime", {}).get("displayAs", ""),
                "dateTime.format": c.get("dateTime", {}).get("format", ""),
                "number.decimalPlaces": c.get("number", {}).get("decimalPlaces", 0),
                "number.displayAs": c.get("number", {}).get("displayAs", ""),
                "number.maximum": c.get("number", {}).get("maximum", 0),
                "number.minimum": c.get("number", {}).get("minimum", 0),
                "choice.allowTextEntry": c.get("choice", {}).get("allowTextEntry", False),
                "choice.choices": c.get("choice", {}).get("choices", []),
                "choice.displayAs": c.get("choice", {}).get("displayAs", ""),
                "personOrGroup.allowMultipleSelection": c.get("personOrGroup", {}).get("allowMultipleSelection", False),
                "personOrGroup.displayAs": c.get("personOrGroup", {}).get("displayAs", ""),
                "personOrGroup.chooseFromType": c.get("personOrGroup", {}).get("chooseFromType", ""),
                "lookup.allowMultipleValues": c.get("lookup", {}).get("allowMultipleValues", False),
                "lookup.allowUnlimitedLength": c.get("lookup", {}).get("allowUnlimitedLength", False),
                "lookup.columnName": c.get("lookup", {}).get("columnName", ""),
                "lookup.listId": c.get("lookup", {}).get("listId", ""),
                "lookup.primaryLookupColumnId": c.get("lookup", {}).get("primaryLookupColumnId", ""),
            })

        df = pd.DataFrame(rows)
        bool_fields = [col for col in df.columns if df[col].dtype == object and df[col].isin([True, False]).any()]
        df = df.astype({col: "bool" for col in bool_fields})
        return df

    def get_site_list_items(self, site_id: str, list_id: str):
        """
        Получить элементы списка SharePoint.
        :param site_id: ID сайта.
        :param list_id: ID списка.
        """
        endpoint = f"/{self.resource()}/{site_id}/lists/{list_id}/items?$expand=fields"
        data = self.get(endpoint).json().get("value", [])
        return data

    def get_site_list_item(self, site_id: str, list_id: str, item_id: str, as_dataframe: bool = True):
        endpoint = f"/{self.resource()}/{site_id}/lists/{list_id}/items/{item_id}?expand=fields"
        item = self.get(endpoint).json()

        if not as_dataframe:
            return item

        row = {
            "id": item.get("id"),
            "etag": item.get("@odata.etag"),
            "createdDateTime": item.get("createdDateTime"),
            "lastModifiedDateTime": item.get("lastModifiedDateTime"),
            "createdBy": item.get("createdBy", {}).get("user", {}).get("email"),
            "lastModifiedBy": item.get("lastModifiedBy", {}).get("user", {}).get("email"),
            "webUrl": item.get("webUrl"),
            **item.get("fields", {})
        }

        return pd.DataFrame([row])





