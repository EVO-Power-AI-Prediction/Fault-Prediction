import sys
from pathlib import Path

import pandas as pd

srcPath = Path(__file__).resolve().parents[1]
if str(srcPath) not in sys.path:
    sys.path.insert(0, str(srcPath))

from core.config.config_loader import ConfigLoader
from core.io.csv_reader import CsvReader
from core.service.minute_summary_service import MinuteSummaryService
from core.util.logger import Logger


def main():
    logger = Logger()

    projectRoot = Path(__file__).resolve().parents[1]

    inputDir = Path(r"C:\Users\SohyunLee\evopower.com.au\Sunghoon Joe - PROJECT BMS\tmp")
    configPath = projectRoot / "configs" / "enerone.json"
    outputPath = Path(
        r"C:\Users\SohyunLee\evopower.com.au\Sunghoon Joe - PROJECT BMS"
        r"\9029MinuteSummary.parquet"
    )

    logger.info(f"Using config: {configPath}")

    config = ConfigLoader(logger).load(configPath)

    csvReader = CsvReader(logger, config)
    service = MinuteSummaryService(logger, config, csvReader)
    outDf = service.buildMinuteSummaryFromFolder(inputDir, outputParquetPath=outputPath)

    logger.info(f"✅ Done. rows={len(outDf)} cols={len(outDf.columns)}")
    """
    logger.info("Loading parquet for sanity check...")
    checkDf = pd.read_parquet(outputPath)

    logger.info(f"Parquet shape: rows={checkDf.shape[0]}, cols={checkDf.shape[1]}")

    logger.info("First 10 columns:")
    for c in list(checkDf.columns[:10]):
        logger.info(f"  - {c}")

    logger.info("Head (first 5 rows):")
    print(checkDf.head(5).to_string(index=False))
    """


if __name__ == "__main__":
    main()
