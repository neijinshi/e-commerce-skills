---
name: amazon-product-opportunity
description: "对候选产品/关键词做选品机会评分：需求(30%)、竞争(25%)、利润(20%)、趋势(15%)、差异化空间(10%)五维打分，输出 A/B/C/D 分级排行、优劣势理由与下一步验证动作。Use when the user uploads 候选品/关键词/类目数据 or asks 选品 / 选品机会 / 选什么品 / 哪个机会大 / 机会挖掘. Upload-and-analyze."
---

# 选品机会挖掘（amazon-product-opportunity）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：最值得看的 3 个机会 + 为什么 + 下一步验证什么。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不下单、不投放。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传一批候选产品 / 机会关键词（含搜索量、竞争度、价格、成本等），问“哪个机会大 / 选品 / 帮我排个序”。
- 选品会前做初筛；初筛后接 `amazon-product-assessment` 做立项评估。

## 2. 输入

一行 = 一个候选品/机会词。可用字段（越多越准）：`candidate`（候选名）、`search_volume`、`monthly_sales`、`price`、`cogs`、`reviews_avg`、`rating_avg`、`competition`（竞争度 0–100）、`cpc`、`growth_rate`。模板见 `templates/opportunity_input_template.csv`，别名见 `references/sop.md`。

必需：`candidate`（或 product_name / keyword），其余缺失维度记 50 分并提示。

## 3. 工作流

1. **确认口径**：搜索量/竞争度来自哪个工具（卖家精灵 / Helium 10 / 领星）；是否同一站点、同一币种。
2. **识别字段**：
   ```bash
   python3 scripts/product_opportunity.py --input <opp.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/product_opportunity.py --input <opp.csv> --outdir <out> --top 20
   ```
4. **读结果**：`product_opportunity.json` 的 `summary.top3` 与每个候选的 `tier`、`strengths`、`weaknesses`。
5. **给结论**：按 `templates/report_template.md` 写老板简报；A 级给“下一步验证动作”。
6. **交接**：A/B 级 → `amazon-product-assessment`（立项评估）→ `amazon-profit-calculator`。

## 4. 评分规则

| 维度 | 权重 | 计算 |
|---|---|---|
| 需求 | 30% | 搜索量（无则月销）的百分位排名 |
| 竞争 | 25% | 竞争度反向排名；无竞争度时用评论数反向推算 |
| 利润 | 20% | 有 cogs：毛利率 `(price−cogs)/price`；否则用 `price/cpc` 覆盖倍数；否则价格百分位 |
| 趋势 | 15% | `50 + 增长率×250`（±20% → 100/0）；缺失记 50 |
| 差异化空间 | 10% | 评分越低、评论越少分数越高 |

分级：≥75 **A 级（优先验证）**；60–75 **B 级（值得跟进）**；45–60 **C 级（观察）**；<45 **D 级（放弃）**。

## 5. 老板视角输出

- 一句话结论：最值得看的 3 个机会。
- 机会排行表：候选 / 总分 / 分级 / 需求 / 竞争 / 利润 / 趋势 / 差异化。
- A 级机会详情：优势、短板、下一步验证动作（打样/询价/小批量测款）。
- 放弃清单：为什么放弃（一句话）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `product_opportunity.xlsx` | 01-机会排行、02-五维评分明细、03-分级说明与动作 |
| `product_opportunity.json` | 机器可读结果 |
| `product_opportunity.md` | 老板简报草稿 |

## 7. 常见坑

- 搜索量高但竞争度也高：不要只看需求分。
- 缺成本时利润分只是“价格/CPC 代理”，不能替代 `amazon-product-calculator` 的利润测算。
- 候选品太少时百分位排名失真：候选 <5 个时仅作参考，并用绝对值判断。
- 工具来源不同（搜索量口径、竞争度算法）不可直接横向比较。

## 参考

- `references/sop.md`：字段、公式、分级、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/opportunity_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
