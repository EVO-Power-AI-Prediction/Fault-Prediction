from __future__ import annotations

import re
from typing import List

import pandas as pd

from core.util.logger import Logger


class LabelBuilder:
    def __init__(self, logger: Logger, presentColRegex: str, mode: str = "any"):
        self.logger = logger
        self.presentRe = re.compile(presentColRegex)
        self.mode = mode

    def _selectPresentCols(self, df: pd.DataFrame) -> List[str]:
        cols = [c for c in df.columns if isinstance(c, str) and self.presentRe.match(c)]
        return cols

    def buildLabels(self, g: pd.DataFrame, horizonMin: int) -> pd.Series:
        cols = self._selectPresentCols(g)
        if not cols:
            return pd.Series([0] * len(g), index=g.index)

        pres = g[cols].fillna(0)

        presAny = (pres.sum(axis=1) > 0).astype("int64")

        h = int(horizonMin)
        future = presAny.shift(-1).rolling(window=h, min_periods=1).max().fillna(0).astype("int64")
        return future
