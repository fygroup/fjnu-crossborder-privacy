"""
闽台跨境电商个人信息合规自检工具 - 安全计算服务
福建师范大学 法学部 / 网络空间安全学院
"""

import os
import uuid
import shutil
from typing import List, Dict, Optional
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import pandas as pd

from .address_parser import AddressParser

app = FastAPI(
    title="闽台跨境电商合规安全计算服务",
    description="福建师范大学 法学部 × 网络空间安全学院 联合研制",
    version="1.0.0"
)

# CORS - allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# RAMDisk path for zero-persistence storage
RAMDISK_PATH = "/dev/shm/compliance_uploads"
os.makedirs(RAMDISK_PATH, exist_ok=True)

API_KEY = os.getenv("API_KEY", "demo_key_change_in_prod")

# ========== Pydantic Models ==========

class IdentifierField(BaseModel):
    field_name: str
    field_type: str = Field(..., pattern="^(direct|quasi|sensitive|non_sensitive)$")
    confidence: float = Field(..., ge=0.0, le=1.0)

class DeIdMetrics(BaseModel):
    k_anonymity: int
    l_diversity: float
    current_methods: List[str]
    suggestion: str

class ReidentificationRisk(BaseModel):
    level: str  # low / medium / high / critical
    level_text: str  # 大白话
    scenarios: List[Dict[str, str]]

class CalculationResult(BaseModel):
    task_id: str
    metrics: DeIdMetrics
    risk_level: str
    risk_level_text: str
    plain_summary: str
    identifier_count: Dict[str, int]
    processing_time_ms: int

class AddressParseRequest(BaseModel):
    address: str
    generalize_to: Optional[str] = "city"  # province / city / district

class AddressParseResult(BaseModel):
    original: str
    parsed: Dict[str, str]
    generalized: str
    generalize_to: str

# ========== Auth Dependency ==========

async def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")
    return x_api_key

# ========== Utility Functions ==========

def calculate_k_anonymity(df: pd.DataFrame, quasi_identifiers: List[str]) -> int:
    if not quasi_identifiers or not all(q in df.columns for q in quasi_identifiers):
        return 999
    try:
        groups = df.groupby(quasi_identifiers, observed=True).size()
        return int(groups.min()) if len(groups) > 0 else 999
    except Exception:
        return 999

def calculate_l_diversity(df: pd.DataFrame, quasi_ids: List[str], sensitive: str) -> float:
    if not all(q in df.columns for q in quasi_ids) or sensitive not in df.columns:
        return 0.0
    try:
        groups = df.groupby(quasi_ids, observed=True)
        l_values = [group[sensitive].nunique() for _, group in groups if len(group) > 0]
        return float(min(l_values)) if l_values else 0.0
    except Exception:
        return 0.0

def detect_deid_methods(df: pd.DataFrame, identifier_fields: List[IdentifierField]) -> List[str]:
    methods = set()
    for f in identifier_fields:
        if f.field_name not in df.columns:
            continue
        col = df[f.field_name].astype(str)
        if col.str.contains(r'\*{2,}', na=False).any():
            methods.add("掩码脱敏")
        if col.str.len().nunique() == 1 and col.str.match(r'^[a-f0-9]{32,64}$', na=False).any():
            methods.add("哈希假名化")
        if col.str.match(r'^\d{3}\*{4}\d{4}$', na=False).any():
            methods.add("手机掩码")
        if col.isna().sum() / len(col) > 0.9:
            methods.add("字段抑制")
    return list(methods)

def find_sensitive_column(columns: List[str]) -> Optional[str]:
    candidates = ["商品名称", "商品类目", "category", "product_name", "item_name"]
    for c in candidates:
        if c in columns:
            return c
    return columns[-1] if columns else None

def assess_risk(k: int, l: float, has_id_card: bool, methods: List[str]) -> (str, str, str):
    if has_id_card:
        return "high", "高风险", "检测到身份证号等敏感字段，建议先完成假名化处理再传输。"

    if k >= 5 and l >= 2:
        return "low", "低风险", "当前去标识化效果较好，风险可控。建议继续保持现有处理方式，可正常传输。"
    elif k >= 3 and l >= 1:
        return "medium", "中等风险", "去标识化基本合格，但仍有优化空间。建议提升地址泛化粒度至市级，或增加掩码位数。"
    else:
        return "high", "高风险", "去标识化效果不足，存在较高重识别风险。建议先按整改建议处理后再传输数据。"

