from flask import render_template, redirect, request, url_for

from . import test_bp
from .views import TestView
from .test_service import TestFolderName, BlockTabel, PdfInvoiceParser

from app.my_routes.base_route import BaseRoute

import json

test_view = TestView()


class TestRoute(BaseRoute):

    def get_messages_report(self):
        try:
            user_prefix = 'faktury'#'v.pivavarchyk'

            client, err = self.get_client("test")
            if err: return err

            df = client.get_messages_with_attachments(
                user_id=f"{user_prefix}@sblgroup.pl",
                # year=2025,
                # month=10,
                excluded_prefixes="transfer",
                sender="efaktury@forbuild.eu",
            )
            parser = PdfInvoiceParser(df, pdf_column="contentBytes")
            parser_df = parser.run()
            parser_df.drop(columns=["contentBytes"], inplace=True, errors="ignore")
            # parser_df.to_excel("output.xlsx", index=False, engine="openpyxl")

            # uploaded = client.upload_all_attachments(
            #     site_id="sblgroupspzoo.sharepoint.com,c4961bf1-06ec-4bfc-8978-36d2e31fefc7,4df206ba-3cf7-4e02-8ffc-5ef199d8836f",
            #     drive_id='b!8RuWxOwG_EuJeDbS4x_vx7oG8k33PAJOj_xe8ZnYg299OOAJj_TtR6yQhhmXQn7W',
            #     messages_df=df,
            #     folder_path="ForBuild"
            # )
            return self.success(parser_df.to_dict(orient="records"))
        except Exception as e:
            return self.error(e)

    # def get_pdf_data(self):
    #     pdf_path = r"tmp\app\data\F-0026_10_2025_PO.pdf"
    #     try:
    #         data = PdfInvoiceReport(pdf_path).as_dict()
    #         return self.success(data)
    #     except Exception as e:
    #         return self.error(e)

    def get_drive_folder_name(self):
        try:
            tmp_data = r'tmp\app\data\site_sbl_list_items.json'
            with open(tmp_data, "r", encoding="utf-8") as f:
                json_data = json.load(f)
            processed = TestFolderName(json_data).test()
            return self.success(processed)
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




@test_bp.route('/')
def index():
    return test_view.index()

@test_bp.route("/<client_name>", methods=["GET"])
def test_route_1(client_name):
    return TestRoute(client_name).get_drive_folder_name()

@test_bp.route("/blockedxlsxlists/<client_name>", methods=["GET"])
def test_route_2(client_name):
    return TestRoute(client_name).get_blocked_ew_xlsx_lists()

@test_bp.route("/pdf/<client_name>", methods=["GET"])
def test_route_3(client_name):
    return TestRoute(client_name).get_pdf_data()

@test_bp.route("/forbuild/<client_name>", methods=["GET"])
def test_route_4(client_name):
    return TestRoute(client_name).get_messages_report()

