"""知识库管理后台：支持 JSON/Excel/CSV/Markdown/Word/TXT 上传解析"""
from __future__ import annotations
import io
import json
import os
import re
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import HTTPException, UploadFile

LAWS_PATH = os.path.join(os.path.dirname(__file__), "knowledge", "laws.json")


def _parse_topics(val: Any) -> List[str]:
    if isinstance(val, list):
        return [str(v).strip() for v in val if str(v).strip()]
    if isinstance(val, str):
        return [v.strip() for v in val.split(",") if v.strip()]
    return []


def _guess_law_name(law_id: str) -> str:
    if law_id.startswith("PIPL"):
        return "中华人民共和国个人信息保护法"
    if law_id.startswith("DSL"):
        return "中华人民共和国数据安全法"
    if law_id.startswith("CSL"):
        return "中华人民共和国网络安全法"
    if law_id.startswith("PIIA"):
        return "个人信息保护法（台湾）"
    return "未知法律"


def _df_to_laws(df: pd.DataFrame) -> List[Dict[str, Any]]:
    col_map: Dict[str, str] = {}
    for col in df.columns:
        c = col.strip().lower()
        if c in ("id", "编号"):
            col_map["id"] = col
        elif c in ("law", "法律", "法律名称"):
            col_map["law"] = col
        elif c in ("article", "条文", "条款", "条"):
            col_map["article"] = col
        elif c in ("text", "正文", "内容", "全文"):
            col_map["text"] = col
        elif c in ("summary", "摘要", "简介"):
            col_map["summary"] = col
        elif c in ("topics", "主题", "标签"):
            col_map["topics"] = col
        elif c in ("scope", "适用范围", "地区"):
            col_map["scope"] = col
        elif c in ("effective_date", "生效日期", "日期"):
            col_map["effective_date"] = col

    laws: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        law = {
            "id": str(row.get(col_map.get("id", "id"), "")).strip(),
            "law": str(row.get(col_map.get("law", "law"), "")).strip(),
            "article": str(row.get(col_map.get("article", "article"), "")).strip(),
            "text": str(row.get(col_map.get("text", "text"), "")).strip(),
            "summary": str(row.get(col_map.get("summary", "summary"), "")).strip(),
            "topics": _parse_topics(row.get(col_map.get("topics", "topics"), "")),
            "scope": str(row.get(col_map.get("scope", "scope"), "mainland")).strip(),
            "effective_date": str(row.get(col_map.get("effective_date", "effective_date"), "")).strip(),
        }
        if law["id"] and law["text"]:
            laws.append(law)
    return laws


def _md_to_laws(text: str) -> List[Dict[str, Any]]:
    laws: List[Dict[str, Any]] = []
    # 优先匹配 "ID: 条文" 格式，如 "PIPL-40: 第四十条"
    pattern = r'(?:^|\n)(?:#{1,3}\s+)?([A-Z]+-\d+)\s*[：:]\s*(.*?)(?:\n|$)(.*?)(?=(?:\n(?:#{1,3}\s+)?[A-Z]+-\d+\s*[：:])|$)'
    matches = re.findall(pattern, text, re.DOTALL)

    if not matches:
        # 备选：按 "第X条" 分片
        pattern2 = r'(?:^|\n)(?:#{1,3}\s+)?(第[一二三四五六七八九十百千\d]+条)[：:]\s*(.*?)(?:\n|$)(.*?)(?=(?:\n(?:#{1,3}\s+)?第[一二三四五六七八九十百千\d]+条[：:])|$)'
        matches2 = re.findall(pattern2, text, re.DOTALL)
        for article, title, content in matches2:
            laws.append({
                "id": f"ART-{len(laws)+1:03d}",
                "law": "未知法律",
                "article": article.strip(),
                "text": (title + "\n" + content).strip(),
                "summary": "",
                "topics": [],
                "scope": "mainland",
                "effective_date": "",
            })
    else:
        for law_id, article, content in matches:
            laws.append({
                "id": law_id.strip(),
                "law": _guess_law_name(law_id.strip()),
                "article": article.strip(),
                "text": content.strip(),
                "summary": "",
                "topics": [],
                "scope": "mainland",
                "effective_date": "",
            })
    return laws


