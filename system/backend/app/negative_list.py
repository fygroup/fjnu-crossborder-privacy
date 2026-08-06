"""负面清单规则引擎:基于 knowledge/negative_list.json 做规则匹配。"""
from __future__ import annotations
import json
import os
from typing import Dict, List, Optional


def _load_rules() -> List[Dict]:
    path = os.path.join(os.path.dirname(__file__), "knowledge", "negative_list.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# 英文参数/关键词 → 中文展示名（用于 matched_because 可读化）
_REASON_I18N = {
    "ecommerce_fulfillment": "电商订单履约",
    "logistics": "物流运输",
    "customs": "海关清关",
    "taiwan": "台湾",
    "tw": "台湾",
    "secret": "秘密",
    "confidential": "机密",
    "birthday": "生日",
    "age": "年龄",
    "face": "人脸",
    "fingerprint": "指纹",
    "location": "位置",
    "tracking": "轨迹",
    "gps": "GPS",
    "coordinates": "坐标",
    "account": "账户",
    "card_no": "银行卡号",
    "iban": "IBAN",
    "medical": "医疗",
    "health": "健康",
    "religion": "宗教",
    "belief": "信仰",
    "employee": "员工",
    "hr": "人力资源",
}


class NegativeListEngine:
    def __init__(self):
        self.rules = _load_rules()

    def _localize_reason(self, reason: str) -> str:
        for en, zh in _REASON_I18N.items():
            reason = reason.replace(f"'{en}'", f"'{zh}'")
        return reason

    def check(
        self,
        field_names: List[str],
        record_count: int,
        destination: str = "taiwan",
        purpose: Optional[str] = None,
        data_categories: Optional[List[str]] = None,
    ) -> Dict:
        hits: List[Dict] = []

        for rule in self.rules:
            matched, reason = self._match_rule(
                rule, field_names, record_count, destination, purpose, data_categories
            )
            if matched:
                hits.append({
                    "id": rule["id"],
                    "category": rule["category"],
                    "title": rule["title"],
                    "matched_because": self._localize_reason(reason),
                    "action": rule["action"],
                    "exemption": rule.get("exemption", ""),
                    "legal_basis": rule.get("legal_basis", ""),
                })

        cats = {h["category"] for h in hits}
        if "禁止项" in cats:
            status = "禁止项"
        elif "条件项" in cats:
            status = "条件项"
        elif "提示项" in cats:
            status = "提示项"
        else:
            status = "未命中"

        required = self._derive_actions(hits)
        return {
            "status": status,
            "hit_rules": hits,
            "blocked_by_rules": [h for h in hits if h["category"] == "禁止项"],
            "required_actions": required,
            "consultation_advice": self._advice(status, destination),
        }

    def _match_rule(
        self,
        rule: Dict,
        field_names: List[str],
        record_count: int,
        destination: str,
        purpose: Optional[str],
        data_categories: Optional[List[str]],
    ):
        trigger = rule["trigger"]
        cond = rule.get("condition", {})
        patterns = rule.get("patterns", [])

        if trigger == "field_pattern":
            for p in patterns:
                for fn in field_names:
                    if p.lower() in fn.lower():
                        return True, f"字段 '{fn}' 包含关键词 '{p}'"
            return False, ""

        if trigger == "record_count":
            min_r = cond.get("min_records", 0)
            if record_count >= min_r:
                return True, f"记录数 {record_count} ≥ {min_r}"
            return False, ""

        if trigger == "record_count_under":
            max_r = cond.get("max_records", 0)
            if record_count <= max_r:
                return True, f"记录数 {record_count} ≤ {max_r}"
            return False, ""

        if trigger == "record_count_sensitive":
            min_r = cond.get("min_records", 0)
            sensitive_keywords = ["身份证", "id_card", "病历", "金融", "生物"]
            has_sensitive = any(
                any(k in fn.lower() for k in sensitive_keywords) for fn in field_names
            )
            if has_sensitive and record_count >= min_r:
                return True, f"含敏感字段且记录数 {record_count} ≥ {min_r}"
            return False, ""

        if trigger == "data_category":
            if not data_categories:
                return False, ""
            for p in patterns:
                if any(p.lower() in c.lower() for c in data_categories):
                    return True, f"数据类型 '{p}' 匹配"
            return False, ""

        if trigger == "purpose":
            if purpose and any(p == purpose for p in patterns):
                return True, f"用途 '{purpose}' 匹配"
            return False, ""

        if trigger == "destination":
            high = cond.get("high_risk_regions", [])
            if destination in high:
                return True, f"接收方所在地 '{destination}' 在高风险列表"
            return False, ""

        if trigger == "metadata":
            return False, ""

        if trigger == "geo_scope":
            if destination in ["taiwan", "tw"]:
                return True, "适用闽台跨境场景"
            return False, ""

        return False, ""

    def _derive_actions(self, hits: List[Dict]) -> List[str]:
        actions = []
        for h in hits:
            if h["category"] in ("禁止项", "条件项"):
                actions.append(h["action"])
        if not actions:
            actions.append("可按一般跨境流程操作,保留同意书与处理记录。")
        return list(dict.fromkeys(actions))

    def _advice(self, status: str, destination: str) -> str:
        if status == "禁止项":
            return "存在禁止项,建议先消除后再考虑出境。"
        if status == "条件项":
            return (
                f"满足条件项需完成相应整改。向 {destination} 传输前,"
                f"建议向接收方确认其符合当地个人资料保护法的安全维护措施。"
            )
        if status == "提示项":
            return f"按 {destination} 法规要求执行常规跨境合规义务即可。"
        return "未命中负面清单,可按一般跨境流程操作。"
