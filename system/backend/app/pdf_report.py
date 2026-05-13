"""HTML → PDF 报告生成。WeasyPrint + wqy-zenhei 字体。"""
from __future__ import annotations
import os
from typing import Dict

from jinja2 import Environment, FileSystemLoader, select_autoescape


_TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")


class PdfReportGenerator:
    def __init__(self):
        self.env = Environment(
            loader=FileSystemLoader(_TEMPLATE_DIR),
            autoescape=select_autoescape(["html"]),
        )

    def render_html(self, payload: Dict) -> str:
        tpl = self.env.get_template("report.html")
        return tpl.render(**payload)

    def generate(self, payload: Dict, out_path: str) -> str:
        from weasyprint import HTML
        html = self.render_html(payload)
        HTML(string=html, base_url=_TEMPLATE_DIR).write_pdf(out_path)
        return out_path
