# AllegroOrderParser      <-- фасад, точка входа
#     ├── HtmlCleaner
#     ├── TextBlockSplitter
#     ├── BlockParsers
#     │      ├── SaleBlockParser
#     │      ├── PaymentBlockParser
#     │      ├── OrderBlockParser
#     │      └── RecipientBlockParser
#     └── OrderBuilder     <-- собирает final dataclass


from dataclasses import dataclass, asdict
from typing import Optional
import re
from app.logs.logger import log_methods, logger
from bs4 import BeautifulSoup

from app.logs.logger import log_methods


@dataclass
class OrderData:
    sale_date: Optional[str] = None
    sale_month: Optional[str] = None

    payment_summ: Optional[float] = None
    paymen_term: Optional[str] = None
    allegro_payment_id: Optional[str] = None

    allegro_order_id: Optional[str] = None

    worker: Optional[str] = None
    project_address: Optional[str] = None
    worker_phone: Optional[str] = None

    seller_id: Optional[str] = None
    seller_phone: Optional[str] = None
    seller_email: Optional[str] = None


class HtmlCleaner:
    @staticmethod
    def extract_clean_text(html: str) -> str:
        soup = BeautifulSoup(html, 'html.parser')
        text = " ".join(soup.get_text().split())
        pattern = r'(?si)(?<=\bz dnia\b).*?(?=\bPozdrawiamy Allegro\b)'
        m = re.search(pattern, text, flags=re.IGNORECASE)
        return m.group(0).strip() if m else ""


class TextBlockSplitter:
    MARKERS = ["od", "Płatność", "Jak", "Dane"]

    @staticmethod
    def split(text: str) -> list[str]:
        blocks = []
        start_idx = 0

        for marker in TextBlockSplitter.MARKERS:
            m = re.search(r'\b' + re.escape(marker) + r'\b', text[start_idx:], flags=re.IGNORECASE)
            if m:
                end = start_idx + m.start()
                blocks.append(text[start_idx:end].strip())
                start_idx = end
        blocks.append(text[start_idx:].strip())

        return blocks


class SaleBlockParser:
    PL_MONTH_MAP = {
        "stycznia": "01", "lutego": "02", "marca": "03", "kwietnia": "04",
        "maja": "05", "czerwca": "06", "lipca": "07", "sierpnia": "08",
        "września": "09", "października": "10", "listopada": "11", "grudnia": "12"
    }

    @staticmethod
    def parse(text: str) -> dict:
        m = re.search(r'(\d{1,2}) (\w+) (\d{4}), (\d{1,2}:\d{2})', text)
        if not m:
            return {}

        day, month_pl, year, time = m.groups()
        month = SaleBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
        iso = f"{year}-{month}-{int(day):02d}T{time}:00Z"

        return {"sale_date": iso, "sale_month": month_pl}


class PaymentBlockParser:
    PL_MONTH_MAP = SaleBlockParser.PL_MONTH_MAP

    @staticmethod
    def parse(text: str) -> dict:
        out = {}

        m = re.search(r'Płatność\s([\d\s,.]+)\s?zł', text)
        if m:
            out["payment_summ"] = float(m.group(1).replace(" ", "").replace(",", "."))

        m = re.search(r'Termin spłaty (\d{1,2} \w+ \d{4})', text)
        if m:
            d, month_pl, y = re.match(r'(\d{1,2}) (\w+) (\d{4})', m.group(1)).groups()
            mm = PaymentBlockParser.PL_MONTH_MAP.get(month_pl.lower(), "01")
            out["paymen_term"] = f"{y}-{mm}-{int(d):02d}T00:00:00Z"

        m = re.search(r'Numer płatności ([\w-]+)', text)
        if m:
            out["allegro_payment_id"] = m.group(1)

        return out


class OrderBlockParser:
    @staticmethod
    def parse(text: str) -> dict:
        m = re.search(r'Tytuł przelewu ([\w-]+)', text)
        return {"allegro_order_id": m.group(1)} if m else {}


