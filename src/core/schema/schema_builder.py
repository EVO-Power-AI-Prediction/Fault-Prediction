from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from core.config.models import ParsedConfig
from core.schema.column_namer import ColumnNamer


@dataclass(frozen=True)
class outputSchema:
    baseColumns: List[str]
    alarmColumns: List[str]
    telemetryColumns: List[str]
    allColumns: List[str]


class SchemaBuilder:
    def __init__(self, config: ParsedConfig):
        self.config = config

    def build(self, globalSbmuIndices: Sequence[int]) -> outputSchema:
        baseCols = [
            "minuteTimestamp",
            "deviceId",
            # "site",
            "sourceFile",
        ]

        alarmCols: List[str] = []
        for k in sorted(self.config.allAlarmKeys()):
            alarmCols.append(ColumnNamer.alarmPresent(k))
            alarmCols.append(ColumnNamer.alarmCount(k))
            alarmCols.append(ColumnNamer.alarmMaxLevel(k))

        telCols: List[str] = []

        for reg, aggs in sorted(self.config.featurePlan.mbmu.items()):
            for agg in aggs:
                telCols.append(ColumnNamer.mbmuFeature(reg, agg))

        for idx in globalSbmuIndices:
            for templateReg, aggs in sorted(self.config.featurePlan.sbmu.items()):
                for agg in aggs:
                    telCols.append(ColumnNamer.sbmuFeature(idx, templateReg, agg))

        allCols = baseCols + alarmCols + telCols
        return outputSchema(
            baseColumns=baseCols,
            alarmColumns=alarmCols,
            telemetryColumns=telCols,
            allColumns=allCols,
        )
