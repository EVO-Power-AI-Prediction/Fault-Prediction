from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from core.config.models import (
    AlarmDef,
    AlarmRegisterSpec,
    FeaturePlan,
    NumericRegisterSpec,
    ParsedConfig,
    RegisterFormat,
    RegisterSpec,
    SbmuLayout,
    StatusRegisterSpec,
)
from core.parsing.register_parser import RegisterParser
from core.util.logger import Logger


class ConfigLoader:
    def __init__(self, logger: Logger):
        self.logger = logger

    def load(self, path: Path) -> ParsedConfig:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))

        timeMax = int(raw.get("timeMaxIntervalInSeconds", 6))

        rfRaw = raw.get("registerFormat", {}) or {}
        radix = str(rfRaw.get("radix", "dec")).lower()
        hexCase = str(rfRaw.get("hexCase", "upper"))

        registerFormat = RegisterFormat(radix=radix, hexCase=hexCase)

        mbmuSpecs = self._loadSection(raw.get("MBMU", {}), sectionName="MBMU", radix=radix)
        sbmuSpecs = self._loadSection(raw.get("SBMU", {}), sectionName="SBMU", radix=radix)

        layoutRaw = raw.get("sbmuLayout")
        self.logger.info(
            f"sbmuLayout raw base={layoutRaw['base']} ({type(layoutRaw['base'])}), "
            f"blockSize={layoutRaw['blockSize']} ({type(layoutRaw['blockSize'])}), radix={radix}"
        )

        if layoutRaw:
            base = RegisterParser.parseInt(layoutRaw["base"], radix)
            block = RegisterParser.parseInt(layoutRaw["blockSize"], radix)
            sbmuLayout = SbmuLayout(base=base, blockSize=block)
        else:
            if len(sbmuSpecs) == 0:
                raise ValueError("SBMU section missing: cannot infer sbmuLayout")
            inferredBase = min(sbmuSpecs.keys())
            inferredBlock = inferredBase
            sbmuLayout = SbmuLayout(base=inferredBase, blockSize=inferredBlock)
            self.logger.warn(
                f"sbmuLayout not found in config. Inferred base={hex(inferredBase)} blockSize={hex(inferredBlock)}."
            )

        fpRaw = raw.get("featurePlan")
        if fpRaw:
            featurePlan = self._loadFeaturePlan(fpRaw, radix)
        else:
            featurePlan = self._defaultFeaturePlan(mbmuSpecs, sbmuSpecs)
            self.logger.warn(
                "featurePlan not found. Using default feature plan (numeric/status only)."
            )

        return ParsedConfig(
            timeMaxIntervalInSeconds=timeMax,
            registerFormat=registerFormat,
            sbmuLayout=sbmuLayout,
            mbmu=mbmuSpecs,
            sbmu=sbmuSpecs,
            featurePlan=featurePlan,
        )

    def _loadFeaturePlan(self, fpRaw: Dict[str, Any], radix: str) -> FeaturePlan:
        mbmu: Dict[int, List[str]] = {}
        sbmu: Dict[int, List[str]] = {}

        for k, aggs in (fpRaw.get("mbmu") or {}).items():
            reg = RegisterParser.parseInt(k, radix)
            mbmu[reg] = list(aggs)

        for k, aggs in (fpRaw.get("sbmu") or {}).items():
            reg = RegisterParser.parseInt(k, radix)
            sbmu[reg] = list(aggs)

        return FeaturePlan(mbmu=mbmu, sbmu=sbmu)

    def _defaultFeaturePlan(
        self, mbmu: Dict[int, RegisterSpec], sbmu: Dict[int, RegisterSpec]
    ) -> FeaturePlan:
        defaultAggs = ["mean", "min", "max", "last"]
        mbmuPlan: Dict[int, List[str]] = {}
        sbmuPlan: Dict[int, List[str]] = {}

        for reg, spec in mbmu.items():
            if spec.numeric or spec.status:
                mbmuPlan[reg] = defaultAggs

        for reg, spec in sbmu.items():
            if spec.numeric or spec.status:
                sbmuPlan[reg] = defaultAggs

        return FeaturePlan(mbmu=mbmuPlan, sbmu=sbmuPlan)

    def _loadSection(
        self, sectionRaw: Dict[str, Any], sectionName: str, radix: str
    ) -> Dict[int, RegisterSpec]:
        out: Dict[int, RegisterSpec] = {}
        for regKey, specRaw in sectionRaw.items():
            if not self._looksLikeRegister(regKey):
                continue

            regInt = RegisterParser.parseInt(regKey, radix)

            required = bool(specRaw.get("required", False))
            target = str(specRaw.get("targetColumn", ""))

            alarmSpec = None
            if "alarmBitLength" in specRaw:
                alarmSpec = self._loadAlarmSpec(specRaw)

            numericSpec = None
            if "conversionFactor" in specRaw or "offset" in specRaw:
                numericSpec = NumericRegisterSpec(
                    offset=float(specRaw.get("offset", 0)),
                    conversionFactor=float(specRaw.get("conversionFactor", 1)),
                )

            statusSpec = None
            if "status" in specRaw and isinstance(specRaw["status"], dict):
                statusSpec = StatusRegisterSpec(
                    status={int(k): str(v) for k, v in specRaw["status"].items()}
                )

            out[regInt] = RegisterSpec(
                required=required,
                targetColumn=target,
                alarm=alarmSpec,
                numeric=numericSpec,
                status=statusSpec,
            )

        return out

    def _loadAlarmSpec(self, specRaw: Dict[str, Any]) -> AlarmRegisterSpec:
        bitlen = int(specRaw["alarmBitLength"])
        amapRaw = specRaw.get("alarmMap", {}) or {}

        alarmMap: Dict[int, Dict[int, AlarmDef]] = {}
        for bitStartStr, valuesMap in amapRaw.items():
            bitStart = int(bitStartStr)
            alarmMap[bitStart] = {}

            for valStr, info in (valuesMap or {}).items():
                v = int(valStr)
                alarmMap[bitStart][v] = AlarmDef(
                    key=str(info.get("key")),
                    severity=str(info.get("severity")),
                    group=str(info.get("group")),
                    level=info.get("level", None),
                )

        return AlarmRegisterSpec(alarmBitLength=bitlen, alarmMap=alarmMap)

    def _looksLikeRegister(self, s: str) -> bool:
        ss = s.strip()
        if ss.lower().startswith("0x"):
            return True
        return all(c.isdigit() or c in "abcdefABCDEF" for c in ss)
