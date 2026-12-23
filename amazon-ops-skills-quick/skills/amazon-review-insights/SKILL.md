---
name: amazon-review-insights
description: "分析亚马逊 Review/评论/退货导出，提取好评卖点、差评痛点、退货原因和高频词，输出 VOC 洞察 Excel+Markdown 老板简报（含产品改良、Listing、图片、广告关键词建议）。Use when the user uploads 评论/评价/退货导出 or asks 评论分析 / Review 分析 / VOC / 用户痛点 / 差评分析 / 好评卖点. Upload-and-analyze."
---

# Review 评论分析（amazon-review-insights）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 的评论管理导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给“最该解决的 1 个痛点、最该放大的 1 个卖点、涉及多少钱”，再给原话证据。
- **自动化程度：上传分析**。只分析上传的评论/退货文件；不自动抓评论、不回复、不修改 Listing。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传评论导出、退货表，问“用户痛点是什么 / 差评为什么 / 好评卖点 / VOC / 怎么改 Listing / 图片怎么做”。
- Listing 文案、Listing 诊断、产品改良、广告关键词之前，需要用户洞察。
- 新品上市前看竞品评论（把竞品评论导出后同样处理）。

## 2. 输入

- 评论文件：`.xlsx` / `.csv`，字段：ASIN、SKU、星级、标题、正文、日期、Verified、变体、有用数（可选）。模板见 `templates/review_input_template.csv`。
- 可选：退货文件（`--returns`）：ASIN、SKU、退货原因、数量、退款金额、日期。
- `--inspect` 可查看列名识别结果。

## 3. 工作流

1. **确认口径**：评论来自本店还是竞品、哪个站点/语言、时间范围、是不是单个 ASIN；样本量多少。
2. **识别字段**：
   ```bash
   python3 scripts/review_insights.py --input <reviews.csv> --returns <returns.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/review_insights.py --input <reviews.csv> --returns <returns.csv> --outdir <out>
   ```
4. **读结果**：看 `02-星级分布`、`03-差评痛点TOP`、`04-好评卖点TOP`、`05-退货原因`、`06-差评高频词`；抽查 `07-原始评论` 的原话，确认主题不是误判。
5. **出老板简报**：按 `templates/report_template.md`，给出四类建议（产品/供应链、Listing/图片、广告关键词、售后）。
6. **交接**：把好评卖点词交给 `amazon-listing-writer` / `amazon-keyword-research`；把差评痛点交给 `amazon-listing-audit`。

## 4. 判断规则

- 好评 = 4–5 星；差评 = 1–2 星；3 星单独列中评。
- 主题提及数 + 占该分段比例 + 平均星级 + 原话，四项一起看。
- 退货原因按退款金额排序；区分产品/物流/买家原因。
- 样本量 <30 条时，只做“观察”，不要下结构性结论。

## 5. 老板视角输出

- 一句话结论：平均星级、差评率、Top 1 痛点、Top 1 卖点。
- 差评痛点 Top 3、好评卖点 Top 3（带原话）。
- 退货原因 Top 3（带退款占比）。
- 4 条建议动作，按影响排序；标注“建议 / 需确认”。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `review_insights.xlsx` | 01-总览、02-星级分布、03-差评痛点TOP、04-好评卖点TOP、05-退货原因、06-差评高频词、07-原始评论 |
| `review_insights.json` | 机器可读结果（供 Listing / 广告技能读取） |
| `review_insights_report.md` | 老板简报草稿 |

## 7. 常见坑

- 只看星级不看原话；4 星里也有缺点，1 星可能只是物流。
- 把 “Changed mind” 当产品问题。
- 主题词典不覆盖新品类/新语言，需要补充。
- 小样本当结构性问题。
- 把竞品评论和本店评论混在一起算平均星级。

## 参考

- `references/sop.md`：分段、主题词典、统计逻辑、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/review_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例评论/退货、预期结果、`python3 tests/run_test.py`。
