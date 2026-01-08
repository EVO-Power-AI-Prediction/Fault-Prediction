from __future__ import annotations

import pandas as pd


def toTimestamp(value) -> pd.Timestamp:
    ts = pd.to_datetime(value, errors="coerce", utc=False)
    if pd.isna(ts):
        raise ValueError(f"Cannot parse timestamp: {value}")
    return ts


def floorToMinute(ts: pd.Timestamp) -> pd.Timestamp:
    return ts.floor("min")
