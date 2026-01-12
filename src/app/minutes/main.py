import sys
from pathlib import Path
from collections import defaultdict

import pandas as pd

srcPath = Path(__file__).resolve().parents[2]
if str(srcPath) not in sys.path:
    sys.path.insert(0, str(srcPath))

from core.config.config_loader import ConfigLoader
from core.io.csv_reader import CsvReader
from core.service.minute_summary_service import MinuteSummaryService
from core.util.logger import Logger


def extractDeviceId(fileName: str) -> str:
    parts = fileName.split("&")
    if len(parts) < 3:
        raise ValueError(f"Invalid filename format: {fileName}")
    return parts[2]


def main():
    logger = Logger()
    projectRoot = Path(__file__).resolve().parents[2]

    inputDir = Path(r"C:\Users\SohyunLee\evopower.com.au\Sunghoon Joe - PROJECT BMS\9029")
    configPath = projectRoot / "configs" / "enerone.json"
    outputDir = Path(
        r"C:\Users\SohyunLee\evopower.com.au\Sunghoon Joe - PROJECT BMS\9029MinuteTables"
    )

    logger.info(f"Using config: {configPath}")

    config = ConfigLoader(logger).load(configPath)

    csvReader = CsvReader(logger, config)
    service = MinuteSummaryService(logger, config, csvReader)

    targetDeviceIds = [
        #    "321050900040",
        #    "321066900039",
        #    "321066900138",
        "3210E0900041",
        #    "322065900197",
        #    "322105900406",
    ]

    deviceFiles = defaultdict(list)
    for csvPath in inputDir.rglob("*.csv"):
        deviceId = extractDeviceId(csvPath.name)
        if deviceId in targetDeviceIds:
            deviceFiles[deviceId].append(csvPath)

    for deviceId in targetDeviceIds:
        files = sorted(deviceFiles.get(deviceId, []))
        if not files:
            logger.warn(f"No files found for deviceId={deviceId} under {inputDir}")
            continue

        outPath = outputDir / f"9029MinuteSummary_{deviceId}.parquet"

        logger.info(f"▶ Building minute table: deviceId={deviceId}, files={len(files)}")
        outDf = service.buildMinuteSummaryFromFolder(
            folderPath=inputDir, outputParquetPath=outPath, targetFiles=files
        )

        logger.info(f"✅ Done deviceId={deviceId}. rows={len(outDf)} cols={len(outDf.columns)}")
        logger.info(f"   -> {outPath}")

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
