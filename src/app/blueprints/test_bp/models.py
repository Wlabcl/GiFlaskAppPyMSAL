from dataclasses import dataclass, asdict


@dataclass
class ForBuildInvoiceItem:
    """Одна строка из таблицы товаров"""
    lp: str
    index: str
    name: str
    quantity: str
    unit_price: str
    net_value: str
    vat_rate: str
    gross_value: str

@dataclass
class ForBuildInvoice:
    invoice_number: str
    seller: str
    buyer: str
    issue_date: str
    sale_date: str
    payment_term: str
    construction: str
    address: str
    responsible: str
    items: list  # список PdfInvoiceItem

    def to_records(self):
        """Разворачивает в список словарей для DataFrame."""
        base = asdict(self)
        items = base.pop("items", [])
        records = []
        for item in items:
            if hasattr(item, "__dataclass_fields__"):
                records.append({**base, **asdict(item)})
            elif isinstance(item, dict):
                records.append({**base, **item})
        if not records:
            records.append(base)
        return records

