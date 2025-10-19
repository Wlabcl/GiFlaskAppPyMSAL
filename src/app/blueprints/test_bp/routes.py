from . import test_bp
from .views import TestView
from .test_service import TestFolderName, BlockTabel, ForBuildInvoiceParser

from app.my_routes.base_route import BaseRoute
from app.my_clients.base_client import log_methods

import pandas as pd
from urllib.parse import quote
import json

test_view = TestView()

@log_methods
class TestRoute(BaseRoute):

    def get_employees_records(self):
        try:
            # ---- Конфигурация ----
            sbl_site_id = "sblgroupspzoo.sharepoint.com,b5464c56-0025-4782-9f2b-6604cd428b3c,5e59d4e4-526a-4f0a-8ec4-da078284370c"
            drive_id = "b!VkxGtSUAgkefK2YEzUKLPOTUWV5qUgpPjsTaB4KENwwu14eYwGSjR5leNma0GawI"
            target_site_id = "sblgroupspzoo.sharepoint.com,81c65e92-53c5-4a19-8afd-dd44e479aa41,93327250-5859-4a4c-8602-790a2eeb3ae"
            target_list_id = "60c55387-c082-409a-bd28-ac1f34953abb"
            site_path = "sblgroupspzoo.sharepoint.com:/sites/aaa-inwest"

            # ---- Получение клиента ----
            client, err = self.get_client("site")
            if err:
                return err

            # ---- Загрузка данных с диска ----
            data = client.get_drive_items(sbl_site_id, drive_id)
            folders = TestFolderName(data)
            employees_df = folders.to_employees_records()

            if employees_df.empty:
                return self.error("Нет найденных сотрудников")

            # ---- Очистка и подготовка ----
            employees_df = employees_df.replace({pd.NA: None})
            processed, skipped, errors = [], [], []

            # ---- Проход по сотрудникам ----
            for _, row in employees_df.iterrows():
                nazwisko = row.get("Nazwisko")
                imie = row.get("Imię")

                if not nazwisko or not imie:
                    continue

                dokument_url = f"https://sblgroupspzoo.sharepoint.com/sites/SBL/Shared Documents/{row.get('path')}"
                fields = {
                    "Nazwisko": nazwisko,
                    "Imi_x0119_": imie,
                    "FirmaLookupId": row.get("FirmaLookupId", 1),
                    "StanowiskoLookupId": row.get("StanowiskoLookupId", 1),
                    "ObywatelstwoLookupId": row.get("ObywatelstwoLookupId", 1),
                    "Dokument": dokument_url
                }

                # --- Проверка на дубликаты ---
                nazwisko_q = quote(fields["Nazwisko"].replace("'", "''"))
                imie_q = quote(fields["Imi_x0119_"].replace("'", "''"))

                site_resp = client.get("/sites/sblgroupspzoo.sharepoint.com:/sites/aaa-inwest").json()
                site_resp_id = site_resp["id"]

                check_query = (
                    f"/sites/{site_resp_id}/lists/{target_list_id}/items?"
                    F"$expand=fields"
                    f"$filter=fields/Nazwisko eq '{nazwisko_q}' and fields/Imi_x0119_ eq '{imie_q}'"
                )

                existing = client.get(
                    check_query,
                ).json().get("value", [])
                print(json.dumps(client.get(check_query).json(), indent=2, ensure_ascii=False))

                if existing:
                    skipped.append(f"{nazwisko} {imie}")
                    continue

                try:
                    # resp = client.post(
                    #     f"/sites/{site_path}/lists/{target_list_id}/items",
                    #     json={"fields": fields}
                    # )
                    processed.append({"Nazwisko": nazwisko, "Imię": imie})
                except Exception as item_err:
                    errors.append({"Nazwisko": nazwisko, "error": str(item_err)})

            summary = {
                "processed": processed,
                "skipped": skipped,
                "errors": errors
            }
            return self.success(summary)

        except Exception as e:
            return self.error(e)


    def get_blocked_ew_xlsx_lists(self):
        try:
            table_files = [
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\ALSTAL\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Atal\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Chemabudowa\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\DomConstruction\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\EBF\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Lewante\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Murapol\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Spravia\Табель-2025.xlsx",
                r"C:\Users\vlabc\SBL Group\Объекты - Документы\Sagaris Żerniki\Табель-2025.xlsx"
            ]
            table_password = "QP58NjC7"

            for file in table_files:
                protector = BlockTabel(file)
                protector.open_workbook()
                protector.protect_sheets_by_month(table_password)
                protector.save_and_close()
            data = {}
            return self.success(data)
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

    def get_ForBuild_messages_report(self):
        try:
            user_prefix = 'faktury'#'v.pivavarchyk'
            ex_prefixes = "transfer"
            f_sender = "efaktury@forbuild.eu"

            client, err = self.get_client("test")
            if err: return err

            df = client.get_messages_with_attachments(
                user_id=f"{user_prefix}@sblgroup.pl",
                year=2025,
                month=10,
                excluded_prefixes=ex_prefixes,
                sender=f_sender,
            )
            parser = ForBuildInvoiceParser(df, pdf_column="contentBytes")
            parser_df = parser.run()
            parser_df.drop(columns=[
                "contentBytes", "message_id"
            ], inplace=True, errors="ignore")
            parser_df.to_excel("output.xlsx", index=False, engine="openpyxl")

            uploaded = client.upload_all_attachments(
                site_id="sblgroupspzoo.sharepoint.com,c4961bf1-06ec-4bfc-8978-36d2e31fefc7,4df206ba-3cf7-4e02-8ffc-5ef199d8836f",
                drive_id='b!8RuWxOwG_EuJeDbS4x_vx7oG8k33PAJOj_xe8ZnYg299OOAJj_TtR6yQhhmXQn7W',
                messages_df=df,
                folder_path="TestForBuild"
            )
            return self.success(uploaded)#parser_df.to_dict(orient="records"))
        except Exception as e:
            return self.error(e)

    def test(self):
        try:
            site_id = "sblgroupspzoo.sharepoint.com,81c65e92-53c5-4a19-8afd-dd44e479aa41,93327250-5859-4a4c-8602-790a2eeb3ae8"
            list_id = "60c55387-c082-409a-bd28-ac1f34953abb"
            list_id_Firmy = "da13ff70-63a2-459a-861a-e909a6b1e936"

            client, err = self.get_client("site")
            if err: return err

            site_resp = client.get("/sites/sblgroupspzoo.sharepoint.com:/sites/aaa-inwest").json()
            site_resp_id = site_resp["id"]

            # data = client.get_lists(site_resp_id)
            data = client.get_site_list_items(site_resp_id, list_id_Firmy)
            # data = {}

            return self.success(data)
        except Exception as e:
            return self.error(e)



@test_bp.route('/')
def index():
    return test_view.index()

@test_bp.route("/forbuild/<client_name>", methods=["GET"])
def messages_report_route(client_name):
    return TestRoute(client_name).get_ForBuild_messages_report()

@test_bp.route("/<client_name>", methods=["GET"])
def employees_records_route(client_name):
    return TestRoute(client_name).get_employees_records()

@test_bp.route("/blockedxlsxlists/<client_name>", methods=["GET"])
def blocked_ew_xlsx_lists_route(client_name):
    return TestRoute(client_name).get_blocked_ew_xlsx_lists()

@test_bp.route("/pdf/<client_name>", methods=["GET"])
def create_hr_lists_route(client_name):
    return TestRoute(client_name).create_hr_lists()

@test_bp.route("/lists/<client_name>", methods=["GET"])
def test_route_1(client_name):
    return TestRoute(client_name).test()

