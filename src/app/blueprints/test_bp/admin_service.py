import time
from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO
from app.models import Message

import datetime
import re
from bs4 import BeautifulSoup, ResultSet, Tag
from html import unescape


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


@log_methods
class AllegroMessageOrderParser:

    def __init__(self, message_body_html):
        self.message_body_html = message_body_html
        self.main(self.message_body_html)        

    def get_body_text(self, body_html: str) -> str:
        test_soup = BeautifulSoup(body_html, 'html.parser')
        test_text = " ".join(test_soup.get_text().split())
        pattern = r'(?si)(?<=\bz dnia\b).*?(?=\bPozdrawiamy Allegro\b)'

        m = re.search(pattern, test_text, flags=re.IGNORECASE)
        body_text = m.group(0).strip() if m else None

        return body_text

    def split_body_text(self, body_text: str) -> list[str]:
        markers = ["od", "Płatność", "Jak", "Dane"]
        blocks = []

        start_idx = 0
        for marker in markers:
            match = re.search(r'\b' + re.escape(marker) + r'\b', body_text[start_idx:], flags=re.IGNORECASE)
            if match:
                end_idx = start_idx + match.start()
                blocks.append(body_text[start_idx:end_idx].strip())
                start_idx = end_idx
            else:
                break
        blocks.append(body_text[start_idx:].strip())

        return blocks

    def parse_sale_date(self, block1_text: str) -> dict:
        pl_month_map = {
            "stycznia": "01", "lutego": "02", "marca": "03", "kwietnia": "04",
            "maja": "05", "czerwca": "06", "lipca": "07", "sierpnia": "08",
            "września": "09", "października": "10", "listopada": "11", "grudnia": "12"
        }

        match = re.search(r'(\d{1,2}) (\w+) (\d{4}), (\d{1,2}:\d{2})', block1_text)
        if not match:
            return {"sale_date": "2014-01-01T00:00:00Z", "sale_month": ""}

        day, month_pl, year, time = match.groups()
        month = pl_month_map.get(month_pl.lower(), "01")  # на случай ошибки
        dt_iso = f"{year}-{month}-{int(day):02d}T{time}:00Z"

        return {"sale_date": dt_iso, "sale_month": month_pl}

    def parse_payment_block(self, block3_text: str) -> dict:
        """
        Извлекает из блока Płatność:
        - сумму платежа,
        - срок платежа (Termin spłaty),
        - идентификатор платежа (Numer płatności)
        и возвращает словарь.
        """

        # Сумма платежа (выбираем первую встреченную сумму с 'zł' после 'Płatność')
        payment_match = re.search(r'Płatność\s([\d\s,.]+)\s?zł', block3_text)
        payment_summ = None
        if payment_match:
            # Преобразуем "649,00" -> 649.00
            payment_summ = float(payment_match.group(1).replace(" ", "").replace(",", "."))

        # Срок платежа (Termin spłaty)
        term_match = re.search(r'Termin spłaty (\d{1,2} \w+ \d{4})', block3_text)
        paymen_term = None
        if term_match:
            day, month_pl, year = re.match(r'(\d{1,2}) (\w+) (\d{4})', term_match.group(1)).groups()
            month_map = {
                "stycznia": "01", "lutego": "02", "marca": "03", "kwietnia": "04",
                "maja": "05", "czerwca": "06", "lipca": "07", "sierpnia": "08",
                "września": "09", "października": "10", "listopada": "11", "grudnia": "12"
            }
            month = month_map.get(month_pl.lower(), "01")
            paymen_term = f"{year}-{month}-{int(day):02d}T00:00:00Z"

        # Идентификатор платежа
        payment_id_match = re.search(r'Numer płatności ([\w-]+)', block3_text)
        allegro_payment_id = payment_id_match.group(1) if payment_id_match else None

        return {
            "payment_summ": payment_summ,
            "paymen_term": paymen_term,
            "allegro_payment_id": allegro_payment_id
        }

    def parse_order_block(self, block4_text: str) -> dict:
        """
        Извлекает Allegro Order ID из блока с инструкцией оплаты.
        """
        order_id_match = re.search(r'Tytuł przelewu ([\w-]+)', block4_text)
        allegro_order_id = order_id_match.group(1) if order_id_match else None

        return {"allegro_order_id": allegro_order_id}

    COMPANY_VARIANTS = [
        "SBL Group Sp. z o.o.", "SBL Group Sp. z o.o", "SBL Group", "Sp. z.o.o."
    ]

    def parse_recipient_block(self, block_text: str) -> dict:
        """
        Извлекает данные из блока Dane odbiorcy i Dane sprzedającego,
        исключая название компании из project_address.
        """

        # Имя рабочего
        worker_match = re.search(r'Dane odbiorcy przesyłki\s+([A-Z][a-zA-Z]+ [A-Z][a-zA-Z]+)', block_text)
        worker = worker_match.group(1) if worker_match else None

        # Захватываем проектный адрес вместе с возможной компанией
        project_match = re.search(rf'{worker}\s+(.+?)\s*(?:Dane do faktury|\+\d{{9,}})', block_text)
        project_address = project_match.group(1).strip() if project_match else None

        # Убираем название компании
        for company in self.COMPANY_VARIANTS:
            if project_address and project_address.startswith(company):
                project_address = project_address[len(company):].strip()
                break

        # Телефон рабочего
        worker_phone_match = re.search(r'\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', block_text)
        worker_phone = " ".join(worker_phone_match.groups()) if worker_phone_match else None

        # Seller ID
        seller_match = re.search(r'Dane sprzedającego\s+([A-Za-z0-9\-]+)', block_text)
        seller_id = seller_match.group(1) if seller_match else None

        # Телефон продавца
        seller_phone_match = re.search(r'Dane sprzedającego.*?\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', block_text, re.DOTALL)
        seller_phone = " ".join(seller_phone_match.groups()) if seller_phone_match else None

        # Email продавца
        seller_email_match = re.search(r'([\w\.-]+@[\w\.-]+)', block_text)
        seller_email = seller_email_match.group(1) if seller_email_match else None

        return {
            "worker": worker,
            "project_address": project_address,
            "worker_phone": worker_phone,
            "seller_id": seller_id,
            "seller_phone": seller_phone,
            "seller_email": seller_email
        }

    def main(self, body_html):
        message_body_text = self.get_body_text(body_html)
        text_blocks = self.split_body_text(message_body_text)
        # for i, b in enumerate(text_blocks, 1):
        #     print(f"--- Блок {i} ---\n{b}\n")

        block1_text, block2_text, block3_text, block4_text, block5_text = text_blocks

        block1_ = self.parse_sale_date(block1_text)
        # block2_ = block2_text
        block3_ = self.parse_payment_block(block3_text)
        block4_ = self.parse_order_block(block4_text)
        block5_ = self.parse_recipient_block(block5_text)
        # print(block1_, block2_, block3_, block4_, block5_, sep="\n\n")

        final_dict = {**block1_, **block3_, **block4_, **block5_}
        return final_dict




# TODO: исправить парсер добавив get_offers_text
def get_order_columns(raw_html: str) -> dict:
    COMPANY = "SBL Group Sp. z o.o."
    COMPANY1 = "SBL Group Sp. z o.o"
    COMPANY2 = "SBL Group"
    COMPANY3 = "Sp. z.o.o."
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
        # for tag in msg_soup.select("img, hr, small"):
        #     tag.decompose()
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

# TODO: исправить вложенность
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
        if address.startswith("SBL"):
            address = address.replace(COMPANY1, "").strip()
            if address.startswith("SBL"):
                address = address.replace(COMPANY2, "").strip()
                if address.startswith("Sp"):
                    address = address.replace(COMPANY3, "").strip()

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
            if not offers_in_msg:
                text = " ".join(td.get_text().split())
                logger.debug(text)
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
        data = []
        for msg in messages_list:
            if not msg.subject.endswith("Allegro Pay Business"):
                continue

            body_content = msg.body.content
            allegro_orders = AllegroMessageOrderParser(body_content)
            data.append(allegro_orders)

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

