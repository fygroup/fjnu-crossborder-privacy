# 商家友好型展示优化实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 优化结果页可读性：合并“通俗解读”到“检测摘要”、后端动态生成两岸法规差异要点、将技术参数重命名为商家易懂的订单相关文案，并同步更新 PDF 报告模板。

**Architecture:** 后端扩展 `qa_rag._compare()` 动态返回 `differences` 列表；前端 `index.html` 调整展示结构、删除冗余卡片、重命名表头与指标；PDF 报告模板 `report.html` 同步对应修改。

**Tech Stack:** FastAPI 0.109 / Python 3.11 / Jinja2 / WeasyPrint / HTML/CSS / JavaScript

## Global Constraints

- 保持后端 `/api/v1/calculate` 接口契约不变（已有 `legal_analysis` 字段）。
- 保持字段检测、风险评分、负面清单等核心逻辑不变。
- 标识符识别结果表头改为：`订单里的字段 / 属于哪种信息 / 泄露风险 / 示例`。
- 去标识化检测指标改为：`身份混淆度`（k-匿名值）、`订单区分度`（l-多样性），并附带白话解释。
- PDF 报告须与线上页面展示一致。

---

## File Structure

| 文件 | 职责 |
|---|---|
| `system/backend/app/qa_rag.py` | 扩展 `_compare()`，基于检索到的大陆/台湾法规动态生成 `differences` 列表。 |
| `system/backend/tests/test_qa_rag.py` | 新增/更新测试，验证 `differences` 字段存在且为列表。 |
| `system/frontend/index.html` | 删除“通俗解读”卡片、重命名表头与指标、增加法规差异要点展示。 |
| `system/backend/app/templates/report.html` | 同步更新报告：合并通俗解读、增加差异要点、重命名指标。 |

---

## Task 1: 后端动态生成两岸法规差异要点

**Files:**
- Modify: `system/backend/app/qa_rag.py:150-156`
- Test: `system/backend/tests/test_qa_rag.py`

**Interfaces:**
- Consumes: `List[Dict]` from RAG retrieve, each with `scope`, `law`, `article`, `summary`, `topics`.
- Produces: `_compare(hits) -> Dict[str, Any]` with keys `mainland`, `taiwan`, `differences`.

- [ ] **Step 1: 查看当前 `_compare()` 实现**

  Read `system/backend/app/qa_rag.py:150-156` to confirm existing structure.

- [ ] **Step 2: 编写扩展后的 `_compare()`**

  Replace the method with the following implementation:

  ```python
  def _compare(self, hits: List[Dict]) -> Dict[str, Any]:
      m = next((h for h in hits if h.get("scope") == "mainland"), None)
      t = next((h for h in hits if h.get("scope") == "taiwan"), None)
      differences = self._derive_differences(hits)
      return {
          "mainland": f"《{m['law']}》{m['article']}:{m.get('summary', '')[:100]}" if m else "",
          "taiwan": f"《{t['law']}》{t['article']}:{t.get('summary', '')[:100]}" if t else "",
          "differences": differences,
      }
  ```

- [ ] **Step 3: 新增 `_derive_differences()` 辅助方法**

  Add this method right after `_compare()`:

  ```python
  def _derive_differences(self, hits: List[Dict]) -> List[str]:
      """基于检索到的大陆/台湾法规，生成两岸差异要点。"""
      mainland = [h for h in hits if h.get("scope") == "mainland"]
      taiwan = [h for h in hits if h.get("scope") == "taiwan"]
      if not mainland or not taiwan:
          return []

      mainland_text = " ".join(
          f"{h.get('law', '')}{h.get('article', '')}{h.get('summary', '')}{' '.join(h.get('topics', []))}"
          for h in mainland
      )
      taiwan_text = " ".join(
          f"{h.get('law', '')}{h.get('article', '')}{h.get('summary', '')}{' '.join(h.get('topics', []))}"
          for h in taiwan
      )
      combined = mainland_text + " " + taiwan_text

      diffs = []
      if "安全评估" in mainland_text or "标准合同" in mainland_text or "认证" in mainland_text:
          diffs.append("大陆要求通过安全评估、标准合同备案或专业认证三选一的事前路径。")
      if "法定事由" in taiwan_text or "同意" in taiwan_text or "当事人" in taiwan_text:
          diffs.append("台湾侧重法定事由或当事人同意，必要时需主管机关许可。")
      if "合同" in combined or "履约" in combined or "履行" in combined:
          diffs.append("电商订单履约两岸均认可为合同所必需，但大陆还要求完成标准合同备案。")
      if "敏感" in combined or "去标识" in combined or "安全措施" in combined:
          diffs.append("两岸均要求对敏感个人信息采取更严格的保护措施，去标识化可降低合规门槛。")
      if "处罚" in combined or "罚" in combined or "责任" in combined:
          diffs.append("违法跨境传输在大陆与台湾均可能面临行政处罚及民事赔偿责任。")

      return diffs[:5]
  ```

