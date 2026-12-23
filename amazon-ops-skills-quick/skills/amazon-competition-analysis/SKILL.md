---
name: amazon-competition-analysis
description: "分析类目竞争格局：CR3/CR5/HHI、品牌份额、价格带竞争、评论与评分门槛、新进入者表现，输出竞争难度评分（0-100）与进入建议（蓝海机会/中度竞争/竞争激烈/红海）。Use when the user uploads 竞品/类目 ASIN 数据 or asks 竞争分析 / 市场竞争 / 竞争格局 / 红海还是蓝海 / 好不好进. Upload-and-analyze."
---

# 市场竞争分析（amazon-competition-analysis）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：竞争有多激烈、门槛在哪、值不值得进。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价、不投放。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传类目 Top ASIN / 竞品表，问“这个类目竞争激不激烈 / 是红海还是蓝海 / 进入门槛多高”。
- `amazon-market-size` 判断市场够大之后，接本技能看竞争门槛。

## 2. 输入

一行 = 一个 ASIN：`asin`、`brand`、`price`、`monthly_sales` 或 `monthly_revenue`、`reviews`、`rating`、`launch_date`（可选，算新进入者）、`bsr`（可选）。模板见 `templates/competition_input_template.csv`，字段别名见 `references/sop.md`。

必需：`brand`、`price`，以及 `monthly_sales` 或 `monthly_revenue` 之一。

## 3. 工作流

1. **确认口径**：数据是否按销量排序的 Top100/Top50（样本偏向头部，结论写清）；币种是否统一。
2. **识别字段**：
   ```bash
   python3 scripts/competition_analysis.py --input <comp.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/competition_analysis.py --input <comp.csv> --outdir <out> --new-months 12 --as-of 2026-12-17
   ```
4. **读结果**：`competition_analysis.json` 的 `summary`：CR3、HHI、评论门槛、`competition_score`、`verdict`。
5. **给结论**：按 `templates/report_template.md` 写老板简报。
6. **交接**：值得进入 → `amazon-product-opportunity` / `amazon-differentiation`；毛利待算 → `amazon-profit-calculator`。

## 4. 评分规则

`competition_score` 0–100（越高越难进 / 竞争越激烈）：

```
集中度 25%   = min(100, sqrt(HHI) / 100)
评论门槛 25% = min(100, log10(1 + Top10 评论中位数) × 25)
评分门槛 15% = clamp((Top10 平均评分 − 3.8) / 1.2 × 100)
价格竞争 15% = min(100, 价格变异系数 × 200)
新进入者 20% = 100 − 新品销售额占比 × 100     # 新品越多越好进
```

| 分数 | 判断 | 建议 |
|---|---|---|
| < 40 | 蓝海机会 | 可进入，尽快占位 |
| 40–60 | 中度竞争 | 可进入，需明确差异化 |
| 60–75 | 竞争激烈 | 谨慎：要有价格/卖点优势 |
| > 75 | 红海 / 头部壁垒高 | 不建议正面进入，除非细分切入 |

## 5. 老板视角输出

- 一句话结论：竞争难度分 + 判断。
- 竞争格局：CR3、CR5、HHI、第一大品牌份额。
- 门槛：Top10 评论中位数、Top10 平均评分。
- 价格竞争：价格带、变异系数、最低价集中度。
- 进入建议（附依据）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `competition_analysis.xlsx` | 01-竞争总览、02-品牌份额、03-价格带竞争、04-新进入者、05-进入评分与建议、06-说明 |
| `competition_analysis.json` | 机器可读结果 |
| `competition_analysis.md` | 老板简报草稿 |

## 7. 常见坑

- 样本只有 Top20 会低估竞争；尽量用 Top50–100。
- 评论数没取中位数而被个别爆款拉高。
- 只看集中度不看评论门槛：HHI 不高但每个竞品都有几千评论，新品也难。
- 把“价格低”当竞争优势，忽略利润（接 `amazon-profit-calculator`）。

## 参考

- `references/sop.md`：公式、评分、判断、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/competition_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
