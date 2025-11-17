import time
from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO
from app.models import Message

import datetime
import re
from bs4 import BeautifulSoup, ResultSet, Tag
from html import unescape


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
    logger.debug(text.split("z dnia")[1].split("NUMER ZAMÓWIENIA"))
    if text:
        logger.debug("+")
        test = text.split("z dnia")[1].split("NUMER ZAMÓWIENIA")
        date = test[0].strip()
        day, month_str, year = date.split()
        month = polish_months[month_str]
        date_obj = datetime.datetime(int(year), month, int(day)) # dateparser.parse(text, languages=['pl'])
        iso_date = date_obj.isoformat() + "Z"
        allegro_order_id = test[1].split("SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")[0].strip()
        allegro_order_link = "https://allegro.pl/moje-allegro/zakupy/kupione/" + allegro_order_id
    else:
        # iso_date = "2020-01-01T00:00:00Z"
        return {
            "allegro_order_id": "allegro_order_id",
            "allegro_order_link": "allegro_order_link",
            "sale_date": "2020-01-01T00:00:00Z"
        }

    # link = soup.find("a", string="SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")
    # logger.debug(link)
    # if not link:
    #     return {
    #         "allegro_order_id": "allegro_order_id",
    #         "allegro_order_link": "allegro_order_link",
    #         "sale_date": "2020-01-01T00:00:00Z"
    #     }
    # allegro_order_link = link['href'].split("?utm_source")[0].replace("t.", "")
    # match = re.search(r"orderId:([0-9a-f-]+?)-invoiceId", link['href'])
    # if match:
    #     allegro_order_id = match.group(1)
        
    return {
        "allegro_order_id": allegro_order_id,
        "allegro_order_link": allegro_order_link,
        "sale_date": iso_date
    }

