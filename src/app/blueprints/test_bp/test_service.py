import json
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles.protection import Protection
from openpyxl.worksheet.protection import SheetProtection
from datetime import datetime

from datetime import datetime





test_info = {
    "sites": {
        "sbl_gruop_hub_site_id": "sblgroupspzoo.sharepoint.com,c4961bf1-06ec-4bfc-8978-36d2e31fefc7,4df206ba-3cf7-4e02-8ffc-5ef199d8836f",
        "sbl_hr_site_id": "sblgroupspzoo.sharepoint.com,cc6a09e9-4f2f-476e-9ab7-7d87bd78f000,93327250-5859-4a4c-8602-790a2eeb3ae8",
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
    },
    "items": {
        "folder_id": "5834"
    }
}


class TestFolderName:
    """
    Обработка списка элементов SharePoint и преобразование в DataFrame.
    """
    _items_data: pd.DataFrame
    test_data: pd.DataFrame

    def __init__(self, items_data_json: json):
        self._items_data = items_data_json
        self.bild_df_of_list_items(self._items_data)

    def test(self):
        return self.test_data.to_dict(orient="records")

    @classmethod
    def bild_df_of_list_items(cls, data_df: pd.DataFrame):
        all_workers = []

        if not data_df or "processed" not in data_df:
            raise ValueError("Некорректные данные: отсутствует ключ 'processed'")
        
        df = pd.DataFrame(data_df["processed"])

        if df.empty:
            print("⚠️ Нет элементов для обработки")
            cls.test_data = pd.DataFrame()

        folders_df = df[df["type"] == "folder"].copy()
        prefix_1 = "SBL - tmp/Pracownicy/"#SBL Group/"#_JDG Labazhevich/"
        
        counteragents = folders_df[
            folders_df["path"].str.startswith(prefix_1, na=False)
            & ~folders_df["path"].str[len(prefix_1):].str.contains("/", na=False)
        ][["name"]].copy()

        for counteragent in counteragents["name"]:
            prefix_2 = prefix_1 + counteragent + "/"
        
            workers = folders_df[
                folders_df["path"].str.startswith(prefix_2, na=False)
                & ~folders_df["path"].str[len(prefix_2):].str.contains("/", na=False)
                & (folders_df["name"].str.split().str.len() == 2)
            ][["name"]].copy()
            workers["counteragent"] = counteragent
            all_workers.append(workers)
        
        cls.test_data = pd.concat(all_workers, ignore_index=True)
        print(len(cls.test_data))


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




import io
import re
import pdfplumber


