from datetime import datetime
import io, re, base64, json, pdfplumber
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles.protection import Protection
from openpyxl.worksheet.protection import SheetProtection

from app.logs.logger import log_methods, logger
from app.my_clients.test_client import TestClient

from .models import ForBuildInvoiceItem, ForBuildInvoice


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


class TestFolderName:
    """
    Обработка структуры папок SharePoint для построения списка сотрудников.
    """
    _items_data: pd.DataFrame
    result_data: pd.DataFrame

    def __init__(self, items_data_json: pd.DataFrame):
        self._items_data = items_data_json
        self.bild_df_of_list_items(self._items_data)

    def get_result_data(self):
        return self.result_data.to_dict(orient="records")

    @classmethod
    def bild_df_of_list_items(cls, data_df: pd.DataFrame):
        all_workers = []

        if data_df.empty:
            print("⚠️ Нет элементов для обработки")
            cls.result_data = pd.DataFrame()
            return

        folders_df = data_df[data_df["type"] == "folder"].copy()
        prefix_1 = "SBL - tmp/Pracownicy/"

        counteragents = folders_df[
            folders_df["path"].str.startswith(prefix_1, na=False)
            & ~folders_df["path"].str[len(prefix_1):].str.contains("/", na=False)
        ][["name"]].copy()

        for counteragent in counteragents["name"]:
            prefix_2 = prefix_1 + counteragent + "/"

            workers = folders_df[
                folders_df["path"].str.startswith(prefix_2, na=False)
                & ~folders_df["path"].str[len(prefix_2):].str.contains("/", na=False)
            ][["name", "path"]].copy()

            workers["Firma"] = counteragent
            all_workers.append(workers)

        cls.result_data = pd.concat(all_workers, ignore_index=True)

    def _parse_name(self, folder_name: str):
        """Парсит имя и фамилию из названия папки."""
        clean_name = (
            folder_name.replace("_", " ")
            .replace("-", " ")
            .replace("  ", " ")
            .strip()
        )

        # Убираем лишние суффиксы вроде дат или UoP
        clean_name = re.sub(r"\b(UoP|B2B|UZ|zleceni[ea]?)\b", "", clean_name, flags=re.I)
        clean_name = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b", "", clean_name)  # даты
        clean_name = re.sub(r"\s+", " ", clean_name).strip()

        parts = clean_name.split()
        nazwisko = parts[0].capitalize() if len(parts) > 0 else ""
        imie = parts[1].capitalize() if len(parts) > 1 else ""
        return imie, nazwisko

    def to_employees_records(self):
        """Преобразует найденные папки в таблицу для загрузки в список Pracownicy."""
        records = []
        for _, row in self.result_data.iterrows():
            folder_name = row["name"]
            firma = row["Firma"]
            path = row["path"]

            imie, nazwisko = self._parse_name(folder_name)

            record = {
                "Title": f"{nazwisko} {imie}",
                "Imię": imie,
                "Nazwisko": nazwisko,
                "Firma": firma,
                "Stanowisko": None,
                "Obywatelstwo": None,
                "Dokument": path,
            }
            records.append(record)

        df = pd.DataFrame(records)
        print(len(df))
        return df.sort_values(by=["Firma", "Nazwisko", "Imię"], ignore_index=True)


class BlockTabel:

    def __init__(self, filepath):
        """
        Инициализация класса с путем к файлу Excel.
        """
        self.filepath = filepath
        self.workbook = None
        # Словарь названий месяцев на русском
        self.months_rus = {
            1: "Январь", 2: "Февраль", 3: "Март",
            4: "Апрель", 5: "Май", 6: "Июнь",
            7: "Июль", 8: "Август", 9: "Сентябрь",
            10: "Октябрь", 11: "Ноябрь", 12: "Декабрь"
        }

    def open_workbook(self):
        """
        Открывает Excel-файл.
        """
        try:
            self.workbook = load_workbook(self.filepath, read_only=False)
            print(f"{self.filepath}\nФайл успешно открыт.")
        except Exception as e:
            raise Exception(f"Ошибка при открытии файла: {e}")

    def get_previous_month(self):
        """
        Возвращает название предыдущего месяца на русском языке.
        """
        current_date = datetime.now()
        previous_month = current_date.month - 1 if current_date.month > 1 else 12
        return self.months_rus[previous_month]

    def protect_sheets_by_month(self, password):
        """
        Защищает ячейки только на листах, соответствующих названию месяца, отстающему на 1.
        """
        if not self.workbook:
            raise Exception("Сначала нужно открыть книгу.")

        previous_month = self.get_previous_month()
        print(f"Ищем листы с названием: {previous_month}")

        for sheet in self.workbook.worksheets:
            if sheet.title.lower() == previous_month.lower():
                print(f"Обрабатывается лист: {sheet.title}")

                # Отметить все ячейки как защищенные
                for row in sheet.iter_rows():
                    for cell in row:
                        if cell is not None:
                            cell.protection = Protection(locked=True, hidden=False)

                # Включить защиту листа
                sheet.protection = SheetProtection()
                sheet.protection.set_password(password)
                sheet.protection.enable()

        print("Подходящие листы защищены.")

    def save_and_close(self):
        """
        Сохраняет изменения и закрывает книгу.
        """
        if not self.workbook:
            raise Exception("Сначала нужно открыть книгу.")

        self.workbook.save(self.filepath)
        self.workbook.close()
        self.workbook = None
        print("Файл сохранен и закрыт.")


