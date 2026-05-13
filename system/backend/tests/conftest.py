"""共享测试 fixtures"""
import os
import sys
import pytest
import pandas as pd

# 让 tests 能 import app.*
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def sample_df():
    """20 行典型电商订单数据"""
    return pd.DataFrame({
        "order_id": [f"TB{i:08d}" for i in range(20)],
        "name": ["王小明", "李大华", "张三丰"] * 6 + ["王小明", "李大华"],
        "phone": ["13888888888"] * 5 + ["13999999999"] * 5 + ["13777777777"] * 10,
        "id_card": ["350102199001011234"] * 20,
        "address": (
            ["福建省福州市鼓楼区软件大道89号"] * 5
            + ["浙江省杭州市西湖区文三路478号"] * 5
            + ["广东省深圳市南山区科技园"] * 5
            + ["台湾台北市信义区松高路12号"] * 5
        ),
        "product": ["茶叶"] * 10 + ["服装"] * 5 + ["电子"] * 5,
        "amount": [299.0] * 20,
        "order_time": ["2024-05-12 10:30"] * 20,
    })


@pytest.fixture
def sample_csv_path(tmp_path, sample_df):
    """落盘的 CSV 文件路径"""
    p = tmp_path / "orders.csv"
    sample_df.to_csv(p, index=False, encoding="utf-8-sig")
    return str(p)


@pytest.fixture
def no_llm_env(monkeypatch):
    """模拟无 LLM Key 的退路场景"""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
