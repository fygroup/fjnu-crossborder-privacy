"""闽台跨境电商个人信息合规自检工具 - FastAPI 后端
福建师范大学 法学院 / 网络空间安全学院
"""
from __future__ import annotations
import asyncio
import base64
import io
import json
import os
import shutil
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import (
    BackgroundTasks, FastAPI, File, Header, HTTPException, Request, UploadFile
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from .address_parser import AddressParser
from .deidentify import Deidentifier, Operation
from .field_detector import FieldDetection, FieldDetector, FieldType
from .file_cleanup import cleanup_loop
from .negative_list import NegativeListEngine
from .pdf_report import PdfReportGenerator
from .qa_rag import QARag
from .rate_limit import InMemoryRateLimiter
from .risk_scenarios import RiskScenarioAnalyzer

# ============ 配置 ============
API_KEY = os.getenv("API_KEY", "demo_key_change_in_prod")
RAMDISK_UPLOADS = "/dev/shm/compliance_uploads"
RAMDISK_REPORTS = "/dev/shm/compliance_reports"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_ROWS = 50_000

os.makedirs(RAMDISK_UPLOADS, exist_ok=True)
os.makedirs(RAMDISK_REPORTS, exist_ok=True)

# 进程级单例
detector = FieldDetector()
deidentifier = Deidentifier()
risk_analyzer = RiskScenarioAnalyzer()
nl_engine = NegativeListEngine()
qa_rag = QARag()
pdf_gen = PdfReportGenerator()
qa_limiter = InMemoryRateLimiter(max_per_window=10, window_seconds=60)

# 内存索引 task_id → 上传文件路径(零持久,断电即失)
TASK_FILES: Dict[str, str] = {}


app = FastAPI(
    title="闽台跨境电商合规安全计算服务",
    description="福建师范大学 法学院 × 网络空间安全学院 联合研制",
    version="2.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


@app.on_event("startup")
async def _startup():
    asyncio.create_task(
        cleanup_loop([RAMDISK_UPLOADS, RAMDISK_REPORTS], ttl_seconds=300, interval=60)
    )


# ============ 模型 ============
class IdentifierIn(BaseModel):
    field_name: str
    field_type: str = Field(..., pattern="^(direct|quasi|sensitive|non_sensitive)$")
    confidence: float = Field(..., ge=0, le=1)


class DeidRequest(BaseModel):
    task_id: str
    csv_b64: str  # 前端把上次上传的文件 b64 回传(零持久原则)
    operations: List[Dict[str, Any]]


class NegativeListRequest(BaseModel):
    field_names: List[str]
    record_count: int
    destination_region: str = "taiwan"
    purpose: Optional[str] = None
    data_categories: Optional[List[str]] = None


class QARequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    session_id: Optional[str] = None


class ReportRequest(BaseModel):
    task_id: str
    payload: Dict[str, Any]  # 直接传 calculate 的返回 + identifiers


# ============ 工具 ============
def _verify(x_api_key: Optional[str]):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")


def _read_dataframe(filename: str, raw: bytes) -> pd.DataFrame:
    name = filename.lower()
    if name.endswith(".csv"):
        return pd.read_csv(io.BytesIO(raw))
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    if name.endswith(".json"):
        return pd.read_json(io.BytesIO(raw))
    raise HTTPException(status_code=400, detail="仅支持 CSV/Excel/JSON")


def _detect_col_role(detections, role: str) -> Optional[str]:
    for d in detections:
        if d.semantic == role:
            return d.field_name
    return None


# ============ 基本接口 ============
@app.get("/")
def root():
    return {
        "project": "闽台跨境电商个人信息合规自检工具",
        "institution": "福建师范大学 法学院 / 网络空间安全学院",
        "version": "2.0.0", "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


# ============ 1. 真实计算 ============
@app.post("/api/v1/calculate")
async def calculate(
    file: UploadFile = File(...),
    identifiers: str = "",
    x_api_key: Optional[str] = Header(None),
):
    _verify(x_api_key)
    start = datetime.now()

    raw = await file.read()
    if len(raw) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"文件超过 {MAX_FILE_SIZE//1024//1024}MB 限制")

    df = _read_dataframe(file.filename or "upload.csv", raw)
    if len(df) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    if len(df) > MAX_ROWS:
        df = df.head(MAX_ROWS)

    task_id = f"calc_{uuid.uuid4().hex[:12]}"

    # 字段检测
    user_overrides = {}
    if identifiers:
        try:
            for item in json.loads(identifiers):
                user_overrides[item["field_name"]] = item
        except Exception:
            raise HTTPException(status_code=400, detail="identifiers 必须是合法 JSON")

    detections = detector.detect_dataframe(df)
    ident_out = []
    for d in detections:
        ov = user_overrides.get(d.field_name)
        if ov:
            ident_out.append({
                "field_name": d.field_name,
                "field_type": ov.get("field_type", d.field_type.value),
                "semantic": d.semantic,
                "confidence": ov.get("confidence", d.confidence),
                "sample": d.sample,
                "detection": d.detection_method,
                "risk_level": d.risk_level,
            })
        else:
            ident_out.append({
                "field_name": d.field_name,
                "field_type": d.field_type.value,
                "semantic": d.semantic,
                "confidence": d.confidence,
                "sample": d.sample,
                "detection": d.detection_method,
                "risk_level": d.risk_level,
            })

    # k/l 指标
    quasi = [d.field_name for d in detections
             if d.field_type in (FieldType.DIRECT, FieldType.QUASI)]
    k = _calc_k(df, quasi)

    sensitive_col = _detect_col_role(detections, "product") or _detect_col_role(detections, "amount")
    l = _calc_l(df, quasi, sensitive_col) if sensitive_col else 0.0

    methods = _detect_methods(df, detections)

    # 场景
    addr_col = _detect_col_role(detections, "address")
    time_col = _detect_col_role(detections, "datetime")
    scenarios = risk_analyzer.analyze(df, address_col=addr_col,
                                      time_col=time_col, sensitive_col=sensitive_col)

    # 负面清单
    nl_result = nl_engine.check(
        field_names=list(df.columns),
        record_count=len(df),
        destination="taiwan",
        purpose="ecommerce_fulfillment",
    )

    has_id_card = any(d.semantic == "id_card" for d in detections)
    risk_level, risk_text, summary = _assess(k, l, has_id_card, nl_result)

    # 法规适用分析
    citations = qa_rag.retrieve(summary or "跨境传输个人信息", top_k=5)
    legal_analysis = qa_rag._compare(citations)

    # 保存上传缓存,5 分钟自动清理
    file_path = os.path.join(RAMDISK_UPLOADS, f"{task_id}.csv")
    df.to_csv(file_path, index=False, encoding="utf-8-sig")
    TASK_FILES[task_id] = file_path

    elapsed = int((datetime.now() - start).total_seconds() * 1000)
    return {
        "task_id": task_id,
        "file_info": {
            "filename": file.filename,
            "rows": int(len(df)),
            "cols": int(len(df.columns)),
            "size_kb": round(len(raw) / 1024, 1),
        },
        "identifiers": ident_out,
        "metrics": {
            "k_anonymity": k,
            "l_diversity": round(l, 2),
            "current_methods": methods,
            "suggestion": _suggestion(detections),
        },
        "scenarios": scenarios,
        "negative_list": nl_result,
        "risk_level": risk_level,
        "risk_level_text": risk_text,
        "risk_score": _risk_score(k, l, has_id_card, nl_result),
        "plain_summary": summary,
        "legal_analysis": legal_analysis,
        "processing_time_ms": elapsed,
    }


def _calc_k(df: pd.DataFrame, quasi: List[str]) -> int:
    if not quasi or not all(c in df.columns for c in quasi):
        return 999
    try:
        sizes = df.groupby(quasi, observed=True, dropna=False).size()
        return int(sizes.min()) if len(sizes) > 0 else 999
    except Exception:
        return 999


def _calc_l(df: pd.DataFrame, quasi: List[str], sensitive: str) -> float:
    if not quasi or sensitive not in df.columns:
        return 0.0
    try:
        nuns = df.groupby(quasi, observed=True)[sensitive].nunique()
        return float(nuns.min()) if len(nuns) > 0 else 0.0
    except Exception:
        return 0.0


def _detect_methods(df: pd.DataFrame, detections) -> List[str]:
    methods = set()
    for d in detections:
        if d.field_name not in df.columns:
            continue
        col = df[d.field_name].astype(str)
        if col.str.contains(r"\*{2,}", na=False).any():
            methods.add("掩码脱敏")
        if col.str.match(r"^[a-f0-9]{32,64}$", na=False).any():
            methods.add("哈希假名化")
        if col.str.match(r"^\d{3}\*{4}\d{4}$", na=False).any():
            methods.add("手机掩码")
    return sorted(methods)


def _assess(k: int, l: float, has_id_card: bool, nl: Dict) -> tuple:
    if nl["status"] == "禁止项":
        return "critical", "禁止出境", "命中负面清单禁止项,该数据禁止出境。"
    if has_id_card:
        return "high", "高风险", "检测到身份证号等敏感字段,建议先完成假名化处理再传输。"
    if k >= 5 and l >= 2:
        return "low", "低风险", "去标识化效果良好,风险可控,可正常传输。"
    if k >= 3 and l >= 1:
        return "medium", "中等风险", "去标识化基本合格,建议提升地址泛化粒度。"
    return "high", "高风险", "去标识化效果不足,存在较高重识别风险,建议先按建议处理。"


def _suggestion(detections: List[FieldDetection]) -> str:
    """根据实际检测到的字段，生成字段级优化建议，不提及 k/l 技术术语。"""
    suggestions = []
    seen = set()
    for d in detections:
        if d.field_name in seen:
            continue
        seen.add(d.field_name)
        if d.semantic == "id_card":
            suggestions.append(f"{d.field_name}：建议使用不可逆哈希（如 SHA-256）处理，原始身份证号不直接出境")
        elif d.semantic == "phone":
            suggestions.append(f"{d.field_name}：建议掩码处理，仅保留前3位与后4位，或使用令牌化替代真实手机号")
        elif d.semantic == "email":
            suggestions.append(f"{d.field_name}：建议对用户名部分掩码或哈希处理")
        elif d.semantic == "name":
            suggestions.append(f"{d.field_name}：建议掩码为姓氏+**或替换为匿名标识")
        elif d.semantic == "address":
            suggestions.append(f"{d.field_name}：建议泛化到省/市级，不保留街道、小区、门牌号")
        elif d.semantic in ("datetime", "time"):
            suggestions.append(f"{d.field_name}：建议泛化到日期或月份，不保留具体时分秒")
    if not suggestions:
        return "当前字段组合风险较低，按现有方式处理即可。"
    return "；".join(suggestions)


def _risk_score(k: int, l: float, has_id_card: bool, nl: Dict) -> float:
    s = 1.0
    if k < 5:
        s += 1.0
    if k < 3:
        s += 0.5
    if l < 2:
        s += 0.5
    if has_id_card:
        s += 1.0
    if nl["status"] == "禁止项":
        s = 5.0
    elif nl["status"] == "条件项":
        s += 0.5
    return min(5.0, round(s, 1))


# ============ 2. 自助脱敏 ============
@app.post("/api/v1/deidentify")
async def deidentify(req: DeidRequest, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    try:
        raw = base64.b64decode(req.csv_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="csv_b64 解码失败")
    df = pd.read_csv(io.BytesIO(raw))

    ops = [Operation(**op) for op in req.operations]
    out_df = deidentifier.apply(df, ops)
    summary = deidentifier.last_summary

    # 重算 k/l
    detections = detector.detect_dataframe(out_df)
    quasi = [d.field_name for d in detections
             if d.field_type in (FieldType.DIRECT, FieldType.QUASI)]
    k = _calc_k(out_df, quasi)
    sens_col = _detect_col_role(detections, "product")
    l = _calc_l(out_df, quasi, sens_col) if sens_col else 0.0

    dei_id = f"dei_{uuid.uuid4().hex[:12]}"
    out_path = os.path.join(RAMDISK_UPLOADS, f"{dei_id}.csv")
    out_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    TASK_FILES[dei_id] = out_path

    has_id = any(d.semantic == "id_card" for d in detections)
    nl_dummy = {"status": "未命中"}
    risk_level, risk_text, _ = _assess(k, l, has_id, nl_dummy)

    return {
        "task_id": req.task_id,
        "deid_id": dei_id,
        "download_url": f"/api/v1/deidentify/download/{dei_id}.csv",
        "ttl_seconds": 300,
        "changes_summary": summary,
        "metrics_after": {
            "k_anonymity": k,
            "l_diversity": round(l, 2),
            "risk_level": risk_level,
            "risk_level_text": risk_text,
        },
    }


@app.get("/api/v1/deidentify/download/{filename}")
async def deid_download(filename: str, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    # 防路径穿越
    safe = os.path.basename(filename)
    path = os.path.join(RAMDISK_UPLOADS, safe)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="文件已过期或不存在")
    return FileResponse(path, filename=safe, media_type="text/csv")


# ============ 3. 负面清单 ============
@app.post("/api/v1/negative-list/check")
async def negative_check(req: NegativeListRequest, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    return nl_engine.check(
        field_names=req.field_names,
        record_count=req.record_count,
        destination=req.destination_region,
        purpose=req.purpose,
        data_categories=req.data_categories,
    )


# ============ 4. RAG 问答 ============
@app.post("/api/v1/qa/ask")
async def qa_ask(req: QARequest, request: Request,
                 x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    client_ip = request.client.host if request.client else "unknown"
    if not qa_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="请求过于频繁,请稍后再试")
    return qa_rag.ask(req.question, req.session_id)


@app.get("/api/v1/qa/preset")
async def qa_preset():
    return {"presets": qa_rag.preset_questions()}


# ============ 5. PDF 报告 ============
@app.post("/api/v1/report/generate")
async def report_generate(req: ReportRequest, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    report_id = f"FJNU-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    payload = dict(req.payload)
    payload.setdefault("report_id", report_id)
    payload.setdefault("generated_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    # 用法规引用兜底
    if "citations" not in payload:
        payload["citations"] = qa_rag.retrieve(payload.get("plain_summary", "跨境传输"), top_k=5)
    if "legal_analysis" not in payload:
        cmp = qa_rag._compare(payload["citations"])
        payload["legal_analysis"] = cmp
    if "required_actions" not in payload:
        payload["required_actions"] = payload.get("negative_list", {}).get("required_actions", [])

    out_path = os.path.join(RAMDISK_REPORTS, f"{report_id}.pdf")
    pdf_gen.generate(payload, out_path)
    size_kb = round(os.path.getsize(out_path) / 1024, 1)
    return {
        "report_id": report_id,
        "download_url": f"/api/v1/report/download/{report_id}.pdf",
        "ttl_seconds": 300,
        "size_kb": size_kb,
    }


@app.get("/api/v1/report/download/{filename}")
async def report_download(filename: str, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    safe = os.path.basename(filename)
    path = os.path.join(RAMDISK_REPORTS, safe)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="报告已过期或不存在")
    return FileResponse(path, filename=safe, media_type="application/pdf")


# ============ 6. 知识库管理后台 ============
from .admin_kb import KnowledgeBaseManager

_kb_mgr = KnowledgeBaseManager()


class LawItem(BaseModel):
    id: str
    law: str = ""
    article: str = ""
    text: str
    summary: str = ""
    topics: List[str] = []
    scope: str = "mainland"
    effective_date: str = ""


@app.get("/api/v1/admin/kb/list")
async def kb_list(page: int = 1, page_size: int = 20, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    return _kb_mgr.list_all(page=page, page_size=page_size)


@app.get("/api/v1/admin/kb/{law_id}")
async def kb_get(law_id: str, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    item = _kb_mgr.get(law_id)
    if not item:
        raise HTTPException(status_code=404, detail="条目不存在")
    return item


@app.post("/api/v1/admin/kb/create")
async def kb_create(item: LawItem, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    created = _kb_mgr.create(item.model_dump())
    qa_rag.rebuild()
    return created


@app.post("/api/v1/admin/kb/upload")
async def kb_upload(file: UploadFile = File(...), x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    result = _kb_mgr.upload_file(file)
    # 重建 BM25 索引
    qa_rag.rebuild()
    return result


@app.put("/api/v1/admin/kb/{law_id}")
async def kb_update(law_id: str, item: LawItem, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    updated = _kb_mgr.update(law_id, item.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="条目不存在")
    qa_rag.rebuild()
    return updated


@app.delete("/api/v1/admin/kb/{law_id}")
async def kb_delete(law_id: str, x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    ok = _kb_mgr.delete(law_id)
    if not ok:
        raise HTTPException(status_code=404, detail="条目不存在")
    qa_rag.rebuild()
    return {"deleted": True, "id": law_id}


@app.post("/api/v1/admin/kb/rebuild")
async def kb_rebuild(x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    qa_rag.rebuild()
    return {"rebuilt": True, "total_laws": len(qa_rag.laws)}


@app.get("/api/v1/admin/kb/export")
async def kb_export(x_api_key: Optional[str] = Header(None)):
    _verify(x_api_key)
    data = _kb_mgr.export()
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=laws_export.json"},
    )


# ============ 兼容旧 demo 接口(保留前端兼容) ============
@app.get("/api/v1/demo/identifiers")
async def demo_identifiers():
    return {"task_id": "demo_001", "file_name": "orders_demo.csv",
            "identifier_fields": []}


@app.get("/api/v1/demo/report")
async def demo_report():
    return {"report_id": "FJNU-DEMO", "generated_at": datetime.now().isoformat()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
