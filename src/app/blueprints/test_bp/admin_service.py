from logger import log_methods, logger
from app.my_clients import AdminClientSPO, CTHubAdminClient
from app.models import Message
from .allegro_service import AllegroReportBuilder

import holidays
from calendar import monthrange
import time
from datetime import date, timedelta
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

        self.site_inwestycji = {
            "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites/$entity",
            "createdDateTime": "2025-12-17T16:48:30.58Z",
            "description": "SBL GROUP Inwestycji",
            "displayName": "Inwestycji",
            "id": "sblgroupspzoo.sharepoint.com,e618f931-c7a2-4fb4-83f3-d25774571bfc,c86db38c-0b19-4821-abee-f8ec9b4a4a89",
            "lastModifiedDateTime": "2025-12-17T19:16:05Z",
            "name": "inwestycji",
            "root": {},
            "siteCollection": {
                "hostname": "sblgroupspzoo.sharepoint.com"
            },
            "webUrl": "https://sblgroupspzoo.sharepoint.com/sites/inwestycji"
        }

        self.list_calendarmask = {
            "@odata.etag": "\"b2f57f47-e6bf-4e04-9295-b337a0dd50ed,8\"",
            "createdBy": {
            "user": {
                "displayName": "Vitali  Pivavarchyk",
                "email": "v.pivavarchyk@sblgroup.pl",
                "id": "538c5816-2461-4eca-87a6-4b98a6707fbb"
            }
            },
            "createdDateTime": "2025-12-29T09:07:28Z",
            "description": "",
            "displayName": "calendar.mask",
            "eTag": "\"b2f57f47-e6bf-4e04-9295-b337a0dd50ed,8\"",
            "id": "b2f57f47-e6bf-4e04-9295-b337a0dd50ed",
            "lastModifiedBy": {
            "user": {
                "displayName": "Vitali  Pivavarchyk",
                "email": "v.pivavarchyk@sblgroup.pl",
                "id": "538c5816-2461-4eca-87a6-4b98a6707fbb"
            }
            },
            "lastModifiedDateTime": "2025-12-29T09:57:56Z",
            "list": {
            "contentTypesEnabled": False,
            "hidden": False,
            "template": "genericList"
            },
            "name": "calendarmask",
            "parentReference": {
            "siteId": "sblgroupspzoo.sharepoint.com,e618f931-c7a2-4fb4-83f3-d25774571bfc,c86db38c-0b19-4821-abee-f8ec9b4a4a89"
            },
            "webUrl": "https://sblgroupspzoo.sharepoint.com/sites/inwestycji/Lists/calendarmask"
        }

        self.list_calendar = {
            "@odata.context": "https://graph.microsoft.com/v1.0/$metadata#sites('sblgroupspzoo.sharepoint.com%2Ce618f931-c7a2-4fb4-83f3-d25774571bfc%2Cc86db38c-0b19-4821-abee-f8ec9b4a4a89')/lists/$entity",
            "@odata.etag": "\"558ad607-800b-4bd4-9606-f8ded9555433,30\"",
            "createdBy": {
            "user": {
                "displayName": "Vitali  Pivavarchyk",
                "email": "v.pivavarchyk@sblgroup.pl",
                "id": "538c5816-2461-4eca-87a6-4b98a6707fbb"
            }
            },
            "createdDateTime": "2025-12-18T14:50:55Z",
            "description": "",
            "displayName": "calendar",
            "eTag": "\"558ad607-800b-4bd4-9606-f8ded9555433,30\"",
            "id": "558ad607-800b-4bd4-9606-f8ded9555433",
            "lastModifiedBy": {
            "user": {
                "displayName": "Vitali  Pivavarchyk",
                "email": "v.pivavarchyk@sblgroup.pl",
                "id": "538c5816-2461-4eca-87a6-4b98a6707fbb"
            }
            },
            "lastModifiedDateTime": "2025-12-18T14:55:58Z",
            "list": {
            "contentTypesEnabled": True,
            "hidden": False,
            "template": "genericList"
            },
            "name": "calendar",
            "parentReference": {
            "siteId": "sblgroupspzoo.sharepoint.com,e618f931-c7a2-4fb4-83f3-d25774571bfc,c86db38c-0b19-4821-abee-f8ec9b4a4a89"
            },
            "webUrl": "https://sblgroupspzoo.sharepoint.com/sites/inwestycji/Lists/calendar"
        }

        # Назначение: единый источник статусов дня (воскресенье, праздник, рабочий и т.п.). Индексы: комбинированный индекс (Year, Month, Day) и индекс на Date.
        self.mask_calendar_columns = [
            # TODO: руками? новый termSet -> ("term", "mask_tags", "Tag", "Zarządzane metadane. Dodatkowe kategorie (schoolHoliday, bankHoliday...)", "_calendar_mask", None),
            ("number", "mask_year", "Rok", "Rok. Indeks", "_calendar_mask", {
                "decimalPlaces": "none",
                "displayAs": "number",
                "minimum": 2022,
                "maximum": 2035,
                "required": True,
                # "indexed": True
            }),
            ("number", "mask_month", "Miesiąc", "Numer Miesiąca. Indeks", "_calendar_mask", {
                "decimalPlaces": "none",
                "displayAs": "number",
                "minimum": 1,
                "maximum": 12,
                "required": True,
                # "indexed": True
            }),
            ("number", "mask_day", "Dzień ", "Dzień. Indeks", "_calendar_mask", {
                "decimalPlaces": "none",
                "displayAs": "number",
                "minimum": 1,
                "maximum": 31,
                "required": True,
                # "indexed": True
            }),
            # TODO: проверить тип, добавить интексацию. поле использовать для фильтров и lookups
            ("dateTime", "mask_date", "Data", "YYYY-MM-DD. Indeks", "_calendar_mask", None),  #  {"enforceUniqueValues": True, "required": True}),
            ("choice", "status_key", "Status dnia", "Typ dnia", "_calendar_mask", {
                "choices": ["Praca", "Weekend", "Święta", "Inne"],
                "displayAs": "dropDownMenu",
                "allowTextEntry": True,
                "defaultValue": {"value": "String"},
                "required": True
                }
            ),
            ("text", "status_label", "Etykieta statusu", "Oznaczenie/Nazwa święta", "_calendar_mask", None),
            ("boolean", "mask_isWeekend", "Weekend", "", "_calendar_mask", None),
            ("boolean", "mask_isHoliday", "Święta", "", "_calendar_mask", None),
            ("multiline_text", "mask_notes", "Notatki", "", "_calendar_mask", None)
        ]
        self.mask_calendar_content_type = (
            "Info Kalendarz",
            "Lista służbowa, wypełniana raz na cały rok. Lista ta: przechowuje wszystkie cechy miesiąca, pozwala łatwo obliczyć kolorystykę, nie psuje się od lutego/świętów/zmiany kalendarza.",
            "Ewidencja.InfoCT",
            {}
        )

        # Назначение: хранит записи работ по конкретной дате и сотруднику (источник правды по часам/объёму). Индексы: (worker_, Date) для быстрого поиска; при агрегации — индекс на Date. Примечание: может быть 0..N записей на один (сотрудник,дата). Для перехода из квадрата используем фильтр worker_+Date. 
        self.daytime_work_columns = [
            # TODO: как использовать базовое поле - "Title"
            # ("lookup", "dt_worker", "Pracownik", "Imię Nazwisko pracownika. Link do listy 'Pracownicy:Title'. Indeks", "_daytime_work", {
            #     "allowMultipleValues": False,
            #     "allowUnlimitedLength": False,
            #     "columnName": "Title",
            #     "listId": "",
            #     "primaryLookupColumnId": "",
            #     "required": True,
            #     # "indexed": True
            # }),
            # ("lookup", "dt_project", "Inwestycja", "Nazwa inwestycji. Link do listy 'Inwestycji:Title'. Indeks", "_daytime_work", {
            #     "allowMultipleValues": False,
            #     "allowUnlimitedLength": False,
            #     "columnName": "Title",
            #     "listId": "",
            #     "primaryLookupColumnId": "",
            #     "required": True,
            #     # "indexed": True
            # }),
            # ("lookup", "dt_ewidencja", "Ewidencja czasu", "Odnośnik do wiersza pracownika w ewidencji czasu pracy", "_daytime_work", {
            #     "allowMultipleValues": False,
            #     "allowUnlimitedLength": False,
            #     "columnName": "Title",
            #     "listId": "",
            #     "primaryLookupColumnId": ""
            # }),
            ("dateTime", "dt_work_date", "Data", "Data wykonania prac", "_daytime_work", {
                "required": True,
                # "indexed": True
            }),
            ("number", "dt_hours", "Liczba godzin", "Liczba przepracowanych godzin", "_daytime_work", {
                "decimalPlaces": "one",
                "displayAs": "number",
                "minimum": 0,
                "maximum": 18
            }),
            # TODO: ?? text | term | choice | lookup -> + Tag??
            ("text", "dt_work_type", "Rodzaj prac", "Opis wykonanych prac", "_daytime_work", None),
            ("number", "dt_work_volume", "Zakres prac", "Ilość lub zakres wykonanych prac", "_daytime_work", {
                "decimalPlaces": "automatic",
                "displayAs": "number",
            }),
            ("number", "dt_day_rate", "Stawka dnia", "Stawka godzinowa pracownika na ten dzień", "_daytime_work", {
                "decimalPlaces": "one",
                "displayAs": "number",
                "minimum": 0,
                "maximum": 18
            }),
        ]
        self.daytime_work_content_type = (
            "Czas Pracy Dzienny",
            "Lista Wykonanie w ciągu dnia. Przeznaczenie: przechowywanie szczegółowych informacji o faktycznie wykonanych pracach. Cechy szczególne: Na każdy dzień — 0, 1 lub kilka wpisów (w zależności od modelu rozliczeniowego). Dane można agregować według daty i pracownika podczas wyświetlania w 'Taśmie godzinowej'.",
            "Ewidencja.InfoCT",
            {}
        )

        # Назначение: компактный визуальный табель; квадраты 1..31; поле для маски календаря/кеширования. Индексы: комбинированный (worker_, Year, Month) для быстрого поиска строки. Примечания: 1.DayN используются только для отображения и быстрого поиска/фильтрации. 2.CalendarMask кешируется Flow’ом при создании/обновлении строки (чтобы JSON-formatter не делал внешних lookups). 3.Для редактирования используем стандартную форму редактирования этой записи (переход по ссылке из квадрата) либо прямой переход в Дневное выполнение с фильтром.
        self.ewidencja_czasu_columns = [
            # TODO: как использовать базовое поле - "Title"
            # ("lookup", "ew_worker", "Pracownik", "Imię Nazwisko pracownika. Link do listy 'Pracownicy:Title'. Indeks", "_ewidencja_czasu", {
            #     "allowMultipleValues": False,
            #     "allowUnlimitedLength": False,
            #     "columnName": "Title",
            #     "listId": "",
            #     "primaryLookupColumnId": "",
            #     "required": True,
            #     # "indexed": True
            # }),
            ("number", "ew_year", "Rok", "Rok. Indeks", "_ewidencja_czasu", {
                "decimalPlaces": "none",
                "displayAs": "number",
                "minimum": 2022,
                "maximum": 2035,
                "required": True,
                # "indexed": True
            }),
            ("number", "ew_month", "Miesiąc", "Numer Miesiąca. Indeks", "_ewidencja_czasu", {
                "decimalPlaces": "none",
                "displayAs": "number",
                "minimum": 1,
                "maximum": 12,
                "required": True,
                # "indexed": True
            }),
            ("text", "ew_day01",  "1", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day02",  "2", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day03",  "3", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day04",  "4", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day05",  "5", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day06",  "6", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day07",  "7", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day08",  "8", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day09",  "9", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day10", "10", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day11", "11", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day12", "12", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day13", "13", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day14", "14", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day15", "15", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day16", "16", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day17", "17", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day18", "18", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day19", "19", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day20", "20", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day21", "21", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day22", "22", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day23", "23", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day24", "24", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day25", "25", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day26", "26", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day27", "27", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day28", "28", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day29", "29", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day30", "30", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ew_day31", "31", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("multiline_text", "ew_calendar_mask", "ew_calendar_mask", "JSON maska/pamięć podręczna od CalendarMask dla miesiąca (fromJSON) — przechowuje statusy 1..31", "_ewidencja_czasu", None),
            ("number", "ew_hours_count", "Liczba godzin", "Liczba godzin", "_ewidencja_czasu", {
                "decimalPlaces": "automatic",
                "displayAs": "number",
                "minimum": 0,
            }),
            # Создавать в ручную, заполнять через Power Avtomation ("url", "ew_url_form", "Formularza edycji", "Szablon odnośnika do formularza edycji tego wiersza", "_ewidencja_czasu", None)
        ]
        self.ewidencja_czasu_content_type = (
            "Czasu Pracy",
            "Karta czasu pracy pracowników. Przeznaczenie: wizualna prezentacja stanu miesiąca: 1 wiersz — 31 kwadratów-dni. Cechy szczególne: Wszystkie kwadraty są klikalne - przejście do odpowiedniego wpisu na liście 'Wykonanie dzienne'. Kolor jest określany przez listę 'Kalendarz-Maska'.",
            "Ewidencja.InfoCT",
            {}
        )

        # Доп. рекомендации (коротко): 1.Генерация CalendarMask для месяца делать автоматом (Power Automate / Azure function) и записывать в ТабельЧасов.CalendarMask. 2.Создать представления и индексы (worker_,Year,Month) и (Year,Month,Date) в Календарь-Маска. 3.Для перехода при клике на квадрат формируй URL с фильтром worker_ и Date (или сразу NewForm с префиллами). 4.Поля Day1..Day31 — хранение «читаемого» значения; детализация в Дневное выполнение.

        self.company_columns = [
            ("text", "company_full_name", "Nazwa Firmy", "", "_info_company", None),
            ("text", "company_short_name", "Skrót Nazwy Firmy", "", "_info_company", None),
            ("text", "company_NIP", "NIP", "", "_info_company", None),
            ("text", "company_REGON", "REGON", "", "_info_company", None),
            ("text", "company_KRS", "KRS", "", "_info_company", None),
            # lookup Список контактов
            # Дата начала
            # Тег "Skrót Nazwy Firmy"
            # Тег "Typ Kontrahenta"
            # Создавать в ручную, заполнять через Power Avtomation ("url", "company_site_url", "Strona WWW", "", "_info_company", None),
            
            # TODO: Сделать общийм для: company, contact, project, worker
            ("text", "company_address", "Adres firmy", "Ul. Nazwa:str #domu:int #mieszkańia:int", "_info_company", None),
            ("text", "company_city", "Miasto", "", "_info_company", None),
            ("text", "company_postal_code", "Kod pocztowy", "", "_info_company", None),
            ("text", "company_country", "Kraj", "", "_info_company", None),
            ("text", "company_email", "Email firmy", "", "_info_company", None),
            ("text", "company_phone", "Telefon firmy", "", "_info_company", None),
            ("boolean", "company_isActive", "Aktywny kontrahent", "", "_info_company", None),
            ("multiline_text", "company_notes", "Notatki", "", "_info_company", None)
        ]
        self.company_content_type = (
            "Kontrahenci",
            "",
            "Ewidencja.InfoCT",
            {}
        )


        self.worker_columns = [
            ("text", "worker_full_name", "Imię i nazwisko", "", "_info_worker", None),
            ("text", "worker_name", "Imię", "", "_info_worker", None),
            ("text", "worker_second_name", "Nazwisko", "", "_info_worker", None),
            ("text", "worker_full_name_ru", "Imię i nazwisko (RU)", "", "_info_worker", None),
            ("dateTime", "worker_BirthDate", "Data urodzenia", "", "_info_worker", None),
            ("multiline_text", "worker_notes", "Notatki", "", "_info_worker", None),
            # ("person", "worker_Account", "Konto M365", "", "_info_worker", None),
            # ("choice", "worker_Department", "Dział", "", "_info_worker", None),
            # ("choice", "worker_Position", "Stanowisko", "", "_info_worker", None),
            # ("lookup", "companyReference", "Powiązany Kontrahent", "", "_info_worker", None),
            ("text", "worker_address", "Adres Pracownika", "Ul. Nazwa:str #domu:int #mieszkańia:int", "_info_worker", None),
            ("text", "worker_city", "Miasto", "", "_info_worker", None),
            ("text", "worker_postal_code", "Kod pocztowy", "", "_info_worker", None),
            ("text", "worker_country", "Kraj", "", "_info_worker", None),
            ("text", "worker_email", "Email Pracownika", "", "_info_worker", None),
            ("text", "worker_phone", "Telefon Pracownika", "", "_info_worker", None),
            ("boolean", "worker_isActive", "Aktywny Pracownik", "", "_info_worker", None),
        ]
        self.worker_content_type = (
            "Pracownicy",
            "",
            "Ewidencja.InfoCT",
            {}
        )


        self.project_info_columns = [
            ("text", "project_code", "Kod projektu", "Unikalny kod projektu lub oddziału", "_info_project", None),
            ("text", "project_name", "Nazwa projektu", "Pełna nazwa projektu lub działu", "_info_project", None),
            ("dateTime", "project_start", "Data rozpoczęcia", "Data rozpoczęcia projektu lub utworzenia oddziału", "_info_project", None),
            ("dateTime", "project_end", "Data zakończenia", "Pożądana lub faktyczna data zakończenia", "_info_project", None),
            ("multiline_text", "project_description", "Opis", "Rozszerzony opis projektu lub działu", "_info_project", None),
            # ("choice", "project_type", "Тип", "Проект или подразделение", "_info_project", None),  
            # ("Lookup", "project_project", "Родительский проект", "Иерархия проектов/подразделений", "_info_project", None),
            # ("text", "project_manager", "Руководитель", "Фио или ссылка на список сотрудников", "_info_project", None),
            # ("choice", "project_status", "Статус", "Активен/Закрыт/Заморожен", "_info_project", None),
            ("text", "project_address", "Adres Inwestycji", "Ul. Nazwa:str #domu:int #mieszkańia:int", "_info_project", None),
            ("text", "project_city", "Miasto", "", "_info_project", None),
            ("text", "project_postal_code", "Kod pocztowy", "", "_info_project", None),
            ("text", "project_country", "Kraj", "", "_info_project", None),
            ("text", "project_email", "Email Inwestycji", "", "_info_project", None),
            ("text", "project_phone", "Telefon Inwestycji", "", "_info_project", None),
            ("boolean", "project_isActive", "Aktywny Inwestycia", "", "_info_project", None),
            ("multiline_text", "project_notes", "Notatki", "", "_info_project", None),
        ]
        self.project_info_content_type = (
            "Inwestycji",
            "",
            "Ewidencja.InfoCT",
            {}
        )


    def run(self):
        data = []
        czasu_columns = [
            ("text", "ka_day01",  "KA1", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day02",  "KA2", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day03",  "KA3", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day04",  "KA4", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day05",  "KA5", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day06",  "KA6", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day07",  "KA7", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day08",  "KA8", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day09",  "KA9", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day10", "KA10", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day11", "KA11", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day12", "KA12", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day13", "KA13", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day14", "KA14", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day15", "KA15", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day16", "KA16", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day17", "KA17", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day18", "KA18", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day19", "KA19", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day20", "KA20", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day21", "KA21", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day22", "KA22", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day23", "KA23", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day24", "KA24", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day25", "KA25", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day26", "KA26", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day27", "KA27", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day28", "KA28", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day29", "KA29", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day30", "KA30", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "ka_day31", "KA31", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day01",  "H1", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day02",  "H2", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day03",  "H3", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day04",  "H4", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day05",  "H5", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day06",  "H6", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day07",  "H7", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day08",  "H8", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day09",  "H9", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day10", "H10", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day11", "H11", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day12", "H12", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day13", "H13", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day14", "H14", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day15", "H15", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day16", "H16", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day17", "H17", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day18", "H18", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day19", "H19", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day20", "H20", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day21", "H21", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day22", "H22", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day23", "H23", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day24", "H24", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day25", "H25", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day26", "H26", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day27", "H27", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day28", "H28", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day29", "H29", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day30", "H30", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
            ("text", "h_day31", "H31", "Znaczenie dnia: godzina lub kod (B, OT, NP itp.)", "_ewidencja_czasu", None),
        ]

        for c in czasu_columns:
            a = self.client.create_site_column(c)
            data.append(a)

        return {"count": len(data), "data": data}

    def _run_build_and_publish_content_type(self, content_type: tuple, columns: list[tuple]) -> str:
        
        ct_resp = self.client.create_site_content_type(
            internal_name=content_type[0],
            description=content_type[1],
            content_type_group=content_type[2],
            base=content_type[3]
        )
        ct_id = ct_resp.get("id")

        logger.debug(f"[content_type] {ct_resp}")

        for col in columns:
            col_resp = self.client.create_site_column(col)
            col_id = col_resp.get("id")

            logger.debug(f"[column] {col_resp}")

            self.client.add_site_column_to_content_type(
                column_id=col_id,
                content_type_id=ct_id
            )

        return self.client.publish_content_type(ct_id)

    def add_calendar_items(self):
        data = []
        for item in self._generate_mask_calendar_items():
            payload = {"fields": item}
            resp_item = self.client.post(
                f"/sites/{self.site_inwestycji.get("id")}/lists/{self.list_calendar.get("id")}/items",
                json=payload)
            data.append(resp_item.json())
            time.sleep(0.3)
        return {"count": len(data), "data": data}

    def add_mask_calendar_items(self):
        data = []
        masks = self._generate_month_masks(2024, 2028)

        for k, i in masks.items():
            cm_item = {
                "cmask_year_month": k,
                "cmask_cmask": str(i)
            }
            payload = {"fields": cm_item}
            resp_item = self.client.post(
                f"/sites/{self.site_inwestycji.get("id")}/lists/{self.list_calendarmask.get("id")}/items",
                json=payload)
            data.append(resp_item.json())
            time.sleep(0.3)

        return {"count": len(data), "data": data}

    def _generate_mask_calendar_items(self, start_year: int = 2024, end_year: int = 2028):
        pl_holidays = holidays.PL(years=range(2022, 2036))

        current = date(start_year, 1, 1)
        end = date(end_year, 12, 31)

        while current <= end:
            is_weekend = current.weekday() >= 6
            is_holiday = current in pl_holidays
            status_label = None

            if is_holiday:
                status = "Święta"
                status_label = pl_holidays[current]
            elif is_weekend:
                status = "Weekend"
            else:
                status = "Praca"

            yield {
                "mask_year": current.year,
                "mask_month": current.month,
                "mask_day": current.day,
                "mask_date": current.isoformat(),
                "status_key": status,
                "mask_isWeekend": is_weekend,
                "mask_isHoliday": is_holiday,
                "status_label": status_label,
            }
            current += timedelta(days=1)

    def _generate_month_masks(self, start_year: int = 2024, end_year: int = 2028):
        pl_holidays = holidays.PL(years=range(start_year, end_year + 1))

        masks = {}

        for year in range(start_year, end_year + 1):
            for month in range(1, 13):
                _, last_day = monthrange(year, month)

                month_mask = {}

                # 1. Заполняем 1..31 как NA
                for d in range(1, 32):
                    month_mask[str(d)] = {
                        "t": "NA",
                        "w": False,
                        "h": False,
                    }

                # 2. Заполняем реальные дни месяца
                for day in range(1, last_day + 1):
                    current = date(year, month, day)

                    is_weekend = current.weekday() >= 6
                    is_holiday = current in pl_holidays

                    if is_holiday:
                        t = "Ho"
                    elif is_weekend:
                        t = "WE"
                    else:
                        t = "P"

                    month_mask[str(day)] = {
                        "t": t,
                        "w": is_weekend,
                        "h": is_holiday,
                    }

                masks[f"{year}.{month}"] = month_mask

        return masks