class PdfInvoiceParser:
    def __init__(self, source_df: pd.DataFrame, pdf_column="pdf_content"):
        self.df = source_df
        self.pdf_column = pdf_column

    def extract_text_tables(self, pdf_bytes):
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            tables = [page.extract_tables() for page in pdf.pages]
        return text, [row for page in tables for tbl in page for row in tbl if any(row)]

    def find(self, pattern, text, flags=0):
        m = re.search(pattern, text, flags)
        return m.group(1).strip() if m else None

    def parse_pdf(self, text, flat_tables):
        # Проверка структуры
        if not text or not text.strip().startswith("Faktura VAT nr"):
            # Возвращаем пустые значения
            return {
                "Faktura VAT nr": None,
                "SPRZEDAWCA": None,
                "Data wystawienia": None,
                "Data sprzedaży": None,
                "Sposób zapłaty": None,
                "Termin płatności": None,
                "NABYWCA": None,
                "Nr dokumentu": None,
                "Data (WZ)": None,
                "Nr zamówienia": None,
                "Data (Zamówienia)": None,
                "Lp.": None,
                "Indeks katalogowy": None,
                "Nazwa produktu": None,
                "PKWiU": None,
                "J.m.": None,
                "Ilość": None,
                "Cena": None,
                "Wartość Netto": None,
                "Podatek VAT": None,
                "Wartość Brutto": None,
                "Kwota Netto": None,
                "Stawka Vat (%)": None,
                "Kwota Vat": None,
                "Kwota Brutto": None,
                "Handlowiec": None,
                "Budowa": None,
                "Adres": None,
                "Odpowiedzialny": None,
                "IsInvoice": False,  # метка для фильтрации
            }

        d = {
            "Faktura VAT nr": self.find(r"Faktura VAT nr:\s*([A-Z0-9/\-]+)", text),
            "SPRZEDAWCA": self.find(r"SPRZEDAWCA.*?\n(.*?)Data", text, re.S),
            "Data wystawienia": self.find(r"Data wystawienia\s*:\s*([\d\-]+)", text),
            "Data sprzedaży": self.find(r"Data sprzedaży\s*:\s*([\d\-]+)", text),
            "Sposób zapłaty": self.find(r"Sposób zapłaty\s*([^\n]*)", text),
            "Termin płatności": self.find(r"Termin płatności\s*([\d\-]+)", text),
            "NABYWCA": self.find(r"NABYWCA.*?\n(.*?)NIP", text, re.S),
            "Handlowiec": self.find(r"Handlowiec:\s*(.*)", text),
            "Budowa": self.find(r"Budowa:\s*(.*)", text),
            "IsInvoice": True,
        }

        budowa_match = re.search(r"Budowa:.*\n(.*)\n(.*)", text)
        if budowa_match:
            d["Adres"], d["Odpowiedzialny"] = budowa_match.groups()

        # Основные таблицы
        for row in flat_tables:
            if row[0] == '1' or (row[0] and re.match(r"^\d+$", row[0])):
                (
                    d["Lp."],
                    d["Indeks katalogowy"],
                    d["PKWiU"],
                    d["J.m."],
                    d["Ilość"],
                    d["Cena"],
                    d["Wartość Netto"],
                    d["Podatek VAT"],
                    _,
                    d["Wartość Brutto"]
                ) = (row + [None] * 10)[:10]
                idx = flat_tables.index(row)
                if idx + 1 < len(flat_tables) and flat_tables[idx + 1][0] is None:
                    d["Nazwa produktu"] = flat_tables[idx + 1][1]
                break

        # Таблицы итогов и заказов
        for row in flat_tables:
            row_join = " ".join(str(x) for x in row)
            if len(row) >= 5 and all(x for x in row[-3:]):
                d["Kwota Netto"], d["Kwota Vat"], d["Kwota Brutto"] = row[0], row[-2], row[-1]
            if "Stawka" in row_join:
                d["Stawka Vat (%)"] = re.sub(r"[^\d,]", "", row_join)
            if "WZ" in row_join:
                d["Nr dokumentu"], d["Data (WZ)"] = row[0], row[1]
            if "ZF" in row_join:
                d["Nr zamówienia"], d["Data (Zamówienia)"] = row[0], row[1]

        return d

    def run(self):
        results = []
        for _, row in self.df.iterrows():
            pdf_bytes = row[self.pdf_column]
            text, flat_tables = self.extract_text_tables(pdf_bytes)
            parsed = self.parse_pdf(text, flat_tables)
            results.append({**row.to_dict(), **parsed})
        return pd.DataFrame(results)


# === Пример использования ===
# df_spo: DataFrame из SharePoint (например, через Office365 REST API)
# колонки: ['FileName', 'Created', 'Vendor', 'pdf_content']
# parser = PdfInvoiceParser(df_spo, pdf_column="pdf_content")
# report_df = parser.run()
# report_df.to_excel("Invoices_Report.xlsx", index=False)





# pdf_path = r"tmp\app\data\F-0026_10_2025_PO.pdf"
# with pdfplumber.open(pdf_path) as pdf:
#     full_text = ""
#     for page_num, page in enumerate(pdf.pages, start=1):
#         # Извлечение текста
#         text = page.extract_text()
#         print(f"--- Страница {page_num} ---")
#         print(text)
#         full_text += text or ""

#         # Извлечение таблиц
#         tables = page.extract_tables()
#         for i, table in enumerate(tables, start=1):
#             print(f"\n-------------Таблица {i} на странице {page_num}:")
#             for row in table:
#                 print(row)
# print("\n-------------Полный текст документа:")
# print(full_text)
