from flask import Blueprint
from . import test_bp
from .views import TestView
from .test_service import TestFolderName, TestClientService
from app.my_routes.base_route import BaseRoute
from app.logs.logger import log_methods, logger

import pandas as pd
import json
from urllib.parse import quote


test_view = TestView()


@log_methods
class TestRoute(BaseRoute):
    """Маршруты для тестовых сценариев работы с Graph."""

    def _run_service(self, method_name: str):
        """
        Универсальный исполнитель сервисных методов TestClientService.
        """
        try:
            client, err = self.get_client("test")
            if err:
                return err

            service = TestClientService(process_client=client)

            if not hasattr(service, method_name):
                return self.error(f"Метод '{method_name}' не найден в TestClientService", 400)

            method = getattr(service, method_name)
            result = method()

            return self.success(result)

        except Exception as e:
            logger.exception(f"Ошибка при вызове {method_name}")
            return self.error(str(e))

    # ─────────────────────────────────────────────────────
    # Маршруты используют единый метод
    # ─────────────────────────────────────────────────────
    def get_ForBuild_invoices(self):
        return self._run_service("run_forbuild_invoce_parser")

    def get_locked_ew(self):
        return self._run_service("run_locking_ew_tables")


    def test(self):
        try:
            target_list_id = "60c55387-c082-409a-bd28-ac1f34953abb"

            client, err = self.get_client("site")
            if err:
                return err

            df_data = client.get_worker_drives(
                url_name="SBL",
                drive_name="Documents",
                folder_name="SBL - tmp/Pracownicy"
            )
            folders = TestFolderName(df_data)
            employees_df = folders.get_result_data()

            # if employees_df.empty:
            #     return self.error("Нет найденных сотрудников")

            # # ---- Очистка и подготовка ----
            # employees_df = employees_df.replace({pd.NA: None})
            # processed, skipped, errors = [], [], []

            # # ---- Проход по сотрудникам ----
            # for _, row in employees_df.iterrows():
            #     nazwisko = row.get("Nazwisko")
            #     imie = row.get("Imię")

            #     if not nazwisko or not imie:
            #         continue

            #     dokument_url = f"https://sblgroupspzoo.sharepoint.com/sites/SBL/Shared Documents/{row.get('path')}"
            #     fields = {
            #         "Nazwisko": nazwisko,
            #         "Imi_x0119_": imie,
            #         "FirmaLookupId": row.get("FirmaLookupId", 1),
            #         "StanowiskoLookupId": row.get("StanowiskoLookupId", 1),
            #         "ObywatelstwoLookupId": row.get("ObywatelstwoLookupId", 1),
            #         "Dokument": dokument_url
            #     }

            #     # --- Проверка на дубликаты ---
            #     nazwisko_q = quote(fields["Nazwisko"].replace("'", "''"))
            #     imie_q = quote(fields["Imi_x0119_"].replace("'", "''"))

            #     site_resp = client.get("/sites/sblgroupspzoo.sharepoint.com:/sites/aaa-inwest").json()
            #     site_resp_id = site_resp["id"]

            #     check_query = (
            #         f"/sites/{site_resp_id}/lists/{target_list_id}/items?"
            #         F"$expand=fields"
            #         f"$filter=fields/Nazwisko eq '{nazwisko_q}' and fields/Imi_x0119_ eq '{imie_q}'"
            #     )

            #     existing = client.get(
            #         check_query,
            #     ).json().get("value", [])
            #     print(json.dumps(client.get(check_query).json(), indent=2, ensure_ascii=False))

            #     if existing:
            #         skipped.append(f"{nazwisko} {imie}")
            #         continue

            #     try:
            #         # resp = client.post(
            #         #     f"/sites/{site_path}/lists/{target_list_id}/items",
            #         #     json={"fields": fields}
            #         # )
            #         processed.append({"Nazwisko": nazwisko, "Imię": imie})
            #     except Exception as item_err:
            #         errors.append({"Nazwisko": nazwisko, "error": str(item_err)})

            # summary = {
            #     "processed": processed,
            #     "skipped": skipped,
            #     "errors": errors
            # }
            return self.success(employees_df.to_dict(orient="records"))

        except Exception as e:
            return self.error(e)

    def create_hr_lists(self):
        try:
            site_id="sblgroupspzoo.sharepoint.com,81c65e92-53c5-4a19-8afd-dd44e479aa41,93327250-5859-4a4c-8602-790a2eeb3ae8"
            
            client, err = self.get_client("site")
            if err: return err

            lookup_refs = client.create_reference_lists(site_id)
            pracownicy_id = client.create_employees_list(site_id, lookup_refs)
            print(f"Pracownicy list ID: {pracownicy_id}")

            return self.success(pracownicy_id)#.to_dict(orient="records"))
        except Exception as e:
            return self.error(e)


@test_bp.route('/')
def index():
    return test_view.index()

@test_bp.route("/<client_name>", methods=["GET"])
def test_route(client_name):
    return TestRoute(client_name).test()


@test_bp.route("/forbuild/<client_name>", methods=["GET"])
def forbuild_invoices_route(client_name):
    return TestRoute(client_name).get_ForBuild_invoices()

@test_bp.route("/lockedew/<client_name>", methods=["GET"])
def locking_ew_tables_route(client_name):
    return TestRoute(client_name).get_locked_ew()

@test_bp.route("/newlists/<client_name>", methods=["GET"])
def create_hr_lists_route(client_name):
    return TestRoute(client_name).create_hr_lists()



@test_bp.route("/service/<client_name>", defaults={"action": "run_forbuild_invoce_parser"})
@test_bp.route("/service/<client_name>/<action>", methods=["GET"])
def dynamic_service_route(client_name, action):
    """
    Универсальный маршрут для вызова сервисов:
    - /service/DefaultClient → run_forbuild_invoce_parser
    - /service/DefaultClient/run_locking_ew_tables → run_locking_ew_tables
    """
    return TestRoute(client_name)._run_service(action)