def generate_suggestion(k: int, l: float, has_id_card: bool) -> str:
    suggestions = []
    if has_id_card:
        suggestions.append("身份证号建议使用不可逆哈希处理，或仅在清关必要场景中传输最小必要信息。")
    if k < 5:
        suggestions.append(f"k-匿名值为 {k}，建议将收货地址泛化至市级，移除街道和门牌号。")
    if l < 2:
        suggestions.append("l-多样性不足，建议对商品类目等敏感属性增加泛化粒度（如从具体SKU映射至大类）。")
    if not suggestions:
        return "去标识化指标达标，无需额外处理。"
    return "；".join(suggestions)

def generate_scenarios(data_type: str, quasi_ids: List[str], risk_level: str) -> List[Dict[str, str]]:
    scenarios = []
    if "address" in quasi_ids or "收货地址" in quasi_ids:
        scenarios.append({
            "name": "地址+房产平台关联攻击",
            "description": "攻击者通过收货地址中的小区名称，在房产交易或租房平台检索该小区住户信息，结合订单中的商品类型（如婴儿用品），推断出具体家庭身份。",
            "risk": "高" if risk_level == "high" else "中",
            "mitigation": "将地址泛化至市级，不保留区县以下信息。"
        })
    if "phone" in quasi_ids or "手机号" in quasi_ids:
        scenarios.append({
            "name": "手机号+快递柜关联攻击",
            "description": "攻击者利用掩码后的手机号前3位与后4位，在快递柜取件通知等公开信息中筛选匹配，还原完整手机号。",
            "risk": "中",
            "mitigation": "使用令牌化替代简单掩码，确保手机号不可还原。"
        })
    if "物流轨迹" in str(quasi_ids) or "location" in quasi_ids:
        scenarios.append({
            "name": "物流轨迹+社交定位关联攻击",
            "description": "攻击者通过包裹的精确物流轨迹（如某小区快递驿站），结合社交媒体上的地理位置打卡信息，定位到具体收件人。",
            "risk": "高" if risk_level == "high" else "中",
            "mitigation": "物流轨迹只保留到区级转运中心，不展示末端网点。"
        })
    if not scenarios:
        scenarios.append({
            "name": "准标识符组合攻击",
            "description": "多个准标识符组合（如性别+生日+城市）可能在大数据环境下唯一识别个人。",
            "risk": "低" if risk_level == "low" else "中",
            "mitigation": "确保准标识符组合满足k≥5的匿名性要求。"
        })
    return scenarios

# ========== API Endpoints ==========

@app.get("/")
def root():
    return {
        "project": "闽台跨境电商个人信息合规自检工具",
        "institution": "福建师范大学 法学部 / 网络空间安全学院",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}

@app.post("/api/v1/calculate", response_model=CalculationResult)
async def calculate_anonymity(
    file: UploadFile = File(...),
    identifiers: str = "",  # JSON string
    x_api_key: str = Header(...)
):
    start_time = datetime.now()

    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")

    # Parse identifiers JSON
    import json
    try:
        identifier_list = [IdentifierField(**item) for item in json.loads(identifiers or "[]")]
    except Exception:
        raise HTTPException(status_code=400, detail="identifiers must be a valid JSON array")

    task_id = f"calc_{uuid.uuid4().hex[:12]}"
    file_path = os.path.join(RAMDISK_PATH, f"{task_id}_{file.filename}")

    try:
        # Write to RAMDisk
        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        # Parse file
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file_path)
        elif file.filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(file_path)
        else:
            raise HTTPException(status_code=400, detail="仅支持 CSV/Excel 文件")

        if len(df) == 0:
            raise HTTPException(status_code=400, detail="文件为空")

        # Identify quasi-identifiers
        quasi_ids = [f.field_name for f in identifier_list if f.field_type in ['quasi', 'direct']]

        # Calculate k-anonymity
        k = calculate_k_anonymity(df, quasi_ids)

        # Calculate l-diversity
        sensitive_col = find_sensitive_column(list(df.columns))
        l = calculate_l_diversity(df, quasi_ids, sensitive_col) if sensitive_col else 0.0

        # Detect de-id methods
        methods = detect_deid_methods(df, identifier_list)

        # Check for ID card
        has_id_card = any(f.field_name in ['id_card', 'id_number', '身份证号', '身分證'] for f in identifier_list)

        # Assess risk
        risk_level, risk_level_text, plain_summary = assess_risk(k, l, has_id_card, methods)

        # Generate suggestion
        suggestion = generate_suggestion(k, l, has_id_card)

        # Count identifiers
        identifier_count = {
            "direct": sum(1 for f in identifier_list if f.field_type == "direct"),
            "quasi": sum(1 for f in identifier_list if f.field_type == "quasi"),
            "sensitive": sum(1 for f in identifier_list if f.field_type == "sensitive"),
            "non_sensitive": sum(1 for f in identifier_list if f.field_type == "non_sensitive")
        }

        processing_time = int((datetime.now() - start_time).total_seconds() * 1000)

        return CalculationResult(
            task_id=task_id,
            metrics=DeIdMetrics(
                k_anonymity=k,
                l_diversity=round(l, 2),
                current_methods=methods,
                suggestion=suggestion
            ),
            risk_level=risk_level,
            risk_level_text=risk_level_text,
            plain_summary=plain_summary,
            identifier_count=identifier_count,
            processing_time_ms=processing_time
        )

    finally:
        # Ensure file is deleted
        if os.path.exists(file_path):
            os.remove(file_path)

