# 闽台跨境电商个人信息合规自检工具 — 真功能化改造设计文档

**版本**: v1.0
**日期**: 2026-05-13
**研制单位**: 福建师范大学 法学部 / 网络空间安全学院
**适用部署**: http://47.122.45.152/
**密级**: 内部

---

## 1. 背景与问题

### 1.1 现状

工具已部署至 http://47.122.45.152/,但用户反馈"偏演示,实际功能没有"。代码审计确认:

| 模块 | 是否真实 | 关键问题 |
|------|---------|---------|
| 字段识别 | 半真 | 前端只匹配字段名,未分析数据值 |
| k-匿名/l-多样性计算 | 真 | 但只读 CSV 前 10KB,Excel 走不通 |
| 重识别风险场景 | 假 | 前端写死 2 个固定场景 |
| 法规适用分析 | 假 | 前端写死 3 行对比表 |
| 负面清单核验 | 假 | 前端写死"未命中" |
| PDF 报告 | 假 | 点击仅 `alert("演示")` |
| 法规 RAG 问答 | 不存在 | UI 和后端都未实现 |
| 整改方案/自助脱敏 | 不存在 | 仅一行文字提示 |

### 1.2 致命部署 Bug

`system/frontend/index.html` 第 413 行写死 `API_BASE = 'http://localhost:9000'`。
浏览器从 47.122.45.152 访问时,会请求**用户本机**的 9000 端口而非服务器,因此 100% 失败,
全部 fallback 到前端的 `fallbackData`(硬编码演示数据),用户因此感觉"全是假的"。

### 1.3 目标

把工具从演示品转为可用工具,实现 PRD 中六大模块的真功能,并保持现有 docker-compose 部署方式。

---

## 2. 总体架构

```
浏览器(用户)
   ↓ HTTP 80
[实机 nginx]  ← 用户已有,本设计不改
   ↓ 反代到 docker host:3000
[docker: frontend nginx :80→3000]
   ├─ 静态资源: index.html
   └─ /api/ 反代 → backend:8000
            ↓
[docker: backend FastAPI :8000]
   ├─ /api/v1/calculate         升级
   ├─ /api/v1/deidentify        新增
   ├─ /api/v1/negative-list/check 新增
   ├─ /api/v1/qa/ask            新增 RAG
   ├─ /api/v1/qa/preset         新增
   └─ /api/v1/report/generate   新增 PDF
            ↓
   ├─ knowledge/laws.json       新增 法规库
   ├─ knowledge/negative_list.json 新增 规则引擎
   ├─ /dev/shm/uploads (tmpfs)  原有,零落盘
   └─ /dev/shm/reports (tmpfs)  新增,PDF 临时
            ↓
[智谱 GLM-4 API]                可选,用 ENV 控制
```

### 2.1 数据流

**正常合规检测路径**:
1. 用户上传 CSV/Excel → `/api/v1/calculate`
2. 后端读全量数据 → 真实 k/l 计算 + 真实场景分析 + 真实负面清单核验
3. 返回完整结果 JSON → 前端渲染
4. 用户点"下载 PDF" → `/api/v1/report/generate` → 后端 HTML→PDF → 返回 download_url
5. 用户点"问问法规" → `/api/v1/qa/ask` → BM25 检索 + GLM-4 生成 → 返回带引用的答案

**自助脱敏路径**:
1. 用户上传文件,看到敏感字段
2. 在"自助脱敏面板"勾选字段→操作(掩码/泛化/哈希)
3. POST `/api/v1/deidentify` → 后端真处理 → 返回脱敏后文件 + 重算后的 k/l
4. 用户下载脱敏后文件,可直接传给境外接收方

---

## 3. 后端详细设计

### 3.1 技术栈

| 项 | 选型 | 说明 |
|---|------|------|
| 框架 | FastAPI 0.109 | 已有 |
| 数据处理 | pandas 2.1 | 已有 |
| PDF 生成 | WeasyPrint 60.2 | HTML→PDF,支持 CSS |
| 中文字体 | wqy-zenhei | yum 装,免费可商用 |
| RAG 检索 | rank-bm25 0.2.2 + jieba 0.42 | 纯 Python,免向量数据库 |
| LLM | 智谱 GLM-4 (bigmodel.cn) | openai SDK 兼容 |
| LLM SDK | openai 1.40 | 用兼容协议 |

### 3.2 接口规范

#### 3.2.1 POST `/api/v1/calculate` (升级)

