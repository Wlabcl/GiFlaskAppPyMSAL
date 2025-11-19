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
from typing import Optional, List
import re
from app.logs.logger import logger
from bs4 import BeautifulSoup


@dataclass
class OfferItemData:
    title: str
    offer_id: str
    sum: float
    qty: Optional[int] = None
    unit_price: Optional[float] = None

@dataclass
class OfferData:
    seller: str
    item: OfferItemData
    items_total: Optional[float] = None
    with_delivery: Optional[float] = None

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



from dataclasses import dataclass
from typing import Optional, List
import re

from dataclasses import dataclass
from typing import Optional, List
import re

@dataclass
class ItemData:
    title: str
    offer_id: Optional[str] = None
    qty: Optional[int] = None
    unit_price: Optional[float] = None
    sum: Optional[float] = None
    seller: Optional[str] = None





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


class OfferAllegroPayBusinessBlockParser:

    @staticmethod
    def parse(offer_block: str) -> List[ItemData]:
        # Извлекаем seller (первое слово после "od ")
        seller_match = re.match(r'od (\S+)', offer_block)
        seller = seller_match.group(1) if seller_match else None

        items: List[ItemData] = []

        # Ищем все товары в блоке
        # (название) (ID в скобках) (сумма) (qty × unit_price) — qty и unit_price опционально
        item_pattern = re.compile(
            r'od\s+\S+\s+(.*?)\s+\((\d+)\)\s+([\d\s,]+) zł(?: (\d+) × ([\d\s,]+) zł)?'
        )

        for m in item_pattern.finditer(offer_block):
            title = m.group(1).strip()
            offer_id = m.group(2)
            sum_price = float(m.group(3).replace(" ", "").replace(",", "."))
            qty = int(m.group(4)) if m.group(4) else None
            unit_price = float(m.group(5).replace(" ", "").replace(",", ".")) if m.group(5) else None

            item = ItemData(
                title=title,
                offer_id=offer_id,
                qty=qty,
                unit_price=unit_price,
                sum=sum_price,
                seller=seller
            )
            items.append(item)

        return items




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
    def parse_order_info(html: str) -> OrderData:
        clean = HtmlCleaner.extract_clean_text(html)
        blocks = TextBlockSplitter.split(clean)

        block1, block2, block3, block4, block5 = blocks

        sale = SaleBlockParser.parse(block1)
        payment = PaymentBlockParser.parse(block3)
        order = OrderBlockParser.parse(block4)
        recipient = RecipientBlockParser.parse(block5)

        result = OrderBuilder.build(sale, payment, order, recipient)
        return OrderBuilder.as_dict(result)
    
    @staticmethod
    def parse_offer_info(html: str) -> List[OfferData]:
        clean = HtmlCleaner.extract_clean_text(html)
        blocks = TextBlockSplitter.split(clean)

        block1, block2, block3, block4, block5 = blocks

        offers = OfferAllegroPayBusinessBlockParser.parse(block2)
        offers_dicts = [item.__dict__ for item in offers]

        return offers_dicts
