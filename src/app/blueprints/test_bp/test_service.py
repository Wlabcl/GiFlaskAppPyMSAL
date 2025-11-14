import pandas as pd
from app.logs.logger import log_methods, logger
from app.my_clients import TestClient, AdminClientSPO
import time
import json
import datetime


@log_methods
class TestClientService:
    """Единый сервис: """

    def __init__(self, process_client: TestClient):
        """
        Args:
            process_client (TestClient): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client

    def run(self):
        site_id = self.client.find_site_by_name("sbl_hr").get("id")
        list_id = self.client.find_list_by_name(site_id, "Faktury ForBuild").get("id")
        items = None
        # Получаем элементы списка
        endpoint = f"/sites/{site_id}/lists/{list_id}/items"
        resp = self.client.get(endpoint)

        if resp.status_code == 200:
            items = resp.json().get("value", [])  # список элементов
            print(f"Найдено {len(items)} элементов")
        else:
            print(f"Ошибка: {resp.status_code}")

        data = self.client.get_lists(site_id)
        return items

# ------------------
    def add_forbuild_invoices_items_to_list(self):
        import pandas as pd
        from .models import ForBuildInvoiceItem, ForBuildInvoice
        import io, re, base64, pdfplumber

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
                            index = (row[1] or "").strip()
                            name = (row[2] or "").strip() if len(row) > 2 else ""

                            # 🧠 Если index содержит перенос строки — делим по первой строке
                            if not name and "\n" in index:
                                parts = [p.strip() for p in index.split("\n") if p.strip()]
                                if len(parts) >= 2:
                                    index, name = parts[0], " ".join(parts[1:])

                            # 🧠 Альтернатива: если всё же слиплось (без \n)
                            elif not name and re.match(r"^[A-Z0-9\-_/]+[A-Z]", index):
                                m = re.match(r"^([A-Z0-9\-_/]+)([A-ZĄĆĘŁŃÓŚŹŻ].+)$", index)
                                if m:
                                    index, name = m.groups()

                            items.append(ForBuildInvoiceItem(
                                lp=row[0],
                                index=index,
                                name=name,
                                quantity=row[4],
                                unit_price=row[5],
                                net_value=row[6],
                                vat_rate=row[7],
                                gross_value=row[9] if len(row) > 9 else None
                            ))
                        except Exception as e:
                            logger.debug(f"⚠️ Ошибка при парсинге строки таблицы: {e}")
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

        user_prefix = "faktury"#"v.pivavarchyk"
        ex_prefixes = "transfer"
        f_sender = "efaktury@forbuild.eu"

        df = self.client.get_messages_with_attachments(
            user_id=f"{user_prefix}@sblgroup.pl",
            # year=2025,
            # month=10,
            # excluded_prefixes=ex_prefixes,
            sender=f_sender,
        )

        parser = PdfInvoiceParser(df, pdf_column="contentBytes")
        result_df = parser.run()
        result_df.drop(columns=["contentBytes", "message_id"], inplace=True, errors="ignore")

        results = self.save_invoices_to_library(
            invoices=result_df
        )
        return results

    def save_invoices_to_library(self, site_name="sbl_hr", list_name="ForBuild", invoices=None):
        if invoices is None or (hasattr(invoices, "empty") and invoices.empty):
            logger.warning("⚠️ Brak faktur do zapisania")
            return []

        # Если это DataFrame — преобразуем в список словарей
        if hasattr(invoices, "to_dict"):
            invoices = invoices.to_dict(orient="records")

        site = self.client.find_site_by_name(site_name)
        site_id = site.get("id")
        library = self.client.find_list_by_name(site_id, list_name)
        list_id = library.get("id")

        results = []

        for inv in invoices:
            
            # если это dataclass (ForBuildInvoice)
            if hasattr(inv, "to_records"):
                records = inv.to_records()
            # если это dict (например, из DataFrame)
            elif isinstance(inv, dict):
                records = [inv]
            else:
                logger.warning(f"⚠️ Nieznany typ rekordu: {type(inv)}")
                continue

            for rec in records:
                logger.debug(f"rec: {json.dumps(rec, ensure_ascii=False)}")
                fields = {
                    "invoice_number": self._normalize_field_value(rec.get("invoice_number")),
                    "seller": self._normalize_field_value(rec.get("seller")),
                    "buyer": self._normalize_field_value(rec.get("buyer")),
                    "issue_date": self._normalize_field_value(rec.get("issue_date"), "date"),
                    "sale_date": self._normalize_field_value(rec.get("sale_date"), "date"),
                    "payment_term": self._normalize_field_value(rec.get("payment_term")),
                    "construction": self._normalize_field_value(rec.get("construction")),
                    "address": self._normalize_field_value(rec.get("address")),
                    "responsible": self._normalize_field_value(rec.get("responsible")),
                    "lp": self._normalize_field_value(rec.get("lp")),
                    "index_name": self._normalize_field_value(rec.get("index")),
                    "lp_name": self._normalize_field_value(rec.get("name")),
                    "quantity": self._normalize_field_value(rec.get("quantity"), "number"),
                    "unit_price": self._normalize_field_value(rec.get("unit_price"), "number"),
                    "net_value": self._normalize_field_value(rec.get("net_value"), "number"),
                    "vat_rate": self._normalize_field_value(rec.get("vat_rate"), "number"),
                    "gross_value": self._normalize_field_value(rec.get("gross_value"), "number"),
                }

                logger.debug(f"fields: {fields}")
                res = self.client.add_list_items_old(site_id, list_id, [fields])
                results.append(res)
                time.sleep(0.2)

        logger.info(f"✅ Zapisano {len(results)} rekordów faktur w bibliotece")
        return results

    def _normalize_field_value(self, value, expected_type="text"):
        """Приводит значения к нужному типу перед отправкой в SharePoint"""
        if value in (None, "None", "", "null"):
            return ""

        if expected_type == "number":
            v = str(value).replace(" ", "").replace(",", ".")
            try:
                return float(v)
            except ValueError:
                return 0.0

        if expected_type == "date":
            if isinstance(value, (datetime.date, datetime.datetime)):
                return value.isoformat()
            try:
                return str(value)
            except Exception:
                return ""

        return str(value).strip()

    def create_invoice_base_columns(self, site_name="sbl_hr", column_group="_invoice_meta"):
        site_id = self.client.find_site_by_name(site_name).get("id")

        columns = [
            # текстовые
            ("invoice_number", "invoice_number", "text", "Numer faktury"),
            ("seller", "seller", "text", "Sprzedawca"),
            ("buyer", "buyer", "text", "Nabywca"),
            ("payment_term", "payment_term", "text", "Termin płatności"),
            ("construction", "construction", "text", "Budowa"),
            ("address", "address", "text", "Adres"),
            ("responsible", "responsible", "text", "Odpowiedzialny"),
            # числовые
            ("quantity", "quantity", "number", "Ilość"),
            ("vat_rate", "vat_rate", "number", "Stawka VAT (%)"),
            # даты
            ("issue_date", "issue_date", "dateTime", "Data wystawienia"),
            ("sale_date", "sale_date", "dateTime", "Data sprzedaży"),
        ]

        created = []
        for display, internal, ftype, desc in columns:
            if ftype == "text":
                created.append(self.client.add_site_column_text(site_id, display, internal, desc, column_group))
            elif ftype == "number":
                created.append(self.client.add_site_column_number(site_id, display, internal, desc, column_group))
            elif ftype == "dateTime":
                created.append(self.client.add_site_column_datetime(site_id, display, internal, desc, column_group))
            time.sleep(0.3)

        logger.info("✅ Utworzono podstawowe kolumny faktur")
        return created
# ------------------


    def run_ew_service(self):
        data = []
        
        formula_summ = (
            '=JEŻELI(CZY.LICZBA(WARTOŚĆ([01]));WARTOŚĆ([01]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([02]));WARTOŚĆ([02]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([03]));WARTOŚĆ([03]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([04]));WARTOŚĆ([04]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([05]));WARTOŚĆ([05]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([06]));WARTOŚĆ([06]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([07]));WARTOŚĆ([07]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([08]));WARTOŚĆ([08]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([09]));WARTOŚĆ([09]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([10]));WARTOŚĆ([10]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([11]));WARTOŚĆ([11]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([12]));WARTOŚĆ([12]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([13]));WARTOŚĆ([13]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([14]));WARTOŚĆ([14]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([15]));WARTOŚĆ([15]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([16]));WARTOŚĆ([16]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([17]));WARTOŚĆ([17]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([18]));WARTOŚĆ([18]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([19]));WARTOŚĆ([19]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([20]));WARTOŚĆ([20]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([21]));WARTOŚĆ([21]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([22]));WARTOŚĆ([22]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([23]));WARTOŚĆ([23]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([24]));WARTOŚĆ([24]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([25]));WARTOŚĆ([25]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([26]));WARTOŚĆ([26]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([27]));WARTOŚĆ([27]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([28]));WARTOŚĆ([28]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([29]));WARTOŚĆ([29]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([30]));WARTOŚĆ([30]);0)'
            '+JEŻELI(CZY.LICZBA(WARTOŚĆ([31]));WARTOŚĆ([31]);0)'
        )
        
        display_name_summ="Czasy Pracy"
        internal_name_summ="summ_time_in_month"
        
        formula_O = (
            '=WARTOŚĆ(JEŻELI([01]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([02]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([03]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([04]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([05]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([06]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([07]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([08]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([09]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([10]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([11]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([12]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([13]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([14]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([15]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([16]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([17]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([18]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([19]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([20]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([21]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([22]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([23]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([24]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([25]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([26]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([27]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([28]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([29]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([30]="O";1;0))'
            '+WARTOŚĆ(JEŻELI([31]="O";1;0))'
        )

        formula_U = formula_O.replace('"O"', '"U"')
        formula_W = formula_O.replace('"O"', '"W"')

        site_name = "sbl_hr"
        column_group = "_pracownik_ew"

        d1 = self.create_sile_calculated_time(url_name=site_name, display_name="Suma O", internal_name="summ_o_days_in_month", column_group=column_group, formula=formula_O)
        d2 = self.create_sile_calculated_time(url_name=site_name, display_name="Suma W", internal_name="summ_w_days_in_month", column_group=column_group, formula=formula_W)
        d3 = self.create_sile_calculated_time(url_name=site_name, display_name="Suma U", internal_name="summ_u_days_in_month", column_group=column_group, formula=formula_U)

        data.append(d1)
        data.append(d2)
        data.append(d3)

        return data

    def create_sile_calculated_time(self, url_name: str = "contentTypeHub", display_name: str = "Suma", internal_name: str = "suma_", description: str = "default", column_group: str = "ew_pr", formula: str | None = None):
        site_id = self.client.find_site_by_name(url_name).get("id")

        new_field = self.client.add_site_column_calculated(
            site_id=site_id,
            display_name=display_name,
            internal_name=internal_name,
            description=description,
            column_group=column_group,
            formula=formula,
            return_type="number"
        )

        return new_field

    def create_site_choice_fields_days(self, url_name: str = "contentTypeHub", description: str = "default", column_group: str = "ew_pr"):
        site_id = self.client.find_site_by_name(url_name).get("id")
        new_fields = []
        for i in range(1, 32):
            if i < 10:
                display_name = f"0{i}"
                str_i = str(i)
                internal_name = f"month_day_0{str_i}"
            else:
                display_name = f"{i}"
                str_i = str(i)
                internal_name = f"month_day_{str_i}"

            new_field = self.client.add_site_column_choice(
                site_id=site_id,
                display_name=display_name,
                internal_name=internal_name,
                description=description,
                column_group=column_group,
                choices=["W", "O", "U", "2", "4", "6", "8", "10", "12"],
                default_value="W"
            )
            new_fields.append(new_field)
        return new_fields


    def run_build_workers_info_with_drive_data(self):
        """
        Загружает папки сотрудников из SharePoint и формирует структуру UserInfo.

        Returns:
            list[dict]: список словарей с данными о пользователях.
        """
        import pandas as pd
        from .models import UserInfo
        import re

        class TestWorkerDocumentsFolder:
            """
            Обработка структуры папок SharePoint для построения списка сотрудников.
            """
            result_data: pd.DataFrame

            def __init__(self, df: pd.DataFrame):
                if df.empty:
                    logger.warning("Нет данных в указанной структуре папок.")
                    return []
                self.drive_items_df = df
        
            def _folder_to_user(self, row: pd.Series) -> UserInfo | None:
                """
                Конвертирует одну строку (папку) в объект UserInfo.
                """
                folder_name = row["item_name"]
                firm_name = self._extract_company(row.get("drive_path"))
                url_path = row.get("url_path") or row.get("drive_path")

                first_name, last_name = self._parse_name(folder_name)
                if not first_name and not last_name:
                    return None

                return UserInfo(
                    display_name=f"{first_name} {last_name}".strip(),
                    given_name=first_name,
                    surname=last_name,
                    hr_department=firm_name,
                    hr_documents_url=url_path,
                )

            def _extract_company(self, path: str) -> str:
                """Извлекает название компании из пути."""
                if not path:
                    return ""
                parts = path.split("/")
                return parts[-2].replace("_", "") if len(parts) > 1 else ""

            def _parse_name(self, folder_name: str) -> tuple[str, str]:
                """Парсит имя и фамилию из названия папки."""
                clean_name = (
                    folder_name.replace("_", " ")
                    .replace("-", " ")
                    .replace("  ", " ")
                    .strip()
                )
                # удаляем служебные части (даты, UoP, B2B и т.д.)
                clean_name = re.sub(r"\b(UoP|B2B|UZ|zleceni[ea]?)\b", "", clean_name, flags=re.I)
                clean_name = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b", "", clean_name)
                clean_name = re.sub(r"\s+", " ", clean_name).strip()

                parts = clean_name.split()
                surname = parts[0].capitalize() if len(parts) > 0 else ""
                first_name = parts[1].capitalize() if len(parts) > 1 else ""
                return first_name, surname
        
            def run(self):
                """Возвращает список пользователей в виде словарей."""
                users = [self._folder_to_user(row) for _, row in self.drive_items_df.iterrows()]
                return [u.to_dict() for u in users if u is not None]

        drive_items_df = self.client.explore_drive_items(
            url_name="SBL",
            drive_name="Documents",
            folder_path="SBL - tmp/Pracownicy",
            max_depth=1,
            include="folders"
        )

        # data = drive_items_df[drive_items_df["depth"] == 0].copy()
        sub_folders_df = drive_items_df[
            (drive_items_df["depth"] == 1) &
            (~drive_items_df["item_name"].str.contains("ZWOLNIONE", case=False, na=False))
        ].copy()

        result_df = TestWorkerDocumentsFolder(sub_folders_df).run()

        site_id = self.client.find_site_by_name("hr").get("id")
        # info_lookup_lists_data_hr = {
        #     "Info | Firmy Zatrudnienia": [
        #         "SBL Group", "JDG Labazhevich", "JDG Vishneuski"
        #     ],
        #     "Info | Stanowisko": [
        #         "Murarz", "Magazynier", "Betoniarz-zbrojarz",
        #         "Kierownik Budowy", "Cieśla", "Cieśla szalunkowy",
        #         "Księgowy", "Monter izolacji budowlanych", "Pomocniczy pracownik budowlany",
        #         "Prezes", "Sprzątaczka", "Technik budownictwa",
        #         "Zbrojarz"
        #     ],
        #     "Info | Obywatelstwa": [
        #         "Polska", "Ukraina",
        #         "Białoruś", "Gruzja",
        #         "Turkmenistan", "Uzbekistan",
        #     ]
        # }
        # list_id = self.client.create_employees_list(site_id, info_lookup_lists_data_hr)

        data = self.client.add_employees_to_list_test(site_id, "89ffb61f-9e0b-47b4-ae6f-fb847ba65c48", result_df)


        return {"result": data, "count": len(data)}

    def run_forbuild_invoce_parser(self):
        import pandas as pd
        from .models import ForBuildInvoiceItem, ForBuildInvoice
        import io, re, base64, pdfplumber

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

        site_id = self.client.find_site_by_name("sbl_hr").get("id")
        drive_id = self.client.find_drive_by_name("Faktury ForBuild").get("id")

        uploaded = self.client.upload_all_attachments(
            site_id=site_id,
            drive_id=drive_id,
            messages_df=df,
        )

        logger.info(f"ForBuild обработано: {len(result_df)} элементов, загружено {len(uploaded)} файлов.")
        return {
            "parsed": result_df.to_dict(orient="records"),
            "uploaded": uploaded.to_dict(orient="records")
        }

    def run_locking_ew_tables(self):
        from openpyxl import load_workbook
        from openpyxl.styles.protection import Protection
        from openpyxl.worksheet.protection import SheetProtection
        from datetime import datetime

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




import re
from bs4 import BeautifulSoup

polish_months = {
        "stycznia": 1,
        "lutego": 2,
        "marca": 3,
        "kwietnia": 4,
        "maja": 5,
        "czerwca": 6,
        "lipca": 7,
        "sierpnia": 8,
        "września": 9,
        "października": 10,
        "listopada": 11,
        "grudnia": 12
    }

def get_order_columns(raw_html: str) -> dict:
    soup = BeautifulSoup(raw_html, 'html.parser')

    link = soup.find("a", string="SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")
    text = soup.get_text()

    if text:
        match = re.search(r"z dnia\s+(\d{1,2}\s\w+\s\d{4})NUMER", text)
        if match:
            date = match.group(1)
            day, month_str, year = date.split()
            month = polish_months[month_str]
            date_obj = datetime.datetime(int(year), month, int(day)) # dateparser.parse(text, languages=['pl'])
            iso_date = date_obj.isoformat() + "Z"
    if link:
        allegro_order_link = link['href']
        match = re.search(r"orderId:([0-9a-f-]+?)-invoiceId", allegro_order_link)
        if match:
            allegro_order_id = match.group(1)
    
    return {"allegro_order_id": allegro_order_id, "tmpURL": allegro_order_link, "sale_date": iso_date}

@log_methods
class AdminClientService:
    def __init__(self, process_client: AdminClientSPO):
        """
        Args:
            process_client (AdminClientSPO): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client

    def run(self):
        return self.run_build_allegro_invoice_report()

    def run_build_allegro_invoice_report(self):
        self.client.set_resource("users")

        user = "v.pivavarchyk@sblgroup.pl"
        year =2025
        month = 11
        f_sender = "powiadomienia@allegro.pl"

        messages_list = self.client.get_messages_with_attachments(
            user_id=user,
            year=year,
            month=month,
            sender=f_sender,
        )

        self.client.set_resource("sites")

        # site_id = self.client.find_site_by_name("faktury").get("id")
        # drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")
        # for msg in messages_list:
        #     if msg.subject.startswith("Tw"):
        #         body_content = msg.body.content
        #         order_columns = get_order_columns(body_content) # {"allegro_order_id": allegro_order_id, "tmpURL": allegro_order_link, "sale_date": date_obj}
        #         for attachment in msg.attachments:
        #             resp = self.client.upload_attachment_to_sharepoint(site_id, drive_id, attachment)
        #             file_id = resp.get("id")
        #             print(file_id)
        #             break
        #     break
        data = "1"

        site_id = self.client.find_site_by_name("faktury").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")

        list_columns = self.client.get_list_columns(site_id, list_id)
        logger.debug(f"list_columns: {list_columns}")

        for msg in messages_list:
            if not msg.subject.startswith("Tw"):
                continue

            body_content = msg.body.content
            order_columns = get_order_columns(body_content)
            logger.debug(f"order_columns: {order_columns}")

            for attachment in msg.attachments:
                # 1. Загружаем файл
                upload_resp = self.client.upload_attachment_to_sharepoint(site_id, drive_id, attachment)
                file_id = upload_resp.get("id")
                logger.debug(f"Uploaded file id: {file_id}")

                # 2. Получаем item_id для обновления метаданных
                item_resp = self.client.get_drive_item(site_id, drive_id, file_id).json()
                data = item_resp
                logger.debug(f"item_resp: {item_resp}")
                item_id = item_resp.get("listItem").get("id")
                logger.debug(f"Uploaded item id: {file_id}")

                # 3. Обновляем поля (метаданные)
                self.client.update_list_item(
                    site_id=site_id,
                    list_id=list_id,  # или реальный list_id библиотеки
                    item_id=item_id,
                    fields={
                        "allegro_order_id": order_columns.get("allegro_order_id"),
                        "tmpURL": order_columns.get("tmpURL"),
                        "sale_date": order_columns.get("sale_date")
                    }
                )

                break  # если нужен только первый файл из письма
            break  # если нужен только первый подходящий email
        return data

