"""按数据值识别字段语义类型(phone/id_card/email/address/name/...)。
与按字段名匹配不同,这里抽样实际数据用正则/关键词判定。
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from enum import Enum
from typing import List
import pandas as pd


class FieldType(str, Enum):
    DIRECT = "direct"
    QUASI = "quasi"
    SENSITIVE = "sensitive"
    NON_SENSITIVE = "non_sensitive"


@dataclass
class FieldDetection:
    field_name: str
    field_type: FieldType
    semantic: str          # phone/id_card/email/address/name/order_id/amount/...
    confidence: float      # 0~1
    sample: str            # 第一个非空样本,用于前端展示
    detection_method: str  # 用了哪条规则
    risk_level: str        # low/medium/high/critical


# 语义类型 → 字段分类映射
SEMANTIC_TO_TYPE = {
    "phone": (FieldType.DIRECT, "high"),
    "id_card": (FieldType.SENSITIVE, "critical"),
    "email": (FieldType.DIRECT, "high"),
    "name": (FieldType.DIRECT, "high"),
    "address": (FieldType.QUASI, "medium"),
    "bank_card": (FieldType.SENSITIVE, "critical"),
    "datetime": (FieldType.QUASI, "medium"),
    "order_id": (FieldType.NON_SENSITIVE, "low"),
    "amount": (FieldType.NON_SENSITIVE, "low"),
    "product": (FieldType.NON_SENSITIVE, "low"),
    "unknown": (FieldType.NON_SENSITIVE, "low"),
}


VALUE_PATTERNS = {
    "phone": re.compile(r"^(?:1\d{10}|\d{3}\*{4}\d{4})$"),
    "id_card": re.compile(r"^(?:\d{17}[\dXx]|\d{6}\*+\d{4})$"),
    "email": re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$"),
    "bank_card": re.compile(r"^\d{16,19}$"),
    "datetime": re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$"),
    "amount": re.compile(r"^\d+(?:\.\d{1,2})?$"),
    "order_id": re.compile(r"^[A-Z]{2,4}\d{6,}$|^\d{12,}$"),
}

ADDRESS_KEYWORDS = ["省", "市", "区", "县", "街道", "路", "号", "巷", "弄"]
NAME_RE = re.compile(r"^[一-龥]{2,5}$|^[一-龥]\*{1,3}$")

# 字段名兜底(当值规则匹配率不足时)
NAME_HINTS = {
    "phone": ["phone", "mobile", "tel", "手机", "联系电话"],
    "id_card": ["id_card", "id_no", "身份证", "身份证号", "身分證"],
    "email": ["email", "mail", "邮箱"],
    "address": ["address", "addr", "地址"],
    "name": ["name", "姓名", "consignee", "收件人", "buyer", "昵称"],
    "amount": ["amount", "price", "金额", "价格"],
    "datetime": ["time", "date", "时间", "日期"],
    "order_id": ["order", "订单号"],
    "product": ["product", "category", "商品", "类目"],
}

SAMPLE_SIZE = 100
MATCH_THRESHOLD = 0.7


class FieldDetector:
    def detect_column(self, series: pd.Series, name: str) -> FieldDetection:
        col = series.dropna().astype(str)
        sample = col.head(SAMPLE_SIZE).tolist()
        first_value = sample[0] if sample else ""
        lower_name = name.lower()

        # 1) 强字段名信号优先（尤其对敏感/身份类字段）
        for semantic in ("id_card", "phone", "email", "address"):
            hints = NAME_HINTS.get(semantic, [])
            if any(h in lower_name for h in hints):
                field_type, risk = SEMANTIC_TO_TYPE[semantic]
                return FieldDetection(name, field_type, semantic, 0.6,
                                      first_value, f"colname:{semantic}", risk)

        # 2) 按值匹配：身份证号若被读成 float 会带 .0，先规范化
        normalized = []
        for v in sample:
            v_strip = v.strip()
            if re.match(r"^\d+\.0+$", v_strip):
                v_strip = v_strip.split(".")[0]
            normalized.append(v_strip)

        for semantic, regex in VALUE_PATTERNS.items():
            matched = sum(1 for v in normalized if regex.match(v))
            if sample and matched / len(sample) >= MATCH_THRESHOLD:
                field_type, risk = SEMANTIC_TO_TYPE[semantic]
                return FieldDetection(name, field_type, semantic,
                                      round(matched / len(sample), 2),
                                      first_value, f"regex:{semantic}", risk)

        # 3) 地址(关键词覆盖率)
        addr_hits = sum(
            1 for v in sample
            if sum(1 for kw in ADDRESS_KEYWORDS if kw in v) >= 2
        )
        if sample and addr_hits / len(sample) >= MATCH_THRESHOLD:
            field_type, risk = SEMANTIC_TO_TYPE["address"]
            return FieldDetection(name, field_type, "address",
                                  round(addr_hits / len(sample), 2),
                                  first_value, "keyword:address", risk)

        # 4) 中文姓名：仅在字段名也暗示姓名时才判定，避免"商品名称"等被误识别
        name_hits = sum(1 for v in sample if NAME_RE.match(v.strip()))
        is_name_col = any(h in lower_name for h in NAME_HINTS.get("name", []))
        if sample and name_hits / len(sample) >= MATCH_THRESHOLD and is_name_col:
            field_type, risk = SEMANTIC_TO_TYPE["name"]
            return FieldDetection(name, field_type, "name",
                                  round(name_hits / len(sample), 2),
                                  first_value, "regex:name", risk)

        # 5) 字段名兜底
        for semantic, hints in NAME_HINTS.items():
            if any(h in lower_name for h in hints):
                field_type, risk = SEMANTIC_TO_TYPE[semantic]
                return FieldDetection(name, field_type, semantic, 0.5,
                                      first_value, f"colname:{semantic}", risk)

        # 6) 默认非敏感
        field_type, risk = SEMANTIC_TO_TYPE["unknown"]
        return FieldDetection(name, field_type, "unknown", 0.3,
                              first_value, "default", risk)

    def detect_dataframe(self, df: pd.DataFrame) -> List[FieldDetection]:
        return [self.detect_column(df[c], c) for c in df.columns]
