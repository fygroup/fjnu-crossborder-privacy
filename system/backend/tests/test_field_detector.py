"""测试基于值的字段类型识别器"""
import pandas as pd
import pytest
from app.field_detector import FieldDetector, FieldType


def test_phone_detected():
    df = pd.DataFrame({"col": ["13888888888", "13999999999", "13777777777"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "phone"
    assert result.confidence >= 0.9


def test_masked_phone_detected():
    df = pd.DataFrame({"col": ["138****8888", "139****9999"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "phone"


def test_id_card_detected():
    df = pd.DataFrame({"col": ["350102199001011234", "330102198512257891"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.SENSITIVE
    assert result.semantic == "id_card"


def test_address_detected():
    df = pd.DataFrame({
        "col": ["福建省福州市鼓楼区软件大道89号", "浙江省杭州市西湖区文三路"]
    })
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.QUASI
    assert result.semantic == "address"


def test_email_detected():
    df = pd.DataFrame({"col": ["a@b.com", "x@y.cn"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "email"


def test_non_sensitive_default():
    df = pd.DataFrame({"col": [1, 2, 3, 4, 5]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.NON_SENSITIVE


def test_detect_dataframe_returns_all_columns(sample_df):
    results = FieldDetector().detect_dataframe(sample_df)
    assert len(results) == len(sample_df.columns)
    semantics = {r.field_name: r.semantic for r in results}
    assert semantics["phone"] == "phone"
    assert semantics["id_card"] == "id_card"
    assert semantics["address"] == "address"
