from dataclasses import dataclass,field
from typing import Optional, List
# from .project import ProjectEntity


@dataclass
class WorkerEntity:
    worker_id: Optional[str] = None
    company_id: Optional[str] = None  # обратная связь

    worker: Optional[str] = None
    worker_phone: Optional[str] = None

    # projects: List[ProjectEntity] = field(default_factory=list)
