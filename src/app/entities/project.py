from dataclasses import dataclass, field
from typing import Optional, List
from .worker import WorkerEntity


@dataclass
class ProjectEntity:
    project_id: Optional[str] = None
    company_id: Optional[str] = None  # обратная связь

    project_name: Optional[str] = None
    project_code: Optional[str] = None
    project_address: Optional[str] = None
    project_budget: Optional[str] = None

    date_start: Optional[str] = None  #  datetime
    date_end: Optional[str] = None  #  datetime

    workers: List[WorkerEntity] = field(default_factory=list)
    # customer: List[CompanyEntity] = field(default_factory=list)
    # subcontractors: List[CompanyEntity] = field(default_factory=list)