**升级要点**:
- 读全量数据(放宽至 10MB / 5万行)
- 字段识别用值分析(身份证用正则,手机号用正则,地址用关键词)
- 真实重识别场景计算
- 真实负面清单核验

**Request** (multipart/form-data):
- `file`: CSV/Excel/JSON,≤10MB
- `identifiers`: JSON 字符串,可选(后端会自动识别,若用户已选会覆盖)

**Response**:
```json
{
  "task_id": "calc_a3f8b1c2",
  "file_info": {"rows": 487, "cols": 8, "size_kb": 124},
  "identifiers": [
    {"field": "phone", "type": "direct", "confidence": 0.98,
     "detection": "regex:^1\\d{10}$", "sample": "138****8888", "risk": "high"},
    {"field": "id_card", "type": "sensitive", "confidence": 0.99,
     "detection": "regex:^\\d{17}[0-9X]$", "sample": "350102********1234", "risk": "critical"}
  ],
  "metrics": {
    "k_anonymity": 2,
    "l_diversity": 1.8,
    "current_methods": ["掩码脱敏","哈希假名化"],
    "field_contributions": [
      {"field": "address", "uniqueness": 0.92, "comment": "区分度最高,建议泛化"},
      {"field": "order_time", "uniqueness": 0.74}
    ]
  },
  "scenarios": [
    {
      "name": "地址+小区关联攻击",
      "description": "样本中 23 条订单的'区县+街道'组合是唯一的",
      "affected_rows": 23,
      "risk": "high",
      "mitigation": "将 address 泛化到市级,使 k≥5"
    }
  ],
  "negative_list": {
    "status": "条件项",
    "hit_rules": [
      {"id": "NL-002", "name": "数据量阈值",
       "matched_because": "记录数 487 < 10万,可豁免安全评估"}
    ],
    "required_actions": ["选择标准合同路径","完成去标识化到 k≥5"]
  },
  "risk_level": "high",
  "risk_score": 4.1,
  "plain_summary": "检测到身份证号等敏感字段且 k-匿名值过低,建议先脱敏再传输",
  "processing_time_ms": 320
}
```

**算法细节**:

a. **字段类型识别**(`app/field_detector.py`):
```python
PATTERNS = {
    "phone": r"^1\d{10}$|^\d{3}\*{4}\d{4}$",
    "id_card": r"^\d{17}[\dXx]$|^\d{6}\*+\d{4}$",
    "email": r"^[\w.-]+@[\w-]+\.[\w.-]+$",
    "address": ["省","市","区","县","街","路","号"],
    "name_cn": r"^[一-龥]{2,5}$"
}
# 对每列采样 100 行,匹配率 > 70% 则判定为该类型
```

b. **真 k/l 计算**(`pandas.groupby`):
```python
quasi_cols = [...]  # 准标识符列
groups = df.groupby(quasi_cols, observed=True, dropna=False).size()
k = int(groups.min())
# l-多样性: 每组中敏感属性(商品类目)的唯一值数
l_per_group = df.groupby(quasi_cols)[sensitive_col].nunique()
l = float(l_per_group.min())
```

c. **重识别场景算法**(`app/risk_scenarios.py`):
- **场景A 地址唯一性**: `df.groupby(['province','city','district']).size()` 找 size==1 的行
- **场景B 时间+地址联合唯一**: `df.groupby(['city','district','order_hour']).size()`
- **场景C 商品偏好攻击**: 用 l-多样性结果

#### 3.2.2 POST `/api/v1/deidentify` (新增)

**Request**:
```json
{
  "task_id": "calc_a3f8b1c2",        // 引用之前的上传
  "operations": [
    {"field": "name", "op": "mask", "params": {"keep_first": 1}},
    {"field": "phone", "op": "mask", "params": {"keep_prefix": 3, "keep_suffix": 4}},
    {"field": "id_card", "op": "hash", "params": {"algorithm": "sha256", "salt": "auto"}},
    {"field": "address", "op": "generalize", "params": {"level": "city"}}
  ]
}
```

**Response**:
```json
{
  "task_id": "calc_a3f8b1c2",
  "download_url": "/api/v1/deidentify/download/dei_xyz123.csv",
  "ttl_seconds": 300,
  "changes_summary": [
    {"field":"name","before":"王某某","after":"王**","rows_affected":487},
    {"field":"phone","before":"13888888888","after":"138****8888","rows_affected":487}
  ],
  "metrics_after": {"k_anonymity": 8, "l_diversity": 3.2, "risk_level": "low"}
}
```

