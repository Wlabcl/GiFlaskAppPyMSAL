from dataclasses import asdict
import time
from logger.logger import log_methods, logger
from app.my_clients import AdminClientSPO, CTHubAdminClient
from app.models import Message
from .allegro_service import AllegroReportBuilder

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

def get_invoice_columns(raw_html: str) -> dict:
    soup = BeautifulSoup(raw_html, 'html.parser')
    text = " ".join(soup.get_text().split())
    if text:
        test = text.split("z dnia")[1].split("NUMER ZAMÓWIENIA")
        allegro_order_id = test[1].split("SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")[0].strip()
    else:
        return {"allegro_order_id": "allegro_order_id"}
    return {"allegro_order_id": allegro_order_id}


@log_methods
class AdminClientService:
    def __init__(self, process_client: AdminClientSPO):
        self.client = process_client
        self.client.set_resource("sites")

    def run(self):
        # data = self.upload_allegro_drive_invoice()
        # return data
        user = "v.pivavarchyk@sblgroup.pl"
        start_year = 2025
        end_year = 2025
        f_sender = "powiadomienia@allegro.pl"
        order_subject_startswith = "Kupiłeś i zapłaciłeś"

        site_id = "sblgroupspzoo.sharepoint.com,a0018a3d-66d5-4dd6-aab1-d80c08f21c96,c86db38c-0b19-4821-abee-f8ec9b4a4a89"
        list_id = "bf660337-d069-416f-ab2a-ba27b23c705f"

        new_o = []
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

                logger.debug(f"[order xxxxxx] {year}-{month}")
                logger.debug(f"[orders count] {len(order_messages_list)}")
                logger.debug(f"[>>>>>>>>>>>>]")
                
                report_builder = AllegroReportBuilder()
                report_builder.build_from_messages(order_messages_list)
                allegro_orders = report_builder.orders_asdict()

                # existing_items = self.client.get_list_items(site_id, list_id)
                # existing_ids = {item["fields"].get("allegro_order_id") for item in existing_items}
                # new_orders = [asdict(o) for o in allegro_orders if o.allegro_order_id not in existing_ids]

                # resp = self.client.add_list_items(site_id, list_id, new_orders)
                # new_o.extend(resp)
                new_o = report_builder.allegro_order_items

        return {"count": len(new_o), "uploads": new_o}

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
                logger.debug(f"{year}-{month}")
                logger.debug(f"Messages count: {len(order_messages_list)}")
                logger.debug(f"Invoices count: {len(invoices)}")
                logger.debug(f"-----------------")
                data.append(invoices)

        return {"count": len(data), "resp": data}

    def run_upload_allegro_invoice_report(self, messages_list: list[Message]) -> list[dict]:
        data = []

        site_id = "sblgroupspzoo.sharepoint.com,a0018a3d-66d5-4dd6-aab1-d80c08f21c96,c86db38c-0b19-4821-abee-f8ec9b4a4a89"
        drive_id = "b!PYoBoNVm1k2qsdgMCPIcloyzbcgZCyFIq-747JtKSokHCw-7ODxlTqO-FssT2Ztc"

        for msg in messages_list:
            body_content = msg.body.content
            if not body_content:
                logger.error(f"no body_content: {msg.message_id}")
            
            # TODO: перенести в AllegroPayBusinessOrderParser
            invoice_columns = get_invoice_columns(body_content)
            allegro_order_id = invoice_columns.get("allegro_order_id")

            for attachment in msg.attachments:
                upload_resp = self.client.upload_message_attachment_to_library(site_id, drive_id, attachment, allegro_order_id)
                data.append(upload_resp)

        return data




@log_methods
class CTHubAdminClientService:
    def __init__(self, cth_process_client: CTHubAdminClient):
        self.client = cth_process_client

    def run(self):
        return self.client.get(f"/sites/{self.client.content_type_hub_site_id}/termStore/groups/1108f15a-88a2-481b-91bc-a68e32f60ed0").json()

    def _run_build_and_publish_content_type(self, ct_name: str, ct_description: str, ct_group: str, ct_parent: dict, columns: list[tuple]) -> str:
        ct_resp = self.client.create_site_content_type(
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



    def create_company_content_type(self) -> str:
        company_info_columns = [
            # Базовый столбец "myItem" ("text", "Title", "Название", "", "_info_contractor", None),
            ("text", "company_full_name", "Nazwa Firmy", "", "_info_contractor", None),
            ("text", "company_short_name", "Skrót Nazwy Firmy", "", "_info_contractor", None),
            ("text", "company_NIP", "NIP", "", "_info_contractor", None),
            ("text", "company_REGON", "REGON", "", "_info_contractor", None),
            ("text", "company_KRS", "KRS", "", "_info_contractor", None),
            # lookup Список контактов
            # Дата начала
            # Тег "Skrót Nazwy Firmy"
            # Тег "Typ Kontrahenta"
            # Создавать в ручную, заполнять через Power Avtomation ("url", "company_site_url", "Strona WWW", "", "_info_contractor", None),
            
            # TODO: Сделать общим для: company, contact, project, worker
            ("multiline_text", "company_address", "Adres firmy", "Ul. Nazwa:str #domu:int #mieszkańia:int", "_info_contractor", None),
            ("text", "company_city", "Miasto", "", "_info_contractor", None),
            ("text", "company_postal_code", "Kod pocztowy", "", "_info_contractor", None),
            ("text", "company_country", "Kraj", "", "_info_contractor", None),
            ("text", "company_email", "Email firmy", "", "_info_contractor", None),
            ("text", "company_phone", "Telefon firmy", "", "_info_contractor", None),
            ("boolean", "company_IsActive", "Aktywny kontrahent", "", "_info_contractor", None),
        ]
        company_info_content_type = (
            "Kontrahenci.InfoCT",
            "",
            "Company.InfoCT",
            {}
        )
        return self._run_build_and_publish_content_type(
            ct_name=company_info_content_type[0],
            ct_description=company_info_content_type[1],
            ct_group=company_info_content_type[2],
            ct_parent=company_info_content_type[3],
            columns=company_info_columns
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
