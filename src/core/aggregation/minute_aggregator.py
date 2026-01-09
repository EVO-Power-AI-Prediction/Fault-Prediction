from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from core.alarm.models import AlarmEvent
from core.schema.column_namer import ColumnNamer


@dataclass
class _AlarmState:
    lastTs: Optional[pd.Timestamp] = None
    count: int = 0
    present: int = 0
    maxLevel: int = 0


class MinuteAggregator:
    def __init__(self, timeMaxIntervalInSeconds: int):
        self.maxInterval = pd.Timedelta(seconds=timeMaxIntervalInSeconds)

        self.alarmStates: Dict[pd.Timestamp, Dict[str, _AlarmState]] = {}

        self.telemetrySamples: Dict[pd.Timestamp, Dict[str, List[float]]] = {}

        self.telemetryFirstLast: Dict[
            pd.Timestamp, Dict[str, Tuple[Optional[float], Optional[float]]]
        ] = {}

    def observe(
        self,
        ts: pd.Timestamp,
        alarmEvents: Sequence[AlarmEvent],
        telemetrySamples: Dict[str, Optional[float]],
    ) -> None:
        minute = ts.floor("min")

        if minute not in self.alarmStates:
            self.alarmStates[minute] = {}

        for ev in alarmEvents:
            st = self.alarmStates[minute].get(ev.alarmKey)
            if st is None:
                st = _AlarmState()
                self.alarmStates[minute][ev.alarmKey] = st

            st.present = 1

            if st.lastTs is None or (ts - st.lastTs) > self.maxInterval:
                st.count += 1
            st.lastTs = ts

            if ev.level is not None:
                st.maxLevel = max(st.maxLevel, int(ev.level))

        if minute not in self.telemetrySamples:
            self.telemetrySamples[minute] = {}
            self.telemetryFirstLast[minute] = {}

        for key, val in telemetrySamples.items():
            if val is None:
                continue
            try:
                if isinstance(val, float) and np.isnan(val):
                    continue
            except Exception:
                pass

            v = float(val)

            self.telemetrySamples[minute].setdefault(key, []).append(v)
            fl = self.telemetryFirstLast[minute].get(key)
            if fl is None:
                self.telemetryFirstLast[minute][key] = (v, v)
            else:
                first, _last = fl
                self.telemetryFirstLast[minute][key] = (first, v)

    def finalise(self, schemaColumns: List[str], deviceId: str, sourceFile: str) -> pd.DataFrame:
        minutes = sorted(set(self.alarmStates.keys()) | set(self.telemetrySamples.keys()))
        rows: List[Dict[str, Any]] = []

        for m in minutes:
            row: Dict[str, Any] = {}
            row["minuteTimestamp"] = m
            row["deviceId"] = deviceId
            row["sourceFile"] = sourceFile

            alarmMap = self.alarmStates.get(m, {})
            for alarmKey, st in alarmMap.items():
                row[ColumnNamer.alarmPresent(alarmKey)] = st.present
                row[ColumnNamer.alarmCount(alarmKey)] = st.count
                row[ColumnNamer.alarmMaxLevel(alarmKey)] = st.maxLevel

            telMap = self.telemetrySamples.get(m, {})
            for featCol, values in telMap.items():
                row[featCol] = values[-1] if values else np.nan

            rows.append(row)

        out = pd.DataFrame(rows)

        alarmCols = [c for c in schemaColumns if c.startswith("ALARM__")]

        missingAlarm = {c: 0 for c in alarmCols if c not in out.columns}
        if missingAlarm:
            out = pd.concat([out, pd.DataFrame(missingAlarm, index=out.index)], axis=1)
        if alarmCols:
            out.loc[:, alarmCols] = out.loc[:, alarmCols].fillna(0).astype("int64")

        missingOther = {c: np.nan for c in schemaColumns if c not in out.columns}
        if missingOther:
            out = pd.concat([out, pd.DataFrame(missingOther, index=out.index)], axis=1)

        out = out.copy()

        return out