**支持的操作**:
- `mask`: 掩码(姓名/手机/邮箱/身份证)
- `hash`: 不可逆哈希(SHA-256/MD5,带 salt)
- `generalize`: 地址泛化(省/市/区) | 时间泛化(小时→天→月)
- `truncate`: 截断(只保留前 N 位)
- `suppress`: 抑制(整列删除)

#### 3.2.3 POST `/api/v1/negative-list/check` (新增)

可独立调用,也被 calculate 内部调用。

**Request**:
```json
{
  "data_categories": ["order","logistics","member"],
  "field_names": ["收件人姓名","手机号","身份证号","收货地址","商品名称"],
  "record_count": 487,
  "destination_region": "taiwan",
  "purpose": "ecommerce_fulfillment"
}
```

**Response**:
```json
{
  "status": "条件项",
  "hit_rules": [
    {
      "id": "NL-002",
      "category": "条件项",
      "title": "数据量级<10万",
      "matched_because": "记录数=487,豁免安全评估",
      "action_needed": "走标准合同备案路径"
    }
  ],
  "blocked_by_rules": [],
  "required_actions": ["选择标准合同路径","签订 SCC","完成去标识化"],
  "consultation_advice": "建议向接收方确认其符合台湾个资法第27条所要求的安全措施"
}
```

#### 3.2.4 POST `/api/v1/qa/ask` (新增 RAG)

**Request**:
```json
{
  "question": "我的订单数据传给台湾仓库要不要申请安全评估?",
  "session_id": "sess_xxx",     // 可选,用于多轮对话
  "stream": false               // 是否流式返回
}
```

**Response**:
```json
{
  "answer": "根据《个人信息保护法》第40条和您描述的场景(订单数据,推测数据量<10万),通常无需申请国家网信办主导的安全评估,可走标准合同备案路径。\n\n您需要做三件事:\n1. 对接收方进行个人信息保护影响评估(PIA)\n2. 与台湾接收方签订《个人信息出境标准合同》\n3. 向省级网信部门备案该合同\n\n需要注意,如您处理个人信息超过 100 万人或累计向境外提供超过 10 万人,则必须走安全评估路径。",
  "citations": [
    {"law":"中华人民共和国个人信息保护法","article":"第四十条",
     "text":"关键信息基础设施运营者...处理个人信息达到国家网信部门规定数量的个人信息处理者..."},
    {"law":"个人信息出境标准合同办法","article":"第四条","text":"..."}
  ],
  "comparison": {
    "mainland": "PIPL 第38条:三选一(评估/认证/标准合同),数据量<10万走标准合同",
    "taiwan": "个资法第27条:接收方应有适当安全维护措施"
  },
  "session_id": "sess_xxx"
}
```

**RAG 流程**:
```
question → jieba 分词 → BM25.get_scores(corpus=laws[].text) → Top5
若 GLM_API_KEY 存在: 调用 GLM-4 生成 → openai.chat.completions.create(model="glm-4-flash", base_url="https://open.bigmodel.cn/api/paas/v4/")
否则: 用模板拼接 Top5 条款 + 结构化结论
```

**Prompt 设计**(中文 + Few-shot):
```
你是闽台跨境电商合规咨询助手,基于以下法规条款回答用户问题。

要求:
1. 必须引用条文编号(如 PIPL 第40条),严禁编造法规
2. 若涉及两岸法规,给出对比说明
3. 给出 3 步可操作的建议
4. 不超过 300 字

【参考法规】
{retrieved_laws}

【用户问题】
{question}

【输出】(JSON 格式: {"answer": "...", "comparison": {"mainland":"","taiwan":""}})
```

#### 3.2.5 GET `/api/v1/qa/preset` (新增)

返回 12 个预设问题,展示在 Q&A 面板的快捷芯片。

```json
{
  "presets": [
    "我的订单数据传给台湾仓库要不要申请安全评估?",
    "客户手机号脱敏成 138****8888 算合规吗?",
    "数据量多少算重要数据?",
    "台湾接收方应该签什么合同?",
    "什么场景下必须做个人信息保护影响评估?",
    "...共12条"
  ]
}
```

#### 3.2.6 POST `/api/v1/report/generate` (新增 PDF)

**Request**:
```json
{"task_id": "calc_a3f8b1c2"}
```

