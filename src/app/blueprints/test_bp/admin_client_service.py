import pandas as pd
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
        return self.run_bild_allegro_order_report()
    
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
                        "tmpURL": invoice_columns.get("tmpURL"),
                        "sale_date": invoice_columns.get("sale_date")
                    }
                )
                data.extend(resp)

        return data

    def run_build_allegro_invoice_list_columns(self):
        self.client.set_resource("sites")
        data = {}

        site_id = self.client.find_site_by_name("faktury").get("id")
        list_id = self.client.find_list_by_name(site_id, "AllegroFaktury").get("id")
        invoice_columns = [
            ("Numer zamówienia", "allegro_order_id", "text", "", "_invoice_meta"),
            ("Numer płatności", "allegro_payment_id", "text", "", "_invoice_meta"),
            ("Termin płatności", "payment_term", "text", "", "_invoice_meta"),
            ("Adres budowy", "project_address", "text", "", "_invoice_meta"),
            #
            ("Kwota płatności", "payment_summ", "number", "", "_invoice_meta"),
            #
            ("Data sprzedaży", "sale_date", "dateTime", "", "_invoice_meta"),
            #
            ("tmpURL", "tmpURL", "text", "", "_tmp"),
        ]

        created_fields = self.client.create_invoice_base_site_columns(invoice_columns, site_id)
        for field in created_fields:
            data = self.client.add_field_to_list(site_id, list_id, field.get("id"))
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
