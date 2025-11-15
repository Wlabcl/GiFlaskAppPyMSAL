from app.logs.logger import log_methods, logger
from app.my_clients import AdminClientSPO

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

    text = soup.get_text()
    if text:
        match = re.search(r"z dnia\s+(\d{1,2}\s\w+\s\d{4})NUMER", text)
        if match:
            date = match.group(1)
            day, month_str, year = date.split()
            month = polish_months[month_str]
            date_obj = datetime.datetime(int(year), month, int(day)) # dateparser.parse(text, languages=['pl'])
            iso_date = date_obj.isoformat() + "Z"

    link = soup.find("a", string="SPRAWDŹ SZCZEGÓŁY ZAMÓWIENIA")
    if link:
        allegro_order_link = link['href'].split("?utm_source")[0].replace("t.", "")
        match = re.search(r"orderId:([0-9a-f-]+?)-invoiceId", link['href'])
        if match:
            allegro_order_id = match.group(1)
    
    return {
        "allegro_order_id": allegro_order_id,
        "allegro_order_link": f"<a href='{allegro_order_link}'>Szczegóły zakupu</a>",
        "sale_date": iso_date
    }

def get_order_columns(raw_html: str) -> dict:
    COMPANY = "SBL Group Sp. z o.o."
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
                product_price_total = spans[0].get_text(strip=True).replace('\xa0zł', '')

                # now check if quantity × price exists
                if len(spans) > 1:
                    quantity_price_raw = (
                        spans[-1].get_text(strip=True)
                        .replace('\xa0zł', '')
                        .replace(' zł', '')
                    )

                    match = re.split(r'\s*[×xX*]\s*', quantity_price_raw)
                    if len(match) == 2:
                        quantity = match[0]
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
                        "quantity": quantity,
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
            payments_data.update({
                "payment_summ": paras[-1].get_text(strip=True).replace(" zł", ""),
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


@log_methods
class AdminClientService:
    def __init__(self, process_client: AdminClientSPO):
        """
        Args:
            process_client (AdminClientSPO): клиент Graph API, инициализированный через GraphAuth.
        """
        self.client = process_client

    def run(self):
        self.client.set_resource("sites")
        data = []

        return data
    
    def run_bild_allegro_order_report(self):
        self.client.set_resource("users")
        data = []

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
        for msg in messages_list:
            if not msg.subject.endswith("Allegro Pay Business"):
                continue

            body_content = msg.body.content
            order_columns = get_order_columns(body_content)
            data.append(order_columns)
            # break

        return data

    def run_build_allegro_invoice_report(self):
        self.client.set_resource("users")

        user = "v.pivavarchyk@sblgroup.pl"
        year = 2025
        month = 11
        f_sender = "powiadomienia@allegro.pl"

        messages_list = self.client.get_messages_with_attachments(
            user_id=user,
            year=year,
            month=month,
            sender=f_sender,
        )

        self.client.set_resource("sites")

        data = []
        site_id = self.client.find_site_by_name("faktury").get("id")
        drive_id = self.client.find_drive_by_name(site_id, "AllegroFaktury").get("id")

        for msg in messages_list:
            if not msg.subject.startswith("Tw"):
                continue

            body_content = msg.body.content
            invoice_columns = get_invoice_columns(body_content)

            for attachment in msg.attachments:
                upload_resp = self.client.upload_attachment_to_sharepoint(site_id, drive_id, attachment)
                file_id = upload_resp.get("id")

                resp = self.client.update_library_item(
                    site_id=site_id,
                    drive_id=drive_id,
                    item_id=file_id,
                    fields={
                        "allegro_order_id": invoice_columns.get("allegro_order_id"),
                        "allegro_order_link": invoice_columns.get("allegro_order_link"),
                        "sale_date": invoice_columns.get("sale_date"),
                        "messages_attachment_id": attachment.attachment_id
                    }
                )
                data.append(resp)
                break
            break

        return data

    def run_build_allegro_invoice_list_columns(self):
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

        created_fields = self.client.create_invoice_base_site_columns(invoice_columns, site_id)
        for field in created_fields:
            resp = self.client.add_field_to_list(site_id, list_id, field.get("id"), field.get("name"))
            data.append(resp)
        return data

