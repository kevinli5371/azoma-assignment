from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Literal


JobStatus = Literal["queued", "running", "succeeded", "failed"]


@dataclass
class Job:
    id: str
    status: JobStatus
    prompt: Optional[str] = None
    error: Optional[str] = None


JOBS: dict[str, Job] = {}