def get_order_columns(raw_html: str) -> dict:
    COMPANY = "SBL Group Sp. z o.o."
    COMPANY1 = "SBL Group Sp. z o.o"
    COMPANY2 = "SBL Group"
    offers = []
    payments = []
    unknown_offers_blocks = []
    unknown_blocks = []
            
    def get_clean_html(raw_html: str) -> BeautifulSoup:
        cleaned = (
            raw_html
            .replace('\\/', '/')
            .replace('<br>', ' ')
        )
        cleaned = unescape(cleaned)
        msg_soup = BeautifulSoup(cleaned, 'html.parser')
        for tag in msg_soup.select("img, hr, small"):
            tag.decompose()
        return msg_soup

    def get_main_blocks(raw_html: str) -> list[Tag]:
        blocks = []

        clean_msg = get_clean_html(raw_html)

        td_tags: ResultSet[Tag] = clean_msg.find_all('td', {'align': 'center', 'style': 'padding:8px 0 0'})
        if td_tags:
            blocks.extend(td_tags[2:])
        return blocks

    def get_offers(block: Tag) -> list[dict]:

        _db_resulte = []

        seller_tag = block.find("p", {"data-cy": "cart.from"})
        seller_id = (
            seller_tag.get_text(strip=True) if seller_tag else "UNKNOWN"
        ).replace('od ', '')

        ofrs_tbls = block.find_all('table', {'data-cy': 'offers.table'})

        if not ofrs_tbls:
            unknown_offers_blocks.append(block)
            return _db_resulte

        for tbl in ofrs_tbls:
            rows = tbl.find_all("tr")

            for row in rows:
                cells = row.find_all("td")
                if len(cells) < 3:
                    continue

                # product name and id
                links = cells[1].find_all("a")
                if len(links) < 2:
                    continue

                name_id = links[0].get_text(strip=True)
                product_id = links[1].get_text(strip=True).strip("()")

                spans = cells[2].find_all("span")
                if not spans:
                    continue

                # total price always in spans[0]
                pp = spans[0].get_text(strip=True).replace('\xa0zł', '')
                product_price_total = pp.replace(",", ".")

                # now check if quantity × price exists
                if len(spans) > 1:
                    quantity_price_raw = (
                        spans[-1].get_text(strip=True)
                        .replace('\xa0zł', '')
                        .replace(' zł', '')
                    )

                    match = re.split(r'\s*[×xX*]\s*', quantity_price_raw)
                    if len(match) == 2:
                        quantity = match[0].replace(",", ".")
                        product_price = match[1]
                    else:
                        quantity = 1
                        product_price = quantity
                else:
                    quantity = 1
                    product_price = quantity

                _db_resulte.append({
                        "product_id": product_id,
                        "name_id": name_id,
                        "product_quantity": quantity,
                        "seller_id": seller_id,
                        "product_price": product_price,
                        "product_price_total": product_price_total
                })

        return _db_resulte

    def parse_line(line: str) -> dict:
        line = line.replace(COMPANY, "").strip()

        phone_match = re.search(r"\+\d+$", line)
        if not phone_match:
            return None

        phone = phone_match.group(0)
        before = line[:phone_match.start()].strip()

        parts = before.split()
        name = " ".join(parts[:2])

        address = " ".join(parts[2:]).strip()
        if address.startswith("S"):
            address.replace(COMPANY1, "")
            if address.startswith("S"):
                address.replace(COMPANY2, "")

        return {
            "worker": name,
            "project_address": address,
            "worker_phone": phone
        }

    blocks = get_main_blocks(raw_html)
    payments_data = {}

    for td in blocks:
        
        if td.get_text(strip=True).startswith("od"):
            offers_in_msg = get_offers(td)
            offers.extend(offers_in_msg)
        elif td.get_text(strip=True).startswith("Jak"):
            paras = td.find_all("p")
            pp = paras[-1].get_text(strip=True).replace(" zł", "")
            payments_data.update({
                "payment_summ": pp.replace(",", "."),
                "allegro_order_id": paras[-3].get_text(strip=True),
                "allegro_payment_link": td.find("a")["href"],
            })
        elif td.get_text(strip=True).startswith("Płatność"):
            paras = td.find_all("p")
            date = paras[-2].get_text(strip=True)
            day, month_str, year = date.split()
            month = polish_months[month_str]
            date_obj = datetime.datetime(int(year), month, int(day))
            iso_date = date_obj.isoformat() + "Z"
            payments_data.update({
                "paymen_term": iso_date,
                "allegro_payment_id": paras[-1].get_text(strip=True)
            })
        elif td.get_text(strip=True).startswith("Dane odbiorcy"):
            paras = td.find("p")
            name_address_phone = parse_line(paras.text)
            payments_data.update(name_address_phone)
        elif td.get_text(strip=True).startswith("Co dalej"):
            continue
        else:
            unknown_blocks.append(td)
        
    payments.append(payments_data)

    return {
        "offers": offers,
        "payments": payments,
        "unknown_offers_blocks": unknown_offers_blocks,
        "unknown_blocks": unknown_blocks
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
        self.main()

    def main(self):
        data = []

        user = "v.pivavarchyk@sblgroup.pl"
        year =2025
        f_sender = "powiadomienia@allegro.pl"

        self.client.set_resource("sites")
        site_id = self.client.find_site_by_name("faktury").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")
        # drive_list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")
        # list_id = self.client.find_list_by_name(site_id, "AllegroZamówienia").get("id")

        for month in range(1, 13):
            logger.debug(month)
            self.client.set_resource("users")
            messages_list = self.client.get_messages_with_attachments(
                user_id=user,
                year=year,
                month=month,
                sender=f_sender,
            )
            resp1 = self.run_build_allegro_invoice_report(site_id=site_id, drive_id=drive_id, messages_list=messages_list)
            # time.sleep(30)
            # resp2 = self.run_add_order_data_to_list_and_drive(site_id=site_id, drive_list_id=drive_list_id, list_id=list_id, messages_list=messages_list)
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
                logger.debug(msg)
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
                logger.debug(fields)
                resp = self.client.update_library_item(
                    site_id=site_id,
                    drive_id=drive_id,
                    item_id=file_id,
                    fields=fields
                )
                data.append(resp)
            #     break
            # break

        return data

    def run_build_allegro_order_report(self, messages_list: list[Message]):
        data = []

        for msg in messages_list:
            if not msg.subject.endswith("Allegro Pay Business"):
                continue

            body_content = msg.body.content
            order_columns = get_order_columns(body_content)
            data.append(order_columns)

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

        for item in allegro_data:
            for item_data in item.get("offers"):
                fields_to_update = {
                    "product_id": item_data.get("product_id"),
                    "name_id": item_data.get("name_id"),
                    "seller_id": item_data.get("seller_id"),
                    "product_quantity": item_data.get("product_quantity"),
                    "product_price": item_data.get("product_price"),
                }
                logger.debug(fields_to_update)
                resp = self.client.add_list_items(site_id, list_id, [fields_to_update])
                data.append(resp)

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
        invoice_columns2 = [
            ("text", "product_id", "Produkt", "", "_order_meta"),
            ("text", "name_id", "Nazwa produktu", "", "_order_meta"),
            ("text", "seller_id", "Sprzedawca", "", "_order_meta"),
            #
            ("number", "product_quantity", "Ilość", "", "_order_meta"),
            ("number", "product_price", "Cena", "", "_order_meta"),
        ]
        created_fields = self.client.create_invoice_base_site_columns(invoice_columns, site_id)
        for field in created_fields:
            resp = self.client.add_field_to_list(site_id, list_id, field.get("id"), field.get("name"))
            data.append(resp)
        return data

