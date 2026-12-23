---
name: amazon-market-size
description: "分析类目市场容量：月销售额/销量规模、均价与价格带分布、品牌集中度（CR3/CR5/HHI）、新品占比与增长趋势，判断市场大小、集中度与是否值得进入。Use when the user uploads 类目/竞品 ASIN 数据 or asks 市场容量 / 市场调研 / 市场规模 / 这个类目多大 / 值不值得做. Upload-and-analyze."
---

# 市场容量分析（amazon-market-size）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：市场多大、钱集中在哪、值不值得进。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价、不投放。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传类目 Top ASIN 数据（卖家精灵 / Helium 10 / 领星竞品导出 / 前台采集），问“这个类目市场多大 / 值不值得进 / 市场容量分析”。
- 选品立项前，先看市场容量与集中度。

## 2. 输入

一行 = 一个 ASIN，建议字段：`asin`、`brand`、`price`、`monthly_sales`（月销量）、`monthly_revenue`（月销售额，可选，缺失时用 售价×销量）、`prev_month_revenue` 或 `prev_month_sales`（可选，算增长）、`rating`、`reviews`、`launch_date`（可选，算新品占比）。模板见 `templates/market_input_template.csv`，字段别名见 `references/sop.md`。

必需：`price`，以及 `monthly_sales` 或 `monthly_revenue` 之一。

## 3. 工作流

1. **确认口径**：搜索量/销量是第三方估算；币种是否统一；`--new-months` 定义新品。
2. **识别字段**：
   ```bash
   python3 scripts/market_size.py --input <market.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/market_size.py --input <market.csv> --outdir <out> --as-of 2026-12-17
   ```
   可选：`--bands 0,15,25,35,50,75`（价格带边界）、`--new-months 12`。
4. **读结果**：看 `market_size.json` 的 `summary`：市场规模档位、集中度、增长、新品占比、判断。
5. **给结论**：按 `templates/report_template.md` 写老板简报；说明数据来源与假设。
6. **交接**：市场值得进 → 接 `amazon-competition-analysis`（竞争门槛）→ `amazon-product-opportunity` / `amazon-product-assessment`。

## 4. 判断规则

| 指标 | 分档 |
|---|---|
| 月销售额 | <5 万 小市场；5–20 万 中等；20–100 万 大市场；≥100 万 超大市场 |
| HHI（品牌份额平方和） | <1500 分散；1500–2500 中度集中；>2500 高度集中 |
| 月增长 | >15% 快速增长；5–15% 稳步增长；−5–5% 平稳；<−5% 萎缩 |
| 新品占比（12 个月内上架） | ≥15% 新品有机会；5–15% 一般；<5% 格局固化 |

- **值得进入**：大/超大市场 + 增长不萎缩 + 非高度集中（或新品占比 ≥15%）。
- **谨慎进入**：小市场；或高度集中且新品占比 <5%。
- **需细分切入**：市场大但高度集中 → 建议只打细分价格带/细分人群。

## 5. 老板视角输出

- 一句话结论：市场多大（月销售额/销量）、集中度、增长、是否值得进。
- 核心指标表：月销售额、月销量、均价、品牌数、CR3、HHI、新品占比、增长。
- 价格带表：哪个价格带钱最多。
- 品牌份额 Top10。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `market_size.xlsx` | 01-市场总览、02-价格带分布、03-品牌份额、04-ASIN明细、05-口径与说明 |
| `market_size.json` | 机器可读结果（summary / price_bands / brands / rows） |
| `market_size.md` | 老板简报草稿 |

## 7. 常见坑

- 把第三方估算销量当真实销量；说明来源与误差。
- 把不同站点/币种放一张表相加。
- 只看市场规模不看集中度：大市场但高度集中，新品很难切。
- 价格带边界拍脑袋：按类目实际价格分布调整 `--bands`。
- 只算一个月的收入；用 `prev_month_*` 看趋势。

## 参考

- `references/sop.md`：字段、公式、分档、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/market_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
