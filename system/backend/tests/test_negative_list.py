import pytest
from app.negative_list import NegativeListEngine


def test_id_card_hits_condition():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["收件人姓名", "身份证号", "收货地址"],
        record_count=100,
        destination="taiwan",
        purpose="ecommerce_fulfillment",
    )
    hit_ids = [h["id"] for h in result["hit_rules"]]
    assert "NL-012" in hit_ids
    assert result["status"] in ("条件项", "禁止项", "提示项")


def test_large_dataset_triggers_evaluation():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["phone"],
        record_count=1_500_000,
        destination="taiwan",
    )
    hit_ids = [h["id"] for h in result["hit_rules"]]
    assert "NL-009" in hit_ids
    assert "需通过国家网信部门安全评估" in " ".join(h["action"] for h in result["hit_rules"])


def test_no_sensitive_field_simple_path():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["订单号", "商品名称", "金额"],
        record_count=100,
        destination="taiwan",
    )
    cats = [h["category"] for h in result["hit_rules"]]
    assert "禁止项" not in cats


def test_biometric_field_blocks():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["指纹"],
        record_count=10,
        destination="taiwan",
    )
    assert result["status"] == "禁止项"


def test_required_actions_present():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["身份证号", "phone"],
        record_count=5000,
        destination="taiwan",
    )
    assert isinstance(result["required_actions"], list)
    assert len(result["required_actions"]) > 0
