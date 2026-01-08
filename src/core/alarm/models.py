from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AlarmEvent:
    timestamp: object
    alarmKey: str
    severity: str
    level: Optional[int] = None
