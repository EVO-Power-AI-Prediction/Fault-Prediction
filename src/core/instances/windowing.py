from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from tqdm import tqdm


def _isNan(x) -> bool:
    try:
        return isinstance(x, float) and np.isnan(x)
    except Exception:
        return False


def _safeFloat(x) -> float:
    if x is None or _isNan(x):
        return np.nan
    try:
        return float(x)
    except Exception:
        return np.nan


def buildWindowsForGroup(
    g: pd.DataFrame,
    telemetryCols: List[str],
    alarmCols: List[str],
    lookbackMin: int,
) -> List[Optional[Dict[str, float]]]:
    if len(g) == 0:
        return []

    s = g.set_index("minuteTimestamp", drop=False)
    start = s.index.min()
    end = s.index.max()
    fullIndex = pd.date_range(start=start, end=end, freq="1min")

    cont = s.reindex(fullIndex)
    cont["minuteTimestamp"] = cont.index

    L = int(lookbackMin)
    out: List[Optional[Dict[str, float]]] = [None] * len(cont)

    telemetryFrame = cont[telemetryCols] if telemetryCols else None
    alarmFrame = cont[alarmCols] if alarmCols else None

    posMap = {ts: idx for idx, ts in enumerate(cont["minuteTimestamp"].tolist())}
    gPositions: List[int] = []
    for i in range(len(g)):
        ts = g.loc[i, "minuteTimestamp"]
        p = posMap.get(ts)
        gPositions.append(-1 if p is None else int(p))

    alarmSum = None
    alarmMax = None
    alarmLast = None

    if alarmFrame is not None and len(alarmCols) > 0:
        alarmNumeric = alarmFrame.apply(pd.to_numeric, errors="coerce")
        alarmNumeric = alarmNumeric.fillna(0).astype("float32")

        alarmSum = alarmNumeric.rolling(window=L, min_periods=L).sum()
        alarmMax = alarmNumeric.rolling(window=L, min_periods=L).max()
        alarmLast = alarmNumeric

    aligned: List[Optional[Dict[str, float]]] = []

    for i in tqdm(range(len(g)), desc=f"windowing(L={L})", leave=False):
        p = gPositions[i]
        if p < (L - 1) or p < 0:
            aligned.append(None)
            continue

        flat: Dict[str, float] = {}

        if telemetryFrame is not None and len(telemetryCols) > 0:
            windowTel = telemetryFrame.iloc[p - (L - 1) : p + 1]

            for dt in range(L):
                rowTel = windowTel.iloc[L - 1 - dt]
                prefix = f"LB{dt:03d}__"
                for c in telemetryCols:
                    flat[prefix + c] = _safeFloat(rowTel.get(c))

        if alarmFrame is not None and alarmSum is not None:
            for c in alarmCols:
                baseName = c.replace("ALARM__", "", 1) if c.startswith("ALARM__") else c

                sumVal = alarmSum.iloc[p][c]
                maxVal = alarmMax.iloc[p][c]
                lastVal = alarmLast.iloc[p][c]

                flat[f"ALARM_LB_SUM__{baseName}"] = _safeFloat(sumVal)
                flat[f"ALARM_LB_MAX__{baseName}"] = _safeFloat(maxVal)
                flat[f"ALARM_LB_LAST__{baseName}"] = _safeFloat(lastVal)

        aligned.append(flat)

    return aligned
