---
name: amazon-procurement
description: "采购与资金规划：按库存、在途、日均销量、生产+物流交期与 MOQ 计算每个 SKU 的建议采购量、下单日、最晚下单日与采购金额，排月度付款计划（定金/尾款账期），在现金预算约束下按优先级分配并识别资金缺口。Use when the user uploads 采购/库存/销量数据 or asks 采购计划 / 采购资金 / 什么时候下单 / 下多少 / 备货资金 / 付款计划. Upload-and-analyze."
---

# 采购与资金规划（amazon-procurement）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：什么时候下单、下多少、每月要备多少现金、资金够不够。
- **自动化程度：上传分析**。只输出采购与资金计划；不下采购单、不付款。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传 SKU 库存、在途、近 30 天销量、采购单价、MOQ、交期、账期，问“采购怎么排 / 每月要多少资金 / 哪些要立即下单”。
- `amazon-replenishment` 给出补货数量后，用本技能排“下单日 + MOQ 取整 + 付款账期 + 现金预算”。

## 2. 输入

一行 = 一个 SKU：`sku`、`product_name`、`supplier`、`cogs`（采购单价）、`moq`、`carton_qty`（整箱数，默认 1）、`lead_time_days`（生产天数，默认 30）、`shipping_days`（物流天数，默认 25）、`freight`（单件头程）、`fba_available`（现有库存）、`in_transit`（在途）、`units_30`（近 30 天销量）或 `daily_sales`、`target_days_cover`（目标覆盖天数，默认 45）、`deposit_rate`（定金比例，默认 30%）、`payment_terms_days`（尾款账期天数，默认 0）。CLI：`--today 2026-12-17`、`--cash-budget 100000`（可用现金）、`--prep-days 15`（下单前准备天数）、`--inspect`。模板见 `templates/procurement_template.csv`，公式见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：`daily_sales` 是否含促销/断货影响；采购单价是否含税；交期是生产天数还是总天数。
2. **识别字段**：
   ```bash
   python3 scripts/procurement.py --input procurement.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/procurement.py --input procurement.csv --outdir <out> --today 2026-12-17 --cash-budget 100000
   ```
4. **读结果**：`procurement.json` 的 `summary`（`p0_orders`、`total_order_amount`、`cash_gap`）与 `orders`、`cash_plan`。
5. **给结论**：按 `templates/report_template.md` 写采购资金计划；需老板拍板下单与付款节奏。
6. **交接**：补货量口径来自 `amazon-replenishment`；库存健康来自 `amazon-fba-health`；资金不足时优先保障 P0 SKU。

## 4. 公式

```
总交期 = 生产天数 + 物流天数
库存覆盖天数 = (现有库存 + 在途) ÷ 日均销量
最晚下单日 = 今天 + 库存覆盖天数 − 总交期
建议下单日 = 最晚下单日 − prep_days（≤今天 → 立即下单）
目标库存 = 日均销量 × (总交期 + target_days_cover)
采购缺口 = max(0, 目标库存 − (现有库存 + 在途))
建议采购量 = ceil(缺口 ÷ 整箱数) × 整箱数，且 ≥ MOQ
采购金额 = 采购量 × cogs；到岸成本 = 采购量 × (cogs + freight)
定金 = 金额 × deposit_rate（下单月支付）
尾款 = 金额 × (1 − deposit_rate)（下单日 + 账期天数 所在月支付）
```

## 5. 老板视角输出

- 一句话结论：立即下单几个 SKU、本月采购金额多少、资金缺口多少。
- 采购计划表（SKU / 下单日 / 最晚下单日 / 采购量 / 金额 / 优先级）。
- 月度资金计划（每月定金 + 尾款）。
- 资金缺口与优先级（预算不够时谁先谁后）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `procurement.xlsx` | 01-采购计划、02-月度资金计划、03-资金缺口与优先级、04-供应商与交期、05-说明 |
| `procurement.json` | 机器可读结果 |
| `procurement.md` | 老板简报草稿 |

## 7. 常见坑

- 库存只算可售不算在途：会重复下单。
- 交期只算生产不算物流：下单太晚断货。
- 忘记 MOQ/整箱：采购量落不了单。
- 现金流只看本月采购金额，不看定金/尾款跨月分布。
- 日均销量受断货影响偏低：补货量不足。

## 参考

- `references/sop.md`：字段、公式、付款、优先级。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/procurement_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
