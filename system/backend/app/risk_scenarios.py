"""重识别风险场景分析:对 DataFrame 做真实计算,不是写死。"""
from __future__ import annotations
from typing import List, Dict, Optional
import pandas as pd

from .address_parser import AddressParser


class RiskScenarioAnalyzer:
    def __init__(self):
        self._addr = AddressParser()

    def analyze(
        self,
        df: pd.DataFrame,
        address_col: Optional[str] = None,
        time_col: Optional[str] = None,
        sensitive_col: Optional[str] = None,
    ) -> List[Dict]:
        scenarios: List[Dict] = []

        if address_col and address_col in df.columns:
            scenarios.append(self._address_uniqueness(df, address_col))

        if address_col and time_col and all(c in df.columns for c in [address_col, time_col]):
            scenarios.append(self._time_address_joint(df, address_col, time_col))

        if address_col and sensitive_col and all(c in df.columns for c in [address_col, sensitive_col]):
            scenarios.append(self._product_preference(df, address_col, sensitive_col))

        if not scenarios:
            scenarios.append({
                "name": "准标识符组合攻击",
                "description": "未识别到典型准标识符,但任何 3 个以上字段的组合仍可能形成唯一指纹。",
                "affected_rows": 0,
                "risk": "low",
                "mitigation": "建议运行 k-匿名检测,确保 k≥5。",
            })
        return [s for s in scenarios if s]

    def _address_uniqueness(self, df: pd.DataFrame, col: str) -> Dict:
        parsed = df[col].astype(str).map(self._addr.parse)
        keys = parsed.map(lambda p: f"{p.get('province','')}|{p.get('city','')}|{p.get('district','')}|{p.get('street','')}|{p.get('detail','')}")
        counts = keys.value_counts()
        unique_count = int((counts == 1).sum())
        risk = "high" if unique_count > len(df) * 0.3 else "medium" if unique_count > 0 else "low"
        return {
            "name": "地址唯一性攻击",
            "description": (
                f"样本 {len(df)} 条订单中,{unique_count} 条的'省+市+区+街道'组合是唯一的。"
                f"攻击者通过房产或租房平台检索该地址,可定位到具体住户。"
            ),
            "affected_rows": unique_count,
            "risk": risk,
            "mitigation": "将地址泛化至市级,使每个组合至少出现 5 次(k≥5)。",
        }

    def _time_address_joint(self, df: pd.DataFrame, addr_col: str, time_col: str) -> Dict:
        addr_keys = df[addr_col].astype(str).map(
            lambda v: self._addr.generalize(v, "city")
        )
        time_keys = pd.to_datetime(df[time_col], errors="coerce").dt.strftime("%Y-%m-%d %H")
        joint = (addr_keys + "|" + time_keys.astype(str)).value_counts()
        unique = int((joint == 1).sum())
        risk = "high" if unique > len(df) * 0.5 else "medium" if unique > 0 else "low"
        return {
            "name": "时间+地址联合唯一性",
            "description": (
                f"'城市+小时'的组合中,{unique} 条记录是唯一的。"
                f"攻击者只需知道收件人在某时某城,即可定位订单。"
            ),
            "affected_rows": unique,
            "risk": risk,
            "mitigation": "时间字段泛化到天或月,地址保留到省级即可。",
        }

    def _product_preference(self, df: pd.DataFrame, addr_col: str, sens_col: str) -> Dict:
        city = df[addr_col].astype(str).map(lambda v: self._addr.generalize(v, "city"))
        grouped = df.assign(_city=city).groupby("_city")[sens_col].nunique()
        single_type_cities = int((grouped == 1).sum())
        risk = "medium" if single_type_cities > 0 else "low"
        return {
            "name": "商品偏好关联攻击",
            "description": (
                f"按城市分组后,有 {single_type_cities} 个城市的{sens_col}属性仅有 1 种取值。"
                f"攻击者结合社媒动态可推测当事人消费偏好。"
            ),
            "affected_rows": single_type_cities,
            "risk": risk,
            "mitigation": "对敏感属性做泛化(如商品分类合并到大类),提升 l-多样性。",
        }