**Response**: 返回 JSON 含下载链接(便于 TTL 复用,避免长时间下载请求):
```json
{
  "report_id": "FJNU-20260513-A1B2",
  "download_url": "/api/v1/report/download/FJNU-20260513-A1B2.pdf",
  "ttl_seconds": 300,
  "pages": 9,
  "size_kb": 245
}
```

下载实际 PDF 用 `GET /api/v1/report/download/{report_id}.pdf`,返回 `application/pdf` 流。

**PDF 内容结构**(10 节,对照 PRD 5.5.3):
1. 封面(福师大 Logo + 报告编号 + 二维码)
2. 评估摘要(风险等级徽章 + 核心结论 + 行动清单)
3. 出境场景描述
4. 标识符识别结果(表格)
5. 去标识化检测明细
6. 法规适用分析
7. 负面清单核验
8. 重识别风险评估
9. 整改任务清单
10. 免责声明 + 参考法规

**HTML 模板**: `app/templates/report.html`,Jinja2,内嵌 CSS 用思源黑体

### 3.3 后端代码组织

```
backend/app/
├── __init__.py
├── main.py                  ← 修改: 注册新路由
├── field_detector.py        ← 新增: 字段类型识别
├── address_parser.py        ← 已有
├── deidentify.py           ← 新增: 脱敏操作
├── risk_scenarios.py       ← 新增: 重识别场景算法
├── negative_list.py        ← 新增: 负面清单规则引擎
├── qa_rag.py               ← 新增: BM25 + GLM 调用
├── pdf_report.py           ← 新增: WeasyPrint 渲染
├── knowledge/
│   ├── laws.json           ← 新增: PIPL+个资法 50条
│   └── negative_list.json  ← 新增: 负面清单规则 20条
└── templates/
    └── report.html          ← 新增: PDF 报告模板
```

---

## 4. 前端详细设计

### 4.1 关键修复

**B1**: `API_BASE` 改成相对路径
```javascript
// 原:
const API_BASE = 'http://localhost:9000';
// 改:
const API_BASE = '/api/v1';  // 走 nginx 代理
```

### 4.2 UI 改动(在 index.html 单文件内)

#### 4.2.1 新增 "💬 法规智能问答" 卡片
- 显示位置: 在"📋 负面清单核验"和"📄 合规报告"之间
- 元素: 12 个预设问题芯片 + 输入框 + 历史对话区
- 交互: 点击芯片→自动填充输入框→发送,或自由输入
- 流式: 用 `EventSource` 接收流式响应,模拟打字效果

#### 4.2.2 新增 "🛠️ 自助脱敏" 卡片
- 显示位置: 在"⚠️ 重识别风险模拟"下方
- 元素: 字段列表(动态生成)+ 每行一个操作下拉框 + "执行并下载" 按钮
- 交互:
  - 根据 `/api/v1/calculate` 返回的字段自动展开
  - 选完操作 → 调用 `/api/v1/deidentify` → 显示 before/after diff
  - "下载脱敏后文件" 按钮 → 触发 blob 下载

#### 4.2.3 改 "📄 合规报告" 按钮
- 原: `onclick="alert('演示')"`
- 改: `onclick="downloadRealPDF()"`
- 实现: fetch POST `/api/v1/report/generate`,获取 download_url 后跳转

#### 4.2.4 渲染逻辑改动
所有渲染从写死的 `fallbackData` 改成读 `/api/v1/calculate` 返回的真实数据:
- `renderResults()` 改用 `backendData.scenarios`(真实场景)而非 `fallbackData.scenarios`
- `renderResults()` 改用 `backendData.negative_list`(真实核验)而非 fallback
- `renderResults()` 改用 `backendData.identifiers`(真实识别)而非前端正则

### 4.3 错误处理
- 后端不可达 → 顶部黄色提示条:"后端服务异常,部分功能不可用",而不是静默 fallback
- 上传文件过大 → toast 提示"文件超过 10MB"
- LLM 不可用 → Q&A 卡片显示"当前 RAG 走规则版,接入 LLM 后体验更佳"

---

## 5. 知识库设计

### 5.1 `knowledge/laws.json`

**规模**: 约 50 条法规条款。

**条款来源**:
- PIPL: 第 4, 13, 17, 21, 24, 28, 38, 39, 40, 55, 56, 57, 62, 66, 72 条 (15 条)
- 台湾个资法: 第 6, 11, 15, 19, 20, 21, 22, 27, 29 条 (9 条)
- 数据出境安全评估办法: 第 4, 8, 14 条 (3 条)
- 个人信息出境标准合同办法: 第 4, 6, 8 条 (3 条)
- 电子商务法: 第 24, 25 条 (2 条)
- 网络数据安全管理条例: 关键条款 (5 条)
- 福建自贸区跨境电商数据跨境便利化文件: (3 条)
- 其他相关函释: (10 条)

