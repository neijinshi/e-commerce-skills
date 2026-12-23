# 新品推广复盘 · SOP

## 1. 目的

对照 `amazon-launch-plan` 的阶段目标，判断新品现在是“达标 / 预警 / 未达标”，并给出下一步（继续加投 / 调整 / 止损）。

## 2. 输入字段

`date`、`asin`/`sku`、`sessions`、`orders`、`units`、`sales`、`ad_spend`、`ad_sales`、`ad_orders`、`price`、`rating`、`reviews`、`fba_available`、`refund_amount`。

## 3. 指标

```
上市天数 = 最新日期 − 上市日期 + 1
阶段：≤14 冷启动期；≤30 爬坡期；≤60 放量期；≤90 稳定期；>90 成熟观察期
近 7 天日均单量 = 最近 7 个日期 units 之和 ÷ 天数
综合 ACOS = Σad_spend ÷ Σad_sales
TACOS = Σad_spend ÷ Σsales
CVR = Σorders ÷ Σsessions；AOV = Σsales ÷ Σorders
自然单占比 = (Σorders − Σad_orders) ÷ Σorders
评价新增 = max(reviews) − min(reviews)
退款率 = Σrefund_amount ÷ Σsales
```

## 4. 阶段目标

| 阶段 | 日均单量（× 目标） | 评价 | 评分 | ACOS（× 目标） | 自然单占比 |
|---|---|---|---|---|---|
| 冷启动期 | 0.30 | 5 | 4.0 | 2.0 | 0 |
| 爬坡期 | 0.60 | 15 | 4.2 | 1.5 | 10% |
| 放量期 | 0.90 | 30 | 4.3 | 1.3 | 30% |
| 稳定期 | 1.00 | 50 | 4.4 | 1.0 | 40% |
| 成熟观察期 | 1.00 | 80 | 4.4 | 1.0 | 40% |

判定：

- 日均单量：实际 ≥ 目标 → 达标；≥ 70% 目标 → 预警；否则未达标。
- ACOS：实际 ≤ 阶段上限 → 达标；≤ 1.3× 上限 → 预警；否则未达标。
- 评分：≥ 目标 → 达标；≥ 目标−0.2 → 预警；否则未达标。
- 评价数：≥ 目标 → 达标；≥ 60% 目标 → 预警；否则未达标。
- 综合评价：0 项未达标 → 达标；1 项 → 预警；≥2 项 → 未达标。

## 5. 下一步动作

- 单量不足：查流量（会话）与转化（CVR），分别接 `amazon-sales-diagnosis`。
- ACOS 超限：拉搜索词报告，接 `amazon-ads-search-term-analysis` / `amazon-negative-targeting`。
- 评分/评价不足：查差评，接 `amazon-review-insights`；上 Vine / 请求评论。
- 自然单占比低：降低广告依赖，优化 Listing 与关键词排名（`amazon-listing-audit` / `amazon-ranking-diagnosis`）。
- 库存可售 < 7 天：接 `amazon-replenishment` 紧急补货。
- 综合评价“未达标”且连续两阶段：考虑调整定价/Listing 或止损。