@app.post("/api/v1/address/parse", response_model=AddressParseResult)
async def parse_address_endpoint(
    request: AddressParseRequest,
    x_api_key: str = Header(...)
):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API Key")

    parser = AddressParser()
    parsed = parser.parse(request.address)
    generalized = parser.generalize(request.address, request.generalize_to)

    return AddressParseResult(
        original=request.address,
        parsed=parsed,
        generalized=generalized,
        generalize_to=request.generalize_to
    )

@app.get("/api/v1/demo/identifiers")
async def get_demo_identifiers():
    """Return demo identifier detection result for frontend simulation"""
    return {
        "task_id": "demo_ident_001",
        "file_name": "orders_demo.csv",
        "total_fields": 8,
        "identifier_fields": [
            {"field_name": "收件人姓名", "field_type": "direct", "confidence": 0.99, "sample": "王**", "risk_level": "high"},
            {"field_name": "手机号", "field_type": "direct", "confidence": 0.99, "sample": "138****8888", "risk_level": "high"},
            {"field_name": "收货地址", "field_type": "quasi", "confidence": 0.95, "sample": "福建省福州市鼓楼区...", "risk_level": "medium"},
            {"field_name": "身份证号", "field_type": "sensitive", "confidence": 0.98, "sample": "350102********1234", "risk_level": "critical"},
            {"field_name": "订单号", "field_type": "non_sensitive", "confidence": 0.95, "sample": "TB20240512001", "risk_level": "low"},
            {"field_name": "商品名称", "field_type": "non_sensitive", "confidence": 0.90, "sample": "高山乌龙茶", "risk_level": "low"},
            {"field_name": "支付金额", "field_type": "non_sensitive", "confidence": 0.85, "sample": "299.00", "risk_level": "low"},
            {"field_name": "下单时间", "field_type": "quasi", "confidence": 0.80, "sample": "2024-05-12 10:30", "risk_level": "medium"}
        ]
    }

@app.get("/api/v1/demo/report")
async def get_demo_report():
    """Return a complete demo report structure"""
    return {
        "report_id": "FJNU-20260512-001",
        "generated_at": datetime.now().isoformat(),
        "risk_level": "medium",
        "risk_score": 3.2,
        "summary": "检测到4个敏感字段，去标识化基本合格但k-匿名值不足，建议将地址泛化至市级后再传输。",
        "sections": {
            "identifier_summary": {
                "direct": 2,
                "quasi": 2,
                "sensitive": 1,
                "non_sensitive": 3
            },
            "de_identification": {
                "k_anonymity": 3,
                "l_diversity": 2.1,
                "current_methods": ["掩码脱敏", "手机掩码"],
                "suggestion": "k-匿名值为3，建议将收货地址泛化至市级，移除街道和门牌号。"
            },
            "legal_analysis": {
                "mainland": "依据《个人信息保护法》第38条，向台湾传输个人信息应通过安全评估、标准合同备案或专业认证。当前场景数据量较小，建议采用标准合同路径。",
                "taiwan": "依据台湾《个人资料保护法》第21条，跨境传输需有法定事由或当事人同意。电商订单履约属于法定事由，但需确保采取适当安全措施。",
                "difference": "大陆侧重事前评估与合同备案，台湾侧重当事人权利保障与事后问责。建议同时满足两岸要求。"
            },
            "negative_list": {
                "status": "未命中",
                "conclusion": "当前订单数据未落入福建自贸区负面清单限制范围，但涉及个人行踪轨迹信息需确保去标识化达标。"
            }
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
