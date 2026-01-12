from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence

import numpy as np
import pandas as pd

from core.aggregation.minute_aggregator import MinuteAggregator
from core.alarm.decoder import AlarmDecoder
from core.config.models import ParsedConfig
from core.io.csv_reader import CsvReader
from core.io.parquet_writer import ParquetWriter
from core.sbmu.detector import SbmuDetector
from core.schema.column_namer import ColumnNamer
from core.schema.schema_builder import SchemaBuilder
from core.util.logger import Logger


class MinuteSummaryService:
    def __init__(self, logger: Logger, config: ParsedConfig, csvReader: CsvReader):
        self.logger = logger
        self.config = config
        self.csvReader = csvReader

        self.sbmuDetector = SbmuDetector(config)
        self.schemaBuilder = SchemaBuilder(config)
        self.alarmDecoder = AlarmDecoder(config)

    def buildMinuteSummaryFromFolder(
        self,
        folderPath: Path,
        outputParquetPath: Path | None = None,
        targetFiles: list[Path] | None = None,
    ) -> pd.DataFrame:
        folderPath = Path(folderPath)
        files = sorted(targetFiles) if targetFiles is not None else sorted(folderPath.glob("*.csv"))
        if not files:
            raise ValueError(f"No CSV files found under: {folderPath}")

        globalIndices = set()
        for f in files:
            rr = self.csvReader.read(f)
            det = self.sbmuDetector.detectFromRegisterInts(rr.registerColsInt)
            globalIndices.update(det.indices)
            self.logger.info(
                f"[PASS1] {f.name}: sbmuIndices={det.indices} hits={det.templateRegsHit}"
            )

        globalIndicesSorted = sorted(globalIndices)
        self.logger.info(f"[PASS1] global SBMU indices: {globalIndicesSorted}")

        schema = self.schemaBuilder.build(globalSbmuIndices=globalIndicesSorted)

        alarmSchemaColumns = [c for c in schema.allColumns if c.startswith("ALARM__")]

        outParts: List[pd.DataFrame] = []

        for f in files:
            rr = self.csvReader.read(f)
            df = rr.df
            tsCol = rr.timestampCol
            deviceId = rr.deviceId

            det = self.sbmuDetector.detectFromRegisterInts(rr.registerColsInt)
            sbmuIndices = det.indices

            colmap = rr.colmapIntToName

            agg = MinuteAggregator(timeMaxIntervalInSeconds=self.config.timeMaxIntervalInSeconds)

            for _, r in df.iterrows():
                ts = pd.to_datetime(r[tsCol], errors="coerce")
                if pd.isna(ts):
                    continue

                rowRegs: Dict[int, object] = {}
                for regInt, colName in colmap.items():
                    rowRegs[regInt] = r[colName]

                alarmEvents = self.alarmDecoder.decodeRow(
                    ts=ts, row=rowRegs, sbmuIndices=sbmuIndices
                )

                telemetry = self._buildTelemetrySample(ts, rowRegs, sbmuIndices)

                agg.observe(ts=ts, alarmEvents=alarmEvents, telemetrySamples=telemetry)

            part = agg.finalise(
                schemaColumns=alarmSchemaColumns,
                deviceId=deviceId,
                sourceFile=f.name,
            )
            outParts.append(part)
            self.logger.info(f"[PASS2] {f.name}: rows={len(part)} cols={len(part.columns)}")

        outDf = pd.concat(outParts, ignore_index=True)
        outDf = outDf.sort_values("minuteTimestamp").reset_index(drop=True)

        if outputParquetPath is not None:
            ParquetWriter(self.logger).write(outDf, Path(outputParquetPath))

        return outDf

    def _buildTelemetrySample(
        self, ts: pd.Timestamp, rowRegs: Dict[int, object], sbmuIndices: Sequence[int]
    ) -> Dict[str, float]:
        out: Dict[str, float] = {}

        for reg, aggs in self.config.featurePlan.mbmu.items():
            if reg not in rowRegs:
                continue

            spec = self.config.mbmu.get(reg)
            v = rowRegs[reg]
            val = self._convert(spec, v)
            if val is None:
                continue

            for agg in aggs:
                col = ColumnNamer.mbmuFeature(reg, agg)
                out[col] = val

        base = self.config.sbmuLayout.base
        block = self.config.sbmuLayout.blockSize

        for idx in sbmuIndices:
            for templateReg, aggs in self.config.featurePlan.sbmu.items():
                offset = templateReg - base
                actualReg = base + idx * block + offset
                if actualReg not in rowRegs:
                    continue

                spec = self.config.sbmu.get(templateReg)
                v = rowRegs[actualReg]
                val = self._convert(spec, v)
                if val is None:
                    continue

                for agg in aggs:
                    col = ColumnNamer.sbmuFeature(idx, templateReg, agg)
                    out[col] = val

        return out

    def _convert(self, spec, rawValue) -> float | None:
        if rawValue is None:
            return None
        try:
            if isinstance(rawValue, float) and np.isnan(rawValue):
                return None
        except Exception:
            pass

        if spec and spec.numeric:
            try:
                return (float(rawValue) + spec.numeric.offset) * spec.numeric.conversionFactor
            except Exception:
                return None

        if spec and spec.status:
            try:
                return float(int(rawValue))
            except Exception:
                return None

        try:
            return float(rawValue)
        except Exception:
            return None
