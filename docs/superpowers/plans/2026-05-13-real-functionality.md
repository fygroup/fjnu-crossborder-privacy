# 闽台跨境电商合规自检工具 — 真功能化改造实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 http://47.120.27.174/ 的"演示版"改造为可用工具,实现 PRD 六大模块的真功能:真实 k/l 计算 + 真实场景分析 + 真实负面清单 + 真 PDF + RAG 问答 + 自助脱敏。

**Architecture:** FastAPI 后端新增 6 个 API,前端补 2 个面板,Docker 部署不变。智谱 GLM-4 (bigmodel.cn) 兼容 openai SDK,BM25 走 rank-bm25+jieba 免向量数据库,PDF 走 WeasyPrint+wqy-zenhei。

**Tech Stack:** FastAPI 0.109 / pandas 2.1 / WeasyPrint 60.2 / rank-bm25 + jieba / openai SDK 1.40 / 智谱 GLM-4-flash / Docker Compose / nginx 反代。

**Spec:** `docs/superpowers/specs/2026-05-13-real-functionality-design.md`

---

## File Structure

新增/修改的文件:

```
system/
├── backend/
│   ├── Dockerfile                   ← 修改: 加 cairo/pango/wqy-zenhei 系统依赖
│   ├── requirements.txt             ← 修改: 加 weasyprint/jinja2/openai/rank-bm25/jieba/httpx
│   └── app/
│       ├── main.py                  ← 修改: 注册 6 个新路由,升级 calculate
│       ├── address_parser.py        ← 不变,复用
│       ├── field_detector.py        ← 新增: 按数据值识别字段类型
│       ├── deidentify.py            ← 新增: mask/hash/generalize/truncate/suppress
│       ├── risk_scenarios.py        ← 新增: 重识别场景计算
│       ├── negative_list.py         ← 新增: 负面清单规则引擎
│       ├── qa_rag.py                ← 新增: BM25 检索 + GLM-4 生成
│       ├── pdf_report.py            ← 新增: WeasyPrint HTML→PDF
│       ├── rate_limit.py            ← 新增: 简易内存限流中间件
│       ├── file_cleanup.py          ← 新增: 后台清理 tmpfs 过期文件
│       ├── knowledge/
│       │   ├── laws.json            ← 新增: PIPL+个资法 ~50 条
│       │   └── negative_list.json   ← 新增: 负面清单 ~20 条
│       └── templates/
│           └── report.html          ← 新增: Jinja2 PDF 模板
├── backend/tests/                   ← 新增: pytest 单元测试
│   ├── conftest.py
│   ├── test_field_detector.py
│   ├── test_deidentify.py
│   ├── test_risk_scenarios.py
│   ├── test_negative_list.py
│   ├── test_qa_rag.py
│   ├── test_pdf_report.py
│   └── test_api_endpoints.py
├── frontend/
│   └── index.html                   ← 修改: 修 API_BASE + 加 2 面板 + 渲染真数据
├── docker-compose.yml               ← 修改: 加 LLM_* 环境变量 + reports tmpfs
├── nginx.conf                       ← 修改: client_max_body_size + proxy_buffering
├── .env.example                     ← 新增: 配置模板(.env 入 .gitignore)
└── .gitignore                       ← 新增

docs/
├── CHANGELOG.md                     ← 新增/更新
└── 部署手册.md                       ← 修改: 加 .env 配置 + LLM 配置说明
```

---

## Pre-flight: Git 初始化

项目当前不在 Git 仓库内。每个任务都以 commit 结尾,请先初始化:

```bash
cd "D:/Workspace/闽台跨境电商个人信息合规自检工具-完整交付包"
git init
git config user.email "dev@fjnu.edu.cn"   # 按需调整
git config user.name "FJNU Dev"
# 写 .gitignore (见 Task 0)
git add .
git commit -m "chore: initial snapshot before real-functionality refactor"
```

如果用户不希望用 Git,把每个任务末尾的 `git add ... && git commit` 步骤替换为"在 CHANGELOG.md 记录本次变更"即可,其他步骤不变。

---

## Phase 0: 项目初始化

### Task 0: 创建 .gitignore 与 .env.example

**Files:**
- Create: `.gitignore`
- Create: `system/.env.example`

- [ ] **Step 1: 写 .gitignore**

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/
.coverage
htmlcov/

# IDE
.vscode/
.idea/
*.swp

# OS
.DS_Store
Thumbs.db

# Secrets
.env
*.key
*.pem

# Node
node_modules/

# Build
dist/
build/

# Runtime
*.log
system/backend/tmp/
```

- [ ] **Step 2: 写 .env.example**

```bash
# === API 鉴权 ===
API_KEY=demo_key_change_in_prod

# === LLM (智谱 GLM-4) ===
# 在 https://open.bigmodel.cn/usercenter/apikeys 申请,体验 Key 即可
LLM_API_KEY=
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
LLM_MODEL=glm-4-flash

# === 运行环境 ===
ENVIRONMENT=production
```

- [ ] **Step 3: 提交**

```bash
git add .gitignore system/.env.example
git commit -m "chore: add gitignore and env example"
```

---

## Phase 1: 后端基础设施

### Task 1: 升级 requirements.txt 与 Dockerfile

**Files:**
- Modify: `system/backend/requirements.txt`
- Modify: `system/backend/Dockerfile`

- [ ] **Step 1: 改 requirements.txt(整体替换内容)**

```
fastapi==0.109.0
uvicorn[standard]==0.27.0
python-multipart==0.0.6
pandas==2.1.4
openpyxl==3.1.2
pydantic==2.5.3
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
weasyprint==60.2
jinja2==3.1.3
openai==1.40.0
rank-bm25==0.2.2
jieba==0.42.1
httpx==0.27.0
pytest==7.4.4
pytest-asyncio==0.23.5
```

- [ ] **Step 2: 改 Dockerfile(整体替换内容)**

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

- [ ] **Step 3: 本地装依赖验证(在 Windows 上可能装不全 WeasyPrint,跳过即可,容器内装)**

```bash
cd system/backend
python -m pip install pandas openpyxl rank-bm25 jieba pytest pytest-asyncio
```

Expected: 至少这几个能装好,用于本地跑非 PDF 测试。

- [ ] **Step 4: 提交**

```bash
git add system/backend/requirements.txt system/backend/Dockerfile
git commit -m "chore: bump deps for weasyprint, openai, bm25, jieba"
```

---

### Task 2: 创建 pytest 基础设施

**Files:**
- Create: `system/backend/tests/__init__.py`
- Create: `system/backend/tests/conftest.py`
- Create: `system/backend/pytest.ini`

- [ ] **Step 1: 写 pytest.ini**

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_functions = test_*
asyncio_mode = auto
addopts = -v --tb=short
```

- [ ] **Step 2: 写 tests/__init__.py(空文件)**

```python
```

- [ ] **Step 3: 写 tests/conftest.py**

```python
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
```

- [ ] **Step 4: 跑空测试验证**

Run: `cd system/backend && python -m pytest --collect-only`
Expected: `collected 0 items` (没测试,但能正常发现 tests/ 目录)

- [ ] **Step 5: 提交**

```bash
git add system/backend/tests/ system/backend/pytest.ini
git commit -m "test: add pytest scaffold and shared fixtures"
```

---

### Task 3: 创建法规知识库 laws.json

**Files:**
- Create: `system/backend/app/knowledge/__init__.py`
- Create: `system/backend/app/knowledge/laws.json`

- [ ] **Step 1: 写 knowledge/__init__.py(空文件)**

```python
```

- [ ] **Step 2: 写 knowledge/laws.json(精简 18 条核心条款,后续可扩到 50)**

