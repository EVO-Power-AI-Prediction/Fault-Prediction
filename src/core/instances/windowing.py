from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def buildWindowsForGroup(
    g: pd.DataFrame,
    featureCols: List[str],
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

    F = cont[featureCols]

    out: List[Optional[Dict[str, float]]] = [None] * len(cont)

    L = lookbackMin

    for i in range(len(cont)):
        j0 = i - (L - 1)
        if j0 < 0:
            continue

        window = F.iloc[j0 : i + 1]
        flat: Dict[str, float] = {}
        for dt in range(L):
            row = window.iloc[L - 1 - dt]
            prefix = f"LB{dt:03d}__"
            for c in featureCols:
                v = row[c]
                try:
                    if isinstance(v, float) and np.isnan(v):
                        flat[prefix + c] = np.nan
                    else:
                        flat[prefix + c] = float(v) if v is not None else np.nan
                except Exception:
                    flat[prefix + c] = np.nan

        out[i] = flat

    posMap = {ts: idx for idx, ts in enumerate(cont["minuteTimestamp"].tolist())}

    aligned: List[Optional[Dict[str, float]]] = []
    for i in range(len(g)):
        ts = g.loc[i, "minuteTimestamp"]
        p = posMap.get(ts)
        aligned.append(out[p] if p is not None else None)

    return aligned
