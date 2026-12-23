---
name: amazon-competitor-analysis
description: "分析竞品 ASIN 集合（或竞品数据表）：价格带、评分/评论门槛、月销份额、Top3 集中度、A+/视频/优惠券覆盖、属性/卖点对比，识别差异化机会与基础项缺口，输出 Excel 竞品矩阵+Markdown 老板简报。Use when the user uploads 竞品数据/竞品ASIN or asks 竞品分析 / 竞品调研 / 对标 / 差异化 / 竞品对比. Upload-and-analyze."
---

# 竞品深度分析（amazon-competitor-analysis）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 竞品/关键词排名导出、卖家精灵/Helium 10/Keepa 导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给“价格带、门槛、Top3 靠什么赢、我们能打什么差异”，再给矩阵。
- **自动化程度：上传分析**。只分析上传的竞品表；不自动抓竞品页面、不改 Listing。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传竞品表/竞品 ASIN 列表，问“竞品怎么样 / 我们和竞品差在哪 / 怎么差异化 / 定价多少合适”。
- Listing 文案、定价、广告卖点、新品立项前，需要竞品对标。
- 定期（每月）竞品复盘。

## 2. 输入

一行一个 ASIN；自有产品用 `is_own=1` 或 `--own-asin` 标记。模板见 `templates/competitor_input_template.csv`，字段与规则见 `references/sop.md`。

建议字段：asin、brand、title、price、rating、reviews、monthly_sales、material、size、color、features、images、video、a_plus、coupon、best_seller、amazon_choice、variations。

## 3. 工作流

1. **确认口径**：竞品是否同规格/同尺寸、销量是哪个工具的估算、数据日期；自有行是否已标 `is_own=1`。
2. **识别字段**：
   ```bash
   python3 scripts/competitor_matrix.py --input <competitors.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/competitor_matrix.py --input <competitors.csv> --outdir <out> --own-asin B0XXXX
   ```
4. **读结果**：看 `02-价格带`、`03-评论与销量门槛`、`04-属性卖点对比`、`05-差异化机会`。
5. **复核属性**：features 列是手工/工具整理，结论要保守；Top3 的机会点要确认供应链能否支持。
6. **输出**：按 `templates/report_template.md` 写老板简报；把机会点交给 `amazon-listing-writer` / `amazon-listing-audit`。

## 4. 判断规则

- 价格指数 = 自有售价 ÷ 竞品中位价 − 1：≤−10% 有优势；±10% 持平；>+10% 偏高。
- Top3 = 月销量最高的 3 个竞品；Top3 份额 = Top3 月销 ÷ 竞品月销合计。
- 机会 = Top3 覆盖 ≥2 且自有没有；基础项缺口 = ≥一半竞品有且自有没有。
- 内容覆盖：A+、视频、优惠券、Best Seller、Amazon's Choice、图片≥7、多变体。

## 5. 老板视角输出

- 一句话：竞品数量、价格中位、自有价格位置、Top3 份额、机会点数量。
- 价格带、评论/销量门槛、Top3 竞品速览。
- 差异化机会与基础项缺口（带覆盖数）。
- 建议：Listing/图片/广告卖点、是否需要补评论/A+/变体、定价区间。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `competitor_analysis.xlsx` | 01-竞品对比矩阵、02-价格带、03-评论与销量门槛、04-属性卖点对比、05-差异化机会、06-说明 |
| `competitor_analysis.json` | 机器可读结果 |
| `competitor_analysis_report.md` | 老板简报草稿 |

## 7. 常见坑

- 竞品销量是估算口径，不同工具差异大；写清来源。
- 不同规格/尺寸混在一起比价。
- 只看价格不看评论门槛。
- features 列为空时强行下属性结论。
- 自有数据缺失还算价格指数/评论差。
- 把一次快照当长期结论；建议每月更新。

## 参考

- `references/sop.md`：计算口径、属性判断、老板输出、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/competitor_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
