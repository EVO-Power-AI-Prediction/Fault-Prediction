from __future__ import annotations

import re
from typing import Dict, List, Tuple

import pandas as pd

from core.util.logger import Logger


class RackFeatureBuilder:
    _SBMU_RE = re.compile(r"^(?P<prefix>SBMU)(?P<idx>\d{2})_(?P<rest>.+)$", re.IGNORECASE)

    def __init__(self, logger: Logger):
        self.logger = logger

    def toRackLong(self, minuteDf: pd.DataFrame) -> pd.DataFrame:
        df = minuteDf.copy()

        baseCols = ["minuteTimestamp", "deviceId"]
        if "sourceFile" in df.columns:
            baseCols.append("sourceFile")

        for c in ["minuteTimestamp", "deviceId"]:
            if c not in df.columns:
                raise ValueError(f"minuteDf missing column: {c}")

        self.logger.info(f"Total columns: {len(df.columns)}")
        self.logger.info(f"Sample columns: {df.columns[:10].tolist()}")

        sbmuCols: List[Tuple[int, str]] = []
        mbmuCols: List[str] = []
        alarmCols: List[str] = []
        otherCols: List[str] = []

        for c in df.columns:
            if c in baseCols:
                continue
            if not isinstance(c, str):
                otherCols.append(c)
                continue

            if c.startswith("ALARM__"):
                alarmCols.append(c)
                continue

            m = self._SBMU_RE.match(c)
            if m:
                idx = int(m.group("idx"))
                sbmuCols.append((idx, c))
                continue

            mbmuCols.append(c)

        self.logger.info(f"SBMU columns found: {len(sbmuCols)}")
        self.logger.info(f"MBMU columns found: {len(mbmuCols)}")
        self.logger.info(f"ALARM columns found: {len(alarmCols)}")
        
        if sbmuCols:
            self.logger.info(f"SBMU sample: {sbmuCols[:3]}")
            rackIds = sorted(set(idx for idx, _ in sbmuCols))
            self.logger.info(f"RackIds detected: {rackIds}")

        if not sbmuCols:
            self.logger.warn("No SBMU columns matched. Rack-long will be empty.")
            return pd.DataFrame(columns=["minuteTimestamp", "deviceId", "rackId"])

        rackIds = sorted(set(idx for idx, _ in sbmuCols))

        parts: List[pd.DataFrame] = []

        for rid in rackIds:
            colsForRack = [c for idx, c in sbmuCols if idx == rid]
            renamed = {c: self._stripSbmuPrefix(c) for c in colsForRack}

            sub = df[baseCols + mbmuCols + alarmCols + colsForRack].copy()
            sub = sub.rename(columns=renamed)
            sub["rackId"] = rid
            parts.append(sub)

        out = pd.concat(parts, ignore_index=True)
        out = out.sort_values(["deviceId", "rackId", "minuteTimestamp"]).reset_index(drop=True)
        return out

    def _stripSbmuPrefix(self, col: str) -> str:
        m = self._SBMU_RE.match(col)
        if not m:
            return col
        rest = m.group("rest")
        return f"RACK__{rest}"
