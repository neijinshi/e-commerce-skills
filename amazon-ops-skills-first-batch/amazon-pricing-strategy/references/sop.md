# 定价策略分析 · SOP

## 1. 目的

给出每个 SKU 的价格区间（保本价 / 建议价 / 上限价）、竞品价位位置、梯度利润模拟与调价建议。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku | 是 | — | 产品 |
| price | 是 | — | 当前售价 |
| cogs / freight / packaging / fba_fee | cogs 必填 | 0 | 变动成本 |
| referral_rate | 否 | 15% | 平台佣金率 |
| target_margin | 否 | 15% | 目标利润率（净/毛利口径按公司习惯） |
| competitor_min_price / avg / max | 建议 | — | 竞品价位带 |
| monthly_sales | 否 | — | 用于月利润模拟 |

## 3. 公式

```
变动成本 C = cogs + freight + packaging + fba_fee
单件利润(p) = p − max(p × referral_rate, 0.30) − C
保本价 floor = C ÷ (1 − referral_rate)
目标利润价 target = C ÷ (1 − referral_rate − target_margin)
建议价 suggested = target；若 target > competitor_avg_price × 1.1 → max(floor, competitor_avg_price)
上限价 ceiling = competitor_max_price（有则用）否则 suggested × 1.2
价位位置：≤ competitor_min_price → 低价带；≤ competitor_avg_price → 中低价带；
         ≤ competitor_max_price → 中高价带；否则 高于竞品最高价
动作：current < floor → 亏损（提价/降本）
      current < suggested × 0.95 → 提价
      current > suggested × 1.05 → 降价/验证溢价
      否则 维持
```

## 4. 价格梯度模拟

取 [保本价, 建议价, 当前价, 建议价×1.05, 建议价×1.10] 去重升序，计算每档单件利润、利润率、按月销量估算的月利润、相对当前月利润的差额。

## 5. 常见坑

- 成本不含头程/包装/FBA/仓储/退货损耗 → 保本价偏低。
- 竞品不可比（尺寸、材质、件数不同）。
- 目标利润率不要与广告前利润率混淆（广告后才是净）。
- 提价前看销量弹性和竞品动作（接 `amazon-competitor-monitor`）。
