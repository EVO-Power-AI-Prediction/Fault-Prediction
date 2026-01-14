from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

srcPath = Path(__file__).resolve().parents[2]
if str(srcPath) not in sys.path:
    sys.path.insert(0, str(srcPath))

from core.service.instance_table_service import InstanceTableService
from core.util.logger import Logger


def parseArgs() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build instance tables from minute parquet.")
    p.add_argument("--minute", required=True, type=str, help="Input minute parquet path")
    p.add_argument("--outdir", required=True, type=str, help="Output folder for instances parquet")
    p.add_argument(
        "--level",
        default="rack",
        choices=["rack"],
        help="Instance level (currently supports: rack)",
    )
    p.add_argument(
        "--windows",
        default="5:15,10:30,30:120",
        type=str,
        help="Comma-separated horizon:lookback pairs in minutes",
    )
    p.add_argument(
        "--label_regex",
        default=r"^ALARM__.*__present$",
        type=str,
        help="Regex for alarm-present columns to consider as label source",
    )
    p.add_argument(
        "--label_mode",
        default="any",
        choices=["any"],
        help="Label mode. any = label=1 if any selected alarm present within horizon",
    )
    p.add_argument(
        "--batch_size",
        default=2000,
        type=int,
        help="Flush parquet part every N rows (memory-safe).",
    )
    return p.parse_args()


def main() -> None:
    args = parseArgs()
    logger = Logger()

    minutePath = Path(args.minute)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    windows = []
    for chunk in args.windows.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        hStr, lStr = chunk.split(":")
        windows.append((int(hStr), int(lStr)))

    # Read parquet with memory efficiency
    logger.info(f"Loading parquet file: {minutePath}")
    df = pd.read_parquet(minutePath)
    logger.info(f"Loaded {len(df)} rows with {len(df.columns)} columns")

    service = InstanceTableService(logger=logger)
    outputs = service.buildFromMinuteDf(
        minuteDf=df,
        level=args.level,
        windows=windows,
        labelPresentColRegex=args.label_regex,
        labelMode=args.label_mode,
        outdir=outdir,
        batchSize=args.batch_size,
    )

    logger.info("✅ Instance tables generated:")
    for w, path in outputs.items():
        logger.info(f"  - {w}: {path}")
    
    # Cleanup memory
    del df


if __name__ == "__main__":
    main()
