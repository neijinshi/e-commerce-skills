# 采购与资金规划 · SOP

## 1. 目的

把“该补多少”落成可执行的采购单：什么时候下单、下多少（MOQ/整箱）、要花多少钱、每月现金需求多少、钱不够先给谁。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku / product_name | 是 | — | 产品 |
| supplier | 否 | — | 供应商 |
| cogs | 是 | — | 采购单价 |
| moq | 否 | 1 | 最小起订量 |
| carton_qty | 否 | 1 | 整箱数量 |
| lead_time_days | 否 | 30 | 生产天数 |
| shipping_days | 否 | 25 | 物流天数 |
| freight | 否 | 0 | 单件头程 |
| fba_available | 是 | — | 现有库存 |
| in_transit | 否 | 0 | 在途 |
| units_30 / daily_sales | 二选一 | — | 日均销量 |
| target_days_cover | 否 | `--target-days 45` | 目标覆盖天数 |
| deposit_rate | 否 | 0.30 | 定金比例 |
| payment_terms_days | 否 | 0 | 尾款账期天数 |

## 3. 公式

```
总交期 L = lead_time_days + shipping_days
库存位置 = fba_available + in_transit
覆盖天数 = 库存位置 ÷ 日均销量
最晚下单日 = 今天 + 覆盖天数 − L
建议下单日 = 最晚下单日 − prep_days
目标库存 = 日均销量 × (L + target_days_cover)
采购缺口 = max(0, 目标库存 − 库存位置)
建议采购量 = 0（缺口=0）；否则 max(moq, ceil(缺口 ÷ carton_qty) × carton_qty)
采购金额 = 采购量 × cogs；到岸成本 = 采购量 × (cogs + freight)
定金 = 采购金额 × deposit_rate（下单日所在月）
尾款 = 采购金额 × (1 − deposit_rate)（下单日 + payment_terms_days 所在月）
```

## 4. 优先级

1. **P0 立即下单**：最晚下单日 ≤ 今天。
2. **P1 本月下单**：建议下单日 ≤ 今天 + 15 天。
3. **P2 计划**：其余。

资金预算约束时：按 P0 → P1 → P2，再按覆盖天数升序分配，超出预算的订单标记“资金不足，需延期/拆单”，并给出缺口金额。

## 5. 常见坑

- 日均销量用断货期数据 → 偏低。
- 尾款账期跨月，月度资金计划要按付款日归月，不是按下单月一刀切。
- 采购量含头程到岸成本才是真实现金支出。
- 在途未入仓仍要算进库存位置，避免重复下单。
