# 滞销库存处理 · SOP

## 1. 目的

识别滞销/冗余库存，量化资金占用，比较四种处理方案的净回收，给推荐方案与时间表。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku / asin | 是其一 | — | 产品 |
| fba_available | 是 | — | 可售库存 |
| cogs | 是 | — | 采购成本 |
| price | 是 | — | 售价 |
| units_30 | 二选一 | — | 近 30 天销量 |
| days_since_last_sale | 否 | — | 距上次出单天数 |
| aged_181_270 / aged_271_365 / aged_365_plus | 否 | 0 | 库龄分段 |
| storage_fee_monthly | 否 | 0.5 | 单件月仓储费 |
| removal_fee_per_unit | 否 | 1.0 | 单件移除费 |

## 3. 判定

```
日均销量 = units_30 ÷ 30
可售天数 = fba_available ÷ 日均销量（日均=0 视为无穷）
滞销 = 可售天数 > slow_days（默认 120） 或 units_30 = 0
       或 days_since_last_sale > 60 或 aged_365_plus > 0
资金占用 = fba_available × cogs
月持有成本 = fba_available × storage_fee_monthly + 资金占用 × capital_cost_rate
预估长期仓储费 = aged_271_365 × 0.5 + aged_365_plus × 1.0
```

## 4. 方案净回收（cogs 为沉没成本）

| 方案 | 清完月数 | 净回收 |
|---|---|---|
| A 继续原价卖 | 库存 ÷ 月销量（=units_30） | 库存 × 售价 × (1−佣金率) − 月数 × 月持有成本 |
| B 降价促销 | 库存 ÷ (units_30 × clearance_lift) | 库存 × 促销价 × (1−佣金率) − 月数 × 月持有成本，促销价 = 售价 × (1−clearance_discount) |
| C 批量清货 | 立即 | 库存 × 售价 × liquidation_rate |
| D 移除/弃置 | 立即 | −库存 × removal_fee |

推荐 = 净回收最高方案。清完月数无法计算（月销量 0）时 A/B 不可行。

## 5. 时间表优先级

1. `aged_365_plus > 0`：立刻（P0）
2. `aged_271_365 > 0`：30 天内（P0）
3. 可售天数 > 2×slow_days 或资金占用大：60 天内（P1）
4. 其他滞销：90 天内（P2）

## 6. 常见坑

- 沉没成本 vs 现金回收：决策看净回收与持有成本，不纠结采购价。
- 清货渠道回收率差异大（10%–30%），用保守值。
- 促销带来的销量增量要用历史数据校准。
