from __future__ import annotations

from typing import Any


class RegisterParser:
    """
    @staticmethod
    def parseIntMixed(x: Any, radix: str) -> int:
        if isinstance(x, int):
            return x
        if isinstance(x, float) and float(x).is_integer():
            return int(x)
        if not isinstance(x, str):
            raise ValueError(f"Cannot parse register from type={type(x)} value={x}")

        s = x.strip()
        if s.lower().startswith("0x"):
            return int(s, 16)

        r = (radix or "dec").lower()

        if r == "hex":
            return int(s, 16)

        if any(c in "abcdefABCDEF" for c in s):
            return int(s, 16)

        return int(s, 10)
    """

    @staticmethod
    def parseInt(x: Any, radix: str) -> int:
        if isinstance(x, int):
            return x
        if isinstance(x, float) and float(x).is_integer():
            return int(x)
        if not isinstance(x, str):
            raise ValueError(f"Cannot parse register from type={type(x)} value={x}")

        s = x.strip()
        if s.lower().startswith("0x"):
            return int(s, 16)

        r = (radix or "dec").lower()
        if r == "hex":
            return int(s, 16)

        if any(c in "abcdefABCDEF" for c in s):
            return int(s, 16)

        return int(s, 10)
