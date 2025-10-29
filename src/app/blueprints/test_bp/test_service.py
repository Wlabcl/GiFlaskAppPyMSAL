from app.logs.logger import log_methods, logger
from app.my_clients import TestClient, AdminClientSPO


@log_methods
class TestClientService:
    """Единый сервис: """

    def __init__(self, process_client: TestClient):
        """
        Args:
            process_client (TestClient): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client

    def run_test_service(self):
        # days_fields = self.create_sile_calculated_time(url_name="aaa-inwest")
        site_id = self.client.find_site_by_name("aaa-hr").get("id")
        # days_fields = self.client.get_site_columns(site_id)
        site_cts = self.client.get(f"/sites/{site_id}/contentTypes").json()
        for ct in site_cts["value"]:
            print(ct["id"], ct["name"])

        return site_id

    def create_site_choice_fields_days(self, url_name: str = "contentTypeHub", description: str = "defold", column_group: str = "ew_pr"):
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

    def create_sile_calculated_time(self, url_name: str = "contentTypeHub", description: str = "defold", column_group: str = "ew_pr"):
        site_id = self.client.find_site_by_name(url_name).get("id")
        formula = (
            "=IF(ISNUMBER(VALUE([01.MM])),VALUE([01.MM]),0)"
            "+IF(ISNUMBER(VALUE([02.MM])),VALUE([02.MM]),0)"
            "+IF(ISNUMBER(VALUE([03.MM])),VALUE([03.MM]),0)"
            "+IF(ISNUMBER(VALUE([04.MM])),VALUE([04.MM]),0)"
            "+IF(ISNUMBER(VALUE([05.MM])),VALUE([05.MM]),0)"
            "+IF(ISNUMBER(VALUE([06.MM])),VALUE([06.MM]),0)"
            "+IF(ISNUMBER(VALUE([07.MM])),VALUE([07.MM]),0)"
            "+IF(ISNUMBER(VALUE([08.MM])),VALUE([08.MM]),0)"
            "+IF(ISNUMBER(VALUE([09.MM])),VALUE([09.MM]),0)"
            "+IF(ISNUMBER(VALUE([10.MM])),VALUE([10.MM]),0)"
            "+IF(ISNUMBER(VALUE([11.MM])),VALUE([11.MM]),0)"
            "+IF(ISNUMBER(VALUE([12.MM])),VALUE([12.MM]),0)"
            "+IF(ISNUMBER(VALUE([13.MM])),VALUE([13.MM]),0)"
            "+IF(ISNUMBER(VALUE([14.MM])),VALUE([14.MM]),0)"
            "+IF(ISNUMBER(VALUE([15.MM])),VALUE([15.MM]),0)"
            "+IF(ISNUMBER(VALUE([16.MM])),VALUE([16.MM]),0)"
            "+IF(ISNUMBER(VALUE([17.MM])),VALUE([17.MM]),0)"
            "+IF(ISNUMBER(VALUE([18.MM])),VALUE([18.MM]),0)"
            "+IF(ISNUMBER(VALUE([19.MM])),VALUE([19.MM]),0)"
            "+IF(ISNUMBER(VALUE([20.MM])),VALUE([20.MM]),0)"
            "+IF(ISNUMBER(VALUE([21.MM])),VALUE([21.MM]),0)"
            "+IF(ISNUMBER(VALUE([22.MM])),VALUE([22.MM]),0)"
            "+IF(ISNUMBER(VALUE([23.MM])),VALUE([23.MM]),0)"
            "+IF(ISNUMBER(VALUE([24.MM])),VALUE([24.MM]),0)"
            "+IF(ISNUMBER(VALUE([25.MM])),VALUE([25.MM]),0)"
            "+IF(ISNUMBER(VALUE([26.MM])),VALUE([26.MM]),0)"
            "+IF(ISNUMBER(VALUE([27.MM])),VALUE([27.MM]),0)"
            "+IF(ISNUMBER(VALUE([28.MM])),VALUE([28.MM]),0)"
            "+IF(ISNUMBER(VALUE([29.MM])),VALUE([29.MM]),0)"
            "+IF(ISNUMBER(VALUE([30.MM])),VALUE([30.MM]),0)"
            "+IF(ISNUMBER(VALUE([31.MM])),VALUE([31.MM]),0)"
        )

        self.client.add_site_column_calculated(
            site_id=site_id,
            display_name="Czasy Pracy",
            internal_name="SUMA_MM",
            description=description,
            column_group=column_group,
            formula=formula,
            return_type="number"
        )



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

        # root_folders_df = drive_items_df[drive_items_df["depth"] == 0].copy()
        sub_folders_df = drive_items_df[drive_items_df["depth"] == 1].copy() 
        result_df = TestWorkerDocumentsFolder(sub_folders_df).run()

        site_id = self.client.find_site_by_name("aaa-inwest").get("id")
        list_id = "60c55387-c082-409a-bd28-ac1f34953abb"
        data = self.client.add_employees_to_list_test(site_id, list_id, result_df)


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



@log_methods
class AdminClientService:
    """Единый сервис: """

    def __init__(self, process_client: AdminClientSPO):
        """
        Args:
            process_client (AdminClientSPO): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client

    def run_test(self):
        my_test_client = self.client.set_resource("sites")

        SITE_ID = "sblgroupspzoo.sharepoint.com,cc6a09e9-4f2f-476e-9ab7-7d87bd78f000,93327250-5859-4a4c-8602-790a2eeb3ae8"

        # 2. Добавляем выпадающий список (Choice column)
        col_choice = my_test_client.add_site_column_choice(
            site_id=SITE_ID,
            display_name="Статус проекта",
            internal_name="StatusProject",
            description="Текущее состояние проекта",
            column_group="ew_pr",
            choices=["Запланирован", "В процессе", "Завершен"],
            default_value="Запланирован"
        )

        # 3. Добавляем вычисляемую колонку
        col_calc = my_test_client.add_site_column_calculated(
            site_id=SITE_ID,
            display_name="Срок (дней)",
            internal_name="ProjectDays",
            description="Разница между датами начала и окончания",
            column_group="ew_pr",
            formula="=DATEDIF([StartDate],[EndDate],\"D\")",
            return_type="number"
        )

        # 4. Создаём тип контента
        ct = my_test_client.add_content_type(
            site_id=SITE_ID,
            name="ct_ew_pr",
            description="Тип контента для документов проекта",
            group="ew_pr",
            parent_id="0x0101009D1CB255DA76424F860D91F20E6C4118"
        )

        # 5. Добавляем колонку выбора в тип контента
        my_test_client.add_column_to_content_type(
            site_id=SITE_ID,
            content_type_id=ct["id"],
            column_id=col_choice["id"]
        )

        # 6. Создаём список с включёнными типами контента
        lst = my_test_client.create_list(
            site_id=SITE_ID,
            display_name="ProjectTasks",
            list_template="genericList",
            content_types_enabled=True
        )

        print("✅ Проверка завершена успешно")

        return {}
