---
name: amazon-deal-planning
description: "大促运营策划：按大促日期倒排 T-30 到 T+3 作战时间表，逐 SKU 测算大促备货量/缺口/最晚下单日、活动价盈亏与利润变化、预热与活动期广告预算出价策略、风险清单与监控指标。Use when the user uploads 大促/秒杀 SKU 方案 or asks 大促策划 / 大促作战计划 / Prime Day / 黑五网一 / 活动准备清单 / 备货够不够. Upload-and-analyze."
---

# 大促运营策划（amazon-deal-planning）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：大促前 30 天每天做什么、备多少货、活动赚不赚、广告投多少、风险在哪。
- **自动化程度：上传分析**。只输出作战计划；不报名活动、不改价、不下采购单。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- Prime Day / 黑五 / 网一 / 圣诞等大促前 2–6 周，用户提供参与大促的 SKU 与活动信息，问“大促怎么准备 / 备多少货 / 广告怎么投”。
- 单个 SKU 的折扣盈亏精细测算可先用 `amazon-promotion-calc`；本技能是“多 SKU + 时间倒排 + 备货 + 广告”的作战计划。

## 2. 输入

一行 = 一个 SKU：`sku`、`product_name`、`price`、`cogs`、`freight`、`packaging`、`fba_fee`、`referral_rate`、`baseline_daily_units`、`deal_price`（或 `discount_rate`）、`deal_type`（秒杀 LD / 大促 Deal / Prime专享 / Coupon）、`deal_days`（默认 2）、`deal_fee`、`ad_budget_pre`、`ad_budget_deal`、`inventory_available`、`lead_time_days`、`unit_lift`（可选，默认按活动类型）、`target_acos`。模板见 `templates/deal_plan_template.csv`，规则见 `references/sop.md`。

CLI：`--event-date 2026-07-15`（大促开始日，必填）、`--prep-days 30`、`--inspect`。

## 3. 工作流

1. **确认大促日期与活动**：活动类型、开始/结束、折扣、报名费、现有库存与交期。
2. **识别字段**：
   ```bash
   python3 scripts/deal_planning.py --input deal.csv --event-date 2026-07-15 --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/deal_planning.py --input deal.csv --event-date 2026-07-15 --outdir <out>
   ```
4. **读结果**：`deal_planning.json` 的 `summary`（`total_stock_gap`、`skus_with_gap`、`latest_order_date`、`total_profit_delta`）与 `timeline`、`skus`、`risks`。
5. **给结论**：按 `templates/report_template.md` 写大促作战计划；待老板拍板备货金额与广告预算。
6. **交接**：补货下单 → `amazon-replenishment` / `amazon-procurement`；活动期竞价 → `amazon-bid-optimizer`；活动后复盘 → `amazon-periodic-report`。

## 4. 核心规则

```
预估活动销量 = 平时日均销量 × 销量倍数（默认：秒杀 4.0 / Deal 3.0 / Prime专享 3.5 / Coupon 2.0）× 活动天数
建议备货量 = 预估活动销量 × 1.2（安全系数）
备货缺口 = max(0, 建议备货量 − 现有库存)
最晚下单日 = 大促日 − 交期；建议下单日 = 大促日 − prep_days（默认 30）
活动单件利润 = 活动价 − 佣金 − 变动成本（不含广告）
活动利润 = 预估销量 × 活动单件利润 − 活动费 − 活动期广告
利润变化 = 活动利润 − 不参加活动（同期平时销量）的利润
盈亏平衡 ACOS = 活动单件利润 ÷ 活动价
```

## 5. 老板视角输出

- 一句话结论：大促日期、几个 SKU、备货缺口合计、最晚下单日、利润变化。
- 倒排作战时间表（T-30 → T+3）。
- SKU 备货与活动盈亏表。
- 广告预算与出价策略。
- 风险清单与监控指标。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `deal_planning.xlsx` | 01-作战时间表、02-SKU备货与活动盈亏、03-广告预算与出价、04-风险清单、05-监控指标、06-说明 |
| `deal_planning.json` | 机器可读结果 |
| `deal_planning.md` | 老板简报草稿 |

## 7. 常见坑

- 备货只看平时日均，没乘活动倍数：大促断货。
- 最晚下单日 < 今天还在等：空运或改数量。
- 活动价算完不含活动费与活动期广告，误判为赚。
- 大促后返还库存/退货没预留。
- 预热期不升广告、活动当天才加预算：错过流量爬坡。

## 参考

- `references/sop.md`：倒排时间表、备货公式、广告策略、风险清单。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/deal_plan_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