**条目结构**:
```json
{
  "id": "PIPL-40",
  "law": "中华人民共和国个人信息保护法",
  "article": "第四十条",
  "text": "[原文]",
  "summary": "[一句话总结]",
  "topics": ["跨境传输","安全评估","数据量阈值"],
  "scope": "mainland",
  "effective_date": "2021-11-01"
}
```

### 5.2 `knowledge/negative_list.json`

**规模**: 约 20 条规则。

**规则类型**:
- 数据类型禁止类(5条): 国家机密、未公开数据、生物识别等
- 数据类型条件类(8条): 健康、金融账户、行踪轨迹等
- 规模阈值类(3条): 10万人、100万人、累计阈值
- 接收方约束(4条): 高风险地区、未签 SCC、未做 PIA

**规则结构**:
```json
{
  "id": "NL-005",
  "category": "条件项",
  "title": "个人行踪轨迹信息",
  "trigger": "field_pattern",
  "patterns": ["位置","经纬度","gps","轨迹","坐标"],
  "condition": {"min_records": 1},
  "action": "需达到 k≥5 或经过去标识化处理",
  "exemption": "已泛化到区级以上,且无精确时间戳",
  "legal_basis": "PIPL 第28条 + 福建自贸区清单"
}
```

---

## 6. 部署与配置

### 6.1 docker-compose.yml 变更

```yaml
version: '3.8'

services:
  compliance-backend:
    build: ./backend
    container_name: fjnu-compliance-backend
    environment:
      - API_KEY=${API_KEY:-demo_key_change_in_prod}
      - LLM_API_KEY=${LLM_API_KEY:-}                                   # 智谱 GLM Key
      - LLM_BASE_URL=${LLM_BASE_URL:-https://open.bigmodel.cn/api/paas/v4/}
      - LLM_MODEL=${LLM_MODEL:-glm-4-flash}                            # 体验免费
      - ENVIRONMENT=production
    tmpfs:
      - /dev/shm/compliance_uploads:size=500m,mode=1777
      - /dev/shm/compliance_reports:size=200m,mode=1777
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  frontend:
    image: nginx:1.25-alpine
    container_name: fjnu-compliance-frontend
    ports:
      - "3000:80"               # 保持 3000,由实机 nginx 反代过来
    volumes:
      - ./frontend:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    restart: unless-stopped
    depends_on:
      - compliance-backend
```

### 6.2 .env 文件(新增,不入 git)

```
LLM_API_KEY=2b936b86a4244b8ba2677cb582ebf78f.pbIWrxTu4PqfhkGp
LLM_MODEL=glm-4-flash
API_KEY=fjnu_prod_key_xxxx
```

### 6.3 backend/Dockerfile 变更

```dockerfile
FROM ac2-registry.cn-hangzhou.cr.aliyuncs.com/ac2/base:alinux3.2304-py310

WORKDIR /app

# WeasyPrint 系统依赖 + 中文字体
RUN yum update -y && \
    yum install -y gcc python3-devel curl \
                   cairo cairo-devel pango pango-devel \
                   gdk-pixbuf2-devel libffi-devel \
                   shared-mime-info \
                   wqy-zenhei-fonts && \
    yum clean all

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN mkdir -p /dev/shm/compliance_uploads /dev/shm/compliance_reports && \
    chmod 1777 /dev/shm/compliance_uploads /dev/shm/compliance_reports

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 6.4 backend/requirements.txt 变更

```diff
 fastapi==0.109.0
 uvicorn[standard]==0.27.0
 python-multipart==0.0.6
 pandas==2.1.4
 openpyxl==3.1.2
 pydantic==2.5.3
 python-jose[cryptography]==3.3.0
 passlib[bcrypt]==1.7.4
+weasyprint==60.2
+jinja2==3.1.3
+openai==1.40.0
+rank-bm25==0.2.2
+jieba==0.42.1
+httpx==0.27.0
```

### 6.5 nginx.conf 变更

```nginx
server {
    listen 80;
    server_name _;
    client_max_body_size 12M;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://compliance-backend:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
        proxy_buffering off;     # 支持流式 SSE
    }
}
```

### 6.6 上线步骤

```bash
# 在服务器上
cd /path/to/system

