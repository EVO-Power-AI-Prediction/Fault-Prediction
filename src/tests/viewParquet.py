import sys
from pathlib import Path

import pandas as pd


def view_parquet(parquet_path: str):
    parquet_path = Path(parquet_path)

    if not parquet_path.exists():
        print(f"❌ File not found: {parquet_path}")
        sys.exit(1)

    print(f"📂 Loading parquet: {parquet_path}")

    df = pd.read_parquet(parquet_path)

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

    # Console display options
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 80)
    pd.set_option("display.max_rows", 50)

    print("\n==============================")
    print("👀 SAMPLE (first 50 rows)")
    print("==============================")
    print(df.head(50).to_string(index=False))

    # Optional export
    out_dir = parquet_path.with_suffix("")
    out_dir.mkdir(exist_ok=True)

    csv_out = out_dir / f"{parquet_path.stem}_preview.csv"
    html_out = out_dir / f"{parquet_path.stem}_preview.html"

    print("\n==============================")
    print("💾 Exporting previews")
    print("==============================")

    df.to_csv(csv_out, index=False, encoding="utf-8-sig")
    df.to_html(
        html_out,
        index=False,
        border=0,
        justify="left",
        max_rows=2000,
    )

    print(f"✅ CSV  : {csv_out}")
    print(f"✅ HTML : {html_out}")
    print("\n🎉 Done.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python view_parquet.py <path_to_parquet>")
        sys.exit(1)

    view_parquet(sys.argv[1])
