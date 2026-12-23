---
name: amazon-product-assessment
description: "对候选产品做立项评估：市场/竞争/利润/运营/风险五维评分（0-100），同步测算单品经济模型（广告前利润、盈亏平衡ACOS、目标利润）、首批投入与回本周期，输出立项/观察/放弃决策表。Use when the user uploads 候选产品成本与市场数据 or asks 立项评估 / 要不要做这个产品 / 能不能立项 / 新品立项. Upload-and-analyze."
---

# 产品立项评估（amazon-product-assessment）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：每个候选品“立项 / 观察 / 放弃”，附利润与首批投入。
- **自动化程度：上传分析**。只分析上传数据；不下采购单、不投放。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 选品初筛（`amazon-product-opportunity`）后，对 A/B 级候选品做立项决策。
- 用户上传候选品的售价、成本、市场数据，问“这几个品能不能做 / 立项评估”。

## 2. 输入

一行 = 一个候选品。字段分五组（缺组记默认分并提示）：

| 组 | 字段 |
|---|---|
| 基本 | `candidate`、`price`、`cogs`（必填） |
| 利润 | `freight`、`packaging`、`fba_fee`、`referral_rate`、`return_rate`、`target_acos`、`cvr`、`target_margin` |
| 市场 | `search_volume`、`growth_rate` |
| 竞争 | `cr3`、`reviews_avg`、`rating_avg` |
| 运营/风险 | `target_monthly_units`、`moq`、`lead_time_days`、`launch_cost`、`ad_budget_first_month`、`ip_risk`、`compliance_risk`、`diff_score` |

模板见 `templates/assessment_input_template.csv`，别名与公式见 `references/sop.md`。

## 3. 工作流

1. **确认成本口径**：币种统一；FBA 费、佣金率是否按类目；`ip_risk/compliance_risk` 填 低/中/高，`diff_score` 1–5。
2. **识别字段**：
   ```bash
   python3 scripts/product_assessment.py --input <candidates.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/product_assessment.py --input <candidates.csv> --outdir <out> --min-score 60
   ```
4. **读结果**：`product_assessment.json` 的 `summary.decisions` 与每个候选的 `decision`、`total_score`、`target_profit`。
5. **给结论**：按 `templates/report_template.md` 写立项决策表；需要老板拍板首批采购金额。
6. **交接**：立项 → `amazon-profit-calculator` 复核 → `amazon-keyword-research` / `amazon-listing-writer` / `amazon-ads-architecture`。

## 4. 评分与决策

五维加权：市场 25% · 竞争 15% · 利润 30% · 运营 15% · 风险 15%（细则见 `references/sop.md`）。

| 情况 | 决策 |
|---|---|
| 总分 ≥ `--min-score`（默认 60）且 广告前利润 > 0 且 目标利润 > 0 | **立项** |
| 总分 ≥ `--min-score` 但 目标利润 ≤ 0 | **观察（利润不达标）** |
| 总分 50–`--min-score` | **观察** |
| 总分 < 50 或 广告前利润 ≤ 0 | **放弃** |

## 5. 老板视角输出

- 一句话结论：几个立项 / 观察 / 放弃。
- 五维评分表。
- 单品经济模型表：售价、广告前利润、盈亏平衡 ACOS、目标 ACOS、目标单件利润、最高 CPC。
- 首批投入与回本：首批数量、首批金额、月利润预估、回本月数。
- 待拍板事项。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `product_assessment.xlsx` | 01-立项决策总览、02-五维评分、03-单品经济模型、04-首批投入与回本、05-口径说明 |
| `product_assessment.json` | 机器可读结果 |
| `product_assessment.md` | 老板简报草稿 |

## 7. 常见坑

- 用“广告前利润率”当净利率（没扣广告与管理费）。
- 首批投入漏算头程/拍摄/认证/首月广告。
- 风险项填得太乐观：IP、合规（认证/专利）一票否决项要保守。
- 回本月数是用“目标利润”算的：达不到目标 ACOS 时回本会更慢。

## 参考

- `references/sop.md`：字段、公式、评分、决策。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/assessment_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
