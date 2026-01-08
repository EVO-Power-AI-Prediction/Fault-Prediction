from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.util.logger import Logger


class ParquetWriter:
    def __init__(self, logger: Logger):
        self.logger = logger

    def write(self, df: pd.DataFrame, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path, index=False)
        self.logger.info(f"Parquet saved: {path}")
