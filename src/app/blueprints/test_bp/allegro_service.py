import re
from typing import Dict, List, Optional, Match
from html import unescape
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from app.models import field, dataclass
from app.entities import MessageEntity, OrderItemEntity, DeliveryEntity, SellerEntity, PaymentEntity, ProjectEntity, OrderEntity, WorkerEntity
from logger.logger import logger


@dataclass
class AllegroOrderContentResult:
    """
    Промежуточный класс
    """
    payment_content: str
    payment_link: Optional[str] = None
    orders_id: List[str] = field(default_factory=list)

@dataclass
class ReMapperOrderResult:
    """
    Промежуточный класс
    """
    orders_items: List[OrderItemEntity] = field(default_factory=list)
    deliveries: List[DeliveryEntity] = field(default_factory=list)
    sellers: List[SellerEntity] = field(default_factory=list)


# TODO: _extract_payment_link: "Spłać zakup"
# AllegroOrderContentResult
class OrderHtmlCleaner:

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
    def _extract_orders_id_from_link(soup: BeautifulSoup) -> List[str]:
        result: list = []

        orders_link = [link.attrs.get("href") for link in soup.find_all("a") if link.text.strip() == "Przejdź do Szczegółów zakupu"]

        for link in orders_link:
            parsed = urlparse(link)
            parts = parsed.path.strip("/").split("/")
            try:
                idx = parts.index("kupione")
                order_id = parts[idx + 1]
            except (ValueError, IndexError) as e:
                logger.error(f"Incorect link path: {e}, link: {link}")
                continue

            result.append(order_id)

        return result

    @staticmethod
    def _extract_payment_link(soup: BeautifulSoup) -> str:
        return [link.attrs.get("href") for link in soup.find_all("a") if link.text.strip() == "Spłać zakup"]
        # pass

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
    def _extract_order_content(text: str) -> str:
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
    def parse_order_content(html: str) -> AllegroOrderContentResult:
        soup = OrderHtmlCleaner._decode_and_normalization_html(html)
        orders_id = OrderHtmlCleaner._extract_orders_id_from_link(soup)
        payment_link = OrderHtmlCleaner._extract_payment_link(soup)
        clean_text = OrderHtmlCleaner._extract_clean_text(soup)
        payment_content = OrderHtmlCleaner._extract_order_content(clean_text)
        
        return AllegroOrderContentResult(payment_content=payment_content, orders_id=orders_id, payment_link=payment_link)

# TODO: payment_exclude_text      : "Szczegóły spłaty Allegro Pay Business Co dalej? O zbliżającym się terminie spłaty przypomnimy Ci mailowo co najmniej 5 dni wcześniej. Jak spłacić Allegro Pay Business? Spłać swój zakup bezpiecznie i wygodnie w panelu Allegro Pay Business . Nie pobieramy żadnych opłat za spłaty."
# TODO: payment_exclude_text      : "Możesz też zapłacić przelewem tradycyjnym . Pamiętaj, że bank może potrzebować kilku dni na rozliczenie takiego przelewu"
# TODO: payment_traditional_blank : {"Nazwa banku": str, "Numer konta": str, "Nazwa odbiorcy": str, "Adres odbiorcy" str, "Tytuł przelewu": str, "Kwota przelewu" str}
# TODO: recipient:invoice_company : {(Dane do faktury)"company_full_name": str, (ul.)"company_address": str, "company_postal_code": str, "company_city": str, "company_NIP": str}
# blocks: List[str]
class OrderContentSplitter:
    MARKERS = ["Płatność", "Dane odbiorcy przesyłki", "Dane sprzedając"]
    
    @staticmethod
    def _find_next_marker(text: str, marker: str) -> Optional[Match[str]]:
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
    def split(text: str, markers: List[str] = MARKERS) -> List[str]:
        blocks: List[str] = []
        start_idx = 0
        text_len = len(text)

        for marker in markers:
            # ищем маркер в оставшейся части текста
            sub = text[start_idx:]
            if not sub:
                break

            m = OrderContentSplitter._find_next_marker(sub, marker)
            if m:
                # m.start() даёт индекс внутри sub, приводим к общему
                end = start_idx + m.start()
                block = text[start_idx:end].strip()
                blocks.append(block)
                # сдвигаем курсор на начало найденного маркера,
                # чтобы следующий маркер искался уже после него
                start_idx = end
            else:
                # маркер не найден — прерываем цикл и добавим остаток позже
                break

        # добавляем оставшийся кусок текста
        block = text[start_idx:].strip()
        blocks.append(block)
        return blocks

