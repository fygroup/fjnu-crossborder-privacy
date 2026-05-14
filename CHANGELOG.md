# 更新日志

## [2.0.0] - 2026-05-13

### 真功能化改造(从演示版到可用版)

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
- 致命 Bug:`frontend/index.html` 的 `API_BASE` 写死 `localhost:9000` 致生产环境 100% 失败,已改为 `/api/v1` 相对路径
- 后端 nginx 反代路径不正确(缺 `/api/` 前缀)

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
- 36 个 pytest 单元测试 + 端到端 API 测试(39 passed + 1 skipped,WeasyPrint 测试本地 skip)

---

## [1.0.0] - 2026-05-13

### 新增
- 六大核心模块完整实现：标识符识别、去标识化检测、重识别风险评估、法规智能问答、负面清单核验、合规报告生成
- Node.js Fastify 后端服务，支持 CSV/Excel 文件解析、k-匿名性/l-多样性计算
- 前端单页应用，支持文件拖拽上传、四步流程引导、结果可视化
- Coze 工作流配置方案与知识库设计文档
- reveal.js 答辩演示文稿（24页）
- 三套测试数据（简单/中等/复杂场景）
- 部署手册、项目申报书、演示脚本与专家Q&A手册
- Puppeteer 自动化截图工具

### 技术特性
- 数据零留存：内存处理，不写入物理磁盘
- 200+ 电商字段别名映射
- 中文地址自动拆解与泛化
- PIPL + 台湾个资法 + 福建自贸区政策三位一体覆盖

### 文档
- 需求规格说明书（PRD）
- Coze 工作流配置方案
- 技术架构与接口设计
- 可行性评估与工作量估算
- 隐私政策与免责声明
- Postman API 测试集合

---

**福建师范大学 法学部 / 网络空间安全学院**
