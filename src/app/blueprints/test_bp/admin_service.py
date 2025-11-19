from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO
from app.models import Message
from .allegro_service import AllegroOrderParser

import datetime
from bs4 import BeautifulSoup


inwestycji_sbl = {
    "ALSTAL": "Unii Lubelskiej 6 / budowa, 61-249 Poznań",
    "Arkop": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
    "Atal": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
    "Biuro": "Rysia 1a / 102, 53-656 Wrocław",
    "Chemabudowa": "Odolanowska 61 / Budowa, 51-219 Wrocław",
    "DomConstruction": "Braci Gierymskich 156 / Budowa, 51-640 Wrocław",
    "EBF": "Wieruszowska 10 / Budowa, 60-166 Poznań",
    "Lewante": "Strachowicka 15 / Budowa, 54-512 Wrocław",
    "Murapol": "None",
    "Sagaris": "Ernesta Maya 11 / budowa, 54-115 Wrocław",
    "Spravia": "None"
  }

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
            "allegro_order_link": "allegro_order_link",
            "sale_date": "2020-01-01T00:00:00Z"
        }
        
    return {
        "allegro_order_id": allegro_order_id,
        "allegro_order_link": allegro_order_link,
        "sale_date": iso_date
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

    def run(self):
        user = "v.pivavarchyk@sblgroup.pl"
        year =2025
        month = 3
        f_sender = "powiadomienia@allegro.pl"

        messages_list = self.client.get_messages_with_attachments(
            user_id=user,
            year=year,
            month=month,
            sender=f_sender,
        )
        order_data = self.run_build_allegro_order_report(messages_list)

        return order_data

    def main(self):
        data = []

        user = "v.pivavarchyk@sblgroup.pl"
        year =2025
        f_sender = "powiadomienia@allegro.pl"

        self.client.set_resource("sites")
        site_id = self.client.find_site_by_name("faktury").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")
        drive_list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "AllegroZamówienia").get("id")

        for month in range(1, 13):
            logger.debug(month)
            self.client.set_resource("users")
            messages_list = self.client.get_messages_with_attachments(
                user_id=user,
                year=year,
                month=3,
                sender=f_sender,
            )
            # resp1 = self.run_build_allegro_invoice_report(site_id=site_id, drive_id=drive_id, messages_list=messages_list)
            # time.sleep(30)
            resp2 = self.run_add_order_data_to_list_and_drive(site_id=site_id, drive_list_id=drive_list_id, list_id=list_id, messages_list=messages_list)
            # data.append({f"resp1 - {month}": resp1, f"resp2 - {month}": resp2})
            # break

        return data

    def run_build_allegro_invoice_report(self, site_id: str, drive_id: str, messages_list: list[Message]):
        data = []

        for msg in messages_list:
            if not msg.subject.startswith("Tw"):
                continue

            body_content = msg.body.content
            if not body_content:
                logger.debug(f"run_build_allegro_invoice_report not body_content: {msg.message_id}")
            invoice_columns = get_invoice_columns(body_content)
            

            for attachment in msg.attachments:
                upload_resp = self.client.upload_attachment_to_sharepoint(site_id, drive_id, attachment)
                file_id = upload_resp.get("id")
                fields={
                    "allegro_order_id": invoice_columns.get("allegro_order_id"),
                    "allegro_order_link": invoice_columns.get("allegro_order_link"),
                    "sale_date": invoice_columns.get("sale_date"),
                    "messages_attachment_id": attachment.attachment_id
                }
                resp = self.client.update_library_item(
                    site_id=site_id,
                    drive_id=drive_id,
                    item_id=file_id,
                    fields=fields
                )
                data.append(resp)
                break
            break

        return data

    def run_build_allegro_order_report(self, messages_list: list[Message]):
        data: list[dict] = []
        for msg in messages_list:
            if not msg.subject.endswith("Allegro Pay Business"):
                continue

            body_content = msg.body.content
            offers_result = AllegroOrderParser.parse_offer_info(body_content)

            result_orders = AllegroOrderParser.parse_order_info(body_content)
            data.append({"offers_result": offers_result, "result_orders": result_orders})