# TODO: проверить
# ReMapperOrderResult
class ReMapperOrder:

    @staticmethod
    def parse_orders(input_block: str, orders_id: Dict[int, str]) -> ReMapperOrderResult:
        """
        Поддержка:
        • Один продавец
        • Много продавцов: каждый начинается с "od <seller_id>"
        """
        orders_items: List[OrderItemEntity] = []
        deliveries: List[DeliveryEntity] = []
        sellers: List[SellerEntity] = []
        
        order_blocks = []
        
        text = input_block.strip()
        pattern = re.compile(r'\bod (\S+)', re.IGNORECASE)
        matches = list(pattern.finditer(text))

        # TODO: нормализовать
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

            delivery = DeliveryBlockParser.parse(block_text)
            delivery.order_id = allegro_order_id
            deliveries.append(delivery)

            seller = SellerEntity(seller_id=seller_id, order_id=allegro_order_id)
            sellers.append(seller)

            order_blocks.append((allegro_order_id, block_text))


        # -------------------------------------------
        # Обработка каждого продавца
        # -------------------------------------------
        for allegro_order_id, block_text in order_blocks:

            # 1) Вырезаем блок доставки (он общий для всех товаров под одним продавцом)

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
                item_name = m.group(1).strip()
                item_id = m.group(2)
                sum_price = float(m.group(3).replace(" ", "").replace(",", "."))

                qty = int(m.group(4)) if m.group(4) else 1
                price_each = (
                    float(m.group(5).replace(" ", "").replace(",", "."))
                    if m.group(5) else sum_price
                )

                item = OrderItemEntity(
                    item_id=item_id,
                    order_id=allegro_order_id,
                    item_name=item_name,
                    item_quantity=qty,
                    item_price=price_each,
                )

                orders_items.append(item)

        return ReMapperOrderResult(orders_items=orders_items, deliveries=deliveries, sellers=sellers)

# DeliveryEntity
class DeliveryBlockParser:

    @staticmethod
    def _extract_block(text: str) -> Optional[str]:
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
    def parse(input_block: str) -> DeliveryEntity:
        delivery_text = DeliveryBlockParser._extract_block(input_block)

        if not delivery_text:
            return DeliveryEntity()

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

        return DeliveryEntity(
            delivery_id=delivery_id,
            delivery_address=delivery_address,
            delivery_date=delivery_date
        )

# PaymentEntity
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
    def parse(text: str, payment_link: str, orders: List[OrderEntity]) -> PaymentEntity:
        out = {"payment_link": payment_link, "orders": orders}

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
            out["sale_month_int"] = month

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
            out["payment_delays"] = float(m.group(1).replace(" ", "").replace(",", "."))
        # ------------------ Całkowita kwota spłaty ------------------
        m = re.search(r'Całkowita kwota spłaty\s*([\d\s,.]+)zł', text)
        if m:
            out["payment_summ_with_delays"] = float(m.group(1).replace(" ", "").replace(",", "."))
        # ------------------ Termin spłaty ------------------
        m = re.search(r'Termin spłaty\s*(\d{1,2}) (\w+) (\d{4})', text)
        if m:
            day, month_pl, year = m.groups()
            mm = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
            out["payment_term"] = f"{year}-{mm}-{int(day):02d}T00:00:00Z"

        # ------------------ Numer płatności ------------------
        m = re.search(r'Numer płatności\s*([\w-]+)', text)
        if m:
            out["payment_id"] = m.group(1)

        result = PaymentEntity(**out)
        return result

# ProjectEntity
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
    def parse(text: str) -> ProjectEntity:
        worker = WorkerEntity()
        project = ProjectEntity()

        # ------------------ Dane odbiorcy przesyłki
        m = re.search(r'Dane odbiorcy przesyłki\s+([A-Z][a-zA-Z]+ [A-Z][a-zA-Z]+)', text)
        if m:
            worker.worker = m.group(1)

            # Адрес получателя
            m2 = re.search(rf'{worker.worker}\s+(.+?)\s*(?:Dane do faktury|\+\d{{9,}})', text)
            if m2:
                addr = m2.group(1).strip()
                for c in RecipientBlockParser.COMPANY_VARIANTS:
                    if addr.startswith(c):
                        addr = addr[len(c):].strip()
                        break
                project.project_address = addr
                for project_name, project_addr in RecipientBlockParser.INVESTMENTS_SBL.items():
                    if project_addr and project_addr.lower() == addr.lower():
                        project.project_name = project_name
                        project.project_id = project_name
                        break

        # Телефон получателя
        m = re.search(r'(\+48)\D?(\d{3})\D?(\d{3})\D?(\d{3})', text)
        if m:
            prefix, *nums = m.groups()
            worker.worker_phone = prefix + " " + " ".join(nums)

        # ------------------ Dane do faktury
        m = re.search(r'Dane do faktury\s+(.+)', text)
        if m:
            project.company_id = m.group(1).strip()

        project.workers = [worker]
        return project