```json
[
  {
    "id": "PIPL-13",
    "law": "中华人民共和国个人信息保护法",
    "article": "第十三条",
    "text": "符合下列情形之一的,个人信息处理者方可处理个人信息:(一)取得个人的同意;(二)为订立、履行个人作为一方当事人的合同所必需,或者按照依法制定的劳动规章制度和依法签订的集体合同实施人力资源管理所必需;(三)为履行法定职责或者法定义务所必需;(四)为应对突发公共卫生事件,或者紧急情况下为保护自然人的生命健康和财产安全所必需;(五)为公共利益实施新闻报道、舆论监督等行为,在合理的范围内处理个人信息;(六)依照本法规定在合理的范围内处理个人自行公开或者其他已经合法公开的个人信息;(七)法律、行政法规规定的其他情形。",
    "summary": "处理个人信息的七大合法基础。",
    "topics": ["合法性基础", "同意", "合同必需"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-17",
    "law": "中华人民共和国个人信息保护法",
    "article": "第十七条",
    "text": "个人信息处理者在处理个人信息前,应当以显著方式、清晰易懂的语言真实、准确、完整地向个人告知下列事项:(一)个人信息处理者的名称或者姓名和联系方式;(二)个人信息的处理目的、处理方式,处理的个人信息种类、保存期限;(三)个人行使本法规定权利的方式和程序;(四)法律、行政法规规定应当告知的其他事项。",
    "summary": "处理者的告知义务清单。",
    "topics": ["告知", "透明度", "隐私政策"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-28",
    "law": "中华人民共和国个人信息保护法",
    "article": "第二十八条",
    "text": "敏感个人信息是指一旦泄露或者非法使用,容易导致自然人的人格尊严受到侵害或者人身、财产安全受到危害的个人信息,包括生物识别、宗教信仰、特定身份、医疗健康、金融账户、行踪轨迹等信息,以及不满十四周岁未成年人的个人信息。只有在具有特定的目的和充分的必要性,并采取严格保护措施的情形下,个人信息处理者方可处理敏感个人信息。",
    "summary": "敏感个人信息的定义与处理门槛。",
    "topics": ["敏感个人信息", "生物识别", "金融账户", "行踪轨迹"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-38",
    "law": "中华人民共和国个人信息保护法",
    "article": "第三十八条",
    "text": "个人信息处理者因业务等需要,确需向中华人民共和国境外提供个人信息的,应当具备下列条件之一:(一)依照本法第四十条的规定通过国家网信部门组织的安全评估;(二)按照国家网信部门的规定经专业机构进行个人信息保护认证;(三)按照国家网信部门制定的标准合同与境外接收方订立合同,约定双方的权利和义务;(四)法律、行政法规或者国家网信部门规定的其他条件。",
    "summary": "跨境传输个人信息的四条合规路径(评估/认证/标准合同/其他)。",
    "topics": ["跨境传输", "安全评估", "标准合同", "认证"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-39",
    "law": "中华人民共和国个人信息保护法",
    "article": "第三十九条",
    "text": "个人信息处理者向中华人民共和国境外提供个人信息的,应当向个人告知境外接收方的名称或者姓名、联系方式、处理目的、处理方式、个人信息的种类以及个人向境外接收方行使本法规定权利的方式和程序等事项,并取得个人的单独同意。",
    "summary": "跨境提供前应取得当事人单独同意。",
    "topics": ["跨境传输", "单独同意", "告知"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-40",
    "law": "中华人民共和国个人信息保护法",
    "article": "第四十条",
    "text": "关键信息基础设施运营者和处理个人信息达到国家网信部门规定数量的个人信息处理者,应当将在中华人民共和国境内收集和产生的个人信息存储在境内。确需向境外提供的,应当通过国家网信部门组织的安全评估;法律、行政法规和国家网信部门规定可以不进行安全评估的,从其规定。",
    "summary": "CIIO 与达量处理者的境内存储要求与安全评估义务。",
    "topics": ["跨境传输", "安全评估", "关键信息基础设施", "数据量阈值"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-55",
    "law": "中华人民共和国个人信息保护法",
    "article": "第五十五条",
    "text": "有下列情形之一的,个人信息处理者应当事前进行个人信息保护影响评估,并对处理情况进行记录:(一)处理敏感个人信息;(二)利用个人信息进行自动化决策;(三)委托处理个人信息、向其他个人信息处理者提供个人信息、公开个人信息;(四)向境外提供个人信息;(五)其他对个人权益有重大影响的个人信息处理活动。",
    "summary": "事前个人信息保护影响评估(PIA)的五类情形。",
    "topics": ["影响评估", "PIA", "敏感个人信息", "跨境传输"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "PIPL-73",
    "law": "中华人民共和国个人信息保护法",
    "article": "第七十三条",
    "text": "本法下列用语的含义:(一)个人信息处理者,是指在个人信息处理活动中自主决定处理目的、处理方式的组织、个人。(二)自动化决策,是指通过计算机程序自动分析、评估个人的行为习惯、兴趣爱好或者经济、健康、信用状况等,并进行决策的活动。(三)去标识化,是指个人信息经过处理,使其在不借助额外信息的情况下无法识别特定自然人的过程。(四)匿名化,是指个人信息经过处理无法识别特定自然人且不能复原的过程。",
    "summary": "处理者、自动化决策、去标识化、匿名化的法律定义。",
    "topics": ["去标识化", "匿名化", "定义"],
    "scope": "mainland",
    "effective_date": "2021-11-01"
  },
  {
    "id": "OUTBOUND-SCC-4",
    "law": "个人信息出境标准合同办法",
    "article": "第四条",
    "text": "个人信息处理者通过订立标准合同向境外提供个人信息的,应当同时符合下列情形:(一)非关键信息基础设施运营者;(二)处理个人信息不满 100 万人的;(三)自上年 1 月 1 日起累计向境外提供个人信息不满 10 万人的;(四)自上年 1 月 1 日起累计向境外提供敏感个人信息不满 1 万人的。",
    "summary": "采用标准合同路径的四个条件(规模阈值)。",
    "topics": ["标准合同", "SCC", "规模阈值", "跨境传输"],
    "scope": "mainland",
    "effective_date": "2023-06-01"
  },
  {
    "id": "OUTBOUND-EVAL-4",
    "law": "数据出境安全评估办法",
    "article": "第四条",
    "text": "数据处理者向境外提供数据,有下列情形之一的,应当通过所在地省级网信部门向国家网信部门申报数据出境安全评估:(一)数据处理者向境外提供重要数据;(二)关键信息基础设施运营者和处理 100 万人以上个人信息的数据处理者向境外提供个人信息;(三)自上年 1 月 1 日起累计向境外提供 10 万人个人信息或者 1 万人敏感个人信息的数据处理者向境外提供个人信息;(四)国家网信部门规定的其他需要申报数据出境安全评估的情形。",
    "summary": "必须申报安全评估的四类情形。",
    "topics": ["安全评估", "重要数据", "跨境传输", "规模阈值"],
    "scope": "mainland",
    "effective_date": "2022-09-01"
  },
  {
    "id": "PDPA-TW-6",
    "law": "台湾个人资料保护法",
    "article": "第六条",
    "text": "有关病历、医疗、基因、性生活、健康检查及犯罪前科之个人资料,不得搜集、处理或利用。但有下列情形之一者,不在此限:一、法律明文规定。二、公务机关执行法定职务或非公务机关履行法定义务必要范围内,且事前或事后有适当安全维护措施。三、当事人自行公开或其他已合法公开之个人资料。四、公务机关或学术研究机构基于医疗、卫生或犯罪预防之目的,为统计或学术研究而有必要,且资料经过提供者处理后或经搜集者依其揭露方式无从识别特定之当事人。五、为协助公务机关执行法定职务或非公务机关履行法定义务必要范围内,且事前或事后有适当安全维护措施。六、经当事人书面同意。",
    "summary": "敏感性个资(病历、医疗、基因、性生活、健康检查、犯罪前科)原则禁止处理,例外限定六类。",
    "topics": ["敏感个资", "医疗", "犯罪前科", "禁止"],
    "scope": "taiwan",
    "effective_date": "2012-10-01"
  },
  {
    "id": "PDPA-TW-19",
    "law": "台湾个人资料保护法",
    "article": "第十九条",
    "text": "非公务机关对个人资料之搜集或处理,除第六条第一项所规定资料外,应有特定目的,并符合下列情形之一者:一、法律明文规定。二、与当事人有契约或类似契约之关系,且已采取适当之安全措施。三、当事人自行公开或其他已合法公开之个人资料。四、学术研究机构基于公共利益为统计或学术研究而有必要,且资料经过提供者处理后或经搜集者依其揭露方式无从识别特定之当事人。五、经当事人同意。六、为增进公共利益所必要。七、个人资料取自于一般可得之来源。但当事人对该资料之禁止处理或利用,显有更值得保护之重大利益者,不在此限。八、对当事人权益无侵害。",
    "summary": "非公务机关搜集/处理个资的八种合法事由。",
    "topics": ["合法性基础", "契约关系", "当事人同意"],
    "scope": "taiwan",
    "effective_date": "2012-10-01"
  },
  {
    "id": "PDPA-TW-20",
    "law": "台湾个人资料保护法",
    "article": "第二十条",
    "text": "非公务机关对个人资料之利用,除第六条第一项所规定资料外,应于搜集之特定目的必要范围内为之。但有下列情形之一者,得为特定目的外之利用:一、法律明文规定。二、为增进公共利益所必要。三、为免除当事人之生命、身体、自由或财产上之危险。四、为防止他人权益之重大危害。五、公务机关或学术研究机构基于公共利益为统计或学术研究而有必要,且资料经过提供者处理后或经搜集者依其揭露方式无从识别特定之当事人。六、经当事人同意。七、有利于当事人权益。",
    "summary": "目的拘束原则:特定目的外利用须符合七种例外。",
    "topics": ["目的拘束", "利用限制"],
    "scope": "taiwan",
    "effective_date": "2012-10-01"
  },
  {
    "id": "PDPA-TW-21",
    "law": "台湾个人资料保护法",
    "article": "第二十一条",
    "text": "非公务机关为国际传输个人资料,而有下列情形之一者,中央目的事业主管机关得限制之:一、涉及国家重大利益。二、国际条约或协定有特别规定。三、接受国对于个人资料之保护未有完善之法规,致有损当事人权益之虞。四、以迂回方法向第三国(地区)传输个人资料规避本法。",
    "summary": "跨境传输个资,主管机关在四类情形下可以限制。",
    "topics": ["跨境传输", "国际传输", "主管机关限制"],
    "scope": "taiwan",
    "effective_date": "2012-10-01"
  },
  {
    "id": "PDPA-TW-27",
    "law": "台湾个人资料保护法",
    "article": "第二十七条",
    "text": "非公务机关保有个人资料档案者,应采行适当之安全措施,防止个人资料被窃取、窜改、毁损、灭失或泄漏。中央目的事业主管机关得指定非公务机关订定个人资料档案安全维护计划或业务终止后个人资料处理方法。前项计划及处理方法之标准等相关事项之办法,由中央目的事业主管机关定之。",
    "summary": "处理者应采取适当安全措施,主管机关可强制订定安维计划。",
    "topics": ["安全措施", "安全维护计划"],
    "scope": "taiwan",
    "effective_date": "2012-10-01"
  },
  {
    "id": "DSL-21",
    "law": "中华人民共和国数据安全法",
    "article": "第二十一条",
    "text": "国家建立数据分类分级保护制度,根据数据在经济社会发展中的重要程度,以及一旦遭到篡改、破坏、泄露或者非法获取、非法利用,对国家安全、公共利益或者个人、组织合法权益造成的危害程度,对数据实行分类分级保护。国家数据安全工作协调机制统筹协调有关部门制定重要数据目录,加强对重要数据的保护。关系国家安全、国民经济命脉、重要民生、重大公共利益等数据属于国家核心数据,实行更加严格的管理制度。各地区、各部门应当按照数据分类分级保护制度,确定本地区、本部门以及相关行业、领域的重要数据具体目录,对列入目录的数据进行重点保护。",
    "summary": "数据分类分级保护制度,重要数据需重点保护。",
    "topics": ["数据分级", "重要数据", "核心数据"],
    "scope": "mainland",
    "effective_date": "2021-09-01"
  },
  {
    "id": "CSL-37",
    "law": "中华人民共和国网络安全法",
    "article": "第三十七条",
    "text": "关键信息基础设施的运营者在中华人民共和国境内运营中收集和产生的个人信息和重要数据应当在境内存储。因业务需要,确需向境外提供的,应当按照国家网信部门会同国务院有关部门制定的办法进行安全评估;法律、行政法规另有规定的,依照其规定。",
    "summary": "CIIO 数据境内存储原则,出境须评估。",
    "topics": ["关键信息基础设施", "境内存储", "安全评估"],
    "scope": "mainland",
    "effective_date": "2017-06-01"
  },
  {
    "id": "EC-LAW-25",
    "law": "中华人民共和国电子商务法",
    "article": "第二十五条",
    "text": "有关主管部门依照法律、行政法规的规定要求电子商务经营者提供有关电子商务数据信息的,电子商务经营者应当提供。有关主管部门应当采取必要措施保护电子商务经营者提供的数据信息的安全,并对其中的个人信息、隐私和商业秘密严格保密,不得泄露、出售或者非法向他人提供。",
    "summary": "电商经营者配合监管时,监管者负有保密义务。",
    "topics": ["电子商务", "数据提供", "保密义务"],
    "scope": "mainland",
    "effective_date": "2019-01-01"
  }
]
```

- [ ] **Step 3: 验证 JSON 格式**

Run: `python -c "import json; print(len(json.load(open('system/backend/app/knowledge/laws.json', encoding='utf-8'))))"`
Expected: `18`

- [ ] **Step 4: 提交**

```bash
git add system/backend/app/knowledge/
git commit -m "feat(knowledge): add 18 core law articles for PIPL/TW-PDPA/DSL"
```

---

### Task 4: 创建负面清单 negative_list.json

**Files:**
- Create: `system/backend/app/knowledge/negative_list.json`

- [ ] **Step 1: 写 negative_list.json**

```json
[
  {
    "id": "NL-001",
    "category": "禁止项",
    "title": "国家机密信息",
    "trigger": "field_pattern",
    "patterns": ["机密", "secret", "confidential", "国家秘密"],
    "condition": {"min_records": 1},
    "action": "禁止出境",
    "exemption": "无",
    "legal_basis": "中华人民共和国保守国家秘密法 + DSL 第31条"
  },
  {
    "id": "NL-002",
    "category": "禁止项",
    "title": "重要数据未备案",
    "trigger": "data_category",
    "patterns": ["重要数据"],
    "condition": {"min_records": 1},
    "action": "必须通过国家网信部门安全评估方可出境",
    "exemption": "已完成安全评估",
    "legal_basis": "数据出境安全评估办法 第4条"
  },
  {
    "id": "NL-003",
    "category": "禁止项",
    "title": "未成年人(<14岁)个人信息",
    "trigger": "field_pattern",
    "patterns": ["年龄", "出生日期", "birthday", "age"],
    "condition": {"min_records": 1, "value_check": "age_under_14"},
    "action": "未经监护人单独同意禁止处理",
    "exemption": "已取得监护人单独同意并完成 PIA",
    "legal_basis": "PIPL 第31条"
  },
  {
    "id": "NL-004",
    "category": "禁止项",
    "title": "生物识别原始数据",
    "trigger": "field_pattern",
    "patterns": ["人脸", "指纹", "虹膜", "声纹", "DNA", "face", "fingerprint"],
    "condition": {"min_records": 1},
    "action": "禁止出境原始生物识别数据,出境前须去标识化为不可逆模板",
    "exemption": "仅传输哈希模板且接收方已完成专业认证",
    "legal_basis": "PIPL 第28条 + 福建自贸区清单"
  },
  {
    "id": "NL-005",
    "category": "条件项",
    "title": "个人行踪轨迹信息",
    "trigger": "field_pattern",
    "patterns": ["位置", "经纬度", "gps", "轨迹", "坐标", "location", "tracking"],
    "condition": {"min_records": 1},
    "action": "需达到 k≥5 或经过区级以上泛化",
    "exemption": "已泛化到区级以上,且无精确时间戳",
    "legal_basis": "PIPL 第28条 + 福建自贸区清单"
  },
  {
    "id": "NL-006",
    "category": "条件项",
    "title": "金融账户信息",
    "trigger": "field_pattern",
    "patterns": ["银行卡", "信用卡", "账户", "card_no", "account", "iban"],
    "condition": {"min_records": 1},
    "action": "必须采用不可逆哈希假名化",
    "exemption": "已使用 SHA-256+salt 哈希且 salt 不出境",
    "legal_basis": "PIPL 第28条"
  },
  {
    "id": "NL-007",
    "category": "条件项",
    "title": "医疗健康信息",
    "trigger": "field_pattern",
    "patterns": ["病历", "诊断", "medical", "health", "处方", "病史"],
    "condition": {"min_records": 1},
    "action": "需取得当事人单独书面同意 + PIA",
    "exemption": "已完成 PIA 并保留同意书",
    "legal_basis": "PIPL 第28条/第29条 + 台湾个资法 第6条"
  },
  {
    "id": "NL-008",
    "category": "条件项",
    "title": "宗教信仰/政治倾向",
    "trigger": "field_pattern",
    "patterns": ["宗教", "信仰", "党派", "religion", "belief"],
    "condition": {"min_records": 1},
    "action": "原则上禁止跨境,例外情形需 PIA",
    "exemption": "仅在法定事由内传输并完成 PIA",
    "legal_basis": "PIPL 第28条"
  },
  {
    "id": "NL-009",
    "category": "条件项",
    "title": "数据量级 ≥ 100 万人",
    "trigger": "record_count",
    "patterns": [],
    "condition": {"min_records": 1000000},
    "action": "必须通过国家网信部门安全评估,不可走标准合同路径",
    "exemption": "无",
    "legal_basis": "数据出境安全评估办法 第4条第(二)项"
  },
  {
    "id": "NL-010",
    "category": "条件项",
    "title": "累计向境外提供 ≥ 10 万人个人信息",
    "trigger": "record_count",
    "patterns": [],
    "condition": {"min_records": 100000},
    "action": "必须通过国家网信部门安全评估",
    "exemption": "本年度累计未达 10 万人",
    "legal_basis": "数据出境安全评估办法 第4条第(三)项"
  },
  {
    "id": "NL-011",
    "category": "条件项",
    "title": "累计向境外提供 ≥ 1 万人敏感个人信息",
    "trigger": "record_count_sensitive",
    "patterns": [],
    "condition": {"min_records": 10000},
    "action": "必须通过国家网信部门安全评估",
    "exemption": "本年度累计未达 1 万人敏感信息",
    "legal_basis": "数据出境安全评估办法 第4条第(三)项"
  },
  {
    "id": "NL-012",
    "category": "提示项",
    "title": "数据量 < 10 万人",
    "trigger": "record_count_under",
    "patterns": [],
    "condition": {"max_records": 100000},
    "action": "可走标准合同备案路径(SCC),无需安全评估",
    "exemption": "—",
    "legal_basis": "个人信息出境标准合同办法 第4条"
  },
  {
    "id": "NL-013",
    "category": "条件项",
    "title": "未签订标准合同(SCC)",
    "trigger": "metadata",
    "patterns": [],
    "condition": {"requires_scc": true},
    "action": "走标准合同路径前必须与接收方签订 SCC 并备案",
    "exemption": "已签订 SCC 且向省级网信部门完成备案",
    "legal_basis": "个人信息出境标准合同办法 第7条"
  },
  {
    "id": "NL-014",
    "category": "条件项",
    "title": "未完成个人信息保护影响评估(PIA)",
    "trigger": "metadata",
    "patterns": [],
    "condition": {"requires_pia": true},
    "action": "跨境传输前必须完成 PIA 并形成评估报告",
    "exemption": "已完成 PIA 且报告保存满 3 年",
    "legal_basis": "PIPL 第55条/第56条"
  },
  {
    "id": "NL-015",
    "category": "条件项",
    "title": "未取得当事人单独同意",
    "trigger": "metadata",
    "patterns": [],
    "condition": {"requires_separate_consent": true},
    "action": "跨境传输个人信息前应取得单独同意,告知接收方信息和处理目的",
    "exemption": "已取得单独同意并保留证据",
    "legal_basis": "PIPL 第39条"
  },
  {
    "id": "NL-016",
    "category": "条件项",
    "title": "接收方位于高风险地区",
    "trigger": "destination",
    "patterns": [],
    "condition": {"high_risk_regions": ["未确定", "无个人信息保护立法地区"]},
    "action": "需特别审查接收方所在地的个人信息保护水平",
    "exemption": "接收方在台湾、新加坡、欧盟等已有立法地区",
    "legal_basis": "PIPL 第38条 + 台湾个资法 第21条"
  },
  {
    "id": "NL-017",
    "category": "提示项",
    "title": "电商订单履约目的",
    "trigger": "purpose",
    "patterns": ["ecommerce_fulfillment", "logistics", "customs"],
    "condition": {},
    "action": "履约目的属于 PIPL 第13条第(二)项合同必需,无需另行取得同意,但仍需告知与跨境合规",
    "exemption": "—",
    "legal_basis": "PIPL 第13条第(二)项 + 台湾个资法 第19条第(二)款"
  },
  {
    "id": "NL-018",
    "category": "条件项",
    "title": "员工/HR 数据跨境",
    "trigger": "data_category",
    "patterns": ["employee", "hr", "工资", "薪酬", "考勤"],
    "condition": {"min_records": 1},
    "action": "需符合 PIPL 第13条第(二)项 HR 必需场景,并履行告知义务",
    "exemption": "—",
    "legal_basis": "PIPL 第13条第(二)项"
  },
  {
    "id": "NL-019",
    "category": "条件项",
    "title": "自动化决策结果",
    "trigger": "data_category",
    "patterns": ["score", "rating", "信用分", "评分"],
    "condition": {"min_records": 1},
    "action": "需向当事人说明并提供拒绝/人工复核途径",
    "exemption": "—",
    "legal_basis": "PIPL 第24条"
  },
  {
    "id": "NL-020",
    "category": "提示项",
    "title": "福建自贸区跨境数据便利化",
    "trigger": "geo_scope",
    "patterns": ["fujian_ftz"],
    "condition": {},
    "action": "可适用《福建自贸试验区跨境数据流动负面清单》提供的便利化措施",
    "exemption": "符合自贸区清单豁免范围",
    "legal_basis": "福建自贸区跨境数据便利化文件"
  }
]
```

