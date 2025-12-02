from dataclasses import asdict
from typing import List
from html import unescape
import re
from app.logs.logger import logger

from bs4 import BeautifulSoup

from app.models import OrderData, OrderItemData



class HtmlCleaner:
    @staticmethod
    def extract_clean_text1(html: str) -> str:
        soup = BeautifulSoup(html, 'html.parser')
        text = " ".join(soup.get_text().split())

        # ---------------------------
        # Исправление слитого текста
        # ---------------------------
        # Вставляем пробел между:
        # 1) строчными буквами и Заглавной → "PozdrawiamyAllegro" → "Pozdrawiamy Allegro"
        # 2) доменом и словом → "allegromail.plPozdrawiamy" → "allegromail.pl Pozdrawiamy"
        # 3) двумя склеенными словами без пробела
        text = re.sub(r'([a-ząćęłńóśźż])([A-ZĄĆĘŁŃÓŚŹŻ])', r'\1 \2', text)
        text = re.sub(r'(\.[a-z]{2,})([A-ZĄĆĘŁŃÓŚŹŻ])', r'\1 \2', text)
        text = re.sub(r'([a-zA-Z])([A-Z][a-z])', r'\1 \2', text)

        # ---------------------------
        # Основной блок извлечения
        # ---------------------------
        pattern = r'(?si)(?<=\bz dnia\b).*?(?=\bPozdrawiamy Allegro\b)'
        m = re.search(pattern, text, flags=re.IGNORECASE)

        return m.group(0).strip() if m else ""

    @staticmethod
    def _extract_clean_text(html: str) -> str:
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

        soup = BeautifulSoup(html, 'html.parser')

        # 3) Получаем текст с сохранением логической структуры
        text = soup.get_text(separator=" ")

        # 4) Финальная нормализация: убираем дубликаты переносов, но НЕ склеиваем строки
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'(\d+),\s+(\d{1,2})', r'\1,\2', text)
        text = text.strip()

        return text

    @staticmethod
    def _extract_main_block(text: str) -> str:
        start_marker = "z dnia"
        end_marker = "Pozdrawiamy Allegro"
        exclude_text = "Powyżej znajdują się dane adresowe więcej niż 1 sprzedającego. Zadbaj o dane innych i nie przekazuj dalej tej wiadomości."

        start_idx = text.find(start_marker)
        end_idx = text.find(end_marker)

        if start_idx == -1 or end_idx == -1 or end_idx <= start_idx:
            return ""  # если маркеры не найдены или в неправильном порядке

        # +len(start_marker) чтобы не включать сам маркер в начало
        main_block = text[start_idx + len(start_marker):end_idx].strip()
        main_block = main_block.replace(exclude_text, "").strip()

        return main_block
    
    @staticmethod
    def run(html):
        text = HtmlCleaner._extract_clean_text(html)
        main_block = HtmlCleaner._extract_main_block(text)
        logger.debug(main_block)
        return main_block


class TextBlockSplitter:
    MARKERS = ["od", "Płatność", "Dane"]
    MARKERS_ABP = ["od", "Płatność", "Jak", "Dane"]
    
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
                blocks.append(text[start_idx:end].strip())
                # сдвигаем курсор на начало найденного маркера,
                # чтобы следующий маркер искался уже после него
                start_idx = end
            else:
                # маркер не найден — прерываем цикл и добавим остаток позже
                break

        # добавляем оставшийся кусок текста
        blocks.append(text[start_idx:].strip())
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


class SaleBlockParser:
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
        m = re.search(r'(\d{1,2}) (\w+) (\d{4}), (\d{1,2}:\d{2})', text)
        if not m:
            return {}

        day, month_pl, year, time = m.groups()
        month = SaleBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
        month_nom = SaleBlockParser.PL_MONTH_NOMINATIVE.get(month_pl.lower())
        iso = f"{year}-{month}-{int(day):02d}T{time}:00Z"

        return {"sale_date": iso, "sale_month": month_nom.capitalize()}