class PdfInvoiceParser:
    def __init__(self, source_df: pd.DataFrame, pdf_column="contentBytes"):
        self.df = source_df
        self.pdf_column = pdf_column

    def _decode(self, content):
        if isinstance(content, str):
            return base64.b64decode(content)
        return content

    def extract_text_tables(self, pdf_bytes):
        """Извлекает текст и таблицы из PDF. Поддерживает base64."""
        # если передана строка — декодируем
        if isinstance(pdf_bytes, str):
            try:
                pdf_bytes = base64.b64decode(pdf_bytes)
            except Exception:
                raise ValueError("Передана строка, не являющаяся корректной base64-кодировкой PDF")

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            tables = [row for page in pdf.pages for tbl in (page.extract_tables() or []) for row in tbl if any(row)]
        return text, tables

    def parse_invoice(self, text, tables):
        if not text or not text.strip().startswith("Faktura VAT nr"):
            return None

        invoice_number = self._find(r"Faktura VAT nr:\s*([A-Z0-9/\-]+)", text)
        seller = self._find(r"SPRZEDAWCA.*?\n(.*?)Data", text, re.S)
        buyer = self._find(r"NABYWCA.*?\n(.*?)NIP", text, re.S)
        issue_date = self._find(r"Data wystawienia\s*:\s*([\d\-]+)", text)
        sale_date = self._find(r"Data sprzedaży\s*:\s*([\d\-]+)", text)
        payment_term = self._find(r"Termin płatności\s*([\d\-]+)", text)
        construction = self._find(r"Budowa:\s*(.*)", text)
        address = self._find(r"Budowa:.*\n(.*)\n", text)
        responsible = self._find(r"Odpowiedzialny:\s*(.*)", text)

        items = []
        for row in tables:
            if len(row) >= 9 and re.match(r"^\d+$", str(row[0])):
                try:
                    items.append(ForBuildInvoiceItem(
                        lp=row[0],
                        index=row[1],
                        name=row[2],
                        quantity=row[4],
                        unit_price=row[5],
                        net_value=row[6],
                        vat_rate=row[7],
                        gross_value=row[9] if len(row) > 9 else None
                    ))
                except Exception:
                    continue

        return ForBuildInvoice(
            invoice_number=invoice_number,
            seller=seller,
            buyer=buyer,
            issue_date=issue_date,
            sale_date=sale_date,
            payment_term=payment_term,
            construction=construction,
            address=address,
            responsible=responsible,
            items=items
        )

    def _find(self, pattern, text, flags=0):
        m = re.search(pattern, text, flags)
        return m.group(1).strip() if m else None

    def run(self) -> pd.DataFrame:
        results = []
        for _, row in self.df.iterrows():
            pdf_bytes = self._decode(row[self.pdf_column])
            text, tables = self.extract_text_tables(pdf_bytes)
            inv = self.parse_invoice(text, tables)
            if not inv:
                continue
            for rec in inv.to_records():
                results.append({**row.to_dict(), **rec})
        return pd.DataFrame(results)


@log_methods
class TestClientService:
    """Единый сервис: загрузка писем, парсинг PDF и выгрузка на SharePoint."""

    def __init__(self, process_client: TestClient):
        self.client = process_client

    def run_forbuild_invoce_parser(self):
        user_prefix = "faktury"#"v.pivavarchyk"
        ex_prefixes = "transfer"
        f_sender = "efaktury@forbuild.eu"

        df = self.client.get_messages_with_attachments(
            user_id=f"{user_prefix}@sblgroup.pl",
            year=2025,
            month=10,
            excluded_prefixes=ex_prefixes,
            sender=f_sender,
        )

        parser = PdfInvoiceParser(df, pdf_column="contentBytes")
        result_df = parser.run()
        result_df.drop(columns=["contentBytes", "message_id"], inplace=True, errors="ignore")

        uploaded = self.client.upload_all_attachments(
            site_id="sblgroupspzoo.sharepoint.com,c4961bf1-06ec-4bfc-8978-36d2e31fefc7,4df206ba-3cf7-4e02-8ffc-5ef199d8836f",
            drive_id="b!8RuWxOwG_EuJeDbS4x_vx7oG8k33PAJOj_xe8ZnYg299OOAJj_TtR6yQhhmXQn7W",
            messages_df=df,
            folder_path="TestForBuild",
        )

        logger.info(f"ForBuild обработано: {len(result_df)} элементов, загружено {len(uploaded)} файлов.")
        return {
            "parsed": result_df.to_dict(orient="records"),
            "uploaded": uploaded.to_dict(orient="records")
        }

    def run_locking_ew_tables(self):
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
        
        return {}

    def run_find_site(self):
        site_id = self.client.find_site_by_name(url_name="SBL")["id"]
        drive_id = self.client.find_drive_by_name(site_id, drive_name="Documents")["id"]
        data = self.client.get_drive_items(site_id, drive_id, folder_path="SBL - tmp/Pracownicy")
        folders = TestFolderName(data)
        employees_df = folders.get_result_data()

        # target_list_id = "60c55387-c082-409a-bd28-ac1f34953abb"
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
        
        return employees_df#.to_dict(orient="records")
