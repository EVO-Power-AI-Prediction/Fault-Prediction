from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from core.alarm.models import AlarmEvent
from core.config.models import AlarmRegisterSpec, ParsedConfig


class AlarmDecoder:
    def __init__(self, config: ParsedConfig):
        self.config = config

    def decodeRow(
        self,
        ts: pd.Timestamp,
        row: Dict[int, Any],
        sbmuIndices: Sequence[int],
    ) -> List[AlarmEvent]:
        events: List[AlarmEvent] = []

        events.extend(self._decodeSection(ts, row, self.config.mbmu, isSbmu=False))

        base = self.config.sbmuLayout.base
        block = self.config.sbmuLayout.blockSize

        for idx in sbmuIndices:
            for templateReg, spec in self.config.sbmu.items():
                if not spec.alarm:
                    continue
                offset = templateReg - base
                actualReg = base + idx * block + offset
                if actualReg not in row:
                    continue
                events.extend(self._decodeAlarmRegister(ts, row[actualReg], spec.alarm))

        return events

    def _decodeSection(
        self,
        ts: pd.Timestamp,
        row: Dict[int, Any],
        specs: Dict[int, Any],
        isSbmu: bool,
    ) -> List[AlarmEvent]:
        out: List[AlarmEvent] = []
        for reg, spec in specs.items():
            if not spec.alarm:
                continue
            if reg not in row:
                continue
            out.extend(self._decodeAlarmRegister(ts, row[reg], spec.alarm))
        return out

    def _decodeAlarmRegister(
        self,
        ts: pd.Timestamp,
        rawValue: Any,
        alarmSpec: AlarmRegisterSpec,
    ) -> List[AlarmEvent]:
        if rawValue is None:
            return []
        try:
            if isinstance(rawValue, float) and np.isnan(rawValue):
                return []
        except Exception:
            pass

        try:
            valueInt = int(rawValue)
        except Exception:
            return []

        bitlen = alarmSpec.alarmBitLength
        events: List[AlarmEvent] = []

        for bitStart, valueMap in alarmSpec.alarmMap.items():
            mask = (1 << bitlen) - 1
            sliced = (valueInt >> bitStart) & mask

            adef = valueMap.get(sliced)
            if adef is None:
                continue

            if adef.severity == "normal":
                continue

            events.append(
                AlarmEvent(
                    timestamp=ts,
                    alarmKey=adef.key,
                    severity=adef.severity,
                    level=adef.level,
                )
            )

        return events