class RecipientBlockParser:
    COMPANY_VARIANTS = [
        "SBL Group Sp. z o.o.", "SBL Group Sp. z o.o", "SBL Group", "Sp. z.o.o."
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

        m = re.search(r'\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', text)
        if m:
            out["worker_phone"] = " ".join(m.groups())

        m = re.search(r'Dane sprzedającego\s+([A-Za-z0-9\-]+)', text)
        if m:
            out["seller_id"] = m.group(1)

        m = re.search(r'Dane sprzedającego.*?\+48\s?(\d{3})\s?(\d{3})\s?(\d{3})', text, re.DOTALL)
        if m:
            out["seller_phone"] = " ".join(m.groups())

        m = re.search(r'([\w\.-]+@[\w\.-]+)', text)
        if m:
            out["seller_email"] = m.group(1)

        return out


class OfferBlockParser:
    """
    Минимальный парсер блока offer_block.
    Извлекает:
        seller
        items[]
        items_total
        with_delivery
    """

    # --- REGEX ---

    # seller: строка начинается с "od {seller_name}"
    SELLER_RE = re.compile(
        r"^od\s+([^\s]+)", re.IGNORECASE
    )

    # item с количеством
    ITEM_WITH_QTY_RE = re.compile(
        r"""
        (?P<title>.+?)                               # название
        \s*\((?P<id>\d+)\)\s+                        # (offer_id)
        (?P<sum>[\d,]+)\s*zł\s+                      # сумма
        (?P<qty>\d+)\s*×\s*(?P<unit>[\d,]+)\s*zł     # qty × unit
        """,
        re.VERBOSE
    )

    # item без количества
    ITEM_SINGLE_RE = re.compile(
        r"""
        (?P<title>.+?)                               # название
        \s*\((?P<id>\d+)\)\s+                        # (offer_id)
        (?P<sum>[\d,]+)\s*zł(?!\s+\d+\s*×)           # сумма, без qty ×
        """,
        re.VERBOSE
    )

    # итоговые суммы
    TOTALS_RE = re.compile(
        r"RAZEM\s+([\d,]+)\s*zł\s+([\d,]+)\s*zł",
        re.IGNORECASE
    )

    # Метка начала доставки
    DELIVERY_MARK = "Metoda dostawy"

    # ----------------------------------------------------

    @staticmethod
    def _to_float(value: str) -> float:
        """Польский формат 419,70 → float 419.70"""
        return float(value.replace(",", ".").replace(" ", ""))

    @staticmethod
    def parse(block: str) -> dict:
        """
        Основной метод парсинга одного offer_block.
        """
        block = block.strip()

        # ---------- SELLER ----------
        seller_match = OfferBlockParser.SELLER_RE.match(block)
        if not seller_match:
            raise ValueError("Seller name not found in offer_block")
        seller = seller_match.group(1)

        # ---------- SPLIT BLOCK ----------
        # отделяем товары (до Metoda dostawy)
        delivery_pos = block.find(OfferBlockParser.DELIVERY_MARK)
        if delivery_pos == -1:
            raise ValueError("Delivery section not found in offer_block")

        goods_text = block[:delivery_pos]
        totals_text = block  # в totals ищем глобально

        items = []

        # ---------- ITEMS WITH QTY ----------
        for m in OfferBlockParser.ITEM_WITH_QTY_RE.finditer(goods_text):
            items.append({
                "title": m.group("title").strip(),
                "offer_id": m.group("id"),
                "sum": OfferBlockParser._to_float(m.group("sum")),
                "qty": int(m.group("qty")),
                "unit_price": OfferBlockParser._to_float(m.group("unit")),
            })

        # ---------- ITEMS WITHOUT QTY ----------
        for m in OfferBlockParser.ITEM_SINGLE_RE.finditer(goods_text):
            # исключить те, что уже найдены с qty
            if any(m.group("id") == it["offer_id"] for it in items):
                continue

            items.append({
                "title": m.group("title").strip(),
                "offer_id": m.group("id"),
                "sum": OfferBlockParser._to_float(m.group("sum")),
                "qty": None,
                "unit_price": None,
            })

        # ---------- TOTALS ----------
        totals = OfferBlockParser.TOTALS_RE.search(totals_text)
        if not totals:
            raise ValueError("Totals not found in offer_block")

        items_total = OfferBlockParser._to_float(totals.group(1))
        with_delivery = OfferBlockParser._to_float(totals.group(2))

        # ---------- RESULT ----------
        return {
            "seller": seller,
            "items": items,
            "items_total": items_total,
            "with_delivery": with_delivery,
        }



class OrderBuilder:
    @staticmethod
    def build(*dicts) -> OrderData:
        merged = {}
        for d in dicts:
            merged.update(d)

        return OrderData(**merged)

    @staticmethod
    def as_dict(order: OrderData) -> dict:
        return asdict(order)


class AllegroOrderParser:

    @staticmethod
    def parse(html: str) -> OrderData:
        clean = HtmlCleaner.extract_clean_text(html)
        blocks = TextBlockSplitter.split(clean)

        block1, block2, block3, block4, block5 = blocks

        sale = SaleBlockParser.parse(block1)
        offers = OfferBlockParser.parse(block2)
        payment = PaymentBlockParser.parse(block3)
        order = OrderBlockParser.parse(block4)
        recipient = RecipientBlockParser.parse(block5)

        logger.debug(offers)
        return OrderBuilder.build(sale, payment, order, recipient)