class PaymentBlockParser:
    PL_MONTH_MAP = SaleBlockParser.PL_MONTH_MAP

    @staticmethod
    def _antiglue(text: str) -> str:
        # -------------------
        # 1. Исправление слипшихся слов
        # -------------------
        # строчные → заглавные: "CzekaszNaPrzesyłkę" -> "Czekasz Na Przesyłkę"
        text = re.sub(r'([a-ząćęłńóśźż])([A-ZĄĆĘŁŃÓŚŹŻ])', r'\1 \2', text)
        # после домена вставляем пробел: "allegromail.plPozdrawiamy" -> "allegromail.pl Pozdrawiamy"
        text = re.sub(r'(\.[a-z]{2,})([A-ZĄĆĘŁŃÓŚŹŻ])', r'\1 \2', text)

        # -------------------
        # 2. Вставка пробела перед ключевыми словами/фразами
        # -------------------
        keywords = [
            "Płatność 30 dni później",
            "Płatność",
            "Termin spłaty",
            "Numer płatności",
            "Koszt odroczenia",
            "Całkowita kwota spłaty",
            "Metoda płatności",
            "Opcja spłaty",
            "Szczegóły spłaty"
        ]
        for kw in keywords:
            # если ключевое слово слиплось с предыдущим текстом, вставляем пробел
            text = re.sub(rf'(?<!\s)(?={re.escape(kw)})', ' ', text)

        # -------------------
        # 3. Исправление слипшихся чисел после валюты
        # -------------------
        text = re.sub(r'(?<=zł)(?=\d)', ' ', text)

        # -------------------
        # 4. Очистка лишних пробелов
        # -------------------
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    @staticmethod
    def parse(text: str) -> dict:
        out = {}

        # нормализация текста
        text = PaymentBlockParser._antiglue(text)

        # ------------------ Парсинг суммы ------------------
        # ищем ключевые слова и цифры, даже если слито
        m = re.search(r'(?:Płatność|Całkowita kwota spłaty)\s*([\d\s,.]+)zł', text)
        if not m:
            # полностью слитая строка
            m = re.search(r'(?:Płatność|Całkowita kwota spłaty)([\d\s,.]+)zł', text)
        if m:
            # убираем лишние пробелы внутри числа и меняем запятую на точку
            out["payment_summ"] = float(m.group(1).replace(" ", "").replace(",", "."))

        # ------------------ Термин сплаты ------------------
        m = re.search(r'Termin spłaty\s*(\d{1,2} \w+ \d{4})', text)
        if not m:
            # слипшийся вариант
            m = re.search(r'Termin spłaty(\d{1,2}\w+\d{4})', text)
            if m:
                s = m.group(1)
                # вставляем пробелы между числом, месяцем и годом
                s = re.sub(r'(\d{1,2})([a-zA-Ząćęłńóśźż]+)(\d{4})', r'\1 \2 \3', s)
                m = re.match(r'(\d{1,2}) (\w+) (\d{4})', s)
                if m:
                    d, month_pl, y = m.groups()
                    mm = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
                    out["payment_term"] = f"{y}-{mm}-{int(d):02d}T00:00:00Z"
        else:
            d, month_pl, y = re.match(r'(\d{1,2}) (\w+) (\d{4})', m.group(1)).groups()
            mm = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
            out["payment_term"] = f"{y}-{mm}-{int(d):02d}T00:00:00Z"

        # ------------------ ID платежа ------------------
        m = re.search(r'Numer płatności\s*([\w-]+)', text)
        if not m:
            m = re.search(r'Numer płatności([\w-]+)', text)
        if m:
            out["allegro_payment_id"] = m.group(1)

        # ------------------ Метод оплаты ------------------
        # Если есть payment_term → это Allegro Pay Business
        # if "payment_term" in out:
        #     out["payment_method"] = "Allegro Pay Business"
        # else:
        #     out["payment_method"] = "Others"

        return out


class OrderBlockParser:
    @staticmethod
    def parse(text: str) -> dict:
        # \s* — любой пробел, включая отсутствие
        m = re.search(r'Tytuł przelewu\s*([\w-]+)', text)
        return {
            "allegro_order_id": m.group(1).replace("Kwota", ""),
            "allegro_order_link": f"https://allegro.pl/moje-allegro/zakupy/kupione/{m.group(1).replace("Kwota", "")}"
        } if m else {}


