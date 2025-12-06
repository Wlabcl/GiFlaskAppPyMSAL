import re
from typing import Dict, List, Optional
from html import unescape
from dataclasses import dataclass
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from app.models import OrderData, OrderItemData, Message
from logger.logger import logger

# {"text_block": str, "orders_id": {int: str}}
class HtmlCleaner:

    @staticmethod
    def _decode_and_normalization_html(html: str) -> BeautifulSoup:
        # 1) Декодируем HTML-сущности заранее
        html = unescape(html.replace("\\/", "/"))

        # 2) Нормализуем <br> → явный перенос строки
        html = re.sub(r'<br\s*/?>', ' ', html, flags=re.IGNORECASE)
        html = (
            html
            .replace("\u200c", "")     # Zero width non-joiner
            .replace("\u200b", "")     # Zero width space (на всякий случай)
            .replace("\u00a0", " ")    # Non-breaking space → обычный пробел
            .replace("\u202f", " ")    # Узкий неразрывный пробел (часто в суммах)
            .replace("\u00d7", "x")    # × → x (иначе регулярки ломаются)
        )

        result = BeautifulSoup(html, 'html.parser')
        
        return result

    @staticmethod
    def _extract_orders_id_from_link(soup: BeautifulSoup) -> Dict[int, str]:
        result: Dict = {}

        orders_link = [link.attrs.get("href") for link in soup.find_all("a") if link.text.strip() == "Przejdź do Szczegółów zakupu"]

        for i, link in enumerate(orders_link):
            parsed = urlparse(link)
            parts = parsed.path.strip("/").split("/")
            try:
                idx = parts.index("kupione")
                order_id = parts[idx + 1]
            except (ValueError, IndexError) as e:
                logger.error(f"Incorect link path: {e}, link: {link}")
                continue

            result[i] = order_id

        return result

    @staticmethod
    def _extract_clean_text(soup: BeautifulSoup) -> str:
        # 1) Получаем текст с сохранением логической структуры
        text = soup.get_text(separator=" ")

        # 2) Финальная нормализация: убираем дубликаты переносов, но НЕ склеиваем строки
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'(\d+),\s+(\d{1,2})', r'\1,\2', text)
        text = text.strip()

        return text

    @staticmethod
    def _extract_main_text_block(text: str) -> str:
        start_marker = " od "
        end_marker = "Pozdrawiamy Allegro"
        exclude_text = "Powyżej znajdują się dane adresowe więcej niż 1 sprzedającego. Zadbaj o dane innych i nie przekazuj dalej tej wiadomości."

        start_idx = text.find(start_marker)
        end_idx = text.find(end_marker)

        if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
            return ""  # если маркеры не найдены или в неправильном порядке

        # +len(start_marker) чтобы не включать сам маркер в начало
        main_block = text[start_idx:end_idx].strip() # [start_idx:end_idx]
        main_block = main_block.replace(exclude_text, "").strip()
        return main_block
    
    @staticmethod
    def run(html) -> Dict[str, str | Dict[int, str]]:
        soup = HtmlCleaner._decode_and_normalization_html(html)
        orders_id = HtmlCleaner._extract_orders_id_from_link(soup)
        text = HtmlCleaner._extract_clean_text(soup)
        text_block = HtmlCleaner._extract_main_text_block(text)
        
        return {"text_block": text_block, "orders_id": orders_id}