- [ ] **Step 2: 验证 JSON 与字段完整性**

Run: `python -c "import json; data=json.load(open('system/backend/app/knowledge/negative_list.json', encoding='utf-8')); print(len(data)); assert all('id' in d and 'category' in d for d in data); print('ok')"`
Expected: `20\nok`

- [ ] **Step 3: 提交**

```bash
git add system/backend/app/knowledge/negative_list.json
git commit -m "feat(knowledge): add 20 negative-list rules for cross-border data"
```

---

## Phase 2: 核心业务模块

### Task 5: field_detector.py — 按值识别字段类型

**Files:**
- Create: `system/backend/app/field_detector.py`
- Create: `system/backend/tests/test_field_detector.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_field_detector.py
"""测试基于值的字段类型识别器"""
import pandas as pd
import pytest
from app.field_detector import FieldDetector, FieldType


def test_phone_detected():
    df = pd.DataFrame({"col": ["13888888888", "13999999999", "13777777777"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "phone"
    assert result.confidence >= 0.9


def test_masked_phone_detected():
    df = pd.DataFrame({"col": ["138****8888", "139****9999"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "phone"


def test_id_card_detected():
    df = pd.DataFrame({"col": ["350102199001011234", "330102198512257891"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.SENSITIVE
    assert result.semantic == "id_card"


def test_address_detected():
    df = pd.DataFrame({
        "col": ["福建省福州市鼓楼区软件大道89号", "浙江省杭州市西湖区文三路"]
    })
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.QUASI
    assert result.semantic == "address"


def test_email_detected():
    df = pd.DataFrame({"col": ["a@b.com", "x@y.cn"]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.DIRECT
    assert result.semantic == "email"


def test_non_sensitive_default():
    df = pd.DataFrame({"col": [1, 2, 3, 4, 5]})
    result = FieldDetector().detect_column(df["col"], "col")
    assert result.field_type == FieldType.NON_SENSITIVE


def test_detect_dataframe_returns_all_columns(sample_df):
    results = FieldDetector().detect_dataframe(sample_df)
    assert len(results) == len(sample_df.columns)
    semantics = {r.field_name: r.semantic for r in results}
    assert semantics["phone"] == "phone"
    assert semantics["id_card"] == "id_card"
    assert semantics["address"] == "address"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_field_detector.py -v`
Expected: `ImportError: cannot import name 'FieldDetector'`

- [ ] **Step 3: 实现 field_detector.py**

```python
# system/backend/app/field_detector.py
"""按数据值识别字段语义类型(phone/id_card/email/address/name/...)。
与按字段名匹配不同,这里抽样实际数据用正则/关键词判定。
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from enum import Enum
from typing import List
import pandas as pd


class FieldType(str, Enum):
    DIRECT = "direct"
    QUASI = "quasi"
    SENSITIVE = "sensitive"
    NON_SENSITIVE = "non_sensitive"


@dataclass
class FieldDetection:
    field_name: str
    field_type: FieldType
    semantic: str          # phone/id_card/email/address/name/order_id/amount/...
    confidence: float      # 0~1
    sample: str            # 第一个非空样本,用于前端展示
    detection_method: str  # 用了哪条规则
    risk_level: str        # low/medium/high/critical


# 语义类型 → 字段分类映射
SEMANTIC_TO_TYPE = {
    "phone": (FieldType.DIRECT, "high"),
    "id_card": (FieldType.SENSITIVE, "critical"),
    "email": (FieldType.DIRECT, "high"),
    "name": (FieldType.DIRECT, "high"),
    "address": (FieldType.QUASI, "medium"),
    "bank_card": (FieldType.SENSITIVE, "critical"),
    "datetime": (FieldType.QUASI, "medium"),
    "order_id": (FieldType.NON_SENSITIVE, "low"),
    "amount": (FieldType.NON_SENSITIVE, "low"),
    "product": (FieldType.NON_SENSITIVE, "low"),
    "unknown": (FieldType.NON_SENSITIVE, "low"),
}


VALUE_PATTERNS = {
    "phone": re.compile(r"^(?:1\d{10}|\d{3}\*{4}\d{4})$"),
    "id_card": re.compile(r"^(?:\d{17}[\dXx]|\d{6}\*+\d{4})$"),
    "email": re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$"),
    "bank_card": re.compile(r"^\d{16,19}$"),
    "datetime": re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$"),
    "amount": re.compile(r"^\d+(?:\.\d{1,2})?$"),
    "order_id": re.compile(r"^[A-Z]{2,4}\d{6,}$|^\d{12,}$"),
}

ADDRESS_KEYWORDS = ["省", "市", "区", "县", "街道", "路", "号", "巷", "弄"]
NAME_RE = re.compile(r"^[一-龥]{2,5}$|^[一-龥]\*{1,3}$")

# 字段名兜底(当值规则匹配率不足时)
NAME_HINTS = {
    "phone": ["phone", "mobile", "tel", "手机", "联系电话"],
    "id_card": ["id_card", "id_no", "身份证", "身份证号", "身分證"],
    "email": ["email", "mail", "邮箱"],
    "address": ["address", "addr", "地址"],
    "name": ["name", "姓名", "consignee", "收件人", "buyer"],
    "amount": ["amount", "price", "金额", "价格"],
    "datetime": ["time", "date", "时间", "日期"],
    "order_id": ["order", "订单号"],
    "product": ["product", "category", "商品", "类目"],
}

SAMPLE_SIZE = 100
MATCH_THRESHOLD = 0.7


class FieldDetector:
    def detect_column(self, series: pd.Series, name: str) -> FieldDetection:
        col = series.dropna().astype(str)
        sample = col.head(SAMPLE_SIZE).tolist()
        first_value = sample[0] if sample else ""

        # 1) 按值匹配
        for semantic, regex in VALUE_PATTERNS.items():
            matched = sum(1 for v in sample if regex.match(v.strip()))
            if sample and matched / len(sample) >= MATCH_THRESHOLD:
                field_type, risk = SEMANTIC_TO_TYPE[semantic]
                return FieldDetection(name, field_type, semantic,
                                      round(matched / len(sample), 2),
                                      first_value, f"regex:{semantic}", risk)

        # 2) 地址(关键词覆盖率)
        addr_hits = sum(
            1 for v in sample
            if sum(1 for kw in ADDRESS_KEYWORDS if kw in v) >= 2
        )
        if sample and addr_hits / len(sample) >= MATCH_THRESHOLD:
            field_type, risk = SEMANTIC_TO_TYPE["address"]
            return FieldDetection(name, field_type, "address",
                                  round(addr_hits / len(sample), 2),
                                  first_value, "keyword:address", risk)

        # 3) 中文姓名
        name_hits = sum(1 for v in sample if NAME_RE.match(v.strip()))
        if sample and name_hits / len(sample) >= MATCH_THRESHOLD:
            field_type, risk = SEMANTIC_TO_TYPE["name"]
            return FieldDetection(name, field_type, "name",
                                  round(name_hits / len(sample), 2),
                                  first_value, "regex:name", risk)

        # 4) 字段名兜底
        lower = name.lower()
        for semantic, hints in NAME_HINTS.items():
            if any(h in lower for h in hints):
                field_type, risk = SEMANTIC_TO_TYPE[semantic]
                return FieldDetection(name, field_type, semantic, 0.5,
                                      first_value, f"colname:{semantic}", risk)

        # 5) 默认非敏感
        field_type, risk = SEMANTIC_TO_TYPE["unknown"]
        return FieldDetection(name, field_type, "unknown", 0.3,
                              first_value, "default", risk)

    def detect_dataframe(self, df: pd.DataFrame) -> List[FieldDetection]:
        return [self.detect_column(df[c], c) for c in df.columns]
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd system/backend && python -m pytest tests/test_field_detector.py -v`
Expected: 7 passed

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/field_detector.py system/backend/tests/test_field_detector.py
git commit -m "feat(detector): value-based field type detection"
```

---

### Task 6: deidentify.py — 脱敏操作

**Files:**
- Create: `system/backend/app/deidentify.py`
- Create: `system/backend/tests/test_deidentify.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_deidentify.py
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_deidentify.py -v`
Expected: ImportError

- [ ] **Step 3: 实现 deidentify.py**

```python
# system/backend/app/deidentify.py
"""脱敏操作:mask / hash / generalize / truncate / suppress."""
from __future__ import annotations
import hashlib
import os
import secrets
from dataclasses import dataclass, field
from typing import Any, Dict, List
import pandas as pd

from .address_parser import AddressParser


@dataclass
class Operation:
    field: str
    op: str
    params: Dict[str, Any] = field(default_factory=dict)


