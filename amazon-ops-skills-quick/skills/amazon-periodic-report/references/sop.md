# 周报月报 · SOP

## 1. 目的

按周/月汇总经营结果，与上期对比，找出增长与下滑的主要 ASIN，给老板一页纸复盘。

## 2. 输入字段

`date`、`asin`/`sku`、`product_name`、`sessions`、`orders`、`units`、`sales`、`ad_spend`、`ad_sales`、`ad_orders`、`refund_amount`。

## 3. 期间口径

- **weekly**：本期 = [end_date − 6 天, end_date]；上期 = [end_date − 13 天, end_date − 7 天]。
- **monthly**：本期 = end_date 所在自然月 1 日至 end_date；上期 = 上一个自然月 1 日至月末。
- `end_date` 默认 = 数据中的最新日期。

## 4. 指标

```
CVR = Σorders ÷ Σsessions
AOV = Σsales ÷ Σorders
ACOS = Σad_spend ÷ Σad_sales
TACOS = Σad_spend ÷ Σsales
退款率 = Σrefund_amount ÷ Σsales
变化率 = (本期 − 上期) ÷ |上期|
```

ASIN 变动：按 `本期销售额 − 上期销售额` 排序，Top5 增长 / Top5 下滑。

## 5. 常见坑

- 本期/上期天数不一致（如自然月未过完）：环比仅供参考，报告脚注说明。
- 最近 1–2 天广告数据可能延迟。
- 退款按退款发生日计入，可能滞后于订单日。
