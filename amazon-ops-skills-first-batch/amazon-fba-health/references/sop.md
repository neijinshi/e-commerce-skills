# FBA 库存健康分析 · SOP

## 1. 目的

一眼看清每个 SKU 的库存健康：会不会断货、是否积压、库龄费风险、IPI 风险，以及对应的动作。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku / asin | 是其一 | — | 产品 |
| fba_available | 是 | — | 可售库存 |
| inbound | 否 | 0 | 在途/待入库 |
| reserved | 否 | 0 | 预留（订单/调仓） |
| unsellable | 否 | 0 | 不可售 |
| aged_181_270 / aged_271_365 / aged_365_plus | 否 | 0 | 库龄分段 |
| units_30 | 二选一 | — | 近 30 天销量 |
| daily_sales | 二选一 | — | 日均销量 |
| price / cogs | 否 | — | 货值/资金占用 |
| lead_time_days | 否 | `--lead-time 45` | 交期 |

## 3. 公式

```
日均销量 = units_30 ÷ 30（无则 daily_sales）
可售天数 FOS = fba_available ÷ 日均销量
含在途天数 = (fba_available + inbound) ÷ 日均销量
断货日期 = 今天 + FOS（天）
冗余库存 = max(0, fba_available + inbound − 日均销量 × target_days)
库龄件数 = aged_181_270 + aged_271_365 + aged_365_plus
库龄占比 = 库龄件数 ÷ max(1, fba_available)
预估长期仓储费 = aged_271_365 × ltsf_271_rate + aged_365_plus × ltsf_365_rate
资金占用 = fba_available × cogs
IPI 预估 = 30×售出率分 + 30×冗余分 + 20×不可售分 + 20×库龄分
  售出率分 = clamp((units_30×3) ÷ (fba_available + units_30×3) × 100)
  冗余分   = clamp(100 − 冗余件数 ÷ max(1, fba_available+inbound) × 100)
  不可售分 = clamp(100 − unsellable ÷ max(1, fba_available+unsellable) × 100)
  库龄分   = clamp(100 − 库龄占比 × 100×1.5)
```

## 4. 状态与动作（按顺序判断）

| 状态 | 条件 | 动作 |
|---|---|---|
| 滞销/无销量 | 日均 = 0 且 可售 > 0 | 接 `amazon-excess-inventory` |
| 断货风险 | FOS < 7 | 紧急补货/空运；必要时提价控速 |
| 库存偏低 | FOS < lead_time（且 ≥7） | 尽快下单补货；核对在途 |
| 库龄风险 | aged_365_plus>0 或 aged_271_365>0 | 优先促销/移除库龄件 |
| 积压 | 含在途天数 > target_days×2.5 或 库龄占比 > 30% | 停补货、降价促销、清货 |
| 健康 | 其余 | 正常按计划补货 |

## 5. 常见坑

- 在途不等于可售；只用于判断后续是否紧张。
- 近 30 天销量受断货影响：断货期日均会被低估 → FOS 虚高。
- 库龄 271+/365+ 的仓储费按站点费率查最新官方表格，脚本费率用参数可调。
