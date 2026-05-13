import pandas as pd
import pytest
from app.deidentify import Deidentifier, Operation


def test_mask_name_keep_first():
    op = Operation(field="name", op="mask", params={"keep_first": 1})
    df = pd.DataFrame({"name": ["王小明", "李大华"]})
    out = Deidentifier().apply(df, [op])
    assert out["name"].tolist() == ["王**", "李**"]


def test_mask_phone():
    op = Operation(field="phone", op="mask", params={"keep_prefix": 3, "keep_suffix": 4})
    df = pd.DataFrame({"phone": ["13888888888", "15999998888"]})
    out = Deidentifier().apply(df, [op])
    assert out["phone"].tolist() == ["138****8888", "159****8888"]


def test_hash_id_card_irreversible():
    op = Operation(field="id_card", op="hash",
                   params={"algorithm": "sha256", "salt": "auto"})
    df = pd.DataFrame({"id_card": ["350102199001011234"] * 2})
    out = Deidentifier().apply(df, [op])
    assert all(len(v) == 64 for v in out["id_card"])
    assert out["id_card"].nunique() == 1  # 同值同盐 → 同哈希


def test_generalize_address_to_city():
    op = Operation(field="address", op="generalize", params={"level": "city"})
    df = pd.DataFrame({"address": ["福建省福州市鼓楼区软件大道89号"]})
    out = Deidentifier().apply(df, [op])
    assert out["address"].iloc[0] == "福建省福州市"


def test_truncate_first_n():
    op = Operation(field="id_card", op="truncate", params={"keep": 6})
    df = pd.DataFrame({"id_card": ["350102199001011234"]})
    out = Deidentifier().apply(df, [op])
    assert out["id_card"].iloc[0] == "350102"


def test_suppress_drops_column():
    op = Operation(field="address", op="suppress", params={})
    df = pd.DataFrame({"address": ["x"], "name": ["y"]})
    out = Deidentifier().apply(df, [op])
    assert "address" not in out.columns
    assert "name" in out.columns


def test_multi_operations(sample_df):
    ops = [
        Operation(field="name", op="mask", params={"keep_first": 1}),
        Operation(field="phone", op="mask", params={"keep_prefix": 3, "keep_suffix": 4}),
        Operation(field="address", op="generalize", params={"level": "city"}),
        Operation(field="id_card", op="hash", params={"algorithm": "sha256"}),
    ]
    out = Deidentifier().apply(sample_df, ops)
    assert out.loc[0, "name"].startswith("王")
    assert "*" in out.loc[0, "phone"]
    assert "区" not in out.loc[0, "address"]
    assert len(out.loc[0, "id_card"]) == 64


def test_changes_summary_reports_before_after():
    op = Operation(field="phone", op="mask", params={"keep_prefix": 3, "keep_suffix": 4})
    df = pd.DataFrame({"phone": ["13888888888"] * 5})
    deidentifier = Deidentifier()
    out = deidentifier.apply(df, [op])
    summary = deidentifier.last_summary
    assert len(summary) == 1
    assert summary[0]["field"] == "phone"
    assert summary[0]["before"] == "13888888888"
    assert summary[0]["after"] == "138****8888"
    assert summary[0]["rows_affected"] == 5
