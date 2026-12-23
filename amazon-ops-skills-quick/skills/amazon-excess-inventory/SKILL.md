---
name: amazon-excess-inventory
description: "滞销库存处理：按可售天数/库龄/动销识别滞销与冗余库存，计算资金占用与持有成本，对比「继续卖 / 降价促销 / 批量清货 / 移除弃置」的回收净额，给出推荐方案、预计回收金额与处理时间表。Use when the user uploads 库存与滞销数据 or asks 滞销 / 清库存 / 冗余库存 / 清货 / 移除 / 库龄处理. Upload-and-analyze."
---

# 滞销库存处理（amazon-excess-inventory）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪些库存压了钱、怎么清最划算、能回收多少、什么时候清完。
- **自动化程度：上传分析**。只输出清货方案；不创建移除单/促销/改价。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传库存表（可售、库龄、近 30 天销量、成本、售价），问“哪些是滞销 / 怎么清 / 能回收多少钱”。
- `amazon-fba-health` 标出“积压/滞销/库龄风险”后，用本技能做方案对比；大促后清尾货。

## 2. 输入

一行 = 一个 SKU：`sku`、`asin`、`product_name`、`fba_available`、`cogs`、`price`、`units_30`（近 30 天销量）、`days_since_last_sale`、`aged_181_270`、`aged_271_365`、`aged_365_plus`、`storage_fee_monthly`（单件月仓储费，可选）、`removal_fee_per_unit`（默认 1.0）。CLI：`--slow-days 120`（可售天数超此判滞销）、`--clearance-discount 0.25`、`--clearance-lift 2.5`、`--liquidation-rate 0.20`、`--capital-cost-rate 0.01`、`--inspect`。模板见 `templates/excess_template.csv`，公式见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：`fba_available` 是否含在途；`units_30` 是否受断货影响；库龄分段。
2. **识别字段**：
   ```bash
   python3 scripts/excess_inventory.py --input excess.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/excess_inventory.py --input excess.csv --outdir <out>
   ```
4. **读结果**：`excess_inventory.json` 的 `summary`（滞销 SKU 数、资金占用、预计回收、库龄费）与 `skus`（`options`、`recommended`）。
5. **给结论**：按 `templates/report_template.md` 写清货方案；需老板拍板降价/移除/清货。
6. **交接**：降价定价 → `amazon-pricing-strategy`；促销 → `amazon-promotion-calc`；补货控制 → `amazon-replenishment`。

## 4. 判定与方案

滞销判定（任一满足）：可售天数 = 库存 ÷ 日均销量 > `--slow-days`（默认 120）；或近 30 天销量 = 0；或 `days_since_last_sale` > 60；或 365+ 库龄 > 0 且动销慢。

四个方案（比较“净回收”，cogs 为沉没成本不计，但资金占用单独展示）：

| 方案 | 净回收 |
|---|---|
| 继续原价卖 | 库存 × 售价 × (1 − 佣金率) − 清完所需月数 × 月持有成本（月数 = 库存 ÷ 月销量） |
| 降价促销 | 库存 × 促销价 × (1 − 佣金率) − 清完月数 × 月持有成本（月销量 × 增量倍数） |
| 批量清货 | 库存 × 售价 × `--liquidation-rate` |
| 移除/弃置 | −库存 × 移除费 |

推荐 = 净回收最高的方案。月持有成本 = 库存 × 仓储费 + 资金占用 × 资金成本率（月）。

## 5. 老板视角输出

- 一句话结论：滞销 SKU 数、压了多少资金、最优先处理谁、预计回收多少。
- 滞销判定表（库存 / 库龄 / 动销 / 资金占用 / 月持有成本）。
- 方案对比表与推荐动作（含预计回收、清完时间）。
- 处理时间表（P0 先清 365+/271+）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `excess_inventory.xlsx` | 01-滞销判定、02-处理方案对比、03-推荐动作与时间表、04-说明 |
| `excess_inventory.json` | 机器可读结果 |
| `excess_inventory.md` | 老板简报草稿 |

## 7. 常见坑

- 忽略持有成本：滞销多放一个月就多扣一个月仓储 + 资金成本。
- 降价促销的增量假设过于乐观：用历史活动倍数。
- 有 365+ 库龄的 SKU 优先处理：仓储费最高、还有移除费上浮。
- 清货价可能低于回收成本：不要盲目降价。

## 参考

- `references/sop.md`：判定、方案公式、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/excess_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