- [ ] **Step 4: 运行现有测试确认未破坏行为**

  ```bash
  cd system/backend
  pytest tests/test_qa_rag.py -v
  ```

  Expected: existing tests still pass.

- [ ] **Step 5: 新增测试验证 `differences` 字段**

  Append to `system/backend/tests/test_qa_rag.py`:

  ```python
  def test_compare_returns_differences():
      rag = QARag()
      hits = rag.retrieve("跨境传输个人信息需要安全评估吗", top_k=5)
      result = rag._compare(hits)
      assert "differences" in result
      assert isinstance(result["differences"], list)
      # 当同时检索到大陆和台湾条文时，应生成至少一条差异要点
      if result["mainland"] and result["taiwan"]:
          assert len(result["differences"]) > 0
  ```

- [ ] **Step 6: 运行新增测试**

  ```bash
  cd system/backend
  pytest tests/test_qa_rag.py::test_compare_returns_differences -v
  ```

  Expected: PASS.

- [ ] **Step 7: Commit**

  ```bash
  git add system/backend/app/qa_rag.py system/backend/tests/test_qa_rag.py
  git commit -m "feat(qa_rag): dynamically generate cross-strait legal differences"
  ```

---

## Task 2: 前端删除“通俗解读”并合并到“检测摘要”

**Files:**
- Modify: `system/frontend/index.html:446-450` and `system/frontend/index.html:700-709`

**Interfaces:**
- Consumes: `data.plain_summary` from `/api/v1/calculate` response.
- Produces: “检测摘要”卡片展示 `plain_summary`；页面不再显示“通俗解读”卡片。

- [ ] **Step 1: 删除“通俗解读” HTML 卡片**

  Remove the following block from `system/frontend/index.html`:

  ```html
  <!-- Plain Summary -->
  <div class="card" id="summaryCard" style="display:none;">
      <h2 style="margin-bottom: 15px;">📝 通俗解读</h2>
      <div id="summaryBox" style="background: #f8f9ff; padding: 15px; border-radius: 8px; line-height: 1.7; color: #444; white-space: pre-wrap;"></div>
  </div>
  ```

- [ ] **Step 2: 修改 `renderResults()` 中的摘要展示逻辑**

  Replace the existing summary rendering block:

  ```javascript
  const summaryText = data.plain_summary || '';
  const riskSummaryEl = document.getElementById('riskSummary');
  if (riskSummaryEl && summaryText) riskSummaryEl.textContent = summaryText;
  const summaryCard = document.getElementById('summaryCard');
  const summaryBox = document.getElementById('summaryBox');
  if (summaryBox && summaryText) {
      summaryBox.textContent = summaryText;
      if (summaryCard) summaryCard.style.display = 'block';
  }
  ```

  With:

  ```javascript
  const summaryText = data.plain_summary || '';
  const riskSummaryEl = document.getElementById('riskSummary');
  if (riskSummaryEl) {
      riskSummaryEl.textContent = summaryText || '检测到敏感字段，建议根据下方详细结果进行去标识化处理后再传输。';
  }
  ```

- [ ] **Step 3: 启动前端本地验证**

  ```bash
  cd system/frontend
  npx serve -l 3001
  ```

  Open `http://localhost:3001`, upload a sample file, and confirm:
  - “通俗解读”卡片不再显示。
  - “检测摘要”中显示后端返回的摘要文本。

- [ ] **Step 4: Commit**

  ```bash
  git add system/frontend/index.html
  git commit -m "feat(frontend): merge plain summary into risk summary, remove standalone card"
  ```

---

## Task 3: 前端重命名标识符识别结果与去标识化检测

**Files:**
- Modify: `system/frontend/index.html:309-352` and `system/frontend/index.html:728-763`