# {
#       "offers_result": [
#         {
#           "offer_id": "13974333453",
#           "qty": 10,
#           "seller": "PaintMouse",
#           "sum": 649.0,
#           "title": "G\u0141OWICA TARCZA DIAMENTOWA SZLIFOWANIE BETON 125 MM",
#           "unit_price": 64.9
#         }
#       ],
#       "result_orders": {
#         "allegro_order_id": "30cb6650-f83b-11ef-b50b-abc56d198f52",
#         "allegro_payment_id": "31189cc5-f83b-11ef-85fa-018a056aa4d3",
#         "paymen_term": "2025-04-02T00:00:00Z",
#         "payment_summ": 649.0,
#         "project_address": "Unii Lubelskiej 6 / budowa, 61-249 Pozna\u0144",
#         "sale_date": "2025-03-03T15:39:00Z",
#         "sale_month": "marca",
#         "seller_email": "e93hlp8f4k@allegromail.pl",
#         "seller_id": "PaintMouse",
#         "seller_phone": "513 767 613",
#         "worker": "Pavel Yatsuk",
#         "worker_phone": "576 525 613"
#       }
#     }
        
        return data

    def run_add_order_data_to_list_and_drive(self, site_id: str, drive_list_id: str, list_id: str, messages_list: list[Message]):
        data = []

        list_items = self.client.get_list_items(site_id, drive_list_id)
        allegro_data = self.run_build_allegro_order_report(messages_list=messages_list)

        list_items_order_ids = merge_by_order_id(sp_items=list_items, allegro_orders=allegro_data)
        for item in list_items_order_ids:
            item_id = item.get("id")
            fields_to_update = {
                "allegro_payment_link": item.get("allegro_payment_link"),
                "payment_summ": item.get("payment_summ"),
                "payment_term": item.get("paymen_term"),
                "allegro_payment_id": item.get("allegro_payment_id"),
                "project_address": item.get("project_address"),
                "worker": item.get("worker"),
                "worker_phone": item.get("worker_phone")

            }
            resp = self.client.update_list_item(site_id, drive_list_id, item_id, fields_to_update)
            data.append(resp)
        return data

        for item in allegro_data:
            for item_data in item.get("offers"):
                fields_to_update = {
                    "product_id": item_data.get("product_id"),
                    "name_id": item_data.get("name_id"),
                    "seller_id": item_data.get("seller_id"),
                    "product_quantity": item_data.get("product_quantity"),
                    "product_price": item_data.get("product_price"),
                    "allegro_order_id": item.get("payments").get("allegro_order_id"),
                    "project_address": item.get("payments").get("project_address")
                }
                resp = self.client.add_list_items(site_id, list_id, [fields_to_update])
                data.append(resp)
            break

        return data



    def run_build_allegro_invoice_list_columns(self, invoice_columns: list[tuple]):
        self.client.set_resource("sites")
        data = []

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")
        invoice_columns = [
            ("text", "allegro_order_id", "Numer zamówienia", "", "_invoice_meta"),
            ("text", "allegro_payment_id", "Numer płatności", "", "_invoice_meta"),
            ("text", "project_address", "Adres budowy", "", "_invoice_meta"),
            #
            ("number", "payment_summ", "Kwota płatności", "", "_invoice_meta"),
            #
            ("dateTime", "sale_date", "Data sprzedaży", "", "_invoice_meta"),
            ("dateTime", "payment_term", "Termin płatności", "", "_invoice_meta"),
            #
            ("multiline_text", "allegro_order_link", "Adres Url", "", "_invoice_meta"),
            ("multiline_text", "messages_attachment_id", "Id załącznika wiadomości", "", "_invoice_meta"),
        ]
        allegro_order_item_info = [
            ("text", "product_id", "Produkt", "", "_order_meta"),
            ("text", "name_id", "Nazwa produktu", "", "_order_meta"),
            ("text", "seller_id", "Sprzedawca", "", "_order_meta"),
            #
            ("number", "product_quantity", "Ilość", "", "_order_meta"),
            ("number", "product_price", "Cena", "", "_order_meta"),
        ]
        allegro_order_info = [
            ("multiline_text", "message_id", "message_id", "", "_order_meta"),
            ("multiline_text", "allegro_order_link", "Order Url", "", "_order_meta"),
            ("multiline_text", "allegro_payment_link", "Płatność Url", "", "_order_meta"),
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
            ("dateTime", "paymen_term", "Termin płatności", "", "_order_meta"),
            ("dateTime", "sale_date", "Data sprzedaży", "", "_order_meta"),
            ("number", "payment_summ", "Kwota płatności", "", "_order_meta"),
            ("bool", "has_invoice", "has_invoice", "", "_order_meta"),
        ]
        created_fields = self.client.create_invoice_base_site_columns(invoice_columns, site_id)
        for field in created_fields:
            resp = self.client.add_field_to_list(site_id, list_id, field.get("id"), field.get("name"))
            data.append(resp)
        return data

