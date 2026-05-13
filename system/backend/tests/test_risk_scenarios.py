import pandas as pd
import pytest
from app.risk_scenarios import RiskScenarioAnalyzer


def test_address_uniqueness_scenario():
    df = pd.DataFrame({
        "address": [
            "福建省福州市鼓楼区软件大道1号",
            "福建省福州市鼓楼区软件大道1号",
            "福建省福州市鼓楼区软件大道2号",   # 唯一
        ]
    })
    scenarios = RiskScenarioAnalyzer().analyze(df, address_col="address")
    addr_scenario = next((s for s in scenarios if "地址" in s["name"]), None)
    assert addr_scenario is not None
    assert addr_scenario["affected_rows"] == 1


def test_time_address_joint_scenario(sample_df):
    scenarios = RiskScenarioAnalyzer().analyze(
        sample_df, address_col="address", time_col="order_time"
    )
    joint = next((s for s in scenarios if "联合唯一" in s["name"]), None)
    assert joint is not None


def test_product_preference_scenario(sample_df):
    scenarios = RiskScenarioAnalyzer().analyze(
        sample_df, address_col="address", sensitive_col="product"
    )
    pref = next((s for s in scenarios if "偏好" in s["name"]), None)
    assert pref is not None


def test_no_columns_returns_generic_scenario():
    df = pd.DataFrame({"x": [1, 2, 3]})
    scenarios = RiskScenarioAnalyzer().analyze(df)
    assert len(scenarios) >= 1
    assert scenarios[0]["risk"] in ["low", "medium", "high"]