**Interfaces:**
- Consumes: `data.identifiers`, `data.metrics` from `/api/v1/calculate` response.
- Produces: UI labels renamed as specified.

- [ ] **Step 1: 修改标识符识别结果表头**

  In `system/frontend/index.html`, update the table header inside `<!-- Identifier Results -->`:

  ```html
  <thead>
      <tr>
          <th>订单里的字段</th>
          <th>属于哪种信息</th>
          <th>泄露风险</th>
          <th>示例</th>
      </tr>
  </thead>
  ```

- [ ] **Step 2: 修改去标识化检测标题与指标卡片**

  Replace the `<!-- De-identification Metrics -->` block content with:

  ```html
  <div class="card">
      <h2 style="margin-bottom: 15px;">🛡️ 去标识化检测</h2>
      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px;">
          <div class="metric-card">
              <div class="metric-value" id="kValue">3</div>
              <div class="metric-label">身份混淆度</div>
              <div style="color: #888; font-size: 0.85em; margin-top: 4px;">数值越大，越难从订单组合中定位到具体买家</div>
              <div class="metric-status status-fail" id="kStatus">❌ 建议 ≥ 5</div>
          </div>
          <div class="metric-card">
              <div class="metric-value" id="lValue">2.1</div>
              <div class="metric-label">订单区分度</div>
              <div style="color: #888; font-size: 0.85em; margin-top: 4px;">数值越大，相同身份组合下的订单差异越丰富</div>
              <div class="metric-status status-pass" id="lStatus">✅ 达标</div>
          </div>
      </div>
      <div class="mt-20" style="background: #f5f5f5; padding: 15px; border-radius: 8px;">
          <strong>当前已识别的脱敏手段：</strong>
          <span id="currentMethods">掩码脱敏、手机掩码</span>
      </div>
      <div class="mt-20">
          <strong>💡 优化建议：</strong>
          <ul class="action-list" id="suggestions">
              <li>k-匿名值为3，建议将收货地址泛化至市级，移除街道和门牌号</li>
              <li>身份证号建议使用不可逆哈希处理</li>
          </ul>
      </div>
  </div>
  ```

- [ ] **Step 3: 验证本地页面**

  Reload `http://localhost:3001`, upload a file, and confirm:
  - 标识符表头为：订单里的字段 / 属于哪种信息 / 泄露风险 / 示例。
  - 去标识化指标显示“身份混淆度”和“订单区分度”，并带有白话解释。

- [ ] **Step 4: Commit**

  ```bash
  git add system/frontend/index.html
  git commit -m "feat(frontend): merchant-friendly labels for identifiers and de-identification metrics"
  ```

---

## Task 4: 前端增加法规差异要点展示

**Files:**
- Modify: `system/frontend/index.html:381-413`

**Interfaces:**
- Consumes: `data.legal_analysis.differences` from `/api/v1/calculate` response.
- Produces: “法规适用分析”卡片下方展示差异要点 bullet list。

- [ ] **Step 1: 在法规对比表下方新增差异要点区域**

  In `system/frontend/index.html`, after the closing `</table>` of the legal analysis section and before the操作建议 div, insert:

  ```html
  <div id="legalDifferences" class="mt-20" style="background: #f8f9ff; padding: 15px; border-radius: 8px; border-left: 4px solid #667eea; display: none;">
      <strong>🌏 两岸法规差异要点</strong>
      <ul id="legalDifferencesList" class="action-list" style="margin-top: 8px;"></ul>
  </div>
  ```

- [ ] **Step 2: 在 `renderResults()` 中填充差异要点**

  Add the following rendering code near the end of `renderResults()` (after the negative list section):

  ```javascript
  // Legal analysis differences
  const diffs = data.legal_analysis && data.legal_analysis.differences ? data.legal_analysis.differences : [];
  const diffCard = document.getElementById('legalDifferences');
  const diffList = document.getElementById('legalDifferencesList');
  if (diffCard && diffList) {
      if (diffs.length > 0) {
          diffList.innerHTML = diffs.map(d => `<li>${d}</li>`).join('');
          diffCard.style.display = 'block';
      } else {
          diffCard.style.display = 'none';
      }
  }
  ```

- [ ] **Step 3: 验证本地页面**

  Reload `http://localhost:3001`, upload a file, and confirm:
  - “法规适用分析”下方出现“两岸法规差异要点”区域。
  - 列表中展示 3-5 条要点。