# TODO: payment_exclude_text      : "Szczegóły spłaty Allegro Pay Business Co dalej? O zbliżającym się terminie spłaty przypomnimy Ci mailowo co najmniej 5 dni wcześniej. Jak spłacić Allegro Pay Business? Spłać swój zakup bezpiecznie i wygodnie w panelu Allegro Pay Business . Nie pobieramy żadnych opłat za spłaty."
# TODO: payment_link              : "Spłać zakup"
# TODO: payment_exclude_text      : "Możesz też zapłacić przelewem tradycyjnym . Pamiętaj, że bank może potrzebować kilku dni na rozliczenie takiego przelewu"
# TODO: payment_traditional_blank : {"Nazwa banku": str, "Numer konta": str, "Nazwa odbiorcy": str, "Adres odbiorcy" str, "Tytuł przelewu": str, "Kwota przelewu" str}
# TODO: recipient:invoice_company : {(Dane do faktury)"company_full_name": str, (ul.)"" Floriańska 6 02,03-707 Warszawa NIP: NIP: 1133067771"
# blocks: list[str]
class TextBlockSplitter:
    MARKERS = ["Płatność", "Dane odbiorcy przesyłki", "Dane sprzedając"]
    
    @staticmethod
    def _find_next_marker(text: str, marker: str):
        """
        Ищет marker в тексте:
        1) сначала — как отдельное слово (\bmarker\b),
        2) если не найдено — любое вхождение marker (учитывает склейку).
        Возвращает объект re.Match или None.
        Поиск не чувствителен к регистру.
        """
        # 1) поиск с границами слова
        m = re.search(r'\b' + re.escape(marker) + r'\b', text, flags=re.IGNORECASE)
        if m:
            return m
        # 2) второй шанс — любое вхождение (чтобы поймать склейку)
        return re.search(re.escape(marker), text, flags=re.IGNORECASE)

    @staticmethod
    def split_other(text: str) -> list[str]:
        blocks: list[str] = []
        start_idx = 0
        text_len = len(text)

        for marker in TextBlockSplitter.MARKERS:
            # ищем маркер в оставшейся части текста
            sub = text[start_idx:]
            if not sub:
                break

            m = TextBlockSplitter._find_next_marker(sub, marker)
            if m:
                # m.start() даёт индекс внутри sub, приводим к общему
                end = start_idx + m.start()
                block = text[start_idx:end].strip()
                blocks.append(block)
                logger.debug(f"[block] {block}")
                # сдвигаем курсор на начало найденного маркера,
                # чтобы следующий маркер искался уже после него
                start_idx = end
            else:
                # маркер не найден — прерываем цикл и добавим остаток позже
                break

        # добавляем оставшийся кусок текста
        block = text[start_idx:].strip()
        blocks.append(block)
        logger.debug(f"[block] {block}")
        return blocks

    @staticmethod
    def split_abp(text: str) -> list[str]:
        blocks = []
        start_idx = 0

        for marker in TextBlockSplitter.MARKERS_ABP:
            m = re.search(r'\b' + re.escape(marker) + r'\b', text[start_idx:], flags=re.IGNORECASE)
            if m:
                end = start_idx + m.start()
                blocks.append(text[start_idx:end].strip())
                start_idx = end
        blocks.append(text[start_idx:].strip())

        return blocks

# List[OrderItemData]
class OffersParser:

    @staticmethod
    def parse(input_block: str, orders_id: Dict[int, str]) -> List[OrderItemData]:
        """
        Поддержка:
        • Один продавец
        • Много продавцов: каждый начинается с "od <seller_id>"
        """
        text = input_block.strip()

        # Все подблоки вида: "od SELLER ... (до следующего od)"
        seller_blocks = []
        pattern = re.compile(r'\bod (\S+)', re.IGNORECASE)
        matches = list(pattern.finditer(text))

        if not matches:
            return []

        for i, m in enumerate(matches):
            seller_id = m.group(1)
            allegro_order_id = orders_id[i]
            start = m.end()

            if i + 1 < len(matches):
                end = matches[i + 1].start()
            else:
                end = len(text)

            block_text = text[start:end].strip()
            seller_blocks.append((seller_id, allegro_order_id, block_text))

        items: List[OrderItemData] = []

        # -------------------------------------------
        # Обработка каждого продавца
        # -------------------------------------------
        for seller_id, allegro_order_id, block_text in seller_blocks:

            # 1) Вырезаем блок доставки (он общий для всех товаров под одним продавцом)
            delivery_raw = DeliveryBlockParser.extract_block(block_text)
            delivery_info = DeliveryBlockParser.parse(delivery_raw)

            # 2) Удаляем блок доставки из текста, чтобы товары не "склеивались" с ним
            block_without_delivery = re.sub(
                r'Metoda dostawy\s*.*?Przejdź do Szczegółów zakupu',
                '',
                block_text,
                flags=re.DOTALL
            )

            # 3) Находим товары
            item_pattern = re.compile(
                r'([A-ZĄĆĘŁŃÓŚŹŻ].+?)\s+\((\d+)\)\s+([\d\s,]+) zł(?:\s+(\d+)\s*x\s*([\d\s,]+) zł)?',
                re.DOTALL
            )

            for m in item_pattern.finditer(block_without_delivery):
                raw_name = m.group(1).strip()
                item_id = m.group(2)
                sum_price = float(m.group(3).replace(" ", "").replace(",", "."))

                qty = int(m.group(4)) if m.group(4) else 1
                price_each = (
                    float(m.group(5).replace(" ", "").replace(",", "."))
                    if m.group(5) else sum_price
                )

                item = OrderItemData(
                    item_name=raw_name,
                    item_id=item_id,
                    item_quantity=qty,
                    item_price=price_each,
                    seller_id=seller_id,
                    allegro_order_id=allegro_order_id,
                    **delivery_info
                )

                items.append(item)

        return items