class RecipientBlockParser:
    INVESTMENTS_SBL = {
        "ALSTAL": "Unii Lubelskiej 6 / budowa, 61-249 Poznań",
        "Arkop": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
        "Atal": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
        "Biuro": "Rysia 1a / 102, 53-656 Wrocław",
        "Biuro": "Białowieska, 101, 63, 54-234 Wroclaw",
        "Biuro": "Stodolna 2 / 7, 54-104 Wrocław",
        "Chemabudowa": "Odolanowska 61 / Budowa, 51-219 Wrocław",
        "DomConstruction": "Braci Gierymskich 156 / Budowa, 51-640 Wrocław",
        "EBF": "Wieruszowska 10 / Budowa, 60-166 Poznań",
        "Lewante": "Strachowicka 15 / Budowa, 54-512 Wrocław",
        "Murapol": None,
        "Sagaris": "Ernesta Maya 11 / budowa, 54-115 Wrocław",
        "Spravia": None
    }

    COMPANY_VARIANTS = [
        "SBL Group Sp. z o.o.", "SBL Group Sp. z o.o", "SBL Group", "Sp. z.o.o.", "Sp. z.o.o."
    ]

    @staticmethod
    def parse(text: str) -> dict:
        out = {}

        m = re.search(r'Dane odbiorcy przesyłki\s+([A-Z][a-zA-Z]+ [A-Z][a-zA-Z]+)', text)
        if m:
            worker = m.group(1)
            out["worker"] = worker

            m2 = re.search(rf'{worker}\s+(.+?)\s*(?:Dane do faktury|\+\d{{9,}})', text)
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

        m = re.search(r'\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', text)
        if m:
            out["worker_phone"] = " ".join(m.groups())

        m = re.search(r'Dane sprzedającego\s+([A-Za-z0-9\-]+)', text)
        if m:
            out["seller_id"] = m.group(1)
            out["seller_link"] = f"https://allegro.pl/uzytkownik/{m.group(1)}"

        m = re.search(r'Dane sprzedającego.*?\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', text, re.DOTALL)
        if m:
            out["seller_phone"] = " ".join(m.groups())

        m = re.search(r'([\w\.-]+@[\w\.-]+)', text)
        if m:
            out["seller_email"] = m.group(1)

        return out


class DeliveryBlockParser:
    @staticmethod
    def parse(offer_block: str) -> dict:
        """
        Извлекает информацию о доставке из блока оффера.
        Возвращает словарь:
        {
            "delivery_id": "Allegro One Box",
            "delivery_address": "Canaletta 4",
            "delivery_date": "sob. 8 mar. w punkcie"
        }
        """
        m = re.search(r'Metoda dostawy\s*(.*?)\s*Przejdź do Szczegółów zakupu', offer_block, re.DOTALL)
        if not m:
            return {}

        delivery_text = " ".join(m.group(1).split())

        if delivery_text.startswith("Kurier,"):
            # delivery_id — первая часть "Kurier, DPD"
            delivery_id_match = re.match(r'(Kurier, [^,]+)', delivery_text)
            delivery_id = delivery_id_match.group(1) if delivery_id_match else "Kurier"

            # delivery_address — всё после delivery_id до первой цифры включительно
            addr_match = re.search(rf'{re.escape(delivery_id)},?\s*(.*?\d+)', delivery_text)
            delivery_address = addr_match.group(1).strip() if addr_match else None

        else:
            delivery_id_match = re.match(r'([^,]+)', delivery_text)
            delivery_address_match = re.search(r',\s*([^0-9]+[0-9]*)', delivery_text)
            delivery_address = delivery_address_match.group(1).strip() if delivery_address_match else None
        delivery_id = delivery_id_match.group(1).strip() if delivery_id_match else None

        delivery_date_match = re.search(r'Przewidywany czas dostawy\s*(.*)', delivery_text)
        delivery_date = delivery_date_match.group(1).strip() if delivery_date_match else None

        return {
            "delivery_id": delivery_id,
            "delivery_address": delivery_address,
            "delivery_date": delivery_date
        }


