from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


def exportInstancesToCsv(
    folderPath: str,
    filePattern: str = "instances_*.parquet",
    recursive: bool = False,
    previewRows: int = 5,
) -> None:
    basePath = Path(folderPath)

    if not basePath.exists():
        print(f"❌ Folder not found: {basePath}")
        sys.exit(1)

    parquetFiles = (
        list(basePath.rglob(filePattern)) if recursive else list(basePath.glob(filePattern))
    )

    if not parquetFiles:
        print(f"⚠️ No parquet files matched: {filePattern}")
        print(f"   folder={basePath}")
        print(f"   recursive={recursive}")
        return

    outputDir = basePath / "9029InstanceTables"
    outputDir.mkdir(parents=True, exist_ok=True)

    print(f"📂 Found {len(parquetFiles)} parquet file(s)")
    print(f"💾 Export directory: {outputDir}")
    print("-" * 80)

    for parquetPath in sorted(parquetFiles):
        try:
            df = pd.read_parquet(parquetPath)
        except Exception as e:
            print(f"❌ Failed to read: {parquetPath.name} ({e})")
            continue

        csvPath = outputDir / f"{parquetPath.stem}.csv"

        try:
            df.to_csv(csvPath, index=False, encoding="utf-8-sig")
        except Exception as e:
            print(f"❌ Failed to write CSV: {csvPath.name} ({e})")
            continue

        print(f"✅ {parquetPath.name} -> {csvPath.name} " f"rows={len(df)} cols={len(df.columns)}")

        if previewRows > 0:
            pd.set_option("display.max_columns", 30)
            pd.set_option("display.width", 200)
            print(df.head(previewRows).to_string(index=False))
            print("-" * 80)

    print("🎉 Done exporting instance tables.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python exportInstancesToCsv.py <instances_folder>")
        print("")
        sys.exit(1)

    exportInstancesToCsv(sys.argv[1])
