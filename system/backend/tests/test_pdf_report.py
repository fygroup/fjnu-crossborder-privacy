import os
import pytest


weasyprint_available = pytest.importorskip("weasyprint", reason="WeasyPrint not installed locally; runs in Docker")


def test_render_html_returns_html_string():
    from app.pdf_report import PdfReportGenerator
    payload = _sample_payload()
    html = PdfReportGenerator().render_html(payload)
    assert "<h1>" in html
    assert payload["report_id"] in html
    assert "福建师范大学" in html


def test_generate_pdf_writes_file(tmp_path):
    from app.pdf_report import PdfReportGenerator
    out = tmp_path / "r.pdf"
    PdfReportGenerator().generate(_sample_payload(), str(out))
    assert out.exists()
    assert out.stat().st_size > 1000
    with open(out, "rb") as f:
        assert f.read(4) == b"%PDF"


def _sample_payload():
    return {
        "report_id": "FJNU-20260513-A1B2",
        "generated_at": "2026-05-13 10:00:00",
        "risk_level": "medium",
        "risk_level_text": "中等风险",
        "risk_score": 3.2,
        "plain_summary": "测试摘要。",
        "required_actions": ["选择标准合同路径", "完成 k≥5 的去标识化"],
        "file_info": {"filename": "test.csv", "rows": 487, "cols": 8, "size_kb": 124},
        "identifiers": [
            {"field_name": "phone", "field_type": "direct", "semantic": "phone",
             "confidence": 0.98, "sample": "138****8888", "risk_level": "high"},
        ],
        "metrics": {"k_anonymity": 3, "l_diversity": 2.1,
                    "current_methods": ["掩码"], "suggestion": "提升 k"},
        "scenarios": [
            {"name": "地址", "description": "test", "affected_rows": 5,
             "risk": "medium", "mitigation": "泛化"},
        ],
        "legal_analysis": {
            "mainland": "PIPL 第38条…",
            "taiwan": "个资法第21条…",
            "differences": [
                "大陆要求通过安全评估、标准合同备案或专业认证三选一的事前路径。",
                "台湾侧重法定事由或当事人同意，必要时需主管机关许可。",
                "电商订单履约两岸均认可为合同所必需，但大陆还要求完成标准合同备案。",
            ],
        },
        "negative_list": {
            "status": "条件项",
            "hit_rules": [{"id": "NL-012", "category": "提示项",
                           "title": "<10万", "matched_because": "100<100000",
                           "action": "走 SCC"}],
            "consultation_advice": "建议向接收方确认安全措施",
        },
        "citations": [{"law": "PIPL", "article": "第38条", "text": "测试条文..."}],
    }