# Проверить
    def run_build_allegro_invoice_list_columns(self):
        self.client.set_resource("sites")

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")
        invoice_columns = [
            ("Numer zamówienia", "allegro_order_id", "text", "", "_invoice_meta"),
            ("tmpURL", "tmpURL", "text", "", "_tmp"),
            ("Termin płatności", "payment_term", "text", "", "_invoice_meta"),
            ("Adres budowy", "project_address", "text", "", "_invoice_meta"),
            ("Data sprzedaży", "sale_date", "dateTime", "", "_invoice_meta"),
        ]

        data = None

        created_fields = self.client.create_invoice_base_site_columns(invoice_columns, site_id)
        for field in created_fields:
            data = self.client.add_field_to_list(site_id, list_id, field.get("id"))
            break
        return data



    def run_build_workers_lists(self):
        self.client.set_resource("sites")

        name_url = "hr"
        # name_list_hr = "Pracownicy HR"
        # info_lookup_lists_data_hr = {
        #     "Info | Firmy Zatrudnienia": [
        #         "SBL Group", "JDG Labazhevich", "JDG Vishneuski"
        #     ],
        #     "Info | Stanowisko": [
        #         "Murarz", "Magazynier", "Betoniarz-zbrojarz",
        #         "Kierownik Budowy", "Cieśla", "Cieśla szalunkowy",
        #         "Księgowy", "Monter izolacji budowlanych", "Pomocniczy pracownik budowlany",
        #         "Prezes", "Sprzątaczka", "Technik budownictwa",
        #         "Zbrojarz"
        #     ],
        #     "Info | Obywatelstwa": [
        #         "Polska", "Ukraina",
        #         "Białoruś", "Gruzja",
        #         "Turkmenistan", "Uzbekistan",
        #     ]
        # }
        # text_columns_data_hr = [
        #     "Nazwisko",
        #     "Imię",
        #     "tmpURL",
        #     "tmpFIRMA",
        #     "tmpST",
        #     "tmpOB"
        # ]

        # hr_lists = self.client.create_employees_list(
        #     url_name=name_url,
        #     lookup_lists_data=info_lookup_lists_data_hr,
        #     # text_columns=text_columns_data_hr,
        #     list_name=name_list_hr)
        
        old_hr_drive_items_df = self.client.explore_drive_items(
            url_name="SBL",
            drive_name="Documents",
            folder_path="SBL - tmp/Pracownicy",
            max_depth=1,
            include="folders"
        )
        
        resulds = self.run_build_workers_info_with_old_hr_drive_data(
            drive_items_df=old_hr_drive_items_df,
            url_name=name_url,
            list_id="872a21d2-3f5b-464d-ac8b-2b439e188639"
        )
        

        # info_lookup_lists_data_ew = {
        #     "Info | Ewidencja Miesiące": [
        #         # "Styczeń",
        #         # "Luty",
        #         # "Marzec",
        #         # "Kwiecień",
        #         # "Maj",
        #         # "Czerwiec",
        #         # "Lipiec",
        #         # "Sierpień",
        #         # "Wrzesień",
        #         # "Październik",
        #         # "Listopad",
        #         # "Grudzień"
        #         "2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06", "2024-07", "2024-08", "2024-09", "2024-10", "2024-11", "2024-12",  
        #         "2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06", "2025-07", "2025-08", "2025-09", "2025-10", "2025-11", "2025-12",  
        #         "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12",  
        #     ],
        #     "Info | Typ Pracy": [
        #         "Praca fizyczna",
        #         "Urlop",
        #         "Projektowa"
        #     ],
        #     "Info | Inwestycji": [
        #         "Arkop",
        #         "EBF",
        #         "Murapol",
        #         "Spravia",
        #         "ALSTAL",
        #         "Atal",
        #         "Chemabudowa",
        #         "DomConstruction",
        #         "Lewante",
        #         "Sagaris",
        #     ]
        # }
        # info_lookup_lists_data_zm = {
        #     "Info | Typ Odzieży": [
        #         "Kurtka zimowa",
        #         "Kurtka ocieplana (wiosenno-jesienna)",
        #         "Kurtka letnia",
        #         "Spodnie robocze ocieplane",
        #         "Spodnie robocze letnie",
        #         "Kombinezon roboczy ocieplany",
        #         "Kombinezon roboczy letni",
        #         "Buty robocze zimowe",
        #         "Buty robocze letnie",
        #         "Polar"
        #     ]
        # }
        # hr_lists = self.client.create_employees_list(
        #     url_name=name_url,
        #     lookup_lists_data=info_lookup_lists_data_ew,
        #     list_name="EW Inwestycji")
        # hr_lists = self.client.create_employees_list(
        #     url_name=name_url,
        #     lookup_lists_data=info_lookup_lists_data_zm,
        #     list_name="EW Zamówień")

        return resulds
    
    def run_build_workers_info_with_old_hr_drive_data(self, drive_items_df: pd.DataFrame, url_name: str, list_id: str):
        """
        Загружает папки сотрудников из SharePoint и формирует структуру UserInfo.

        Returns:
            list[dict]: список словарей с данными о пользователях.
        """

        from .models import UserInfo
        import re

        class TestWorkerDocumentsFolder:
            """
            Обработка структуры папок SharePoint для построения списка сотрудников.
            """
            result_data: pd.DataFrame

            def __init__(self, df: pd.DataFrame):
                if df.empty:
                    logger.warning("Нет данных в указанной структуре папок.")
                    return []
                self.drive_items_df = df
        
            def _folder_to_user(self, row: pd.Series) -> UserInfo | None:
                """
                Конвертирует одну строку (папку) в объект UserInfo.
                """
                folder_name = row["item_name"]
                firm_name = self._extract_company(row.get("drive_path"))
                url_path = row.get("url_path") or row.get("drive_path")

                first_name, last_name = self._parse_name(folder_name)
                if not first_name and not last_name:
                    return None

                return UserInfo(
                    display_name=f"{first_name} {last_name}".strip(),
                    given_name=first_name,
                    surname=last_name,
                    hr_department=firm_name,
                    hr_documents_url=url_path,
                )

            def _extract_company(self, path: str) -> str:
                """Извлекает название компании из пути."""
                if not path:
                    return ""
                parts = path.split("/")
                return parts[-2].replace("_", "") if len(parts) > 1 else ""

            def _parse_name(self, folder_name: str) -> tuple[str, str]:
                """Парсит имя и фамилию из названия папки."""
                clean_name = (
                    folder_name.replace("_", " ")
                    .replace("-", " ")
                    .replace("  ", " ")
                    .strip()
                )
                # удаляем служебные части (даты, UoP, B2B и т.д.)
                clean_name = re.sub(r"\b(UoP|B2B|UZ|zleceni[ea]?)\b", "", clean_name, flags=re.I)
                clean_name = re.sub(r"\b\d{1,2}\.\d{1,2}\.\d{2,4}\b", "", clean_name)
                clean_name = re.sub(r"\s+", " ", clean_name).strip()

                parts = clean_name.split()
                surname = parts[0].capitalize() if len(parts) > 0 else ""
                first_name = parts[1].capitalize() if len(parts) > 1 else ""
                return first_name, surname
        
            def run(self):
                """Возвращает список пользователей в виде словарей."""
                users = [self._folder_to_user(row) for _, row in self.drive_items_df.iterrows()]
                return [u.to_dict() for u in users if u is not None]

        sub_folders_df = drive_items_df[
            (drive_items_df["depth"] == 1) &
            (~drive_items_df["item_name"].str.contains("ZWOLNIONE", case=False, na=False))
        ].copy()

        result_df = TestWorkerDocumentsFolder(sub_folders_df).run()

        data = self.client.add_users_to_hr_list(url_name, list_id, result_df)


        return {"result": data, "count": len(data)}
