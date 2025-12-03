from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO, CTHubAdminClient
from app.models import Message
from .allegro_service import AllegroParser, ReportBuilder

import os
import datetime
from bs4 import BeautifulSoup


allegro_invoice_info = [
    ("multiline_text", "allegro_order_link", "Order Url", "", "_invoice_meta"),
    ("multiline_text", "messages_attachment_id", "messages_attachment_id", "", "_invoice_meta"),
    ("multiline_text", "messages_attachment_hash", "messages_attachment_hash", "", "_invoice_meta"),
    ("text", "attachment_original_name", "attachment_original_name", "", "_invoice_meta"),
    ("text", "allegro_order_id", "Numer zamówienia", "", "_invoice_meta"),
    ("text", "allegro_payment_id", "Numer płatności", "", "_invoice_meta"),
    ("text", "project_name", "Nazwa inwestycji", "", "_invoice_meta"),
    ("number", "payment_summ", "Kwota płatności", "", "_invoice_meta"),
    ("dateTime", "sale_date", "Data sprzedaży", "", "_invoice_meta"),
    ("dateTime", "payment_term", "Termin płatności", "", "_invoice_meta"),
]

allegro_order_item_info = [
    ("multiline_text", "item_link", "Produkt Url", "", "_order_item_meta"),
    ("text", "allegro_order_id", "Numer zamówienia", "", "_order_item_meta"),
    ("text", "delivery_address", "Adres doctawy", "", "_order_item_meta"),
    ("text", "delivery_date", "Data doctawy", "", "_order_item_meta"),
    ("text", "delivery_id", "Dostawca", "", "_order_item_meta"),
    ("text", "item_id", "item_id", "", "_order_item_meta"),
    ("text", "item_name", "Nazwa produktu", "", "_order_item_meta"),
    ("text", "seller_id", "Sprzedawca", "", "_order_item_meta"),
    ("number", "item_quantity", "Ilość", "", "_order_item_meta"),
    ("number", "item_price", "Cena", "", "_order_item_meta"),
]

allegro_order_info = [
    ("multiline_text", "message_id", "message_id", "", "_order_meta"),
    ("multiline_text", "allegro_order_link", "Order Url", "", "_order_meta"),
    ("multiline_text", "seller_link", "Sprzedawca Url", "", "_order_meta"),
    ("multiline_text", "invoice_link", "Faktura Url", "", "_order_meta"),
    ("text", "allegro_order_id", "Numer zamówienia", "", "_order_meta"),
    ("text", "allegro_payment_id", "Numer płatności", "", "_order_meta"),
    ("text", "project_address", "Adres budowy", "", "_order_meta"),
    ("text", "project_name", "Nazwa inwestycji", "", "_order_meta"),
    ("text", "sale_month", "Miesiąc", "", "_order_meta"),
    ("text", "seller_email", "Mail Sprzedawcy", "", "_order_meta"),
    ("text", "seller_id", "seller_id", "", "_order_meta"),
    ("text", "seller_phone", "Telefon Sprzedawcy", "", "_order_meta"),
    ("text", "worker", "Pracownik", "", "_order_meta"),
    ("text", "worker_phone", "Telefon Pracownika", "", "_order_meta"),
    ("dateTime", "payment_term", "Termin płatności", "", "_order_meta"),
    ("dateTime", "sale_date", "Data sprzedaży", "", "_order_meta"),
    ("number", "payment_summ", "Kwota płatności", "", "_order_meta"),
    ("boolean", "has_invoice", "has_invoice", "", "_order_meta"),
]

def my_save_html_export_file(html: str) -> None:
    folder = "exports"
    os.makedirs(folder, exist_ok=True)  # создаём папку, если её нет

    filename = "page.html"
    path = os.path.join(folder, filename)

    # Генерация уникального имени
    if os.path.exists(path):
        base, ext = os.path.splitext(filename)
        i = 1
        while True:
            new_name = f"{base}_{i}{ext}"
            new_path = os.path.join(folder, new_name)
            if not os.path.exists(new_path):
                path = new_path
                break
            i += 1

    # Записываем файл
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

    logger.debug(f"{path}")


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