# {"delivery_id": str, "delivery_address": str, "delivery_date": str}
class DeliveryBlockParser:
    @staticmethod
    def extract_block(text: str) -> Optional[str]:
        """
        Вырезает фрагмент от 'Metoda dostawy' до 'Przejdź do Szczegółów zakupu'.
        """
        m = re.search(
            r'Metoda dostawy\s*(.*?)\s*Przejdź do Szczegółów zakupu',
            text,
            re.DOTALL
        )
        return m.group(1) if m else None

    @staticmethod
    def parse(delivery_text: str) -> dict:
        if not delivery_text:
            return {}

        t = " ".join(delivery_text.split())

        # ID доставки = первая часть до запятой
        m_id = re.match(r'([^,]+)', t)
        delivery_id = m_id.group(1).strip() if m_id else None

        # Улица + номер + необязательная часть "/ budowa"
        m_addr = re.search(
            r'([A-ZĄĆĘŁŃÓŚŹŻa-ząćęłńóśźż \.-]+?\d+[A-Za-z]?(?:\s*/\s*[A-Za-z0-9 ]+)?)',
            t
        )

        delivery_address = m_addr.group(1).strip() if m_addr else None


        # Дата (если есть)
        m_date = re.search(r'Przewidywany czas dostawy\s*(.+)', t)
        delivery_date = m_date.group(1).strip() if m_date else None

        delivery_data = {
            "delivery_id": delivery_id,
            "delivery_address": delivery_address,
            "delivery_date": delivery_date
        }

        return delivery_data

#  {'payment_summ': float, 'sale_date': iso, 'sale_month': str, 'number_month': int, 'payment_method': str, 'payment_option': int, 'cost_postponement': float, 'total_payment_summ': float, 'payment_term': iso, 'allegro_payment_id': str}
class PaymentBlockParser:
    PL_MONTH_MAP = {
        "stycznia": "01",
        "lutego": "02",
        "marca": "03",
        "kwietnia": "04",
        "maja": "05",
        "czerwca": "06",
        "lipca": "07",
        "sierpnia": "08",
        "września": "09",
        "października": "10",
        "listopada": "11",
        "grudnia": "12"
    }

    PL_MONTH_NOMINATIVE = {
        "stycznia": "styczeń",
        "lutego": "luty",
        "marca": "marzec",
        "kwietnia": "kwiecień",
        "maja": "maj",
        "czerwca": "czerwiec",
        "lipca": "lipiec",
        "sierpnia": "sierpień",
        "września": "wrzesień",
        "października": "październik",
        "listopada": "listopad",
        "grudnia": "grudzień"
    }

    @staticmethod
    def parse(text: str) -> dict:
        out = {}

        # ------------------ Płatność ------------------
        m = re.search(r'Płatność\s*([\d\s,.]+)zł', text)
        if m:
            out["payment_summ"] = float(m.group(1).replace(" ", "").replace(",", "."))

        # ------------------ Data Płatności ------------------
        m = re.search(r'przekazana\s*(\d{1,2}) (\w+) (\d{4}),\s*(\d{1,2}:\d{2})', text)
        if m:
            day, month_pl, year, time = m.groups()
            month = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
            month_nom = PaymentBlockParser.PL_MONTH_NOMINATIVE.get(month_pl.lower())
            iso = f"{year}-{month}-{int(day):02d}T{time}:00Z"
            out["sale_date"] = iso
            out["sale_month"] = month_nom.capitalize()
            out["number_month"] = month

        # ------------------ Metoda płatności ------------------
        # ищем ключевые слова в тексте
        if re.search(r'Metoda płatności Allegro Pay Business', text):
            out["payment_method"] = "Allegro Pay Business"
        elif m := re.search(r'Metoda płatności\s*([^N]+)Numer płatności', text):
            out["payment_method"] = m.group(1).strip()
        else:
            out["payment_method"] = "Others"

        # ------------------ Opcja spłaty ------------------
        m = re.search(r'Opcja spłaty Płatność\s*([^N]+)dni później', text)
        if m:
            out["payment_option"] = int(m.group(1))
        # ------------------ Koszt odroczenia ------------------
        m = re.search(r'Koszt odroczenia\s*([\d\s,.]+)zł', text)
        if m:
            out["cost_postponement"] = float(m.group(1).replace(" ", "").replace(",", "."))
        # ------------------ Całkowita kwota spłaty ------------------
        m = re.search(r'Całkowita kwota spłaty\s*([\d\s,.]+)zł', text)
        if m:
            out["total_payment_summ"] = float(m.group(1).replace(" ", "").replace(",", "."))
        # ------------------ Termin spłaty ------------------
        m = re.search(r'Termin spłaty\s*(\d{1,2}) (\w+) (\d{4})', text)
        if m:
            day, month_pl, year = m.groups()
            mm = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
            out["payment_term"] = f"{year}-{mm}-{int(day):02d}T00:00:00Z"

        # ------------------ Numer płatności ------------------
        m = re.search(r'Numer płatności\s*([\w-]+)', text)
        if m:
            out["allegro_payment_id"] = m.group(1)

        return out