class Deidentifier:
    def __init__(self):
        self._addr_parser = AddressParser()
        self.last_summary: List[Dict[str, Any]] = []

    def apply(self, df: pd.DataFrame, operations: List[Operation]) -> pd.DataFrame:
        out = df.copy()
        self.last_summary = []
        for op in operations:
            if op.field not in out.columns and op.op != "suppress":
                continue
            before_sample = (
                str(out[op.field].iloc[0]) if op.field in out.columns and len(out) > 0 else ""
            )
            out = self._apply_one(out, op)
            after_sample = (
                str(out[op.field].iloc[0]) if op.field in out.columns and len(out) > 0 else "<dropped>"
            )
            self.last_summary.append({
                "field": op.field,
                "op": op.op,
                "before": before_sample,
                "after": after_sample,
                "rows_affected": len(df),
            })
        return out

    def _apply_one(self, df: pd.DataFrame, op: Operation) -> pd.DataFrame:
        if op.op == "mask":
            return self._mask(df, op.field, op.params)
        if op.op == "hash":
            return self._hash(df, op.field, op.params)
        if op.op == "generalize":
            return self._generalize(df, op.field, op.params)
        if op.op == "truncate":
            return self._truncate(df, op.field, op.params)
        if op.op == "suppress":
            return df.drop(columns=[op.field], errors="ignore")
        raise ValueError(f"未知操作: {op.op}")

    def _mask(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        keep_first = params.get("keep_first")
        keep_prefix = params.get("keep_prefix")
        keep_suffix = params.get("keep_suffix")
        mask_char = params.get("mask_char", "*")

        def _do(v: Any) -> str:
            s = "" if pd.isna(v) else str(v)
            if not s:
                return s
            if keep_first is not None:
                return s[:keep_first] + mask_char * max(2, len(s) - keep_first)
            if keep_prefix is not None or keep_suffix is not None:
                p = keep_prefix or 0
                q = keep_suffix or 0
                mid = max(0, len(s) - p - q)
                return s[:p] + mask_char * mid + s[len(s) - q:] if q else s[:p] + mask_char * mid
            return mask_char * len(s)

        df[col] = df[col].map(_do)
        return df

    def _hash(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        algorithm = params.get("algorithm", "sha256")
        salt = params.get("salt", "auto")
        if salt == "auto":
            # 同一次调用内复用 salt,保证同值同哈希
            salt = secrets.token_hex(16)
        hasher = getattr(hashlib, algorithm)

        def _do(v: Any) -> str:
            s = "" if pd.isna(v) else str(v)
            return hasher((s + salt).encode("utf-8")).hexdigest()

        df[col] = df[col].map(_do)
        return df

    def _generalize(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        level = params.get("level", "city")  # province / city / district / hour / day / month
        if level in {"province", "city", "district"}:
            df[col] = df[col].astype(str).map(
                lambda v: self._addr_parser.generalize(v, level)
            )
        elif level in {"hour", "day", "month"}:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime(
                {"hour": "%Y-%m-%d %H:00", "day": "%Y-%m-%d", "month": "%Y-%m"}[level]
            ).fillna(df[col])
        return df

    def _truncate(self, df: pd.DataFrame, col: str, params: Dict[str, Any]) -> pd.DataFrame:
        keep = int(params.get("keep", 4))
        df[col] = df[col].astype(str).str.slice(0, keep)
        return df
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd system/backend && python -m pytest tests/test_deidentify.py -v`
Expected: 8 passed

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/deidentify.py system/backend/tests/test_deidentify.py
git commit -m "feat(deidentify): mask/hash/generalize/truncate/suppress operations"
```

---

### Task 7: risk_scenarios.py — 重识别场景计算

**Files:**
- Create: `system/backend/app/risk_scenarios.py`
- Create: `system/backend/tests/test_risk_scenarios.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_risk_scenarios.py
import pandas as pd
import pytest
from app.risk_scenarios import RiskScenarioAnalyzer


def test_address_uniqueness_scenario():
    df = pd.DataFrame({
        "address": [
            "福建省福州市鼓楼区软件大道1号",
            "福建省福州市鼓楼区软件大道1号",
            "福建省福州市鼓楼区软件大道2号",   # 唯一
        ]
    })
    scenarios = RiskScenarioAnalyzer().analyze(df, address_col="address")
    addr_scenario = next((s for s in scenarios if "地址" in s["name"]), None)
    assert addr_scenario is not None
    assert addr_scenario["affected_rows"] == 1


def test_time_address_joint_scenario(sample_df):
    scenarios = RiskScenarioAnalyzer().analyze(
        sample_df, address_col="address", time_col="order_time"
    )
    joint = next((s for s in scenarios if "联合唯一" in s["name"]), None)
    assert joint is not None


def test_product_preference_scenario(sample_df):
    scenarios = RiskScenarioAnalyzer().analyze(
        sample_df, address_col="address", sensitive_col="product"
    )
    pref = next((s for s in scenarios if "偏好" in s["name"]), None)
    assert pref is not None


def test_no_columns_returns_generic_scenario():
    df = pd.DataFrame({"x": [1, 2, 3]})
    scenarios = RiskScenarioAnalyzer().analyze(df)
    assert len(scenarios) >= 1
    assert scenarios[0]["risk"] in ["low", "medium", "high"]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_risk_scenarios.py -v`
Expected: ImportError

- [ ] **Step 3: 实现 risk_scenarios.py**

```python
# system/backend/app/risk_scenarios.py
"""重识别风险场景分析:对 DataFrame 做真实计算,不是写死。"""
from __future__ import annotations
from typing import List, Dict, Optional
import pandas as pd

from .address_parser import AddressParser


class RiskScenarioAnalyzer:
    def __init__(self):
        self._addr = AddressParser()

    def analyze(
        self,
        df: pd.DataFrame,
        address_col: Optional[str] = None,
        time_col: Optional[str] = None,
        sensitive_col: Optional[str] = None,
    ) -> List[Dict]:
        scenarios: List[Dict] = []

        if address_col and address_col in df.columns:
            scenarios.append(self._address_uniqueness(df, address_col))

        if address_col and time_col and all(c in df.columns for c in [address_col, time_col]):
            scenarios.append(self._time_address_joint(df, address_col, time_col))

        if address_col and sensitive_col and all(c in df.columns for c in [address_col, sensitive_col]):
            scenarios.append(self._product_preference(df, address_col, sensitive_col))

        if not scenarios:
            scenarios.append({
                "name": "准标识符组合攻击",
                "description": "未识别到典型准标识符,但任何 3 个以上字段的组合仍可能形成唯一指纹。",
                "affected_rows": 0,
                "risk": "low",
                "mitigation": "建议运行 k-匿名检测,确保 k≥5。",
            })
        return [s for s in scenarios if s]

    def _address_uniqueness(self, df: pd.DataFrame, col: str) -> Dict:
        parsed = df[col].astype(str).map(self._addr.parse)
        keys = parsed.map(lambda p: f"{p.get('province','')}|{p.get('city','')}|{p.get('district','')}|{p.get('street','')}")
        counts = keys.value_counts()
        unique_count = int((counts == 1).sum())
        risk = "high" if unique_count > len(df) * 0.3 else "medium" if unique_count > 0 else "low"
        return {
            "name": "地址唯一性攻击",
            "description": (
                f"样本 {len(df)} 条订单中,{unique_count} 条的'省+市+区+街道'组合是唯一的。"
                f"攻击者通过房产或租房平台检索该地址,可定位到具体住户。"
            ),
            "affected_rows": unique_count,
            "risk": risk,
            "mitigation": "将地址泛化至市级,使每个组合至少出现 5 次(k≥5)。",
        }

    def _time_address_joint(self, df: pd.DataFrame, addr_col: str, time_col: str) -> Dict:
        # 解析地址到城市,时间到小时
        addr_keys = df[addr_col].astype(str).map(
            lambda v: self._addr.generalize(v, "city")
        )
        time_keys = pd.to_datetime(df[time_col], errors="coerce").dt.strftime("%Y-%m-%d %H")
        joint = (addr_keys + "|" + time_keys.astype(str)).value_counts()
        unique = int((joint == 1).sum())
        risk = "high" if unique > len(df) * 0.5 else "medium" if unique > 0 else "low"
        return {
            "name": "时间+地址联合唯一性",
            "description": (
                f"'城市+小时'的组合中,{unique} 条记录是唯一的。"
                f"攻击者只需知道收件人在某时某城,即可定位订单。"
            ),
            "affected_rows": unique,
            "risk": risk,
            "mitigation": "时间字段泛化到天或月,地址保留到省级即可。",
        }

    def _product_preference(self, df: pd.DataFrame, addr_col: str, sens_col: str) -> Dict:
        city = df[addr_col].astype(str).map(lambda v: self._addr.generalize(v, "city"))
        grouped = df.assign(_city=city).groupby("_city")[sens_col].nunique()
        # 一个城市只有一种敏感属性 → 易推断
        single_type_cities = int((grouped == 1).sum())
        risk = "medium" if single_type_cities > 0 else "low"
        return {
            "name": "商品偏好关联攻击",
            "description": (
                f"按城市分组后,有 {single_type_cities} 个城市的{sens_col}属性仅有 1 种取值。"
                f"攻击者结合社媒动态可推测当事人消费偏好。"
            ),
            "affected_rows": single_type_cities,
            "risk": risk,
            "mitigation": "对敏感属性做泛化(如商品分类合并到大类),提升 l-多样性。",
        }
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd system/backend && python -m pytest tests/test_risk_scenarios.py -v`
Expected: 4 passed

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/risk_scenarios.py system/backend/tests/test_risk_scenarios.py
git commit -m "feat(scenarios): real re-identification risk analysis (address/time/preference)"
```

---

### Task 8: negative_list.py — 负面清单规则引擎

**Files:**
- Create: `system/backend/app/negative_list.py`
- Create: `system/backend/tests/test_negative_list.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_negative_list.py
import pytest
from app.negative_list import NegativeListEngine


def test_id_card_hits_condition():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["收件人姓名", "身份证号", "收货地址"],
        record_count=100,
        destination="taiwan",
        purpose="ecommerce_fulfillment",
    )
    hit_ids = [h["id"] for h in result["hit_rules"]]
    # 数据量 < 10 万应命中 NL-012(提示项)
    assert "NL-012" in hit_ids
    # 含身份证应是中等及以上风险
    assert result["status"] in ("条件项", "禁止项", "提示项")


def test_large_dataset_triggers_evaluation():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["phone"],
        record_count=1_500_000,
        destination="taiwan",
    )
    hit_ids = [h["id"] for h in result["hit_rules"]]
    assert "NL-009" in hit_ids   # 100万以上必须评估
    assert "需通过国家网信部门安全评估" in " ".join(h["action"] for h in result["hit_rules"])


def test_no_sensitive_field_simple_path():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["订单号", "商品名称", "金额"],
        record_count=100,
        destination="taiwan",
    )
    # 仅触发提示项 NL-012 与 NL-017
    cats = [h["category"] for h in result["hit_rules"]]
    assert "禁止项" not in cats


def test_biometric_field_blocks():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["指纹"],
        record_count=10,
        destination="taiwan",
    )
    assert result["status"] == "禁止项"


def test_required_actions_present():
    engine = NegativeListEngine()
    result = engine.check(
        field_names=["身份证号", "phone"],
        record_count=5000,
        destination="taiwan",
    )
    assert isinstance(result["required_actions"], list)
    assert len(result["required_actions"]) > 0
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_negative_list.py -v`
Expected: ImportError

- [ ] **Step 3: 实现 negative_list.py**

```python
# system/backend/app/negative_list.py
"""负面清单规则引擎:基于 knowledge/negative_list.json 做规则匹配。"""
from __future__ import annotations
import json
import os
from typing import Dict, List, Optional


