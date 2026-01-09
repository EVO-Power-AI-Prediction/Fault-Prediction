from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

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
    ) -> Dict[str, Path]:
        if "minuteTimestamp" not in minuteDf.columns:
            raise ValueError("minuteDef must contain column: minuteTimestamp")
        if "deviceId" not in minuteDf.columns:
            raise ValueError("minuteDf must contain column: deviceId")

        df = minuteDf.copy()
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

        rackLong = featureBuilder.toRackLong(df)

        outputs: Dict[str, Path] = {}
        specs = [WindowSpec(h, l) for (h, l) in windows]

        for spec in specs:
            self.logger.info(
                f"Building instances for {spec.key()} (h={spec.horizonMin}m, l={spec.lookbackMin}m)"
            )
            inst = self._buildOneWindow(
                rackLong=rackLong,
                spec=spec,
                labelBuilder=labelBuilder,
            )
            outPath = outdir / f"instances_rack_{spec.key()}.parquet"
            inst.to_parquet(outPath, index=False)
            outputs[spec.key()] = outPath
            self.logger.info(f"✅ Wrote {outPath} rows={len(inst)} cols={len(inst.columns)}")

        return outputs

    def _buildOneWindow(
        self,
        rackLong: pd.DataFrame,
        spec: WindowSpec,
        labelBuilder: LabelBuilder,
    ) -> pd.DataFrame:
        required = {"minuteTimestamp", "deviceId", "rackId"}
        if not required.issubset(set(rackLong.columns)):
            raise ValueError(
                f"rackLong missing required columns: {required - set(rackLong.columns)}"
            )

        keyCols = ["minuteTimestamp", "deviceId", "rackId"]
        featureCols = [
            c
            for c in rackLong.columns
            if c not in keyCols and not (isinstance(c, str) and c.startswith("ALARM__"))
        ]

        rows = []
        for (deviceId, rackId), g in rackLong.groupby(["deviceId", "rackId"], sort=False):
            g = g.sort_values("minuteTimestamp").reset_index(drop=True)

            ySeries = labelBuilder.buildLabels(g, horizonMin=spec.horizonMin)

            X = buildWindowsForGroup(g, featureCols=featureCols, lookbackMin=spec.lookbackMin)

            if len(X) != len(ySeries):
                raise RuntimeError("Window features and lables length mismatch.")

            for i in range(len(X)):
                if X[i] is None:
                    continue

                rowTs = g.iloc[i]["minuteTimestamp"]
                row = {
                    "minuteTimestamp": g.loc[i, "minuteTimestamp"],
                    "deviceId": deviceId,
                    "rackId": int(rackId),
                    "y": int(ySeries.iloc[i]),
                }
                row.update(X[i])
                rows.append(row)

        out = pd.DataFrame(rows)
        if len(out) == 0:
            return out

        out = out.sort_values(["deviceId", "rackId", "minuteTimestamp"]).reset_index(drop=True)
        return out