class OfferAllegroPayBusinessBlockParser:

    @staticmethod
    def parse(offer_block: str) -> List[OrderItemData]:
        # Продавец — всегда одно слово после "od "
        seller_match = re.match(r'od (\S+)', offer_block)
        seller_id = seller_match.group(1) if seller_match else None

        items: List[OrderItemData] = []

        # Находим все товары: название + (ID) + сумма + (опционально item_quantity × item_price)
        item_pattern = re.compile(
            r'([A-Z].+?)\s+\((\d+)\)\s+([\d\s,]+) zł(?: (\d+) × ([\d\s,]+) zł)?'
        )

        delivery_info = DeliveryBlockParser.parse(offer_block)

        for m in item_pattern.finditer(offer_block):
            item_name = m.group(1).strip()
            item_id = m.group(2)
            sum_price = float(m.group(3).replace(" ", "").replace(",", "."))
            item_quantity = int(m.group(4)) if m.group(4) else 1
            item_price = float(m.group(5).replace(" ", "").replace(",", ".")) if m.group(5) else sum_price

            item = OrderItemData(
                item_name=item_name,
                item_id=item_id,
                item_quantity=item_quantity,
                item_price=item_price,
                # sum=sum_price,
                seller_id=seller_id,
                **delivery_info,
            )

            # Можно сразу формировать ссылку на товар
            item.item_link = f"https://allegro.pl/oferta/{item_id}"

            items.append(item)
            
        return items




class ReportBuilder:
    @staticmethod
    def build_allegro_order(*dicts) -> OrderData:
        merged = {}
        for d in dicts:
            merged.update(d)

        return OrderData(**merged)
    
    @staticmethod
    def build_allegro_order_items(items: list[OrderItemData], order_dict: dict) -> list[OrderItemData]:
        order_id = order_dict.get("allegro_order_id", "")
        for item in items:
            item.allegro_order_id = order_id
        return items

    @staticmethod
    def order_as_dict(order: OrderData) -> dict:
        return asdict(order)
    
    @staticmethod
    def order_items_as_list_dict(order_items: List[OrderItemData]) -> list[dict]:
        return [asdict(item) for item in order_items]



class AllegroPayBusinessOrderParser:

    @staticmethod
    def parse_abp(html: str) -> tuple[OrderData, list[OrderItemData]]:
        clean = HtmlCleaner.run(html)
        blocks = TextBlockSplitter.split_abp(clean)

        # TODO: добавить проверку на устойчивость
        if not len(blocks) == 5:
            logger.debug(f"HtmlCleaner: {clean}")
            for block in blocks:
                logger.debug(f"TextBlockSplitter: {block}")
            return None, None, html
            

        block1, block2, block3, block4, block5 = blocks

        sale = SaleBlockParser.parse(block1)
        order_items = OfferAllegroPayBusinessBlockParser.parse(block2)
        payment = PaymentBlockParser.parse(block3)
        order = OrderBlockParser.parse(block4)
        recipient = RecipientBlockParser.parse(block5)
        logger.debug(block1)
        logger.debug(sale)
        logger.debug(order_items)
        logger.debug(payment)
        logger.debug(order)
        logger.debug(recipient)
        logger.debug("-----")

        # allegro_order = ReportBuilder.build_allegro_order(sale, payment, order, recipient)
        # allegro_order_items = ReportBuilder.build_allegro_order_items(order_items, order)

        # return allegro_order, allegro_order_items, None
        return {}

    @staticmethod
    def parse_other(html: str) -> tuple[OrderData, list[OrderItemData]]:
        clean = HtmlCleaner.run(html)
        blocks = TextBlockSplitter.split_other(clean)

        # TODO: добавить проверку на устойчивость
        # if not len(blocks) == 4:
        #     logger.debug(f"HtmlCleaner: {clean}")
        #     for block in blocks:
        #         logger.debug(f"TextBlockSplitter: {block}")
        #     return None, None, html

        # block1, block2, block3, block4 = blocks

        # sale = SaleBlockParser.parse(block1)
        # payment = PaymentBlockParser.parse(block3)

        # logger.debug(f"payment: {payment}\n{block3}")


        return {}