# {"worker": str, "project_address": str, "project_name": str, "invoice_company": str}
class RecipientBlockParser:
    INVESTMENTS_SBL = {
        "ALSTAL": "Unii Lubelskiej 6 / budowa, 61-249 Poznań",
        "Arkop": None,
        "Atal": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
        "Biuro": "Rysia 1a / 102,53-656 Wrocław",
        "Biuro": "Białowieska, 101,63, 54-234 Wroclaw",
        "Biuro": "Stodolna 2 / 7,54-104 Wrocław",
        "Chemabudowa": "Odolanowska 61 / Budowa, 51-219 Wrocław",
        "DomConstruction": "Braci Gierymskich 156 / Budowa, 51-640 Wrocław",
        "EBF": "Wieruszowska 10 / Budowa, 60-166 Poznań",
        "Lewante": "Strachowicka 15 / Budowa, 54-512 Wrocław",
        "Murapol": None,
        "Sagaris": "Ernesta Maya 11 / budowa, 54-115 Wrocław",
        "Spravia": None
    }

    COMPANY_VARIANTS = [
        "Sp. z.o.o.", "SBL Group Sp. z o.o.", "SBL Group Sp. z o.o", "SBL Group", "Sp. z.o.o."
    ]

    @staticmethod
    def parse(text: str) -> Dict:
        out = {}

        # ------------------ Dane odbiorcy przesyłki
        m = re.search(r'Dane odbiorcy przesyłki\s+([A-Z][a-zA-Z]+ [A-Z][a-zA-Z]+)', text)
        if m:
            out["worker"] = m.group(1)

            # Адрес получателя
            m2 = re.search(rf'{out["worker"]}\s+(.+?)\s*(?:Dane do faktury|\+\d{{9,}})', text)
            if m2:
                addr = m2.group(1).strip()
                for c in RecipientBlockParser.COMPANY_VARIANTS:
                    if addr.startswith(c):
                        addr = addr[len(c):].strip()
                        break
                out["project_address"] = addr
                for project_name, project_addr in RecipientBlockParser.INVESTMENTS_SBL.items():
                    if project_addr and project_addr.lower() == addr.lower():
                        out["project_name"] = project_name
                        break

        # Телефон получателя
        m = re.search(r'(\+48)\D?(\d{3})\D?(\d{3})\D?(\d{3})', text)
        if m:
            prefix, *nums = m.groups()
            out["worker_phone"] = prefix + " " + " ".join(nums)

        # ------------------ Dane do faktury
        m = re.search(r'Dane do faktury\s+(.+)', text)
        if m:
            out["invoice_company"] = m.group(1).strip()

        return out

# [{'seller_id': str, 'seller_phone': str, 'seller_email': str}]
class SellersBlockParser:

    @staticmethod
    def parse(text: str) -> List[Dict]:

        sellers = []
        seller_blocks = re.findall(
            r'(?:Dane sprzedającego|Dane sprzedających)\s+(.+?)(?=(?:Dane sprzedającego|Dane sprzedających|$))',
            text
        )

        for block in seller_blocks:
            block = block.strip()
            if not block:
                continue

            # разделяем на отдельных продавцов по email
            individual_blocks = re.findall(r'(.+?@allegromail\.pl)', block)
            if individual_blocks:
                start = 0
                for email_full in individual_blocks:
                    # получаем кусок текста до этого email
                    idx = block.find(email_full, start)
                    seller_text = block[start:idx + len(email_full)].strip()
                    start = idx + len(email_full)

                    # seller_id — первое слово блока
                    seller_id = seller_text.split()[0]

                    # ищем телефон внутри блока
                    m_phone = re.search(r'(\+48)\D?(\d{3})\D?(\d{3})\D?(\d{3})', seller_text)
                    if m_phone:
                        prefix, *nums = m_phone.groups()
                        seller_phone = prefix + " " + " ".join(nums)
                    else:
                        seller_phone = None

                    # email — берём точно
                    m_email = re.search(r'([\w\.-]+@allegromail\.pl)', seller_text)
                    seller_email = m_email.group(1) if m_email else None

                    sellers.append({
                        "seller_id": seller_id,
                        "seller_phone": seller_phone,
                        "seller_email": seller_email
                    })

        return sellers

