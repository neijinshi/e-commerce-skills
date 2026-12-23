# 大促运营策划 · SOP

## 1. 目的

围绕大促日期把动员拆成：倒排时间表 + 每 SKU 备货/盈亏 + 广告预算出价 + 风险与监控。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku / product_name | 是 | — | 产品 |
| price / cogs | 是 | — | 平时售价、采购成本 |
| freight / packaging / fba_fee | 否 | 0 | 头程/包装/FBA 费 |
| referral_rate | 否 | 15% | 佣金率 |
| baseline_daily_units | 是 | — | 平时日均销量 |
| deal_type | 否 | Deal | 秒杀 LD / 大促 Deal / Prime专享 / Coupon |
| discount_rate / deal_price | 二选一 | 15% | 折扣率或活动价 |
| deal_days | 否 | 2 | 活动天数 |
| deal_fee | 否 | 0 | 活动报名/服务费 |
| unit_lift | 否 | 按类型 | 活动期销量倍数 |
| ad_budget_pre | 否 | 0 | 预热期广告预算 |
| ad_budget_deal | 否 | 0 | 活动期广告预算 |
| inventory_available | 否 | 0 | 现有可售库存 |
| lead_time_days | 否 | 45 | 下单到可售交期 |
| target_acos | 否 | 20% | 目标 ACOS |

默认销量倍数：秒杀 LD 4.0；大促 Deal 3.0；Prime专享 3.5；Coupon 2.0。

## 3. 公式

```
活动价 = deal_price 或 price × (1 − discount_rate)
预估活动销量 = baseline_daily_units × 销量倍数 × deal_days
建议备货量 = 预估活动销量 × 1.2
备货缺口 = max(0, 建议备货量 − inventory_available)
建议下单日 = 大促日 − prep_days（默认 30）
最晚下单日 = 大促日 − lead_time_days
活动单件利润 = 活动价 − max(活动价×rate, 0.30) − 变动成本
活动利润 = 预估销量 × 活动单件利润 − deal_fee − ad_budget_deal
平时同期利润 = baseline_daily_units × deal_days × 平时单件利润
利润变化 = 活动利润 − 平时同期利润
盈亏平衡 ACOS = 活动单件利润 ÷ 活动价
```

## 4. 倒排时间表（以大促日 T 为基准）

| 节点 | 日期 | 动作 |
|---|---|---|
| T-30 | 大促日 − 30 | 备货下单；确认活动报名资格与价格规则 |
| T-21 | 大促日 − 21 | 头程发出；确认 FBA 入仓时效 |
| T-14 | 大促日 − 14 | 活动报名截止；Listing/图片/A+ 检查；库存到仓确认 |
| T-7 | 大促日 − 7 | 价格/优惠券核对；广告预热预算生效；否词清理 |
| T-3 | 大促日 − 3 | 库存盘点；竞价预热上调 10–20% |
| T-1 | 大促日 − 1 | 价格/优惠券生效检查；广告预算/库存确认 |
| T0 | 大促日 | 活动开始：每小时监控销量/预算/库存/Buy Box |
| T+1 | 大促日 + 1 | 中期调整：加预算/提竞价/补库存 |
| T+3 | 大促日 + 3 | 复盘：销量/ACOS/利润/退货，接 `amazon-periodic-report` |

## 5. 广告策略

- 预热期（T-14 ~ T-1）：加预算 20–30%，主推断词组与核心精准词，提前积累点击与转化数据。
- 活动期：出价 +20–30%，预算按 ad_budget_deal ÷ deal_days 分配；每 2–4 小时盯预算是否撞线。
- 活动结束：出价回落，保留表现好的词。

## 6. 风险清单

- 备货缺口 > 0：断货风险（P0）。
- 最晚下单日 < 今天：来不及备货（P0）。
- 活动单件利润 ≤ 0：卖越多亏越多（P1）。
- 库存可售 > 预估销量 × 2：大促后积压（P2）。
- 利润变化 < 0：活动不划算，需重谈折扣或降费（P1）。
