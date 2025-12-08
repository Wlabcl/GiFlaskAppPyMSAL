from dataclasses import dataclass
from typing import Optional


@dataclass
class CompanyEntity:
    company_id: Optional[str] = None