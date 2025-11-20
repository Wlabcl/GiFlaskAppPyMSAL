from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO
from app.models import Message
from .allegro_service import AllegroPayBusinessOrderParser, ReportBuilder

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
        data = self.main()

        return data

    def main(self):
        user = "v.pivavarchyk@sblgroup.pl"
        year =2025
        month = 3
        f_sender = "powiadomienia@allegro.pl"
        order_subject_startswith = "Kupiłeś i zapłaciłeś"
        invoice_subject_startswith = "Tw"

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "allegro_orders").get("id")

        # for month in range(1, 13):
        #     pass

        order_messages_list = self.client.get_allegro_order_messages(
            user_id=user,
            year=year,
            month=month,
            sender=f_sender,
            subject_startswith=order_subject_startswith
        )

        # invoice_messages_list = self.client.get_messages_with_attachments(
        #     user_id=user,
        #     year=year,
        #     month=month,
        #     sender=f_sender,
        #     subject_startswith=invoice_subject_startswith
        # )

        order_report = self.run_build_allegro_order_report(order_messages_list)
        order = order_report.get("order_data")[0]
        logger.debug(len(order))
        resp = self.client.add_list_items(site_id, list_id, [order])
        logger.debug(len(resp))
        # invoice_resp = self.run_upload_allegro_invoice_report(invoice_messages_list)




        return resp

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
                break
            break

        return data

    def run_build_allegro_order_report(self, messages_list: list[Message]) -> dict[list[dict], list[dict]]:
        order_data: list[dict] = []
        order_items_data: list[dict] = []

        for msg in messages_list:
            if msg.subject.endswith("Allegro Pay Business"):
                body_content = msg.body.content
                if not body_content:
                    logger.debug(f"no body_content: {msg.message_id}")
                order, order_items = AllegroPayBusinessOrderParser.parse(body_content)
                order.message_id = msg.message_id
                o = ReportBuilder.order_as_dict(order)
                o_i = ReportBuilder.order_items_as_list_dict(order_items)

                order_data.append(o)
                order_items_data.extend(o_i)
            else:
                # TODO: добавть OtherAllegroOrderParser
                continue
        
        return {"order_data": order_data, "order_items_data": order_items_data}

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

