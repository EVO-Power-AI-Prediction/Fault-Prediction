from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

srcPath = Path(__file__).resolve().parents[2]
if str(srcPath) not in sys.path:
    sys.path.insert(0, str(srcPath))

from core.util.logger import Logger


def parseArgs() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Verify instance table parquet datasets (folder-based)."
    )
    p.add_argument(
        "--indir",
        required=True,
        type=str,
        help="Instance output root folder (contains window subfolders or parquet dataset folders)",
    )
    p.add_argument(
        "--glob",
        default="*",
        type=str,
        help="Glob pattern under indir to select datasets (e.g., 'h5_l15*' or '*').",
    )
    p.add_argument(
        "--topk_nan",
        default=10,
        type=int,
        help="Top-K NaN ratio features to print.",
    )
    return p.parse_args()


def isParquetDatasetFolder(p: Path) -> bool:
    if not p.is_dir():
        return False
    return any(
        x.is_file() and x.suffix == ".parquet" and x.name.startswith("part_") for x in p.iterdir()
    )


def verifyOneDataset(logger: Logger, datasetPath: Path, topkNan: int) -> None:
    logger.info(f"📦 Dataset: {datasetPath}")

    df = pd.read_parquet(datasetPath)

    logger.info(f"Rows: {len(df)} | Cols: {len(df.columns)}")

    if "y" in df.columns:
        yCounts = df["y"].value_counts(dropna=False)
        yRatio = df["y"].value_counts(normalize=True, dropna=False)
        logger.info(f"y counts:\n{yCounts}")
        logger.info(f"y ratio:\n{yRatio}")
    else:
        logger.warn("⚠️ 'y' column not found")

    nanRatio = df.isna().mean().sort_values(ascending=False)
    logger.info(f"Top {topkNan} NaN ratio features:")
    logger.info(nanRatio.head(topkNan).to_string())

    tsCols = [c for c in df.columns if "timestamp" in c.lower()]
    if tsCols:
        logger.info(f"Timestamp-like columns: {tsCols}")

    del df


def main() -> None:
    args = parseArgs()
    logger = Logger()

    indir = Path(args.indir)
    if not indir.exists():
        raise FileNotFoundError(f"indir not found: {indir}")

    if isParquetDatasetFolder(indir):
        logger.info("Found 1 dataset folder (indir itself).")
        verifyOneDataset(logger, indir, args.topk_nan)
        return

    candidates = sorted(indir.glob(args.glob))

    datasets: list[Path] = []

    for p in candidates:
        if isParquetDatasetFolder(p):
            datasets.append(p)
        elif p.is_dir():
            for child in sorted(p.iterdir()):
                if isParquetDatasetFolder(child):
                    datasets.append(child)

    if not datasets:
        logger.warn("No parquet dataset folders found (no part_*.parquet). Check --indir / --glob.")
        return

    logger.info(f"Found {len(datasets)} dataset(s) to verify.")
    for ds in datasets:
        verifyOneDataset(logger, ds, args.topk_nan)


if __name__ == "__main__":
    main()