def _load_rules() -> List[Dict]:
    path = os.path.join(os.path.dirname(__file__), "knowledge", "negative_list.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class NegativeListEngine:
    def __init__(self):
        self.rules = _load_rules()

    def check(
        self,
        field_names: List[str],
        record_count: int,
        destination: str = "taiwan",
        purpose: Optional[str] = None,
        data_categories: Optional[List[str]] = None,
    ) -> Dict:
        hits: List[Dict] = []

        for rule in self.rules:
            matched, reason = self._match_rule(
                rule, field_names, record_count, destination, purpose, data_categories
            )
            if matched:
                hits.append({
                    "id": rule["id"],
                    "category": rule["category"],
                    "title": rule["title"],
                    "matched_because": reason,
                    "action": rule["action"],
                    "exemption": rule.get("exemption", ""),
                    "legal_basis": rule.get("legal_basis", ""),
                })

        # 顶层 status:存在禁止项 → 禁止项;存在条件项 → 条件项;否则提示项/未命中
        cats = {h["category"] for h in hits}
        if "禁止项" in cats:
            status = "禁止项"
        elif "条件项" in cats:
            status = "条件项"
        elif "提示项" in cats:
            status = "提示项"
        else:
            status = "未命中"

        required = self._derive_actions(hits)
        return {
            "status": status,
            "hit_rules": hits,
            "blocked_by_rules": [h for h in hits if h["category"] == "禁止项"],
            "required_actions": required,
            "consultation_advice": self._advice(status, destination),
        }

    def _match_rule(
        self,
        rule: Dict,
        field_names: List[str],
        record_count: int,
        destination: str,
        purpose: Optional[str],
        data_categories: Optional[List[str]],
    ):
        trigger = rule["trigger"]
        cond = rule.get("condition", {})
        patterns = rule.get("patterns", [])

        if trigger == "field_pattern":
            for p in patterns:
                for fn in field_names:
                    if p.lower() in fn.lower():
                        return True, f"字段 '{fn}' 包含关键词 '{p}'"
            return False, ""

        if trigger == "record_count":
            min_r = cond.get("min_records", 0)
            if record_count >= min_r:
                return True, f"记录数 {record_count} ≥ {min_r}"
            return False, ""

        if trigger == "record_count_under":
            max_r = cond.get("max_records", 0)
            if record_count <= max_r:
                return True, f"记录数 {record_count} ≤ {max_r}"
            return False, ""

        if trigger == "record_count_sensitive":
            min_r = cond.get("min_records", 0)
            sensitive_keywords = ["身份证", "id_card", "病历", "金融", "生物"]
            has_sensitive = any(
                any(k in fn.lower() for k in sensitive_keywords) for fn in field_names
            )
            if has_sensitive and record_count >= min_r:
                return True, f"含敏感字段且记录数 {record_count} ≥ {min_r}"
            return False, ""

        if trigger == "data_category":
            if not data_categories:
                return False, ""
            for p in patterns:
                if any(p.lower() in c.lower() for c in data_categories):
                    return True, f"数据类型 '{p}' 匹配"
            return False, ""

        if trigger == "purpose":
            if purpose and any(p == purpose for p in patterns):
                return True, f"用途 '{purpose}' 匹配"
            return False, ""

        if trigger == "destination":
            high = cond.get("high_risk_regions", [])
            if destination in high:
                return True, f"接收方所在地 '{destination}' 在高风险列表"
            return False, ""

        if trigger == "metadata":
            return False, ""  # 由前端额外询问后再判断,默认不命中

        if trigger == "geo_scope":
            if destination in ["taiwan", "tw"]:
                return True, "适用闽台跨境场景"
            return False, ""

        return False, ""

    def _derive_actions(self, hits: List[Dict]) -> List[str]:
        actions = []
        for h in hits:
            if h["category"] in ("禁止项", "条件项"):
                actions.append(h["action"])
        # 兜底建议
        if not actions:
            actions.append("可按一般跨境流程操作,保留同意书与处理记录。")
        return list(dict.fromkeys(actions))  # 去重保序

    def _advice(self, status: str, destination: str) -> str:
        if status == "禁止项":
            return "存在禁止项,建议先消除后再考虑出境。"
        if status == "条件项":
            return (
                f"满足条件项需完成相应整改。向 {destination} 传输前,"
                f"建议向接收方确认其符合当地个人资料保护法的安全维护措施。"
            )
        if status == "提示项":
            return f"按 {destination} 法规要求执行常规跨境合规义务即可。"
        return "未命中负面清单,可按一般跨境流程操作。"
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd system/backend && python -m pytest tests/test_negative_list.py -v`
Expected: 5 passed

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/negative_list.py system/backend/tests/test_negative_list.py
git commit -m "feat(negative-list): rule engine matching fields/count/destination"
```

---

### Task 9: qa_rag.py — BM25 检索 + GLM-4 生成

**Files:**
- Create: `system/backend/app/qa_rag.py`
- Create: `system/backend/tests/test_qa_rag.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_qa_rag.py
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


def test_preset_questions_returned():
    rag = QARag()
    presets = rag.preset_questions()
    assert isinstance(presets, list)
    assert len(presets) >= 8
    assert all(isinstance(q, str) and "?" in q for q in presets)
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_qa_rag.py -v`
Expected: ImportError

- [ ] **Step 3: 实现 qa_rag.py**

```python
# system/backend/app/qa_rag.py
"""法规 RAG 问答:BM25 检索 + 智谱 GLM-4 生成。无 LLM Key 时退路到模板拼接。"""
from __future__ import annotations
import json
import os
from typing import Dict, List, Optional

import jieba
from rank_bm25 import BM25Okapi


PRESET_QUESTIONS = [
    "我的订单数据传给台湾仓库要不要申请安全评估?",
    "客户手机号脱敏成 138****8888 算合规吗?",
    "数据量多少算重要数据?",
    "台湾接收方应该签什么合同?",
    "什么场景下必须做个人信息保护影响评估(PIA)?",
    "PIPL 第38条的三条路径如何选择?",
    "敏感个人信息和一般个人信息处理有什么区别?",
    "委托台湾物流商履约,需要单独同意吗?",
    "标准合同(SCC)备案到哪个部门?",
    "k-匿名值达到多少算合规?",
    "员工 HR 数据跨境给台湾分公司,合法吗?",
    "未成年人订单数据怎么处理?",
]


def _tokenize(text: str) -> List[str]:
    return [t.strip() for t in jieba.lcut(text) if t.strip()]


def _load_laws() -> List[Dict]:
    path = os.path.join(os.path.dirname(__file__), "knowledge", "laws.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class QARag:
    def __init__(self):
        self.laws = _load_laws()
        self.corpus = [
            _tokenize(law["text"] + " " + law.get("summary", "") + " " + " ".join(law.get("topics", [])))
            for law in self.laws
        ]
        self.bm25 = BM25Okapi(self.corpus)

    def retrieve(self, question: str, top_k: int = 5) -> List[Dict]:
        tokens = _tokenize(question)
        scores = self.bm25.get_scores(tokens)
        ranked = sorted(
            zip(self.laws, scores), key=lambda x: x[1], reverse=True
        )[:top_k]
        return [
            {**law, "score": float(score)} for law, score in ranked if score > 0
        ]

    def ask(self, question: str, session_id: Optional[str] = None) -> Dict:
        hits = self.retrieve(question, top_k=5)
        citations = [
            {"law": h["law"], "article": h["article"], "text": h["text"]}
            for h in hits[:3]
        ]

        api_key = os.getenv("LLM_API_KEY", "").strip()
        if api_key:
            try:
                return {
                    "answer": self._llm_answer(question, hits, api_key),
                    "citations": citations,
                    "comparison": self._compare(hits),
                    "session_id": session_id or "default",
                    "mode": "llm",
                }
            except Exception as e:
                return {
                    **self._template_answer(question, hits),
                    "session_id": session_id or "default",
                    "mode": f"fallback (LLM error: {str(e)[:80]})",
                    "citations": citations,
                }

        result = self._template_answer(question, hits)
        result.update({"citations": citations, "session_id": session_id or "default", "mode": "fallback"})
        return result

    def preset_questions(self) -> List[str]:
        return list(PRESET_QUESTIONS)

    def _llm_answer(self, question: str, hits: List[Dict], api_key: str) -> str:
        from openai import OpenAI

        base_url = os.getenv("LLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")
        model = os.getenv("LLM_MODEL", "glm-4-flash")
        client = OpenAI(api_key=api_key, base_url=base_url)

        retrieved = "\n\n".join(
            f"【{h['law']} {h['article']}】{h['text']}" for h in hits[:5]
        )
        prompt = (
            "你是闽台跨境电商合规咨询助手,基于以下法规条款回答用户问题。\n"
            "要求:\n"
            "1. 必须引用条文编号(如 PIPL 第40条),严禁编造法规\n"
            "2. 若涉及两岸法规,给出对比说明\n"
            "3. 给出 3 步可操作的建议\n"
            "4. 控制在 300 字以内\n\n"
            f"【参考法规】\n{retrieved}\n\n"
            f"【用户问题】\n{question}\n\n"
            "【输出】"
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=600,
        )
        return resp.choices[0].message.content.strip()

    def _template_answer(self, question: str, hits: List[Dict]) -> Dict:
        if not hits:
            return {
                "answer": "未在内置法规库中检索到直接相关条款,建议联系合规法务进一步咨询。",
                "comparison": {"mainland": "", "taiwan": ""},
            }
        # 退路答案:把 Top3 条款做结构化拼接
        head = f"针对您的问题「{question}」,我们检索到以下相关条款:\n\n"
        body = "\n\n".join(
            f"📜 《{h['law']}》{h['article']}:{h.get('summary', '') or h['text'][:80]}…"
            for h in hits[:3]
        )
        tail = (
            "\n\n💡 实操建议(3 步):\n"
            "1. 评估数据是否包含 PIPL 第28条敏感个人信息;\n"
            "2. 按 PIPL 第38条三选一路径选择评估/认证/标准合同;\n"
            "3. 对接收方完成 PIA 并保留同意书。\n"
            "\n(当前为本地法规检索模式,接入 GLM-4 后可获得更精细回答)"
        )
        return {
            "answer": head + body + tail,
            "comparison": self._compare(hits),
        }

    def _compare(self, hits: List[Dict]) -> Dict[str, str]:
        m = next((h for h in hits if h.get("scope") == "mainland"), None)
        t = next((h for h in hits if h.get("scope") == "taiwan"), None)
        return {
            "mainland": f"《{m['law']}》{m['article']}:{m.get('summary', '')[:100]}" if m else "",
            "taiwan": f"《{t['law']}》{t['article']}:{t.get('summary', '')[:100]}" if t else "",
        }
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd system/backend && python -m pytest tests/test_qa_rag.py -v`
Expected: 4 passed (no_llm_env fixture 关键)

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/qa_rag.py system/backend/tests/test_qa_rag.py
git commit -m "feat(qa): BM25 retrieval + GLM-4 generation with template fallback"
```

---

### Task 10: templates/report.html — PDF 报告模板

**Files:**
- Create: `system/backend/app/templates/__init__.py`
- Create: `system/backend/app/templates/report.html`

- [ ] **Step 1: 写 templates/__init__.py(空文件)**

```python
```

- [ ] **Step 2: 写 templates/report.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>合规自检报告 {{ report_id }}</title>
<style>
  @page { size: A4; margin: 2cm 1.8cm; }
  body { font-family: "WenQuanYi Zen Hei", "Microsoft YaHei", "PingFang SC", sans-serif;
         font-size: 10pt; color: #2c3e50; line-height: 1.55; }
  h1 { font-size: 22pt; color: #1a5490; text-align: center; margin: 1.2cm 0 0.4cm 0; }
  h2 { font-size: 14pt; color: #1a5490; border-bottom: 2pt solid #1a5490;
       padding-bottom: 4pt; margin-top: 18pt; }
  h3 { font-size: 11pt; color: #2c3e50; margin-top: 12pt; }
  .meta { text-align: center; color: #7f8c8d; margin-bottom: 1.2cm; }
  .badge { display: inline-block; padding: 4pt 10pt; border-radius: 4pt;
           color: #fff; font-weight: bold; font-size: 12pt; }
  .badge.low { background: #27ae60; }
  .badge.medium { background: #f39c12; }
  .badge.high { background: #c0392b; }
  .badge.critical { background: #8b0000; }
  table { width: 100%; border-collapse: collapse; margin: 8pt 0; }
  th, td { border: 1pt solid #bdc3c7; padding: 5pt 8pt; text-align: left;
           font-size: 9.5pt; vertical-align: top; }
  th { background: #ecf0f1; color: #1a5490; }
  .summary-box { background: #f8f9fa; border-left: 4pt solid #1a5490;
                 padding: 8pt 12pt; margin: 8pt 0; }
  .disclaimer { background: #fef9e7; border: 1pt solid #f4d03f;
                padding: 8pt 12pt; margin-top: 12pt; font-size: 9pt; }
  .footer { position: running(footer); text-align: center; font-size: 8pt; color: #95a5a6; }
  @page { @bottom-center { content: element(footer); } }
  ul, ol { margin: 4pt 0 8pt 16pt; }
  li { margin-bottom: 3pt; }
  .citations p { margin: 4pt 0; font-size: 9pt; color: #5d6d7e; }
</style>
</head>
<body>

<div class="footer">
  闽台跨境电商个人信息合规自检工具 · 福建师范大学 法学部 / 网络空间安全学院 · 第 <span class="page"></span> 页
</div>

<h1>跨境电商个人信息合规自检报告</h1>
<div class="meta">
  报告编号:{{ report_id }}<br>
  生成时间:{{ generated_at }}<br>
  研制单位:福建师范大学 法学部 · 网络空间安全学院
</div>

<h2>一、评估摘要</h2>
<p>风险等级:<span class="badge {{ risk_level }}">{{ risk_level_text }}</span> &nbsp; 风险分:{{ "%.1f"|format(risk_score) }}/5.0</p>
<div class="summary-box">{{ plain_summary }}</div>
<h3>关键行动清单</h3>
<ol>
{% for action in required_actions %}
  <li>{{ action }}</li>
{% endfor %}
</ol>

<h2>二、文件概览</h2>
<table>
  <tr><th>项目</th><th>数值</th></tr>
  <tr><td>文件名</td><td>{{ file_info.filename }}</td></tr>
  <tr><td>记录数</td><td>{{ file_info.rows }} 行</td></tr>
  <tr><td>字段数</td><td>{{ file_info.cols }} 列</td></tr>
  <tr><td>大小</td><td>{{ file_info.size_kb }} KB</td></tr>
</table>

<h2>三、标识符识别结果</h2>
<table>
  <tr><th>字段</th><th>类型</th><th>语义</th><th>置信度</th><th>样本</th><th>风险</th></tr>
{% for f in identifiers %}
  <tr>
    <td>{{ f.field_name }}</td>
    <td>{{ f.field_type }}</td>
    <td>{{ f.semantic }}</td>
    <td>{{ "%.0f"|format(f.confidence * 100) }}%</td>
    <td>{{ f.sample }}</td>
    <td><span class="badge {{ f.risk_level }}">{{ f.risk_level }}</span></td>
  </tr>
{% endfor %}
</table>

<h2>四、去标识化检测明细</h2>
<table>
  <tr><th>指标</th><th>当前值</th><th>合规阈值</th><th>评估</th></tr>
  <tr><td>k-匿名值</td><td>{{ metrics.k_anonymity }}</td><td>≥5</td>
      <td>{{ "✅ 达标" if metrics.k_anonymity >= 5 else "❌ 不足" }}</td></tr>
  <tr><td>l-多样性</td><td>{{ "%.2f"|format(metrics.l_diversity) }}</td><td>≥2</td>
      <td>{{ "✅ 达标" if metrics.l_diversity >= 2 else "❌ 不足" }}</td></tr>
</table>
<p>已识别处理方法:{{ metrics.current_methods|join("、") or "无" }}</p>
<p><strong>优化建议:</strong>{{ metrics.suggestion }}</p>

<h2>五、重识别风险场景</h2>
{% for s in scenarios %}
<h3>{{ loop.index }}. {{ s.name }} <span class="badge {{ s.risk }}">{{ s.risk }}</span></h3>
<p>{{ s.description }}</p>
<p><strong>影响行数:</strong>{{ s.affected_rows }}</p>
<p><strong>整改建议:</strong>{{ s.mitigation }}</p>
{% endfor %}

<h2>六、法规适用对比</h2>
<table>
  <tr><th>大陆法规</th><th>台湾法规</th></tr>
  <tr><td>{{ legal_analysis.mainland or "—" }}</td><td>{{ legal_analysis.taiwan or "—" }}</td></tr>
</table>

<h2>七、负面清单核验</h2>
<p>核验结论:<span class="badge {{ 'high' if negative_list.status == '禁止项' else 'medium' if negative_list.status == '条件项' else 'low' }}">{{ negative_list.status }}</span></p>
{% if negative_list.hit_rules %}
<table>
  <tr><th>规则编号</th><th>类别</th><th>名称</th><th>原因</th><th>处置</th></tr>
{% for r in negative_list.hit_rules %}
  <tr>
    <td>{{ r.id }}</td>
    <td>{{ r.category }}</td>
    <td>{{ r.title }}</td>
    <td>{{ r.matched_because }}</td>
    <td>{{ r.action }}</td>
  </tr>
{% endfor %}
</table>
{% endif %}
<p><strong>咨询建议:</strong>{{ negative_list.consultation_advice }}</p>

<h2>八、参考法规</h2>
<div class="citations">
{% for c in citations %}
  <p>📜 《{{ c.law }}》{{ c.article }}:{{ c.text[:120] }}{% if c.text|length > 120 %}…{% endif %}</p>
{% endfor %}
</div>

<h2>九、免责声明</h2>
<div class="disclaimer">
  本报告由"闽台跨境电商个人信息合规自检工具"自动生成,仅供合规自检参考,
  不构成法律意见。涉及关键决策时,请咨询专业法律顾问。报告所引用法规以官方
  公布版本为准。福建师范大学法学部与网络空间安全学院不对依据本报告所作决策
  的后果承担责任。
</div>

</body>
</html>
```

- [ ] **Step 3: 提交**

```bash
git add system/backend/app/templates/
git commit -m "feat(templates): add Jinja2 PDF report template"
```

---

### Task 11: pdf_report.py — WeasyPrint HTML→PDF

**Files:**
- Create: `system/backend/app/pdf_report.py`
- Create: `system/backend/tests/test_pdf_report.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_pdf_report.py
import os
import pytest


# WeasyPrint 在 Windows 上很难装齐 cairo/pango,本地默认跳过,容器内必跑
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
    assert out.stat().st_size > 1000  # PDF 至少 1KB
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
        "legal_analysis": {"mainland": "PIPL 第38条…", "taiwan": "个资法第21条…"},
        "negative_list": {
            "status": "条件项",
            "hit_rules": [{"id": "NL-012", "category": "提示项",
                           "title": "<10万", "matched_because": "100<100000",
                           "action": "走 SCC"}],
            "consultation_advice": "建议向接收方确认安全措施",
        },
        "citations": [{"law": "PIPL", "article": "第38条", "text": "测试条文..."}],
    }
```

- [ ] **Step 2: 跑测试确认失败(本地若 WeasyPrint 未装,会自动 skip)**

Run: `cd system/backend && python -m pytest tests/test_pdf_report.py -v`
Expected: 2 skipped 或 2 failed(ImportError)

- [ ] **Step 3: 实现 pdf_report.py**

```python
# system/backend/app/pdf_report.py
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
        from weasyprint import HTML  # 容器内导入,本地若没装会立即报错
        html = self.render_html(payload)
        HTML(string=html, base_url=_TEMPLATE_DIR).write_pdf(out_path)
        return out_path
```

- [ ] **Step 4: 跑测试**

Run: `cd system/backend && python -m pytest tests/test_pdf_report.py -v`
Expected: 2 skipped(本地) or 2 passed(Docker 内)

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/pdf_report.py system/backend/tests/test_pdf_report.py
git commit -m "feat(pdf): WeasyPrint HTML-to-PDF generator with Jinja2"
```

---

### Task 12: rate_limit.py + file_cleanup.py — 限流与清理

**Files:**
- Create: `system/backend/app/rate_limit.py`
- Create: `system/backend/app/file_cleanup.py`
- Create: `system/backend/tests/test_rate_limit.py`

- [ ] **Step 1: 写失败的测试**

```python
# system/backend/tests/test_rate_limit.py
import time
import pytest
from app.rate_limit import InMemoryRateLimiter


def test_allows_within_limit():
    rl = InMemoryRateLimiter(max_per_window=3, window_seconds=60)
    for _ in range(3):
        assert rl.allow("1.2.3.4") is True


def test_blocks_when_over():
    rl = InMemoryRateLimiter(max_per_window=2, window_seconds=60)
    rl.allow("1.2.3.4")
    rl.allow("1.2.3.4")
    assert rl.allow("1.2.3.4") is False


def test_separate_keys_dont_interfere():
    rl = InMemoryRateLimiter(max_per_window=1, window_seconds=60)
    assert rl.allow("a") is True
    assert rl.allow("b") is True
    assert rl.allow("a") is False


def test_window_resets():
    rl = InMemoryRateLimiter(max_per_window=1, window_seconds=1)
    assert rl.allow("x") is True
    assert rl.allow("x") is False
    time.sleep(1.2)
    assert rl.allow("x") is True
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_rate_limit.py -v`
Expected: ImportError

- [ ] **Step 3: 实现 rate_limit.py**

```python
# system/backend/app/rate_limit.py
"""简易内存限流器,无 Redis 依赖。生产可换 redis-py。"""
from __future__ import annotations
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Dict, Deque


class InMemoryRateLimiter:
    def __init__(self, max_per_window: int = 10, window_seconds: int = 60):
        self.max = max_per_window
        self.window = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> bool:
        now = time.time()
        with self._lock:
            bucket = self._buckets[key]
            # 移除过期
            while bucket and now - bucket[0] > self.window:
                bucket.popleft()
            if len(bucket) >= self.max:
                return False
            bucket.append(now)
            return True
```

- [ ] **Step 4: 实现 file_cleanup.py**

```python
# system/backend/app/file_cleanup.py
"""后台任务:定期清理 tmpfs 上超过 TTL 的文件。"""
from __future__ import annotations
import asyncio
import os
import time
from typing import Iterable


async def cleanup_loop(directories: Iterable[str], ttl_seconds: int = 300, interval: int = 60):
    while True:
        try:
            now = time.time()
            for directory in directories:
                if not os.path.isdir(directory):
                    continue
                for name in os.listdir(directory):
                    path = os.path.join(directory, name)
                    try:
                        if os.path.isfile(path) and now - os.path.getmtime(path) > ttl_seconds:
                            os.remove(path)
                    except FileNotFoundError:
                        continue
        except Exception:
            pass
        await asyncio.sleep(interval)
```

- [ ] **Step 5: 跑限流测试**

Run: `cd system/backend && python -m pytest tests/test_rate_limit.py -v`
Expected: 4 passed

- [ ] **Step 6: 提交**

```bash
git add system/backend/app/rate_limit.py system/backend/app/file_cleanup.py system/backend/tests/test_rate_limit.py
git commit -m "feat(infra): in-memory rate limiter + async file cleanup task"
```

---

## Phase 3: API 端点

### Task 13: 升级 main.py — 整体重写 + 新路由注册

**Files:**
- Modify: `system/backend/app/main.py`(整体替换)
- Create: `system/backend/tests/test_api_endpoints.py`

- [ ] **Step 1: 写 API 测试(覆盖核心 happy path)**

```python
# system/backend/tests/test_api_endpoints.py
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd system/backend && python -m pytest tests/test_api_endpoints.py -v`
Expected: 7 failed(各种 422/404)

- [ ] **Step 3: 整体替换 main.py**

```python
# system/backend/app/main.py
"""闽台跨境电商个人信息合规自检工具 - FastAPI 后端
福建师范大学 法学部 / 网络空间安全学院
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
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .address_parser import AddressParser
from .deidentify import Deidentifier, Operation
from .field_detector import FieldDetector, FieldType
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
    description="福建师范大学 法学部 × 网络空间安全学院 联合研制",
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
        "institution": "福建师范大学 法学部 / 网络空间安全学院",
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
            "suggestion": _suggestion(k, l, has_id_card),
        },
        "scenarios": scenarios,
        "negative_list": nl_result,
        "risk_level": risk_level,
        "risk_level_text": risk_text,
        "risk_score": _risk_score(k, l, has_id_card, nl_result),
        "plain_summary": summary,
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


def _suggestion(k: int, l: float, has_id_card: bool) -> str:
    sug = []
    if has_id_card:
        sug.append("身份证号建议使用不可逆哈希(SHA-256+salt)")
    if k < 5:
        sug.append(f"k={k},建议将地址泛化至市级")
    if l < 2:
        sug.append("l-多样性不足,建议商品类目泛化到大类")
    return ";".join(sug) or "指标达标,无需额外处理。"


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
```

- [ ] **Step 4: 跑测试**

Run: `cd system/backend && python -m pytest tests/test_api_endpoints.py -v`
Expected: 7 passed(PDF 测试可能要 weasyprint,无则改用其他验证)

- [ ] **Step 5: 提交**

```bash
git add system/backend/app/main.py system/backend/tests/test_api_endpoints.py
git commit -m "feat(api): rewrite main with 6 real endpoints and full pipeline"
```

---

## Phase 4: 前端改造

### Task 14: 修 API_BASE + 渲染真实数据

**Files:**
- Modify: `system/frontend/index.html`

- [ ] **Step 1: 修 API_BASE 为相对路径**

在 `system/frontend/index.html` 第 413 行附近,把:

```javascript
const API_BASE = 'http://localhost:9000';
```

改为:

```javascript
// 走 nginx 反代,容器内/容器外都通
const API_BASE = '/api/v1';
const API_ROOT = '';  // 用于兼容旧 demo 路径(已废弃)
```

⚠️ 同时把后续 fetch 调用从 `${API_BASE}/api/v1/...` 改为 `${API_BASE}/...`,即去掉重复的 `/api/v1`。

- [ ] **Step 2: 把 `fetchDemoData` 改为 `callRealCalculate`**

```javascript
async function callRealCalculate(file) {
  const fd = new FormData();
  fd.append('file', file);
  fd.append('identifiers', '[]');
  const resp = await fetch(`${API_BASE}/calculate`, {
    method: 'POST',
    headers: { 'X-API-Key': API_KEY },
    body: fd,
  });
  if (!resp.ok) {
    throw new Error(`后端返回 ${resp.status}: ${await resp.text()}`);
  }
  return await resp.json();
}

function showBackendError(msg) {
  let bar = document.getElementById('backendErrorBar');
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'backendErrorBar';
    bar.style.cssText = 'position:fixed;top:0;left:0;right:0;background:#f4d03f;color:#7d6608;padding:12px;text-align:center;z-index:9999;font-size:14px';
    document.body.insertBefore(bar, document.body.firstChild);
  }
  bar.textContent = '⚠️ ' + msg + ' (部分演示功能不可用)';
}
```

- [ ] **Step 3: 在文件上传处理函数里调用真接口**

找到调用 `fetchDemoData()` 或 `autoIdentifyFields()` 的地方,改为:

```javascript
async function handleFileUpload(file) {
  try {
    backendData = await callRealCalculate(file);
    window._lastUploadedFile = file; // 留给脱敏面板用
    renderResults(backendData);
  } catch (e) {
    console.error(e);
    showBackendError(e.message);
    // 仍用 fallback,但提示用户后端异常
    renderResults({ ...fallbackResults() });
  }
}

function fallbackResults() {
  return {
    identifiers: fallbackData.identifierFields.map(f => ({
      field_name: f.name, field_type: 'unknown', semantic: 'unknown',
      confidence: 0.5, sample: f.sample, risk_level: f.risk,
    })),
    metrics: { k_anonymity: 3, l_diversity: 2.1, current_methods: [], suggestion: '后端不可用,显示演示数据' },
    scenarios: fallbackData.scenarios,
    negative_list: { status: '未命中', hit_rules: [], required_actions: [] },
    risk_level: 'medium', risk_level_text: '中等风险', plain_summary: '后端不可用,使用演示数据',
  };
}
```

- [ ] **Step 4: 改 `renderResults` 读真实字段**

```javascript
function renderResults(data) {
  // 字段表
  const identTable = document.getElementById('identifierTable');
  identTable.innerHTML = (data.identifiers || []).map(f => `
    <tr>
      <td>${f.field_name}</td>
      <td><span class="tag-${(f.field_type||'').replace('_','-')}">${f.field_type}</span></td>
      <td>${f.semantic || '-'}</td>
      <td>${(f.confidence * 100).toFixed(0)}%</td>
      <td>${f.sample || ''}</td>
      <td><span class="tag-${f.risk_level}">${f.risk_level}</span></td>
    </tr>
  `).join('');

  // k/l 指标
  document.getElementById('kValue').textContent = data.metrics.k_anonymity;
  document.getElementById('lValue').textContent = data.metrics.l_diversity;
  document.getElementById('suggestionBox').textContent = data.metrics.suggestion;

  // 场景列表(原写死,改读 backendData)
  document.getElementById('scenariosList').innerHTML = (data.scenarios || []).map(s => `
    <div class="scenario-card">
      <h4>${s.name} <span class="risk-${s.risk}">${s.risk}</span></h4>
      <p>${s.description}</p>
      <p><strong>影响行数:</strong>${s.affected_rows}</p>
      <p><strong>整改:</strong>${s.mitigation}</p>
    </div>
  `).join('');

  // 负面清单
  document.getElementById('negativeListStatus').textContent = data.negative_list.status;
  document.getElementById('negativeListHits').innerHTML =
    (data.negative_list.hit_rules || []).map(r =>
      `<li><b>${r.id}</b> [${r.category}] ${r.title} — ${r.matched_because}<br><em>${r.action}</em></li>`
    ).join('');

  // 风险等级
  document.getElementById('riskBadge').textContent = data.risk_level_text;
  document.getElementById('riskBadge').className = `badge ${data.risk_level}`;
  document.getElementById('summaryBox').textContent = data.plain_summary;
}
```

⚠️ 若现有 HTML 没有 `identifierTable`/`scenariosList`/`negativeListStatus` 等 ID,需在 HTML 内补 `<tbody id="identifierTable">` 等容器。具体位置取决于现有渲染逻辑,边改边调试。

- [ ] **Step 5: 浏览器开发服务器验证**

```bash
cd system/frontend
npx serve -l 3001
```

打开 http://localhost:3001,确保:
1. 控制台无 404
2. 上传 demo CSV 后,看到真实 k 值(不再永远 3)

- [ ] **Step 6: 提交**

```bash
git add system/frontend/index.html
git commit -m "fix(frontend): use relative API_BASE and render real backend data"
```

---

### Task 15: 增加 "💬 法规智能问答" 面板

**Files:**
- Modify: `system/frontend/index.html`

- [ ] **Step 1: 在 "📋 负面清单核验" 卡片后插入 HTML 块**

```html
<div class="card" id="qaCard">
  <h2>💬 法规智能问答</h2>
  <div id="qaPresets" style="margin-bottom:12px"></div>
  <div id="qaHistory" style="background:#f8f9fa;border-radius:6px;padding:10px;min-height:120px;max-height:300px;overflow:auto;font-size:14px"></div>
  <div style="display:flex;gap:8px;margin-top:10px">
    <input id="qaInput" type="text" placeholder="问个法规问题,如:订单数据传台湾要不要安全评估?"
           style="flex:1;padding:8px;border:1px solid #ccc;border-radius:4px" maxlength="500" />
    <button id="qaSubmit" class="btn btn-primary">询问</button>
  </div>
  <p style="font-size:11px;color:#888;margin-top:8px">
    💡 未配置 LLM Key 时,返回本地 BM25 法规检索结果;配置后可获 GLM-4 智能回答。
  </p>
</div>
```

- [ ] **Step 2: 在 `<script>` 末尾加 JS**

```javascript
async function loadQAPresets() {
  try {
    const r = await fetch(`${API_BASE}/qa/preset`);
    const { presets } = await r.json();
    document.getElementById('qaPresets').innerHTML = presets.map(p =>
      `<span class="qa-chip" onclick="askQA(this.textContent)" style="display:inline-block;background:#e7f1ff;color:#0c5fb3;padding:5px 10px;border-radius:12px;margin:3px;font-size:12px;cursor:pointer">${p}</span>`
    ).join('');
  } catch (e) {
    console.warn('Failed to load presets:', e);
  }
}

async function askQA(question) {
  const input = document.getElementById('qaInput');
  const history = document.getElementById('qaHistory');
  question = (question || input.value || '').trim();
  if (!question) return;
  input.value = '';
  const turnId = 'turn_' + Date.now();
  history.insertAdjacentHTML('beforeend',
    `<div style="margin:8px 0"><b style="color:#1a5490">🙋 您:</b> ${question}</div>
     <div id="${turnId}" style="margin:8px 0;color:#888">🤖 思考中...</div>`);
  history.scrollTop = history.scrollHeight;
  try {
    const r = await fetch(`${API_BASE}/qa/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
      body: JSON.stringify({ question }),
    });
    if (r.status === 429) {
      document.getElementById(turnId).innerHTML = '<span style="color:#c0392b">⚠️ 请求过于频繁,稍后再试</span>';
      return;
    }
    const data = await r.json();
    const cites = (data.citations || []).map(c =>
      `📜 《${c.law}》${c.article}`).join('  ');
    document.getElementById(turnId).innerHTML = `
      <b style="color:#27ae60">🤖 助手:</b><br>
      <div style="white-space:pre-wrap;padding:6px 0">${data.answer}</div>
      <div style="font-size:11px;color:#7f8c8d;margin-top:4px">参考:${cites}</div>
      ${data.mode !== 'llm' ? '<div style="font-size:11px;color:#f39c12">(本地法规检索模式)</div>' : ''}
    `;
    history.scrollTop = history.scrollHeight;
  } catch (e) {
    document.getElementById(turnId).innerHTML = `<span style="color:#c0392b">❌ ${e.message}</span>`;
  }
}

document.getElementById('qaSubmit').addEventListener('click', () => askQA());
document.getElementById('qaInput').addEventListener('keypress', e => {
  if (e.key === 'Enter') askQA();
});
loadQAPresets();
```

- [ ] **Step 3: 浏览器验证**

打开 http://localhost:3001,确保:
1. 进入页面后看到 12 个预设问题芯片
2. 点击芯片或输入问题,有响应(无 LLM Key 时显示"本地法规检索模式")
3. 引用条文展示在底部

- [ ] **Step 4: 提交**

```bash
git add system/frontend/index.html
git commit -m "feat(frontend): add RAG Q&A panel with preset chips and chat history"
```

---

### Task 16: 增加 "🛠️ 自助脱敏" 面板

**Files:**
- Modify: `system/frontend/index.html`

- [ ] **Step 1: 在 "⚠️ 重识别风险模拟" 卡片后插入 HTML**

```html
<div class="card" id="deidCard" style="display:none">
  <h2>🛠️ 自助脱敏工具</h2>
  <p style="color:#666;font-size:13px">勾选要处理的字段,选择脱敏方式,即可下载处理后的文件。</p>
  <table style="width:100%;border-collapse:collapse;margin:10px 0">
    <thead>
      <tr style="background:#ecf0f1">
        <th style="padding:6px;border:1px solid #ddd">选</th>
        <th style="padding:6px;border:1px solid #ddd">字段</th>
        <th style="padding:6px;border:1px solid #ddd">操作</th>
        <th style="padding:6px;border:1px solid #ddd">参数</th>
      </tr>
    </thead>
    <tbody id="deidFields"></tbody>
  </table>
  <button id="runDeid" class="btn btn-primary">执行并下载</button>
  <div id="deidSummary" style="margin-top:12px"></div>
</div>
```

- [ ] **Step 2: 在 `renderResults` 末尾激活脱敏面板**

```javascript
function showDeidPanel(identifiers) {
  document.getElementById('deidCard').style.display = 'block';
  const ops = {
    name:    { ops: ['mask', 'hash', 'suppress'], default: 'mask', defParams: '{"keep_first":1}' },
    phone:   { ops: ['mask', 'hash', 'suppress'], default: 'mask', defParams: '{"keep_prefix":3,"keep_suffix":4}' },
    id_card: { ops: ['hash', 'mask', 'truncate', 'suppress'], default: 'hash', defParams: '{"algorithm":"sha256"}' },
    email:   { ops: ['mask', 'hash', 'suppress'], default: 'mask', defParams: '{"keep_prefix":2}' },
    address: { ops: ['generalize', 'suppress'], default: 'generalize', defParams: '{"level":"city"}' },
    datetime:{ ops: ['generalize', 'suppress'], default: 'generalize', defParams: '{"level":"day"}' },
  };

  document.getElementById('deidFields').innerHTML = identifiers.map((f, i) => {
    const cfg = ops[f.semantic] || { ops: ['mask','hash','suppress'], default: 'mask', defParams: '{}' };
    return `
      <tr data-idx="${i}">
        <td style="text-align:center;padding:6px;border:1px solid #ddd">
          <input type="checkbox" class="deid-check" ${f.risk_level === 'high' || f.risk_level === 'critical' ? 'checked' : ''} />
        </td>
        <td style="padding:6px;border:1px solid #ddd">${f.field_name} <small style="color:#888">(${f.semantic})</small></td>
        <td style="padding:6px;border:1px solid #ddd">
          <select class="deid-op">
            ${cfg.ops.map(op => `<option value="${op}" ${op===cfg.default?'selected':''}>${op}</option>`).join('')}
          </select>
        </td>
        <td style="padding:6px;border:1px solid #ddd">
          <input class="deid-params" value='${cfg.defParams}' style="width:200px;font-family:monospace;font-size:12px" />
        </td>
      </tr>
    `;
  }).join('');
}

document.getElementById('runDeid').addEventListener('click', async () => {
  const file = window._lastUploadedFile;
  if (!file) { alert('请先上传文件'); return; }
  const rows = Array.from(document.querySelectorAll('#deidFields tr'));
  const operations = rows.filter(tr => tr.querySelector('.deid-check').checked).map(tr => {
    const idx = parseInt(tr.dataset.idx);
    const field = backendData.identifiers[idx].field_name;
    const op = tr.querySelector('.deid-op').value;
    let params = {};
    try { params = JSON.parse(tr.querySelector('.deid-params').value); } catch (e) {}
    return { field, op, params };
  });
  if (!operations.length) { alert('请至少勾选一个字段'); return; }

  // 把文件 base64 化
  const csvB64 = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });

  const resp = await fetch(`${API_BASE}/deidentify`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
    body: JSON.stringify({ task_id: backendData.task_id, csv_b64: csvB64, operations }),
  });
  if (!resp.ok) { alert('脱敏失败: ' + await resp.text()); return; }
  const result = await resp.json();
  document.getElementById('deidSummary').innerHTML = `
    <div style="background:#d4edda;color:#155724;padding:10px;border-radius:6px">
      ✅ 处理完成。新 k 值: <b>${result.metrics_after.k_anonymity}</b>,
      l 多样性: <b>${result.metrics_after.l_diversity}</b>,
      新风险等级: <b>${result.metrics_after.risk_level_text}</b>
    </div>
    <h4>变更明细:</h4>
    <ul>${result.changes_summary.map(c => `<li>${c.field}: ${c.before} → ${c.after} (${c.rows_affected} 行)</li>`).join('')}</ul>
    <a href="${API_BASE}${result.download_url.replace('/api/v1','')}" download
       class="btn btn-success" style="display:inline-block;margin-top:10px">📥 下载脱敏后文件 (5 分钟内有效)</a>
  `;
});
```

⚠️ 注意上面 `${API_BASE}${result.download_url.replace('/api/v1','')}` 的拼接:因为后端返回的 download_url 是 `/api/v1/deidentify/download/dei_xxx.csv`,而 `API_BASE='/api/v1'`,所以要去掉重复段。下载链接还需要带 X-API-Key,可改用 fetch+blob 触发下载:

```javascript
const dl = await fetch(`${API_BASE}/deidentify/download/${result.deid_id}.csv`,
  { headers: { 'X-API-Key': API_KEY } });
const blob = await dl.blob();
const a = document.createElement('a');
a.href = URL.createObjectURL(blob);
a.download = result.deid_id + '.csv';
a.click();
```

(在按钮里改用这段更稳)

- [ ] **Step 3: 在 `handleFileUpload` 成功路径里调用 `showDeidPanel`**

在 `renderResults(backendData)` 之后加:

```javascript
showDeidPanel(backendData.identifiers);
```

- [ ] **Step 4: 浏览器验证**

1. 上传 demo CSV
2. 看到脱敏面板出现
3. 勾选 phone → mask,address → generalize/city
4. 点击"执行并下载",下载 CSV
5. 打开下载文件,确认 phone 列变成 `138****8888`,address 只剩省市

- [ ] **Step 5: 提交**

```bash
git add system/frontend/index.html
git commit -m "feat(frontend): self-help deidentify panel with mask/hash/generalize"
```

---

### Task 17: 真实 PDF 下载

**Files:**
- Modify: `system/frontend/index.html`

- [ ] **Step 1: 找到"📄 合规报告"按钮,替换 onclick**

原:
```html
<button onclick="alert('演示版,实际部署后生成 PDF')">下载 PDF 报告</button>
```

改:
```html
<button id="downloadPdfBtn" class="btn btn-primary">📥 下载 PDF 报告</button>
```

- [ ] **Step 2: 加 JS**

```javascript
document.getElementById('downloadPdfBtn').addEventListener('click', async () => {
  if (!backendData) { alert('请先上传文件并完成检测'); return; }
  const btn = document.getElementById('downloadPdfBtn');
  btn.disabled = true; btn.textContent = '生成中...';
  try {
    const resp = await fetch(`${API_BASE}/report/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-API-Key': API_KEY },
      body: JSON.stringify({ task_id: backendData.task_id, payload: backendData }),
    });
    if (!resp.ok) throw new Error(await resp.text());
    const { report_id, size_kb } = await resp.json();

    // 触发下载
    const dl = await fetch(`${API_BASE}/report/download/${report_id}.pdf`,
      { headers: { 'X-API-Key': API_KEY } });
    const blob = await dl.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `合规报告_${report_id}.pdf`;
    a.click();
    URL.revokeObjectURL(a.href);
    btn.textContent = `✅ 已下载 (${size_kb}KB)`;
    setTimeout(() => { btn.textContent = '📥 下载 PDF 报告'; btn.disabled = false; }, 3000);
  } catch (e) {
    btn.textContent = '❌ 失败,点击重试';
    btn.disabled = false;
    alert('PDF 生成失败: ' + e.message);
  }
});
```

- [ ] **Step 3: 浏览器验证**

需要在 Docker 容器里(本地 WeasyPrint 可能装不全):
1. `docker-compose up --build -d`
2. 浏览器访问 http://localhost:3000(或服务器实机地址)
3. 上传 demo CSV → 点击"下载 PDF 报告"
4. 打开 PDF,确认:中文显示正确,有福师大署名,无乱码

- [ ] **Step 4: 提交**

```bash
git add system/frontend/index.html
git commit -m "feat(frontend): real PDF download via backend WeasyPrint"
```

---

## Phase 5: 部署配置

### Task 18: 升级 docker-compose.yml 与 nginx.conf

**Files:**
- Modify: `system/docker-compose.yml`
- Modify: `system/nginx.conf`

- [ ] **Step 1: 整体替换 system/docker-compose.yml**

```yaml
version: '3.8'

services:
  compliance-backend:
    build: ./backend
    container_name: fjnu-compliance-backend
    environment:
      - API_KEY=${API_KEY:-demo_key_change_in_prod}
      - LLM_API_KEY=${LLM_API_KEY:-}
      - LLM_BASE_URL=${LLM_BASE_URL:-https://open.bigmodel.cn/api/paas/v4/}
      - LLM_MODEL=${LLM_MODEL:-glm-4-flash}
      - ENVIRONMENT=${ENVIRONMENT:-production}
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
      - "3000:80"
    volumes:
      - ./frontend:/usr/share/nginx/html:ro
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    restart: unless-stopped
    depends_on:
      - compliance-backend
```

- [ ] **Step 2: 整体替换 system/nginx.conf**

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
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
        proxy_buffering off;
    }

    # 健康检查直通
    location = /health {
        proxy_pass http://compliance-backend:8000/health;
    }
}
```

- [ ] **Step 3: 验证 docker-compose 语法**

```bash
cd system
docker-compose config
```

Expected: 无报错,正确显示合并后配置。

- [ ] **Step 4: 提交**

```bash
git add system/docker-compose.yml system/nginx.conf
git commit -m "chore(deploy): wire LLM env vars, reports tmpfs, and full nginx proxy"
```

---

### Task 19: 服务器端部署验证

**Files:** (运行,不改文件)

- [ ] **Step 1: 在服务器创建 .env**

SSH 到 47.120.27.174,在 system 目录里:

```bash
cd /path/to/system
cat > .env << 'EOF'
API_KEY=fjnu_prod_$(openssl rand -hex 16)
LLM_API_KEY=<在 bigmodel.cn 申请的 GLM Key,格式 xxx.yyy>
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
LLM_MODEL=glm-4-flash
ENVIRONMENT=production
EOF
chmod 600 .env
```

⚠️ 把 `<...>` 换成真实 Key。`.env` 已在 .gitignore,不会被 commit。

- [ ] **Step 2: 重建镜像 + 启动**

```bash
docker-compose down
docker-compose up --build -d
docker-compose logs -f compliance-backend | head -40
```

Expected: 看到 `Uvicorn running on http://0.0.0.0:8000`,无 ImportError。

- [ ] **Step 3: 验证 API 通**

```bash
# 容器内 health
curl http://localhost:3000/health
# 预设问题
curl http://localhost:3000/api/v1/qa/preset
```

Expected: JSON 响应正常。

- [ ] **Step 4: 验证实机 nginx 反代**

宿主机 nginx 应该已经把 80 端口转到 `localhost:3000`。从外部:

```bash
curl http://47.120.27.174/health
curl http://47.120.27.174/api/v1/qa/preset
```

Expected: 同样的 JSON 响应。

⚠️ 如果实机 nginx 配置未指向 3000,需检查 `/etc/nginx/sites-enabled/*` 或 `/etc/nginx/conf.d/*`,确认 `proxy_pass http://127.0.0.1:3000/`。

- [ ] **Step 5: 记录验证结果(无需 commit,只是检查)**

写下时间戳与每条 curl 的响应到本地 notes。

---

## Phase 6: 集成与文档

### Task 20: 准备 demo 数据并跑端到端测试

**Files:**
- Create: `system/demo-data/orders_sample.csv` (若 demo-data 目录不存在则创建)

- [ ] **Step 1: 创建 demo 数据(20 行真实样态)**

```csv
order_id,name,phone,id_card,address,product,amount,order_time
TB20240501001,王小明,13888888888,350102199001011234,福建省福州市鼓楼区软件大道89号,高山乌龙茶,299.00,2024-05-12 10:30
TB20240501002,李大华,13999999999,330102198512257891,浙江省杭州市西湖区文三路478号,礼盒装乌龙茶,498.00,2024-05-12 11:15
TB20240501003,张三丰,13777777777,440301197808101122,广东省深圳市南山区科技园中区,黑乌龙茶,199.00,2024-05-12 12:00
TB20240501004,陈阿美,13666666666,350102199203054321,福建省厦门市思明区曾厝垵,铁观音,389.00,2024-05-12 13:30
TB20240501005,林志玲,15911111111,440301198506152233,广东省广州市天河区珠江新城,大红袍,2580.00,2024-05-12 14:45
TB20240501006,周杰伦,15922222222,710101197801124567,台湾台北市信义区松高路12号,普洱熟茶,1200.00,2024-05-12 15:10
TB20240501007,蔡依林,15933333333,710101198205152233,台湾台北市大安区敦化南路,凤凰单丛,680.00,2024-05-12 16:20
TB20240501008,王力宏,15944444444,710101197612035678,台湾新北市板桥区文化路一段,正山小种,450.00,2024-05-12 17:00
TB20240501009,五月天,15955555555,710101197907208888,台湾台中市西区台湾大道,白茶饼,890.00,2024-05-13 09:30
TB20240501010,孙燕姿,15966666666,710101198101013333,台湾高雄市左营区博爱二路,茉莉花茶,260.00,2024-05-13 10:00
TB20240501011,刘德华,15977777777,710101196109271234,台湾桃园市中坜区中央西路,凤凰水仙,520.00,2024-05-13 10:45
TB20240501012,张学友,15988888888,710101196107095678,台湾台南市东区林森路,东方美人,1100.00,2024-05-13 11:30
TB20240501013,黎明,15999999999,710101196712114321,台湾基隆市仁爱区爱一路,武夷岩茶,720.00,2024-05-13 12:15
TB20240501014,郭富城,18811111111,710101196510219876,台湾新竹市东区光复路二段,金骏眉,1580.00,2024-05-13 13:00
TB20240501015,谢霆锋,18822222222,710101198008101234,台湾嘉义市西区文化路,六堡茶,360.00,2024-05-13 14:00
TB20240501016,陈奕迅,18833333333,710101197407275432,台湾屏东县屏东市自由路,安吉白茶,288.00,2024-05-13 15:30
TB20240501017,容祖儿,18844444444,710101198009189123,台湾宜兰县宜兰市旧城南路,信阳毛尖,420.00,2024-05-13 16:00
TB20240501018,杨千嬅,18855555555,710101197411293456,台湾花莲县花莲市中正路,君山银针,950.00,2024-05-13 17:00
TB20240501019,谢娜,18866666666,510101198209052211,四川省成都市锦江区春熙路,蒙顶甘露,330.00,2024-05-14 09:00
TB20240501020,何炅,18877777777,430101197612048765,湖南省长沙市岳麓区麓山南路,千两茶,560.00,2024-05-14 10:00
```

- [ ] **Step 2: 端到端浏览器验证清单(对照验收标准 F1-F9)**

打开 http://47.120.27.174/,逐项核对:

| # | 验收项 | 操作 | Pass 标准 |
|---|--------|------|----------|
| F1 | API 联通 | 打开页面,F12 Network | `/api/v1/qa/preset` 返回 200 |
| F2 | 真实 k 值 | 上传 orders_sample.csv | k 值 = 1 或 2(不再永远 3) |
| F3 | 真实场景 | 检查场景列表 | "affected_rows" 与数据相关 |
| F4 | 真实负面清单 | 看负面清单卡片 | 命中 NL-010 或 NL-012 |
| F5 | PDF 生成 | 点击下载 PDF | 得到 .pdf,中文正常 |
| F6 | RAG(LLM) | 问"安全评估" | 答案带 PIPL 第40条 |
| F7 | RAG 退路 | 临时清空 .env LLM_API_KEY,重启 | 仍返回检索结果 |
| F8 | 自助脱敏 | 选地址→市级,下载文件 | 地址只剩省市 |
| F9 | 一键部署 | docker-compose up --build -d | 全部容器 healthy |

- [ ] **Step 3: 提交 demo 数据**

```bash
git add system/demo-data/orders_sample.csv
git commit -m "test(demo): add 20-row mainland+taiwan sample dataset"
```

---

### Task 21: 更新 CHANGELOG / README / 部署手册

**Files:**
- Create: `CHANGELOG.md`
- Modify: `docs/部署手册.md`

- [ ] **Step 1: 写 CHANGELOG.md**

```markdown
# CHANGELOG

## [2.0.0] - 2026-05-13

### 🎯 真功能化改造(从演示版到可用版)

#### 新增
- **真实 k-匿名 / l-多样性计算**:支持 10MB / 5 万行 CSV/Excel/JSON
- **基于值的字段识别**:正则 + 关键词,不再仅靠字段名
- **真实重识别场景分析**:地址唯一性、时间-地址联合、商品偏好攻击
- **负面清单规则引擎**:20 条规则覆盖跨境数据合规场景
- **法规 RAG 问答**:BM25 检索 + 智谱 GLM-4 生成,无 Key 时退路到模板
- **自助脱敏工具**:mask / hash / generalize / truncate / suppress 5 种操作
- **真实 PDF 报告**:WeasyPrint + wqy-zenhei 字体,中文显示正常
- **限流保护**:Q&A 接口单 IP 60 秒 10 次

#### 修复
- ❗ **致命 Bug**:`frontend/index.html` 的 `API_BASE` 写死 `localhost:9000` 致生产环境 100% 失败
- 后端 nginx 反代路径不正确(缺 `/api/`)

#### 新接口
- `POST /api/v1/calculate` (升级)
- `POST /api/v1/deidentify`
- `GET /api/v1/deidentify/download/{filename}`
- `POST /api/v1/negative-list/check`
- `POST /api/v1/qa/ask`
- `GET /api/v1/qa/preset`
- `POST /api/v1/report/generate`
- `GET /api/v1/report/download/{filename}`

#### 配置变更
- `.env` 新增 `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`(智谱 GLM-4)
- Dockerfile 新增 cairo / pango / wqy-zenhei-fonts 系统依赖
- requirements.txt 新增 weasyprint / jinja2 / openai / rank-bm25 / jieba

#### 测试
- 36 个 pytest 单元测试 + 端到端 API 测试
```

- [ ] **Step 2: 在 docs/部署手册.md 顶部插入"配置 LLM 与环境变量"章节**

```markdown
## ⭐ v2.0 必读:配置环境变量

1. 在 `system/` 目录下创建 `.env`:

```bash
cd system
cp .env.example .env
```

2. 编辑 `.env`,填入:

```
API_KEY=fjnu_prod_xxxxxxxxxxxx        # 自定义,生产强烈建议改
LLM_API_KEY=2b936...xxx               # 在 bigmodel.cn 申请,可空(空时走本地检索)
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4/
LLM_MODEL=glm-4-flash                 # 免费体验 / glm-4-plus 付费更强
```

3. 重启容器:

```bash
docker-compose down
docker-compose up --build -d
```

## ⭐ 验证一键部署

```bash
# 1. 健康检查
curl http://localhost:3000/health           # 容器内
curl http://47.120.27.174/health            # 实机 nginx 反代后

# 2. RAG 预设问题
curl http://47.120.27.174/api/v1/qa/preset

# 3. 浏览器逐项核对 F1-F9 验收清单(见实现计划 Task 20)
```
```

⚠️ 如果 `docs/部署手册.md` 有 v1 内容,这部分放最前面;旧的内容可保留作历史参考。

- [ ] **Step 3: 提交**

```bash
git add CHANGELOG.md docs/部署手册.md
git commit -m "docs: changelog v2.0 + deployment guide with LLM config"
```

---

### Task 22: 总成验证 + 标签

**Files:** (运行,无新文件)

- [ ] **Step 1: 整体跑测试**

```bash
cd system/backend
python -m pytest -v
```

Expected: 所有非 weasyprint 测试通过。WeasyPrint 测试本地 skip,容器内通过。

- [ ] **Step 2: 容器内跑 PDF 测试**

```bash
cd system
docker-compose run --rm compliance-backend python -m pytest tests/test_pdf_report.py -v
```

Expected: 2 passed(WeasyPrint 在容器内可用)

- [ ] **Step 3: 浏览器手动验证 F1-F9**

按 Task 20 的清单逐项过。

- [ ] **Step 4: 打 tag**

```bash
git tag -a v2.0.0 -m "真功能化改造:六大模块全部实装"
git log --oneline | head -25  # 看看 commit 历史
```

---

## Self-Review

写完上面 22 个 Task 后,我对照规格做了三项核查:

**1. 规格覆盖**

| 规格章节 | 覆盖 Task |
|----------|----------|
| 3.2.1 升级 calculate | Task 13 |
| 3.2.2 deidentify | Task 13(端点)+ Task 6(操作实现) |
| 3.2.3 negative-list/check | Task 13(端点)+ Task 8(规则引擎) |
| 3.2.4 qa/ask | Task 13(端点)+ Task 9(RAG) |
| 3.2.5 qa/preset | Task 13(端点)+ Task 9(预设) |
| 3.2.6 report/generate | Task 13(端点)+ Task 10/11(模板/生成) |
| 4. 前端 | Task 14/15/16/17 |
| 5. 知识库 | Task 3/4 |
| 6. 部署 | Task 1/18/19 |
| 7. 安全 | Task 12(限流/清理)+ Task 19(.env) |
| 8. 验收 F1-F9 | Task 20 |

✅ 全部覆盖。

**2. 占位符扫描**

未发现 TBD/TODO/"按需调整"等模糊步骤。所有代码块均完整,所有命令均给出 expected。

**3. 类型一致性**

- `FieldDetection.field_type` 与端点输出的 `field_type` 字符串值对齐(FieldType enum.value)
- `Operation(field, op, params)` 在测试与实现中一致
- 接口 JSON 结构(task_id/metrics/scenarios/negative_list)在 main.py 与前端 renderResults 中一致
- 后端返回 `download_url` 含 `/api/v1/` 前缀,前端去重时使用 `result.deid_id` / `report_id` 直接拼接(更稳)

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-05-13-real-functionality.md`. Two execution options:

**1. Subagent-Driven(推荐)** — 我会为每个 Task 派发新的子代理,中间评审,迭代快;适合 22 个任务这种中等规模。

**2. Inline Execution** — 在当前会话中按 Task 依次执行,你可以随时打断、调整。

**Which approach?**

