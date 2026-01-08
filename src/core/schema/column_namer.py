from __future__ import annotations


class ColumnNamer:
    @staticmethod
    def alarmPresent(alarmKey: str) -> str:
        return f"ALARM__{alarmKey}__present"

    @staticmethod
    def alarmCount(alarm_key: str) -> str:
        return f"ALARM__{alarm_key}__count"

    @staticmethod
    def alarmMaxLevel(alarm_key: str) -> str:
        return f"ALARM__{alarm_key}__maxLevel"

    @staticmethod
    def mbmuFeature(reg: int, agg: str) -> str:
        return f"MBMU_{reg}__{agg}"

    @staticmethod
    def sbmuFeature(idx: int, templateReg: int, agg: str) -> str:
        return f"SBMU{idx:02d}_{templateReg}__{agg}"
