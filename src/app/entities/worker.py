from dataclasses import dataclass,field
from typing import Optional, List
from .project import ProjectEntity


@dataclass
class WorkerEntity:
    worker_id: Optional[str] = None
    company_id: Optional[str] = None  # обратная связь

    projects: List[ProjectEntity] = field(default_factory=list)

    worker: Optional[str] = None
    worker_phone: Optional[str] = None