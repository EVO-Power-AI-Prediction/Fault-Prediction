from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set


@dataclass(frozen=True)
class SbmuLayout:
    base: int
    blockSize: int


@dataclass(frozen=True)
class AlarmDef:
    key: str
    severity: str
    group: str
    level: Optional[int] = None


@dataclass(frozen=True)
class AlarmRegisterSpec:
    alarmBitLength: int
    alarmMap: Dict[int, Dict[int, AlarmDef]]


@dataclass(frozen=True)
class NumericRegisterSpec:
    offset: float = 0.0
    conversionFactor: float = 1.0


@dataclass(frozen=True)
class StatusRegisterSpec:
    status: Dict[int, str]


@dataclass(frozen=True)
class RegisterSpec:
    required: bool = False
    targetColumn: str = ""
    sourceAliases: Optional[List[str]] = None

    alarm: Optional[AlarmRegisterSpec] = None
    numeric: Optional[NumericRegisterSpec] = None
    status: Optional[StatusRegisterSpec] = None


@dataclass(frozen=True)
class FeaturePlan:
    mbmu: Dict[int, List[str]]
    sbmu: Dict[int, List[str]]


@dataclass(frozen=True)
class ParsedConfig:
    timeMaxIntervalInSeconds: int
    sbmuLayout: SbmuLayout
    mbmu: Dict[int, RegisterSpec]
    sbmu: Dict[int, RegisterSpec]
    featurePlan: FeaturePlan
    registerFormat: RegisterFormat

    def allAlarmKeys(self) -> Set[str]:
        keys: Set[str] = set()
        for spec in list(self.mbmu.values()) + list(self.sbmu.values()):
            if spec.alarm:
                for bitStart, vmap in spec.alarm.alarmMap.items():
                    for val, adef in vmap.items():
                        keys.add(adef.key)
        return keys


@dataclass(frozen=True)
class RegisterFormat:
    radix: str = "dec"
    hexCase: str = "upper"
