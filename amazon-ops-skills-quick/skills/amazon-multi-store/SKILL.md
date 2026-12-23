---
name: amazon-multi-store
description: "多店铺多产品经营分析：按店铺/产品/类目汇总销售、利润、利润率、ACOS、TACOS 等 KPI，做产品四象限（销售额×利润率）与集中度风险评估，输出加码/优化/测试/淘汰的资源分配建议。Use when the user uploads 多店铺/多产品经营数据 or asks 多店铺分析 / 多产品分析 / 产品矩阵 / 哪个店赚钱 / 资源怎么分配 / 经营决策看板. Upload-and-analyze."
---

# 多店铺多产品分析（amazon-multi-store）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪个店/哪个产品最赚钱、哪些该加码、哪些该淘汰、风险在哪。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价/改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传多店铺/多站点/多产品的经营汇总表（销售额、利润、广告、库存），问“整体怎么分配资源 / 哪个店最赚钱 / 哪些产品该淘汰”。
- 月度/季度经营会；多站点老板决策看板。

## 2. 输入

一行 = 店铺 × 产品（期间汇总）。字段：`store`（或 `marketplace`/`site`）、`asin`/`sku`、`product_name`、`category`、`sales`、`orders`、`units`、`sessions`、`ad_spend`、`ad_sales`、`profit`、`inventory`（可选）、`price`、`currency`（可选）、`growth_rate`（可选）。模板见 `templates/multi_store_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：所有金额是否已换算成同一币种（`currency` 列出现多币种会警告）；利润是净利还是毛利。
2. **识别字段**：
   ```bash
   python3 scripts/multi_store.py --input multi.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/multi_store.py --input multi.csv --outdir <out>
   ```
4. **读结果**：`multi_store.json` 的 `summary`（`quadrant_counts`、`top_store`、`top_product`、`top_action`）与 `products`。
5. **给结论**：按 `templates/report_template.md` 写经营决策看板。
6. **交接**：明星产品 → `amazon-replenishment` / `amazon-ads-architecture`；低利走量 → `amazon-pricing-strategy` / `amazon-profit-calculator`；淘汰产品 → `amazon-excess-inventory`。

## 4. 四象限与建议

以“销售额中位数”与“利润率中位数”把产品分成四象限：

| 销售额 | 利润率 | 象限 | 建议 |
|---|---|---|---|
| 高 | 高 | 明星（加码） | 加预算/备货/扩词，重点保护 |
| 高 | 低 | 走量（优化） | 降本、提价、控广告，向利润要空间 |
| 低 | 高 | 利基（测试放大） | 小步放量测试，看能否扩到高销 |
| 低 | 低 | 淘汰/观察 | 停止投入，清库存或下架 |

集中度：单一产品/店铺销售额占比 >50% 标记高风险；>70% 极高风险。

## 5. 老板视角输出

- 一句话结论：总销售额/利润/利润率、最赚钱的店与产品、最该做的一件事。
- 店铺对比表。
- 产品四象限表与资源分配建议。
- 类目汇总与集中度风险。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `multi_store.xlsx` | 01-经营总览、02-店铺对比、03-产品四象限、04-类目汇总、05-资源分配建议、06-说明 |
| `multi_store.json` | 机器可读结果 |
| `multi_store.md` | 老板简报草稿 |

## 7. 常见坑

- 多币种直接相加：先换算或按站点拆开。
- 利润口径不一致（毛利 vs 净利；是否扣广告/仓储）。
- 只按销售额排名：高销低利产品可能是“赔钱赚吆喝”。
- 集中度过高：一个产品/店铺出问题全盘受影响。

## 参考

- `references/sop.md`：指标、象限、集中度、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/multi_store_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
