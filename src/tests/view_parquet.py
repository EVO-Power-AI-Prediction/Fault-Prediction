import sys
from pathlib import Path

import pandas as pd


def viewParquet(parquetPath: str):
    parquetPath = Path(parquetPath)

    if not parquetPath.exists():
        print(f"❌ File not found: {parquetPath}")
        sys.exit(1)

    print(f"📂 Loading parquet: {parquetPath}")

    df = pd.read_parquet(parquetPath)

    print("\n==============================")
    print("📊 BASIC INFO")
    print("==============================")
    print(f"Rows : {df.shape[0]}")
    print(f"Cols : {df.shape[1]}")

    print("\n📌 Columns:")
    for i, c in enumerate(df.columns, 1):
        print(f"{i:02d}. {c}")

    print("\n==============================")
    print("🔍 Dtypes")
    print("==============================")
    print(df.dtypes)

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 80)
    pd.set_option("display.max_rows", 50)

    print("\n==============================")
    print("👀 SAMPLE (first 50 rows)")
    print("==============================")
    print(df.head(50).to_string(index=False))

    out_dir = parquetPath.with_suffix("")
    out_dir.mkdir(exist_ok=True)

    csvOut = out_dir / f"{parquetPath.stem}_preview.csv"
    htmlOut = out_dir / f"{parquetPath.stem}_preview.html"

    print("\n==============================")
    print("💾 Exporting previews")
    print("==============================")

    df.to_csv(csvOut, index=False, encoding="utf-8-sig")
    df.to_html(
        htmlOut,
        index=False,
        border=0,
        justify="left",
        max_rows=2000,
    )

    print(f"✅ CSV  : {csvOut}")
    print(f"✅ HTML : {htmlOut}")
    print("\n🎉 Done.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python view_parquet.py <path_to_parquet>")
        sys.exit(1)

    viewParquet(sys.argv[1])