class LawParser:
    @staticmethod
    def parse_json(file_bytes: bytes) -> List[Dict[str, Any]]:
        data = json.loads(file_bytes.decode("utf-8"))
        if isinstance(data, dict):
            data = [data]
        return data if isinstance(data, list) else []

    @staticmethod
    def parse_csv(file_bytes: bytes) -> List[Dict[str, Any]]:
        df = pd.read_csv(io.BytesIO(file_bytes))
        return _df_to_laws(df)

    @staticmethod
    def parse_excel(file_bytes: bytes) -> List[Dict[str, Any]]:
        df = pd.read_excel(io.BytesIO(file_bytes))
        return _df_to_laws(df)

    @staticmethod
    def parse_markdown(file_bytes: bytes) -> List[Dict[str, Any]]:
        text = file_bytes.decode("utf-8")
        return _md_to_laws(text)

    @staticmethod
    def parse_docx(file_bytes: bytes) -> List[Dict[str, Any]]:
        try:
            from docx import Document  # type: ignore
        except ImportError as e:
            raise HTTPException(status_code=500, detail="python-docx 未安装，无法解析 Word 文件") from e
        doc = Document(io.BytesIO(file_bytes))
        text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        return _md_to_laws(text)

    @staticmethod
    def parse_txt(file_bytes: bytes) -> List[Dict[str, Any]]:
        text = file_bytes.decode("utf-8")
        return _md_to_laws(text)


class KnowledgeBaseManager:
    """知识库 CRUD + 文件导入导出"""

    def __init__(self, laws_path: Optional[str] = None):
        self.laws_path = laws_path or LAWS_PATH

    def _load(self) -> List[Dict[str, Any]]:
        with open(self.laws_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _save(self, laws: List[Dict[str, Any]]) -> None:
        with open(self.laws_path, "w", encoding="utf-8") as f:
            json.dump(laws, f, ensure_ascii=False, indent=2)

    def list_all(self, page: int = 1, page_size: int = 20) -> Dict[str, Any]:
        laws = self._load()
        total = len(laws)
        start = (page - 1) * page_size
        end = start + page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": laws[start:end],
        }

    def get(self, law_id: str) -> Optional[Dict[str, Any]]:
        for law in self._load():
            if law.get("id") == law_id:
                return law
        return None

    def create(self, item: Dict[str, Any]) -> Dict[str, Any]:
        laws = self._load()
        if any(l.get("id") == item.get("id") for l in laws):
            raise HTTPException(status_code=400, detail=f"ID {item['id']} 已存在")
        laws.append(item)
        self._save(laws)
        return item

    def update(self, law_id: str, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        laws = self._load()
        for i, law in enumerate(laws):
            if law.get("id") == law_id:
                laws[i].update(item)
                laws[i]["id"] = law_id
                self._save(laws)
                return laws[i]
        return None

    def delete(self, law_id: str) -> bool:
        laws = self._load()
        new_laws = [l for l in laws if l.get("id") != law_id]
        if len(new_laws) == len(laws):
            return False
        self._save(new_laws)
        return True

    def upload_file(self, file: UploadFile) -> Dict[str, Any]:
        raw = file.file.read()
        filename = (file.filename or "").lower()
        parser = LawParser()

        if filename.endswith(".json"):
            new_laws = parser.parse_json(raw)
        elif filename.endswith((".xlsx", ".xls")):
            new_laws = parser.parse_excel(raw)
        elif filename.endswith(".csv"):
            new_laws = parser.parse_csv(raw)
        elif filename.endswith(".md"):
            new_laws = parser.parse_markdown(raw)
        elif filename.endswith(".docx"):
            new_laws = parser.parse_docx(raw)
        elif filename.endswith(".txt"):
            new_laws = parser.parse_txt(raw)
        else:
            raise HTTPException(
                status_code=400,
                detail="不支持的文件格式，请上传 JSON/Excel/CSV/Markdown/Word/TXT",
            )

        valid = []
        for law in new_laws:
            if law.get("id") and law.get("text"):
                if "topics" not in law:
                    law["topics"] = []
                valid.append(law)

        laws = self._load()
        existing_ids = {l["id"]: i for i, l in enumerate(laws)}
        added = 0
        updated = 0
        for law in valid:
            if law["id"] in existing_ids:
                laws[existing_ids[law["id"]]] = law
                updated += 1
            else:
                laws.append(law)
                added += 1

        self._save(laws)
        return {
            "parsed": len(new_laws),
            "valid": len(valid),
            "added": added,
            "updated": updated,
            "total": len(laws),
        }

    def export(self) -> bytes:
        laws = self._load()
        return json.dumps(laws, ensure_ascii=False, indent=2).encode("utf-8")
