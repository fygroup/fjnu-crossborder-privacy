import pytest
from app.qa_rag import QARag


def test_retrieve_returns_top_k():
    rag = QARag()
    hits = rag.retrieve("跨境传输个人信息需要安全评估吗", top_k=5)
    assert len(hits) <= 5
    assert all("id" in h and "score" in h for h in hits)


def test_retrieve_picks_relevant_articles():
    rag = QARag()
    hits = rag.retrieve("数据出境安全评估", top_k=3)
    ids = [h["id"] for h in hits]
    assert any("OUTBOUND-EVAL" in i or "PIPL-40" in i or "PIPL-38" in i for i in ids)


def test_fallback_when_no_llm_key(no_llm_env):
    rag = QARag()
    result = rag.ask("跨境传输个人信息需要安全评估吗?")
    assert result["answer"]
    assert isinstance(result["citations"], list)
    assert len(result["citations"]) > 0
    assert "comparison" in result


def test_compare_returns_differences():
    rag = QARag()
    hits = rag.retrieve("跨境传输个人信息需要安全评估吗", top_k=5)
    result = rag._compare(hits)
    assert "differences" in result
    assert isinstance(result["differences"], list)
    # 当同时检索到大陆和台湾条文时，应生成至少一条差异要点
    if result["mainland"] and result["taiwan"]:
        assert len(result["differences"]) > 0


def test_preset_questions_returned():
    rag = QARag()
    presets = rag.preset_questions()
    assert isinstance(presets, list)
    assert len(presets) >= 8
    assert all(isinstance(q, str) and "?" in q for q in presets)