def get_invoice_columns(raw_html: str) -> dict:
    soup = BeautifulSoup(raw_html, 'html.parser')

    text = " ".join(soup.get_text().split())
    if text:
        test = text.split("z dnia")[1].split("NUMER ZAMÓWIENIA")
        date = test[0].strip()
        day, month_str, year = date.split()
        month = polish_months[month_str]
        date_obj = datetime.datetime(int(year), month, int(day))
        iso_date = date_obj.isoformat() + "Z"
        allegro_order_id = test[1].split("SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")[0].strip()
        allegro_order_link = f"https://allegro.pl/moje-allegro/zakupy/kupione/{allegro_order_id}"
    else:
        return {
            "allegro_order_id": "allegro_order_id",
            # "allegro_order_link": "allegro_order_link",
            # "sale_date": "2020-01-01T00:00:00Z"
        }
        
    return {
        "allegro_order_id": allegro_order_id,
        # "allegro_order_link": allegro_order_link,
        # "sale_date": iso_date
    }

def merge_by_order_id(sp_items: list[dict], allegro_orders: list[dict]) -> list[dict]:
    # 1. Создаём быстрый lookup по allegro_order_id
    allegro_map = {}
    for order in allegro_orders:
        for payment in order.get("payments", []):
            oid = payment.get("allegro_order_id")
            if oid:
                allegro_map[oid] = payment  # сразу сохраняем только payment

    # 2. Пройти SP items и искать совпадения
    result = []
    for item in sp_items:
        oid = item["fields"].get("allegro_order_id")
        if oid and oid in allegro_map:
            merged = {}
            merged.update(item["fields"])      # добавляем данные из SP
            merged.update(allegro_map[oid])    # добавляем данные из Allegro
            result.append(merged)

    return result


