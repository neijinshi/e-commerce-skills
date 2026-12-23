# 促销活动测算 · SOP

## 1. 目的

判断一次促销（Coupon / 秒杀 / 专享折扣 / 满减）划不划算：促销价单件还赚不赚、活动期总利润比不做活动多还是少、需要多少销量增量才能回本。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku | 是 | — | 产品 |
| price / cogs | 是 | — | 平时售价、采购成本 |
| freight / packaging / fba_fee | 否 | 0 | 头程/包装/FBA 费 |
| referral_rate | 否 | 15% | 佣金率 |
| promo_type | 否 | Deal | Coupon / 秒杀 LD / 大促 Deal / 专享折扣 / 满减 |
| discount_rate | 二选一 | — | 折扣率（0.2 或 20%） |
| discount_amount | 二选一 | — | 直降金额 |
| promo_fee | 否 | 0 | 活动固定费用（报名费/服务费） |
| per_unit_fee | 否 | 0 | 单件额外费用 |
| baseline_daily_units | 是 | — | 平时日均销量 |
| duration_days | 否 | 1 | 活动天数 |
| expected_lift | 否 | 2.0 | 预估销量倍数（1.5 = 提升 50%） |
| extra_ad_spend | 否 | 0 | 活动额外广告费 |

## 3. 公式

```
变动成本 C = cogs + freight + packaging + fba_fee
平时单件利润 P0 = price − max(price×rate, 0.30) − C
促销价 P = price − discount_amount  或  price × (1 − discount_rate)
促销单件利润 P1 = P − max(P×rate, 0.30) − C − per_unit_fee
基准销量 Q0 = baseline_daily_units × duration_days
预估销量 Q1 = Q0 × expected_lift
活动总费用 F = promo_fee + extra_ad_spend
基准利润 = Q0 × P0
活动利润 = Q1 × P1 − F
利润变化 = 活动利润 − 基准利润
盈亏平衡倍数 = (Q0 × P0 + F) ÷ (Q0 × P1)      （P1 ≤ 0 时无解）
```

## 4. 判定

- `利润变化 ≥ 0` → **划算**
- `利润变化 > −5% × 基准利润` → **谨慎**
- 否则 → **亏本**（含促销单件亏损）

## 5. 敏感性情景

按倍数 [1.0, 1.5, 2.0, 3.0, 5.0] 计算利润变化，判断在什么增量下回本。

## 6. 常见坑

- 漏算固定费用与额外广告。
- 促销价按折后价再算佣金：脚本已按折后价算佣金。
- 增量假设没有依据：用历史同类活动。
- 促销带来的新客复购/评论价值不体现在模型里：需老板另行判断。
