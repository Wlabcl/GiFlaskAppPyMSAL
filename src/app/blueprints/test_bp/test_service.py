import json
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles.protection import Protection
from openpyxl.worksheet.protection import SheetProtection
from datetime import datetime
import pdfplumber

from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import List, Dict, Any

from app.exceptions import CustomError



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


@dataclass
class PdfPage:
    page_number: int
    text: str
    tables: List[List[List[str]]] = field(default_factory=list)


class PdfInvoiceReport:
    """Единый класс: открывает PDF, извлекает текст и таблицы, парсит ключевые данные."""

    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.pages: List[PdfPage] = []
        self.full_text: str = ""
        self.fields: Dict[str, Any] = {}

        self._load_pdf()
        self._extract_fields()

    def _load_pdf(self):
        """Извлекает текст и таблицы из PDF."""
        with pdfplumber.open(self.pdf_path) as pdf:
            for num, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                tables = page.extract_tables() or []
                self.pages.append(PdfPage(num, text, tables))
                self.full_text += text

    def _extract_fields(self):
        """Парсит ключевые значения из текста."""
        text = self.full_text

        def find(pattern: str):
            m = re.search(pattern, text)
            return m.group(1) if m else None

        def find_all(pattern: str):
            return re.findall(pattern, text)

        self.fields = {
            "invoice_number": find(r"Faktura VAT nr:\s*([A-Z0-9\/\-]+)"),
            "nip_list": find_all(r"NIP[:\s]*([0-9]{10})"),
            "issue_date": find(r"Data wystawienia\s*:\s*([\d\-]+)"),
            "sale_date": find(r"Data sprzedaży\s*:\s*([\d\-]+)"),
            "total_net": find(r"RAZEM[:\s]*([\d,]+)"),
            "total_brut": find(r"Do zapłaty[:\s]*([\d,]+)")
        }

        # разделяем NIP продавца и покупателя
        if len(self.fields["nip_list"]) > 1:
            self.fields["seller_nip"], self.fields["buyer_nip"] = self.fields["nip_list"][:2]
        else:
            self.fields["seller_nip"] = self.fields["nip_list"][0] if self.fields["nip_list"] else None
            self.fields["buyer_nip"] = None

    def as_dict(self) -> Dict[str, Any]:
        """Сводит результат в единый словарь."""
        return {
            "file": self.pdf_path,
            "fields": self.fields,
            "full_text": self.full_text,
            "pages": [p.__dict__ for p in self.pages]
        }