@log_methods
class AdminClientService:
    def __init__(self, process_client: AdminClientSPO):
        """
        Args:
            process_client (AdminClientSPO): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client
        self.client.set_resource("sites")

    def run(self):
        user = "v.pivavarchyk@sblgroup.pl"
        start_year = 2025
        end_year = 2025
        f_sender = "powiadomienia@allegro.pl"
        order_subject_startswith = "Kupiłeś i zapłaciłeś"

        for year in range(start_year, end_year + 1):
            for month in range(1, 13):
                if not month == 12:
                    continue

                order_messages_list = self.client.get_messages_with_body(
                    user_id=user,
                    year=year,
                    month=month,
                    sender=f_sender,
                    subject_startswith=order_subject_startswith
                )

                logger.debug(f"{year}-{month}")
                logger.debug(f"Messages count: {len(order_messages_list)}")
                logger.debug(f"-----------------")
                
                # order_report = self.run_build_allegro_order_report(order_messages_list)
                report_builder = ReportBuilder()

                # передаем список сообщений (Message) из твоей логики
                allegro_order_items, allegro_orders = report_builder.build_from_messages(order_messages_list)

                # allegro_order_items — список OrderItemData
                # allegro_orders — список OrderData
                # for order in allegro_orders:
                #     print(order)
                # for item in allegro_order_items:
                #     print(item)

        return {"allegro_order_items": allegro_order_items, "allegro_orders": allegro_orders}

    def update_list_items_with_invoice_link(self):

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "allegro_orders").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")


        # 1. Получаем все элементы списка
        list_items = self.client.get_list_items(site_id, list_id)

        # 2. Получаем все файлы из библиотеки с webUrl
        library_files = self.client.get_drive_items_with_metadata(drive_id)

        file_map = {}
        for f in library_files:
            list_item = f.get("listItem")
            if not list_item:
                continue
            fields = list_item.get("fields", {})
            order_id = fields.get("allegro_order_id")
            web_url = list_item.get("webUrl")  # webUrl элемента библиотеки
            if order_id and web_url:
                file_map[order_id.lower()] = web_url

        updates = []
        for item in list_items:
            order_id = item["fields"].get("allegro_order_id")
            if order_id and order_id.lower() in file_map:
                updates.append({
                    "id": item["id"],
                    "fields": {
                        "has_invoice": True,
                        "invoice_link": file_map[order_id.lower()]
                    }
                })


        # 5. Отправка батч-запросов по 20 элементов
        BATCH_SIZE = 20
        for i in range(0, len(updates), BATCH_SIZE):
            batch_items = updates[i:i + BATCH_SIZE]
            batch_requests = []
            for u in batch_items:
                batch_requests.append({
                    "id": str(u["id"]),
                    "method": "PATCH",
                    "url": f"/sites/{site_id}/lists/{list_id}/items/{u['id']}/fields",
                    "body": u["fields"],
                    "headers": {"Content-Type": "application/json"}
                })
            
            logger.info(f"Updating batch {i//BATCH_SIZE + 1}, {len(batch_items)} items")
            self.client.post("/$batch", json={"requests": batch_requests})

        logger.debug(f"list_items: {len(list_items)}")
        logger.debug(f"list_item: {list_items[0]}")
        logger.debug(f"library_files: {len(library_files)}")
        logger.debug(f"library_file: {library_files[0]}")
        logger.debug(f"updates: {len(updates)}")
        logger.info(f"Updated {len(updates)} items with invoice links.")

    def upload_allegro_drive_invoice(self):
        user = "v.pivavarchyk@sblgroup.pl"
        start_year = 2025
        end_year = 2025
        f_sender = "powiadomienia@allegro.pl"
        invoice_subject_startswith = "Tw"

        data = []
        for year in range(start_year, end_year + 1):
            for month in range(1, 13):

                order_messages_list = self.client.get_messages_with_body_and_attachments(
                    user_id=user,
                    year=year,
                    month=month,
                    sender=f_sender,
                    subject_startswith=invoice_subject_startswith
                )

                if order_messages_list == []:
                    logger.debug(f"{year}-{month}")
                    logger.debug(f"Messages count: {len(order_messages_list)}")
                    logger.debug(f"-----------------")
                    continue
                
                invoices = self.run_upload_allegro_invoice_report(order_messages_list)

                
                data.append(invoices)

        return {"count": len(data), "resp": data}

    def upload_allegro_list_order(self):
        user = "v.pivavarchyk@sblgroup.pl"
        start_year = 2025
        end_year = 2025
        f_sender = "powiadomienia@allegro.pl"
        order_subject_startswith = "Kupiłeś i zapłaciłeś"

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "allegro_orders").get("id")

        data = []
        ord = 0
        for year in range(start_year, end_year + 1):
            for month in range(1, 13):

                order_messages_list = self.client.get_messages_with_body(
                    user_id=user,
                    year=year,
                    month=month,
                    sender=f_sender,
                    subject_startswith=order_subject_startswith
                )

                if order_messages_list == []:
                    logger.debug(f"{year}-{month}")
                    logger.debug(f"Messages count: {len(order_messages_list)}")
                    logger.debug(f"-----------------")
                    continue
                
                order_report = self.run_build_allegro_order_report(order_messages_list)
                orders = order_report.get("order_data")
                                
                if orders == []:
                    logger.debug(f"{year}-{month}")
                    logger.debug(f"Messages count: {len(order_messages_list)}")
                    logger.debug(f"loaded orders count: {len(orders)}")
                    logger.debug(f"-----------------")
                    continue


                # logger.debug(f"{year}-{month}")
                # logger.debug(f"Messages count: {len(order_messages_list)}")
                # logger.debug(f"loaded orders count: {len(orders)}")
                # logger.debug(f"-----------------")
                ord += len(orders)

                # for order in orders:
                    # logger.debug(f"order: {order}")
                    # logger.debug(f"order: {order.get("allegro_order_id")}|{order.get("payment_summ")}|{order.get("payment_term")}|{order.get("project_name")}|{order.get("has_invoice")}")
                    # data.append(order)

                existing_items = self.client.get_list_items(site_id, list_id)
                existing_ids = {item["fields"].get("allegro_order_id") for item in existing_items}
                new_orders = [o for o in orders if o.get("allegro_order_id") not in existing_ids]

                resp = self.client.add_list_items(site_id, list_id, new_orders)

                logger.debug(f"{year}-{month}")
                logger.debug(f"loaded messages count: {len(order_messages_list)}")
                logger.debug(f"loaded orders count: {len(new_orders)}")
                logger.debug(f"uploaded orders count:{len(resp)}")
                
                [data.append(x.get("id")) for x in resp]

        return {"count": len(data), "count_o": ord, "resp": data}

    def run_upload_allegro_invoice_report(self, messages_list: list[Message]) -> list[dict]:
        data = []

        site_id = self.client.find_site_by_name("faktury").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")

        for msg in messages_list:
            body_content = msg.body.content
            if not body_content:
                logger.debug(f"no body_content: {msg.message_id}")
            
            # TODO: перенести в AllegroPayBusinessOrderParser
            invoice_columns = get_invoice_columns(body_content)
            allegro_order_id = invoice_columns.get("allegro_order_id")

            for attachment in msg.attachments:
                upload_resp = self.client.upload_message_attachment_to_library(site_id, drive_id, attachment, allegro_order_id)
                data.append(upload_resp)

        return data

    def run_build_allegro_order_report(self, messages_list: list[Message]):
        results = []

        for msg in messages_list:
            body = msg.body.content
            if not body:
                logger.error(f"no body_content: {msg.message_id}")
                continue

            # ---------------- Тип письма ----------------
            if msg.subject.endswith("Allegro Pay Business"):
                parsed = AllegroParser.parse_abp(body)
                logger.debug(f"[ABP] parse result: {parsed}")
            else:
                parsed = AllegroParser.parse_other(body)
                logger.debug(f"[OTH] parse result: {parsed}")

            # ---------------- Проверка на ошибки ----------------
            if parsed.get("error"):
                logger.error(
                    f"Parse error for message {msg.message_id}: "
                    f"type={parsed.get('error_type')} "
                    f"expected={parsed.get('expected')} "
                    f"got={parsed.get('got')}"
                )
                # можно продолжить, можно накопить ошибки
                continue

            # ---------------- Нормальная обработка ----------------
            sale = parsed["sale"]
            items = parsed["order_items"]
            payment = parsed["payment"]
            order = parsed.get("order")      # может быть None
            recipient = parsed["recipient"]

            results.append({
                "message_id": msg.message_id,
                "sale": sale,
                "order_items": items,
                "payment": payment,
                "order": order,
                "recipient": recipient
            })

        return results





@log_methods
class CTHubAdminClientService:
    def __init__(self, cth_process_client: CTHubAdminClient):
        self.client = cth_process_client

    def run(self):
        return self.create_contractors_content_type()

    def _run_build_and_publish_content_type(self, ct_name: str, ct_description: str, ct_group: str, ct_parent: dict, columns: list[tuple]) -> str:
        ct_resp = self.client.create_site_content_type_by_base_item(
            internal_name=ct_name,
            description=ct_description,
            content_type_group=ct_group,
            base=ct_parent
        )
        ct_id = ct_resp.get("id")

        for col in columns:
            col_resp = self.client.create_site_column(col)
            col_id = col_resp.get("id")

            self.client.add_site_column_to_content_type(
                column_id=col_id,
                content_type_id=ct_id
            )

        return self.client.publish_content_type(ct_id)



    def create_contractors_content_type(self) -> str:
        contractors_info_columns = [
            ("text", "menuCompanyName", "menuCompanyName", "", "_info_contractor", None),
            ("text", "shortCompanyName", "Skrót nazwy", "", "_info_contractor", None),
            ("text", "NIP", "NIP", "", "_info_contractor", None),
            ("text", "REGON", "REGON", "", "_info_contractor", None),
            ("text", "KRS", "KRS", "", "_info_contractor", None),
            ("choice", "contractorType", "Typ kontrahenta", "", "_info_contractor", {"choices": ["Klient", "Dostawca", "Podwykonawca", "Inne"], "default": "Inne"}),
            ("multiline_text", "companyAddress", "Adres firmy", "", "_info_contractor", None),
            ("text", "companyCity", "Miasto", "", "_info_contractor", None),
            ("text", "postalCode", "Kod pocztowy", "", "_info_contractor", None),
            ("text", "companyCountry", "Kraj", "", "_info_contractor", None),
            ("text", "companyEmail", "Email firmy", "", "_info_contractor", None),
            ("text", "companyPhone", "Telefon firmy", "", "_info_contractor", None),
            ("boolean", "companyIsActive", "Aktywny kontrahent", "", "_info_contractor", None),
            # ("hyperlinkOrPicture", "companyUrl", "Strona WWW", "", "_info_contractor", None),
        ]
        contractors_info_content_type = (
            "Kontrahenci.InfoCT",
            "",
            "Organization.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=contractors_info_content_type[0],
            ct_description=contractors_info_content_type[1],
            ct_group=contractors_info_content_type[2],
            ct_parent=contractors_info_content_type[3],
            columns=contractors_info_columns
        )



    def create_employees_content_type(self) -> str:
        employees_info_columns = [
            ("text", "employeeFullName", "Imię i nazwisko"),
            ("text", "employeeShortName", "Skrót imienia"),
            ("person", "employeeAccount", "Konto M365"),
            ("text", "employeePhone", "Telefon"),
            ("text", "employeeEmail", "Email"),
            ("date", "employeeBirthDate", "Data urodzenia"),
            ("choice", "employeeDepartment", "Dział"),
            ("choice", "employeePosition", "Stanowisko"),
            ("text", "employeeCity", "Miasto"),
            ("text", "employeeAddress", "Adres"),
            ("text", "employeePostalCode", "Kod pocztowy"),
            ("boolean", "employeeIsActive", "Aktywny pracownik"),
            ("multiline_text", "employeeNotes", "Notatki"),
            ("number", "employeeBaseRate", "Stawka podstawowa"),
            ("number", "employeeTaxRate", "Stawka podatkowa"),
            ("choice", "employeeContractType", "Rodzaj umowy"),
            ("lookup", "contractorReference", "Powiązany Kontrahent"),
        ]
        employees_info_content_type = (
            "Pracownicy.InfoCT",
            "",
            "Employees.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=employees_info_content_type[0],
            ct_description=employees_info_content_type[1],
            ct_group=employees_info_content_type[2],
            ct_parent=employees_info_content_type[3],
            columns=employees_info_columns
        )



    def create_project_content_type(self) -> str:
        project_info_columns = [
            # Базовая информация
            ("Text",          "ProjectCode",        "Код проекта",              "Уникальный код проекта или подразделения",                      "Основные"),
            ("Text",          "ProjectName",        "Название проекта",         "Полное название проекта или подразделения",                    "Основные"),
            ("Choice",        "ProjectType",        "Тип",                      "Проект или подразделение",                                     "Основные"),  
            ("Lookup",        "ParentProject",      "Родительский проект",      "Иерархия проектов/подразделений",                              "Основные"),

            # Детали и параметры
            ("Text",          "Manager",            "Руководитель",             "Фио или ссылка на список сотрудников",                         "Параметры"),
            ("Number",        "DefaultRate",        "Базовая ставка",           "Ставка по умолчанию для данного проекта",                      "Параметры"),
            ("Choice",        "Status",             "Статус",                   "Активен/Закрыт/Заморожен",                                     "Параметры"),

            # Контакты и информация
            ("Text",          "Location",           "Локация",                  "Место выполнения работ или офис подразделения",                "Контакты"),
            ("Text",          "Contacts",           "Контакты",                 "Рабочие контактные данные",                                    "Контакты"),

            # Системные данные
            ("DateTime",      "StartDate",          "Дата начала",              "Дата начала проекта или создания подразделения",               "Системные данные"),
            ("DateTime",      "EndDate",            "Дата завершения",          "Желаемая или фактическая дата окончания",                      "Системные данные"),
            ("MultiLineText", "Description",        "Описание",                 "Расширенное описание проекта или подразделения",               "Системные данные")
        ]
        project_info_content_type = (
            "Inwestycji.InfoCT",
            "",
            "Project.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=project_info_content_type[0],
            ct_description=project_info_content_type[1],
            ct_group=project_info_content_type[2],
            ct_parent=project_info_content_type[3],
            columns=project_info_columns
        )



    def create_workdaytime_content_type(self) -> str:
        workdaytime_info_columns = [
            ("User", "Employee", "Сотрудник", "ФИО сотрудника", "Base"),
            ("Number", "Year", "Год", "Год выполнения работ", "Base"),
            ("Number", "Month", "Месяц", "Номер месяца", "Base"),
            ("Date", "WorkDate", "Дата", "Дата выполнения работ", "Base"),

            ("Number", "Hours", "Кол-во часов", "Количество отработанных часов", "Work"),
            ("Text", "WorkType", "Вид работ", "Описание вида выполненных работ", "Work"),
            ("Number", "WorkVolume", "Объем работ", "Количество или объем выполненного", "Work"),
            ("Number", "Rate", "Ставка", "Часовая ставка сотрудника на этот день", "Work"),

            ("Lookup", "EmployeeRef", "Ссылка на Табель", "Ссылка на строку сотрудника в ТабельЧасов", "Link")
        ]
        workdaytime_info_content_type = (
            "CzasPracyDzienny.InfoCT",
            "Lista Wykonanie w ciągu dnia. Przeznaczenie: przechowywanie szczegółowych informacji o faktycznie wykonanych pracach. Cechy szczególne: Na każdy dzień — 0, 1 lub kilka wpisów (w zależności od modelu rozliczeniowego). Dane można agregować według daty i pracownika podczas wyświetlania w 'Taśmie godzinowej'.",
            "WorkDayTime.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=workdaytime_info_content_type[0],
            ct_description=workdaytime_info_content_type[1],
            ct_group=workdaytime_info_content_type[2],
            ct_parent=workdaytime_info_content_type[3],
            columns=workdaytime_info_columns
        )



    def create_tablehours_content_type(self) -> str:
        tablehours_info_columns = [
            ("User", "Employee", "Сотрудник", "ФИО сотрудника", "Base"),
            ("Number", "Year", "Год", "Год табеля", "Base"),
            ("Number", "Month", "Месяц", "Номер месяца", "Base"),

            # 31 день
            ("Number", "Day01", "1", "Отработанные часы или код дня", "Work"),
            ("Number", "Day02", "2", "", "Work"),
            ("Number", "Day03", "3", "", "Work"),
            ("Number", "Day04", "4", "", "Work"),
            ("Number", "Day05", "5", "", "Work"),
            ("Number", "Day06", "6", "", "Work"),
            ("Number", "Day07", "7", "", "Work"),
            ("Number", "Day08", "8", "", "Work"),
            ("Number", "Day09", "9", "", "Work"),
            ("Number", "Day10", "10", "", "Work"),
            ("Number", "Day11", "11", "", "Work"),
            ("Number", "Day12", "12", "", "Work"),
            ("Number", "Day13", "13", "", "Work"),
            ("Number", "Day14", "14", "", "Work"),
            ("Number", "Day15", "15", "", "Work"),
            ("Number", "Day16", "16", "", "Work"),
            ("Number", "Day17", "17", "", "Work"),
            ("Number", "Day18", "18", "", "Work"),
            ("Number", "Day19", "19", "", "Work"),
            ("Number", "Day20", "20", "", "Work"),
            ("Number", "Day21", "21", "", "Work"),
            ("Number", "Day22", "22", "", "Work"),
            ("Number", "Day23", "23", "", "Work"),
            ("Number", "Day24", "24", "", "Work"),
            ("Number", "Day25", "25", "", "Work"),
            ("Number", "Day26", "26", "", "Work"),
            ("Number", "Day27", "27", "", "Work"),
            ("Number", "Day28", "28", "", "Work"),
            ("Number", "Day29", "29", "", "Work"),
            ("Number", "Day30", "30", "", "Work"),
            ("Number", "Day31", "31", "", "Work"),

            ("LookupMulti", "DailyRef", "Дневные записи", "Связанные записи 'ДневноеВыполнение'", "Link")
        ]
        tablehours_info_content_type = (
            "KartaCzasu.InfoCT",
            "Karta czasu pracy pracowników. Przeznaczenie: wizualna prezentacja stanu miesiąca: 1 wiersz — 31 kwadratów-dni. Cechy szczególne: Wszystkie kwadraty są klikalne - przejście do odpowiedniego wpisu na liście 'Wykonanie dzienne'. Kolor jest określany przez listę 'Kalendarz-Maska'.",
            "TableHours.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=tablehours_info_content_type[0],
            ct_description=tablehours_info_content_type[1],
            ct_group=tablehours_info_content_type[2],
            ct_parent=tablehours_info_content_type[3],
            columns=tablehours_info_columns
        )



    def create_calendarmask_content_type(self) -> str:
        calendarmask_info_columns = [
            ("Number", "Year", "Год", "Год", "Base"),
            ("Number", "Month", "Месяц", "Номер месяца", "Base"),

            # 31 тип дня (воскресенье/праздник/обычный)
            ("Choice", "Day01Type", "1", "Тип дня: Рабочий/Воскресенье/Праздник", "Base"),
            ("Choice", "Day02Type", "2", "", "Base"),
            ("Choice", "Day03Type", "3", "", "Base"),
            ("Choice", "Day04Type", "4", "", "Base"),
            ("Choice", "Day05Type", "5", "", "Base"),
            ("Choice", "Day06Type", "6", "", "Base"),
            ("Choice", "Day07Type", "7", "", "Base"),
            ("Choice", "Day08Type", "8", "", "Base"),
            ("Choice", "Day09Type", "9", "", "Base"),
            ("Choice", "Day10Type", "10", "", "Base"),
            ("Choice", "Day11Type", "11", "", "Base"),
            ("Choice", "Day12Type", "12", "", "Base"),
            ("Choice", "Day13Type", "13", "", "Base"),
            ("Choice", "Day14Type", "14", "", "Base"),
            ("Choice", "Day15Type", "15", "", "Base"),
            ("Choice", "Day16Type", "16", "", "Base"),
            ("Choice", "Day17Type", "17", "", "Base"),
            ("Choice", "Day18Type", "18", "", "Base"),
            ("Choice", "Day19Type", "19", "", "Base"),
            ("Choice", "Day20Type", "20", "", "Base"),
            ("Choice", "Day21Type", "21", "", "Base"),
            ("Choice", "Day22Type", "22", "", "Base"),
            ("Choice", "Day23Type", "23", "", "Base"),
            ("Choice", "Day24Type", "24", "", "Base"),
            ("Choice", "Day25Type", "25", "", "Base"),
            ("Choice", "Day26Type", "26", "", "Base"),
            ("Choice", "Day27Type", "27", "", "Base"),
            ("Choice", "Day28Type", "28", "", "Base"),
            ("Choice", "Day29Type", "29", "", "Base"),
            ("Choice", "Day30Type", "30", "", "Base"),
            ("Choice", "Day31Type", "31", "", "Base")
        ]
        calendarmask_info_content_type = (
            "MaskaKalendarza.InfoCT",
            "Lista służbowa, wypełniana raz na cały rok. Lista ta: przechowuje wszystkie cechy miesiąca, pozwala łatwo obliczyć kolorystykę, nie psuje się od lutego/świętów/zmiany kalendarza.",
            "CalendarMask.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=calendarmask_info_content_type[0],
            ct_description=calendarmask_info_content_type[1],
            ct_group=calendarmask_info_content_type[2],
            ct_parent=calendarmask_info_content_type[3],
            columns=calendarmask_info_columns
        )



    def create_accrualswriteoffsemployees_content_type(self) -> str:
        accrualswriteoffsemployees_info_columns = [
            ("User", "Employee", "Сотрудник", "ФИО сотрудника", "Base"),
            ("Number", "Year", "Год", "Год начисления", "Base"),
            ("Number", "Month", "Месяц", "Месяц начисления", "Base"),

            ("Number", "HoursTotal", "Итого часов", "Общее количество часов", "Work"),
            ("Number", "RateFinal", "Итоговая ставка", "Итоговая ставка сотрудника", "Finance"),

            ("Number", "Bonus", "Бонус", "Дополнительное начисление", "Finance"),
            ("Number", "Penalty", "Штраф", "Размер штрафа", "Finance"),
            ("Text", "PenaltyReason", "Основание штрафа", "Причина применения штрафа", "Finance"),
            ("Number", "ExtraWriteOff", "Доп. списания", "Дополнительные списания", "Finance"),
            ("Number", "Taxes", "Налоги", "Начисленные налоги", "Finance"),

            ("Number", "ToCard", "К выплате на карту", "Сумма перевода", "Finance"),
            ("Number", "Cash", "К выплате наличными", "Сумма выдачи наличными", "Finance"),

            ("Choice", "Status", "Статус", "Черновик / Проверено / Утверждено / Закрыто", "Verification"),

            ("Lookup", "DailyRef", "Связанные дни", "Ссылки на записи ДневноеВыполнение", "Link")
        ]
        accrualswriteoffsemployees_info_content_type = (
            "NaliczeniaOdpisyPracownicy.InfoCT",
            "",
            "AccrualsWriteOffsEmployees.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=accrualswriteoffsemployees_info_content_type[0],
            ct_description=accrualswriteoffsemployees_info_content_type[1],
            ct_group=accrualswriteoffsemployees_info_content_type[2],
            ct_parent=accrualswriteoffsemployees_info_content_type[3],
            columns=accrualswriteoffsemployees_info_columns
        )



    def create_salaryemployees_content_type(self) -> str:
        salaryemployees_info_columns = [
            ("User", "Employee", "Сотрудник", "ФИО сотрудника", "Base"),
            ("Number", "Year", "Год", "Год", "Base"),
            ("Number", "Month", "Месяц", "Месяц", "Base"),

            ("Number", "HoursTotal", "Итого часов", "Фактически закрытые часы", "Work"),
            ("Number", "RateFinal", "Итоговая ставка", "Финальная ставка", "Finance"),
            ("Number", "Accrued", "Начислено", "Итоговое начисление", "Finance"),
            ("Number", "Taxes", "Налоги", "Финальные налоги", "Finance"),

            ("Number", "ToCard", "Карта", "Сумма перечисленная на карту", "Finance"),
            ("Number", "Cash", "Наличные", "Сумма к выдаче наличными", "Finance"),

            ("Date", "PaidDate", "Дата выплаты", "Дата окончательной выплаты", "Finance"),

            ("Text", "Comment", "Комментарий", "Примечание бухгалтера", "Finance"),

            ("Lookup", "AccrualRef", "Источник", "Ссылка на запись в НачисленияСписанияСотрудников", "Link")
        ]
        salaryemployees_info_content_type = (
            "WynagrodzeniePracowników.InfoCT",
            "",
            "SalaryEmployees.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=salaryemployees_info_content_type[0],
            ct_description=salaryemployees_info_content_type[1],
            ct_group=salaryemployees_info_content_type[2],
            ct_parent=salaryemployees_info_content_type[3],
            columns=salaryemployees_info_columns
        )



    def create_cashmanager_content_type(self) -> str:
        cashmanager_info_columns = [
            ("User", "Manager", "Руководитель", "Лицо, получившее средства", "Base"),
            ("Number", "Year", "Год", "Год", "Base"),
            ("Number", "Month", "Месяц", "Месяц", "Base"),

            ("Number", "GivenCash", "Выдано наличными", "Сумма выданная руководителю", "Finance"),
            ("Number", "SpentCash", "Израсходовано", "Сумма расходов", "Finance"),
            ("Number", "Balance", "Остаток", "Остаток наличных у руководителя", "Finance"),

            ("Date", "IssuedDate", "Дата выдачи", "Дата передачи средств", "Finance"),

            ("Text", "Reason", "Основание", "Основание выдачи средств", "Finance"),
            ("Lookup", "SourceRef", "Источник", "Ссылка на НачисленияСписанияСотрудников", "Link")
        ]
        cashmanager_info_content_type = (
            "GotówkaKierownik.InfoCT",
            "",
            "CashManager.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=cashmanager_info_columns[0],
            ct_description=cashmanager_info_columns[1],
            ct_group=cashmanager_info_columns[2],
            ct_parent=cashmanager_info_columns[3],
            columns=cashmanager_info_content_type
        )