- [ ] **Step 4: Commit**

  ```bash
  git add system/frontend/index.html
  git commit -m "feat(frontend): display cross-strait legal differences"
  ```

---

## Task 5: PDF 报告模板同步更新

**Files:**
- Modify: `system/backend/app/templates/report.html`

**Interfaces:**
- Consumes: `plain_summary`, `legal_analysis` (with `differences`), `identifiers`, `metrics` from PDF generation payload.
- Produces: PDF report with merged summary, renamed labels, and differences section.

- [ ] **Step 1: 合并/简化评估摘要**

  Replace the existing “一、评估摘要” section:

  ```html
  <h2>一、评估摘要</h2>
  <p>风险等级:<span class="badge {{ risk_level }}">{{ risk_level_text }}</span> &nbsp; 风险分:{{ "%.1f"|format(risk_score) }}/5.0</p>
  <div class="summary-box">{{ plain_summary }}</div>
  ```

  (If a separate “通俗解读” section exists in the template, remove it.)

- [ ] **Step 2: 在法规适用对比后增加差异要点**

  After the legal comparison table (`<h2>六、法规适用对比</h2>` section), add:

  ```html
  {% if legal_analysis.differences %}
  <h3>两岸法规差异要点</h3>
  <ul>
  {% for d in legal_analysis.differences %}
    <li>{{ d }}</li>
  {% endfor %}
  </ul>
  {% endif %}
  ```

- [ ] **Step 3: 重命名标识符识别结果表头**

  Update the table header in “三、标识符识别结果”:

  ```html
  <tr><th>订单里的字段</th><th>属于哪种信息</th><th>泄露风险</th><th>示例</th></tr>
  ```

- [ ] **Step 4: 重命名去标识化检测指标**

  Update the metrics table in “四、去标识化检测明细”:

  ```html
  <table>
    <tr><th>指标</th><th>当前值</th><th>合规阈值</th><th>评估</th></tr>
    <tr><td>身份混淆度（k-匿名值）</td><td>{{ metrics.k_anonymity }}</td><td>≥5</td>
        <td>{{ "✅ 达标" if metrics.k_anonymity >= 5 else "❌ 不足" }}</td></tr>
    <tr><td>订单区分度（l-多样性）</td><td>{{ "%.2f"|format(metrics.l_diversity) }}</td><td>≥2</td>
        <td>{{ "✅ 达标" if metrics.l_diversity >= 2 else "❌ 不足" }}</td></tr>
  </table>
  <p><strong>当前已识别的脱敏手段:</strong>{{ metrics.current_methods|join("、") or "无" }}</p>
  <p><strong>优化建议:</strong>{{ metrics.suggestion }}</p>
  ```

- [ ] **Step 5: 生成 PDF 验证**

  ```bash
  cd system/backend
  # 运行 PDF 测试
  pytest tests/test_pdf_report.py -v
  ```

  Expected: tests pass and generated PDF reflects the new labels and differences section.

- [ ] **Step 6: Commit**

  ```bash
  git add system/backend/app/templates/report.html
  git commit -m "feat(report): sync merchant-friendly labels and legal differences"
  ```

---

## Self-Review

### Spec Coverage

| 需求 | 对应任务 |
|---|---|
| 删除/合并“通俗解读” | Task 2 |
| 后端动态生成两岸法规差异要点 | Task 1 |
| 前端展示法规差异要点 | Task 4 |
| 标识符识别结果表头重命名 | Task 3, Task 5 |
| 去标识化检测指标重命名及白话解释 | Task 3, Task 5 |
| PDF 报告同步 | Task 5 |

### Placeholder Scan

- 无 TBD/TODO。
- 所有步骤包含实际代码或命令。
- 无 “similar to Task N” 描述。

### Type Consistency

- `_compare()` 返回结构在 Task 1 中定义为 `Dict[str, Any]`，包含 `mainland`、`taiwan`、`differences`。
- Task 4 中使用 `data.legal_analysis.differences` 读取，与返回结构一致。
- Task 5 中使用 `legal_analysis.differences` 渲染，与返回结构一致。

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-08-06-merchant-friendly-ui.md`.

Two execution options:

1. **Subagent-Driven (recommended)** - Dispatch a fresh subagent per task, review between tasks, fast iteration.
2. **Inline Execution** - Execute tasks in this session using `superpowers:executing-plans`, batch execution with checkpoints.

Which approach would you prefer?