# List[SellerEntity]
class SellersBlockParser:

    @staticmethod
    def parse(text: str, list_sellers: List[SellerEntity]) -> List[SellerEntity]:

        sellers: List[SellerEntity] = []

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

                    seller = {
                        "seller_id": seller_id,
                        "seller_phone": seller_phone,
                        "seller_email": seller_email
                    }
                    for s in list_sellers:
                        if s.seller_id != seller.get("seller_id"):
                            continue
                        s.seller_phone = seller.get("seller_phone")
                        s.seller_email = seller.get("seller_email")

        return sellers


class AllegroParser:

    # TODO: нормализовать
    # TODO: Как использовать для доп. обработки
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
    def _build_orders(
        orders_id: List[str],
        sellers: List[SellerEntity],
        deliveries: List[DeliveryEntity],
        # items_map: List[OrderItemEntity],
        payment_id: Optional[str],
        recipient: ProjectEntity
    ) -> List[OrderEntity]:

        orders: List[OrderEntity] = []

        # Индексация для быстрого доступа
        sellers_map     = {s.order_id: s for s in sellers}
        deliveries_map  = {d.order_id: d for d in deliveries}

        for oid in orders_id:

            seller    = sellers_map.get(oid)
            delivery  = deliveries_map.get(oid)

            if not seller or not delivery:
                # логировать проблему
                logger.warning(f"Missing seller or delivery for order_id={oid}")
                continue

            order = OrderEntity(
                seller=seller,
                delivery=delivery,
                order_id=oid,
                payment_id=payment_id,
                # items=items_map,
                recipient=recipient
            )

            orders.append(order)

        return orders

    @staticmethod
    def parse(html: str) -> Dict:
        payment_content = OrderHtmlCleaner.parse_order_content(html)
        blocks = OrderContentSplitter.split(payment_content.payment_content)

        check = AllegroParser._parse_common(payment_content.payment_content, blocks)
        if check["error"]:
            return check

        orders_block, payment_block, recipient_block, sellers_block = check["parsed"]

        re_map_result = ReMapperOrder.parse_orders(
            orders_block,
            payment_content.orders_id
        )
        
        items = re_map_result.orders_items

        payment = PaymentBlockParser.parse(
            text=payment_block,
            payment_link=payment_content.payment_link,
            orders=payment_content.orders_id,
        )

        SellersBlockParser.parse(sellers_block, list_sellers=re_map_result.sellers)
        recipient = RecipientBlockParser.parse(recipient_block)
        
        orders = AllegroParser._build_orders(
            orders_id=payment_content.orders_id,
            sellers=re_map_result.sellers,
            deliveries=re_map_result.deliveries,
            # items_map=items,
            payment_id=payment.payment_id,
            recipient=recipient
        )

        payment.project_id = recipient.project_id

        return {
            "error": False,
            "payment": payment,
            "orders": orders,
            "items": items
        }

@dataclass
class AllegroReportBuilder:
    allegro_order_items: List[OrderItemEntity] = field(default_factory=list)
    allegro_orders: List[OrderEntity] = field(default_factory=list)
    allegro_payments: List[PaymentEntity] = field(default_factory=list)

    def orders_asdict(self) -> Dict:
        orders_asdict: List = []

        for order in self.allegro_orders:
            order_asdict = {
                "delivery_address": order.delivery.delivery_address,
                "delivery_date": order.delivery.delivery_date,
                "delivery_id": order.delivery.delivery_id,

                "order_id": order.order_id,

                "payment_id": order.payment_id,

                "project_address": order.recipient.project_address,
                "project_name": order.recipient.project_name,
                "company_id": order.recipient.workers[0].company_id,

                "worker": order.recipient.workers[0].worker,
                "worker_phone": order.recipient.workers[0].worker_phone,

                "seller_email": order.seller.seller_email,
                "seller_id": order.seller.seller_id,
                "seller_phone": order.seller.seller_phone
            }
            orders_asdict.append(order_asdict)
        return orders_asdict

    def build_from_messages(self, messages_list: List[MessageEntity]) -> None:
        for msg in messages_list:
            body_content = msg.body.content
            if not body_content:
                logger.error(f"[Messages] No body content: {msg.message_id}")
                continue

            order_data_dict = AllegroParser.parse(body_content)

            if order_data_dict.get("error"):
                logger.error(
                    f"Parse error for message {msg.message_id}: "
                    f"type={order_data_dict.get('error_type')} "
                    f"expected={order_data_dict.get('expected')} "
                    f"got={order_data_dict.get('got')}"
                )
                # можно продолжить, можно накопить ошибки
                continue

            payment: PaymentEntity = order_data_dict.get("payment", {})
            payment.message_id = msg.message_id

            self.allegro_order_items.extend(order_data_dict.get("items", {}))
            self.allegro_orders.extend(order_data_dict.get("orders", {}))
            self.allegro_payments.append(payment)

        return None

