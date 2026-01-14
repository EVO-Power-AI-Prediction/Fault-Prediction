from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from tqdm import tqdm

from core.instances.feature_builder import RackFeatureBuilder
from core.instances.label_builder import LabelBuilder
from core.instances.windowing import buildWindowsForGroup
from core.util.logger import Logger


@dataclass(frozen=True)
class WindowSpec:
    horizonMin: int
    lookbackMin: int

    def key(self) -> str:
        return f"h{self.horizonMin}_l{self.lookbackMin}"


class InstanceTableService:
    def __init__(self, logger: Logger):
        self.logger = logger

    def buildFromMinuteDf(
        self,
        minuteDf: pd.DataFrame,
        level: str,
        windows: List[Tuple[int, int]],
        labelPresentColRegex: str,
        labelMode: str,
        outdir: Path,
        batchSize: int = 100,
    ) -> Dict[str, Path]:
        if "minuteTimestamp" not in minuteDf.columns:
            raise ValueError("minuteDef must contain column: minuteTimestamp")
        if "deviceId" not in minuteDf.columns:
            raise ValueError("minuteDf must contain column: deviceId")

        # Avoid unnecessary copy, work with original reference
        df = minuteDf
        if "minuteTimestamp" in df.columns:
            df["minuteTimestamp"] = pd.to_datetime(df["minuteTimestamp"], errors="coerce")
            df = df.dropna(subset=["minuteTimestamp"]).reset_index(drop=True)

        if level != "rack":
            raise ValueError(f"Unsupported level={level}. Only 'rack' is supported now.")

        featureBuilder = RackFeatureBuilder(self.logger)
        labelBuilder = LabelBuilder(
            self.logger,
            presentColRegex=labelPresentColRegex,
            mode=labelMode,
        )

        self.logger.info("Building rack-long format...")
        rackLong = featureBuilder.toRackLong(df)
        self.logger.info(f"Rack-long format: {len(rackLong)} rows")

        outputs: Dict[str, Path] = {}
        specs = [WindowSpec(h, l) for (h, l) in windows]

        # Add progress tracking for window processing
        for spec_idx, spec in enumerate(specs, 1):
            self.logger.info(
                f"[{spec_idx}/{len(specs)}] Building instances for {spec.key()} (h={spec.horizonMin}m, l={spec.lookbackMin}m)"
            )

            partsDir = outdir / f"instances_rack_{spec.key()}_parts"
            partsDir.mkdir(parents=True, exist_ok=True)

            writtenRows, writtenCols = self._buildOneWindow(
                rackLong=rackLong,
                spec=spec,
                labelBuilder=labelBuilder,
                partsDir=partsDir,
                batchSize=batchSize,
            )

            outputs[spec.key()] = partsDir
            self.logger.info(
                f"✅ [{spec_idx}/{len(specs)}] Wrote {partsDir} rows={writtenRows} cols={writtenCols} (parts)"
            )

        return outputs

    def _flushRowsToParquet(
        self,
        rows: List[Dict],
        partPath: Path,
    ) -> Tuple[int, int]:
        dfPart = pd.DataFrame(rows)
        if (len)(dfPart) == 0:
            return 0, 0

        if "y" in dfPart.columns:
            dfPart["y"] = pd.to_numeric(dfPart["y"], errors="coerce").fillna(0).astype("int8")
        if "rackId" in dfPart.columns:
            dfPart["rackId"] = (
                pd.to_numeric(dfPart["rackId"], errors="coerce").fillna(-1).astype("int16")
            )

        for c in dfPart.columns:
            if c in {"minuteTimestamp", "deviceId", "rackId", "y"}:
                continue
            dfPart[c] = pd.to_numeric(dfPart[c], errors="coerce").astype("float32")

        dfPart.to_parquet(partPath, index=False)
        return len(dfPart), len(dfPart.columns)

    def _buildOneWindow(
        self,
        rackLong: pd.DataFrame,
        spec: WindowSpec,
        labelBuilder: LabelBuilder,
        partsDir: Path,
        batchSize: int,
    ) -> Tuple[int, int]:
        required = {"minuteTimestamp", "deviceId", "rackId"}
        if not required.issubset(set(rackLong.columns)):
            raise ValueError(
                f"rackLong missing required columns: {required - set(rackLong.columns)}"
            )

        keyCols = ["minuteTimestamp", "deviceId", "rackId"]

        alarmCols = [c for c in rackLong.columns if isinstance(c, str) and c.startswith("ALARM__")]
        telemetryCols = [c for c in rackLong.columns if c not in keyCols and c not in alarmCols]

        rows: List[Dict] = []
        partIdx = 0
        writtenRows = 0
        writtenCols = 0

        groups = list(rackLong.groupby(["deviceId", "rackId"], sort=False))
        totalGroups = len(groups)
        self.logger.info(f"  Total groups to process: {totalGroups}")

        # Show unique deviceIds and rackIds
        uniqueDevices = rackLong["deviceId"].nunique()
        uniqueRacks = rackLong["rackId"].nunique()
        self.logger.info(f"  Unique devices: {uniqueDevices}, Unique racks: {uniqueRacks}")
        self.logger.info(f"  Data distribution:")
        for (dev, rack), gdata in rackLong.groupby(["deviceId", "rackId"], sort=False):
            self.logger.info(f"    - {dev}:{rack} → {len(gdata)} rows")

        # Process groups with periodic logging
        for groupIdx, ((deviceId, rackId), g) in enumerate(groups, 1):
            if groupIdx % max(1, totalGroups // 10) == 0 or groupIdx == 1:
                self.logger.info(f"  Progress: {groupIdx}/{totalGroups} groups processed")

            self.logger.info(
                f"  [Group {groupIdx}/{totalGroups}] Processing {deviceId}:{rackId} ({len(g)} rows)"
            )
            g = g.sort_values("minuteTimestamp").reset_index(drop=True)

            ySeries = labelBuilder.buildLabels(g, horizonMin=spec.horizonMin)
            self.logger.info(f"    └─ Labels built: {len(ySeries)} labels")

            self.logger.info(
                f"    Building windows (lookback={spec.lookbackMin}m) for {len(g)} rows..."
            )
            import time

            startTime = time.time()
            X = buildWindowsForGroup(
                g, telemetryCols=telemetryCols, alarmCols=alarmCols, lookbackMin=spec.lookbackMin
            )
            elapsedSec = time.time() - startTime
            self.logger.info(
                f"    └─ Windows built: {len(X)} windows in {elapsedSec:.2f}s, {len(X[0]) if X and X[0] else 0} features/window"
            )

            if len(X) != len(ySeries):
                raise RuntimeError("Window features and lables length mismatch.")

            rowsAddedThisBatch = 0
            for i in range(len(X)):
                if X[i] is None:
                    continue

                row = {
                    "minuteTimestamp": g.loc[i, "minuteTimestamp"],
                    "deviceId": deviceId,
                    "rackId": int(rackId),
                    "y": int(ySeries.iloc[i]),
                }
                row.update(X[i])
                rows.append(row)
                rowsAddedThisBatch += 1

                # Flush batch to free memory
                if len(rows) >= batchSize:
                    partIdx += 1
                    partPath = partsDir / f"part_{partIdx:05d}.parquet"
                    nRows, nCols = self._flushRowsToParquet(rows, partPath)
                    writtenRows += nRows
                    writtenCols = max(writtenCols, nCols)
                    self.logger.info(
                        f"  └─ Part {partIdx}: {nRows} rows written (cumulative: {writtenRows}, cols: {nCols})"
                    )
                    rows = []  # Clear memory

            self.logger.info(
                f"    └─ Added {rowsAddedThisBatch} rows (total in buffer: {len(rows)})"
            )

            # Clear group memory after processing
            del g, ySeries, X

            if groupIdx % max(1, totalGroups // 10) == 0 or groupIdx == totalGroups:
                self.logger.info(
                    f"  ✓ Completed {groupIdx}/{totalGroups} groups (written: {writtenRows} rows)"
                )
        # Final flush
        if rows:
            partIdx += 1
            partPath = partsDir / f"part_{partIdx:05d}.parquet"
            self.logger.info(f"  Flushing final batch ({len(rows)} rows)...")
            nRows, nCols = self._flushRowsToParquet(rows, partPath)
            writtenRows += nRows
            writtenCols = max(writtenCols, nCols)
            self.logger.info(
                f"  └─ Part {partIdx} (final): {nRows} rows written (cumulative: {writtenRows}, cols: {nCols})"
            )
            rows = []

        return writtenRows, writtenCols
