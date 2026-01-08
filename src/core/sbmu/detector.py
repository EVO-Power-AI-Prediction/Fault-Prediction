from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Set

from core.config.models import ParsedConfig


@dataclass(frozen=True)
class SbmuDetectionResult:
    indices: List[int]
    templateRegsHit: int


class SbmuDetector:
    def __init__(self, config: ParsedConfig):
        self.config = config
        self.base = config.sbmuLayout.base
        self.block = config.sbmuLayout.blockSize
        self.templateRegs: Set[int] = set(config.sbmu.keys())

    def detectFromRegisterInts(self, regInts: Iterable[int]) -> SbmuDetectionResult:
        indices: Set[int] = set()
        hits = 0

        print("base", self.base, hex(self.base), "block", self.block, hex(self.block))
        print("templateRegs sample", sorted(list(self.templateRegs))[:10])
        print("regInts sample", sorted(list(set(regInts)))[:20])

        for reg in regInts:
            if reg < self.base:
                continue
            rel = reg - self.base
            idx = rel // self.block
            offset = rel % self.block
            templateReg = self.base + offset

            if templateReg in self.templateRegs:
                indices.add(idx)
                hits += 1

        return SbmuDetectionResult(indices=sorted(indices), templateRegsHit=hits)
