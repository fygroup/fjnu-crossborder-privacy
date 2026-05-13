import io
import json
import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def headers():
    return {"x-api-key": "demo_key_change_in_prod"}


@pytest.fixture
def csv_file(sample_df):
    buf = io.BytesIO()
    sample_df.to_csv(buf, index=False, encoding="utf-8-sig")
    buf.seek(0)
    return ("orders.csv", buf, "text/csv")


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_calculate_real(client, headers, csv_file):
    r = client.post(
        "/api/v1/calculate",
        files={"file": csv_file},
        data={"identifiers": "[]"},
        headers=headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert "task_id" in body
    assert "identifiers" in body
    assert "metrics" in body
    assert "scenarios" in body
    assert "negative_list" in body
    assert body["file_info"]["rows"] == 20


def test_calculate_wrong_key(client, csv_file):
    r = client.post(
        "/api/v1/calculate",
        files={"file": csv_file},
        headers={"x-api-key": "wrong"},
    )
    assert r.status_code == 403


def test_qa_preset(client, headers):
    r = client.get("/api/v1/qa/preset", headers=headers)
    assert r.status_code == 200
    assert len(r.json()["presets"]) >= 8


def test_qa_ask_fallback(client, headers, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    r = client.post(
        "/api/v1/qa/ask",
        json={"question": "跨境传输安全评估"},
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["answer"]
    assert len(r.json()["citations"]) > 0


def test_negative_list_check(client, headers):
    r = client.post(
        "/api/v1/negative-list/check",
        json={
            "field_names": ["身份证号", "phone"],
            "record_count": 500,
            "destination_region": "taiwan",
            "purpose": "ecommerce_fulfillment",
        },
        headers=headers,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("禁止项", "条件项", "提示项", "未命中")


def test_deidentify_returns_download_url(client, headers, csv_file, sample_df):
    # 先 calculate 拿 task_id
    r1 = client.post(
        "/api/v1/calculate",
        files={"file": csv_file},
        data={"identifiers": "[]"},
        headers=headers,
    )
    task_id = r1.json()["task_id"]

    # 再 deidentify
    r2 = client.post(
        "/api/v1/deidentify",
        json={
            "task_id": task_id,
            "csv_b64": _df_to_b64(sample_df),  # 让前端发原始数据,免在 RAM 持久
            "operations": [
                {"field": "phone", "op": "mask",
                 "params": {"keep_prefix": 3, "keep_suffix": 4}},
            ],
        },
        headers=headers,
    )
    assert r2.status_code == 200
    body = r2.json()
    assert "download_url" in body
    assert "metrics_after" in body


def _df_to_b64(df):
    import base64
    buf = io.BytesIO()
    df.to_csv(buf, index=False, encoding="utf-8-sig")
    return base64.b64encode(buf.getvalue()).decode("ascii")