# 1. 创建 .env(把 GLM Key 写进去,Key 不入仓库)
cat > .env << 'EOF'
LLM_API_KEY=<你在 bigmodel.cn 获取的体验/正式 Key,格式为 xxx.yyy>
LLM_MODEL=glm-4-flash
API_KEY=fjnu_prod_key_<随机字符串>
EOF
chmod 600 .env  # 限制读权限

# 2. 拉最新代码后,重新构建
docker-compose down
docker-compose up --build -d

# 3. 验证
docker-compose logs -f compliance-backend  # 看启动日志
curl http://localhost:3000/api/v1/qa/preset  # 测 nginx 代理是否通
```

---

## 7. 安全与合规

### 7.1 数据零留存承诺保持

- 上传文件→`/dev/shm/compliance_uploads`(tmpfs,断电即失)
- 脱敏后文件→`/dev/shm/compliance_uploads`,5 分钟自动清理
- PDF 报告→`/dev/shm/compliance_reports`,5 分钟自动清理
- 后端处理完毕立即 `os.remove()`

### 7.2 API Key 保护

- API Key 用 .env,不提交 git
- .env 加入 .gitignore
- docker-compose 用 `${LLM_API_KEY:-}` 注入,避免硬编码

### 7.3 LLM 调用限流

- 单 IP 每分钟最多 10 次 `/api/v1/qa/ask`
- 单次问题字符数<500
- 用 FastAPI middleware 实现简单内存限流(无 Redis)

### 7.4 上传文件校验

- 最大 10MB
- 只接受 .csv/.xlsx/.xls/.json
- 解析时 try/except,异常返回 4xx 不崩溃

---

## 8. 验收标准

| 验收项 | 标准 |
|--------|------|
| F1: API 联通 | 浏览器 Network 面板看到 `/api/v1/calculate` 返回 200 |
| F2: 真实 k 值 | 上传 demo-data/simple_order_20.csv,k 值不再永远是 3 |
| F3: 真实场景 | 不同数据集触发不同的场景描述 |
| F4: 真实负面清单 | 含身份证的数据 → 条件项,纯订单号 → 未命中 |
| F5: PDF 生成 | 点击下载得到 .pdf 文件,正确显示中文 |
| F6: RAG 问答 | 配 GLM Key 时,问"安全评估"返回带 PIPL 第40条引用的答案 |
| F7: RAG 退路 | 不配 GLM Key 时,仍返回检索到的法规条文 + 模板答案 |
| F8: 自助脱敏 | 选"地址→泛化市级",下载文件后地址只剩省市 |
| F9: 重新部署 | `docker-compose up --build -d` 一行命令即可上线 |

---

## 9. 不在本期范围(YAGNI)

- 用户账户系统、登录
- 历史检测记录持久化
- 批量文件处理
- 繁体中文 UI
- 移动端适配
- 法规知识库后台编辑界面
- 报告模板自定义
- 多租户

这些功能 PRD 中提到,但本期(2-3天工作量)不做,留待 v2。

---

## 10. 风险与缓解

| 风险 | 概率 | 影响 | 缓解 |
|------|-----|-----|------|
| WeasyPrint 在 Alibaba Linux 装失败 | 中 | PDF 不可用 | Dockerfile 明确装 cairo/pango,有备选 fpdf2 |
| GLM API 限流 | 低 | RAG 慢 | 实现退路:规则版回答始终可用 |
| 大文件(>10MB)解析超时 | 中 | 用户体验差 | 客户端先校验文件大小,后端 60s 超时 |
| 中文字体缺失 | 中 | PDF 乱码 | yum 装 wqy-zenhei,模板指定 font-family |
| API_KEY 泄露 | 低 | 滥用 | .env 600 权限,部署文档强调换 Key |

---

**附录 A: 接口认证**

所有 `/api/v1/*` 接口(除 `/api/v1/qa/preset`)都需要 `X-API-Key` Header。
当前 demo Key: `demo_key_change_in_prod`,上线必须改。

**附录 B: 智谱 GLM-4 模型说明**

- `glm-4-flash`: 免费,响应快,适合体验和高频问答(本项目默认)
- `glm-4-plus`: 付费,质量更高,适合正式上线后切换
- 限流: glm-4-flash 60 RPM,glm-4-plus 200 RPM
- OpenAI 兼容: `from openai import OpenAI; client = OpenAI(api_key=KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")`

---

*完。本设计覆盖 PRD 5.4 全部模块,可作为后续 plan 与实现的依据。*