class AllegroParser:

    @staticmethod
    def _parse_common(clean: str, blocks: list, expected: int = 4) -> Dict[str, bool | List[str]]:
        """
        Универсальный обработчик:
        - проверяет количество блоков
        - логирует отклонение
        - возвращает унифицированный ответ
        """

        if len(blocks) != expected:
            logger.debug(f"[HtmlCleaner] {clean}")
            for i, block in enumerate(blocks, 1):
                logger.debug(f"[TextBlockSplitter][Block_{i}] {block}")

            # TODO: Как использовать для доп. обработки
            return {
                "error": True,
                "error_type": "wrong_block_count",
                "expected": expected,
                "got": len(blocks),
                "raw": clean,
                "parsed": None,
            }

        return {"error": False, "parsed": blocks}

    @staticmethod
    def parse(html: str) -> Dict:
        clean = HtmlCleaner.run(html)
        blocks = TextBlockSplitter.split_other(clean.get("text_block"))
        check = AllegroParser._parse_common(clean, blocks)

        #TODO: нормализовать
        if check["error"]:
            return check

        block1, block2, block3, block4 = check["parsed"]

        return {
            "error": False,
            "order_items": OffersParser.parse(block1, clean.get("orders_id")),
            "payment": PaymentBlockParser.parse(block2),
            "recipient": RecipientBlockParser.parse(block3),
            "sellers": SellersBlockParser.parse(block4),
        }

@dataclass
class AllegroReportBuilder:
    allegro_order_items: List[OrderItemData] = None
    allegro_orders: List[OrderData] = None

    def __post_init__(self):
        self.allegro_order_items = []
        self.allegro_orders = []

    def build_from_messages(self, messages_list: List[Message]) -> List[OrderData]:
        for msg in messages_list:
            body_content = msg.body.content
            if not body_content:
                logger.error(f"[Messages] No body content: {msg.message_id}")
                continue

            order_data_dict = AllegroParser.parse(body_content)

            logger.debug(f"[OTR]: {order_data_dict.get("order_items")}")
            logger.debug(f"[OTR]: {order_data_dict.get("payment")}")
            logger.debug(f"[OTR]: {order_data_dict.get("recipient")}")
            logger.debug(f"[OTR]: {order_data_dict.get("sellers")}")

            if order_data_dict.get("error"):
                logger.error(
                    f"Parse error for message {msg.message_id}: "
                    f"type={order_data_dict.get('error_type')} "
                    f"expected={order_data_dict.get('expected')} "
                    f"got={order_data_dict.get('got')}"
                )
                # можно продолжить, можно накопить ошибки
                continue

            # Формируем OrderData
            recipient = order_data_dict.get("recipient", {})
            payment = order_data_dict.get("payment", {})

            order_info = OrderData(
                message_id=msg.message_id,
                sale_date=payment.get("sale_date"),
                sale_month=payment.get("sale_month"),
                payment_method=payment.get("payment_method"),
                number_month=payment.get("number_month"),
                payment_summ=payment.get("payment_summ"),
                payment_term=payment.get("payment_term", payment.get("sale_date")),
                allegro_payment_id=payment.get("allegro_payment_id"),
                # allegro_order_id=order.get("allegro_order_id"),
                worker=recipient.get("worker"),
                project_address=recipient.get("project_address"),
                project_name=recipient.get("project_name"),
                worker_phone=recipient.get("worker_phone"),
                # seller_id=recipient.get("sellers").get("seller_id"),
                # seller_count=len(recipient.get("sellers", [])) if "sellers" in recipient else 1,
                has_invoice=False
            )
            self.allegro_orders.append(order_info)
            # break

        return self.allegro_orders

