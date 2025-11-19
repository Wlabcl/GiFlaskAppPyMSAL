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
from bs4 import BeautifulSoup


@dataclass
class OrderItemData:
    title: str
    offer_id: Optional[str] = None
    qty: Optional[int] = None
    unit_price: Optional[float] = None
    sum: Optional[float] = None
    seller: Optional[str] = None
    order: Optional[str] = None
    title_link: Optional[str] = None

    def __post_init__(self):
        if self.offer_id and not self.title_link:
            self.title_link = (
                f"https://allegro.pl/oferta/{self.offer_id}"
            )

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
    project: Optional[str] = None
    worker_phone: Optional[str] = None

    seller_id: Optional[str] = None
    seller_phone: Optional[str] = None
    seller_email: Optional[str] = None

    allegro_order_link: Optional[str] = None
    seller_link: Optional[str] = None

    def __post_init__(self):
        if self.allegro_order_id and not self.allegro_order_link:
            self.allegro_order_link = (
                f"https://allegro.pl/moje-allegro/zakupy/kupione/{self.allegro_order_id}"
            )

        if self.seller_id and not self.seller_link:
            self.seller_link = (
                f"https://allegro.pl/uzytkownik/{self.seller_id}"
            )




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
    INVESTMENTS_SBL = {
        "ALSTAL": "Unii Lubelskiej 6 / budowa, 61-249 Poznań",
        "Arkop": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
        "Atal": "Bieńkowskiego 22 / Budowa, 54-115 Wrocław",
        "Biuro": "Rysia 1a / 102, 53-656 Wrocław",
        "Chemabudowa": "Odolanowska 61 / Budowa, 51-219 Wrocław",
        "DomConstruction": "Braci Gierymskich 156 / Budowa, 51-640 Wrocław",
        "EBF": "Wieruszowska 10 / Budowa, 60-166 Poznań",
        "Lewante": "Strachowicka 15 / Budowa, 54-512 Wrocław",
        "Murapol": None,
        "Sagaris": "Ernesta Maya 11 / budowa, 54-115 Wrocław",
        "Spravia": None
    }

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
                for project_name, project_addr in RecipientBlockParser.INVESTMENTS_SBL.items():
                    if project_addr and project_addr.lower() == addr.lower():
                        out["project"] = project_name
                        break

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
    def parse(offer_block: str) -> List[OrderItemData]:
        # Извлекаем seller (первое слово после "od ")
        seller_match = re.match(r'od (\S+)', offer_block)
        seller = seller_match.group(1) if seller_match else None

        items: List[OrderItemData] = []

        # Ищем все товары в блоке
        # (название) (ID в скобках) (сумма) (qty × unit_price) — qty и unit_price опционально
        item_pattern = re.compile(
            r'od\s+\S+\s+(.*?)\s+\((\d+)\)\s+([\d\s,]+) zł(?: (\d+) × ([\d\s,]+) zł)?'
        )

        for m in item_pattern.finditer(offer_block):
            title = m.group(1).strip()
            offer_id = m.group(2)
            sum_price = float(m.group(3).replace(" ", "").replace(",", "."))
            qty = int(m.group(4)) if m.group(4) else 1
            unit_price = float(m.group(5).replace(" ", "").replace(",", ".")) if m.group(5) else sum_price

            item = OrderItemData(
                title=title,
                offer_id=offer_id,
                qty=qty,
                unit_price=unit_price,
                sum=sum_price,
                seller=seller
            )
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
            item.order = order_id
        return items

    @staticmethod
    def order_as_dict(order: OrderData) -> dict:
        return asdict(order)
    
    @staticmethod
    def order_items_as_list_dict(order_items: List[OrderItemData]) -> list[dict]:
        return [asdict(item) for item in order_items]



class AllegroPayBusinessOrderParser:

    @staticmethod
    def parse(html: str) -> tuple[OrderData, list[OrderItemData]]:
        clean = HtmlCleaner.extract_clean_text(html)
        blocks = TextBlockSplitter.split(clean)

        block1, block2, block3, block4, block5 = blocks

        sale = SaleBlockParser.parse(block1)
        order_items = OfferAllegroPayBusinessBlockParser.parse(block2)
        payment = PaymentBlockParser.parse(block3)
        order = OrderBlockParser.parse(block4)
        recipient = RecipientBlockParser.parse(block5)

        allegro_order = ReportBuilder.build_allegro_order(sale, payment, order, recipient)
        allegro_order_items = ReportBuilder.build_allegro_order_items(order_items, order)

        return allegro_order, allegro_order_items

