from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

from core.config.models import ParsedConfig
from core.parsing.register_parser import RegisterParser
from core.util.logger import Logger

_REGISTER_COL_RE = re.compile(
    r"""^\s*
        \[?\s*
        (?:reg|r)?\s*[_\-:]?\s*
        (?P<token>0x[0-9a-fA-F]+|[0-9a-fA-F]+)
        \s*\]?
        \s*$""",
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class CsvReadResult:
    df: pd.DataFrame
    timestampCol: str
    deviceId: str
    registerColsInt: List[int]
    colmapIntToName: Dict[int, str]


def extractRegisterToken(col: str) -> Optional[str]:
    if col is None:
        return None
    s = str(col).strip()
    m = _REGISTER_COL_RE.match(s)
    if not m:
        return None
    return m.group("token")


class CsvReader:
    def __init__(self, logger: Logger, config: ParsedConfig):
        self.logger = logger
        self.config = config

    def read(self, path: Path) -> CsvReadResult:
        df = pd.read_csv(path)

        tsCol = self._findTimestampCol(df.columns)
        if tsCol is None:
            raise ValueError(
                f"Timestamp column not found in {path.name}. Expected one of DATE/TIMESTAMP/timestamp"
            )

        df[tsCol] = pd.to_datetime(df[tsCol], errors="coerce")
        df = df.dropna(subset=[tsCol]).sort_values(tsCol)

        stem = path.stem
        parts = stem.split("&")

        if len(parts) >= 3:
            deviceId = parts[2]
        else:
            deviceId = stem

        colmap: Dict[int, str] = {}
        regs: List[int] = []

        radix = self.config.registerFormat.radix
        for c in df.columns:
            if c == tsCol:
                continue

            token = extractRegisterToken(c)
            if token is None:
                continue

            try:
                regInt = RegisterParser.parseInt(token, radix)
                colmap[regInt] = c
                regs.append(regInt)
            except Exception:
                continue

        regs = sorted(set(regs))
        return CsvReadResult(
            df=df,
            timestampCol=tsCol,
            deviceId=deviceId,
            registerColsInt=regs,
            colmapIntToName=colmap,
        )

    def _findTimestampCol(self, cols) -> str | None:
        candidates = [c for c in cols if str(c).strip().upper() in ("DATE", "TIMESTAMP")]
        if len(candidates) > 0:
            return candidates[0]

        for c in cols:
            if str(c).strip().lower() == "timestamp":
                return c
        return None
