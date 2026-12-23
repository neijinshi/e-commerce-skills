# 运营日报分析 · SOP

## 1. 目的

把每日数据变成一张老板 3 分钟能看完的简报：今天卖了多少、比过去 7 天好还是差、哪个 ASIN 出问题、预估影响多少钱、今天先做什么。

## 2. 输入

一行 = 一个日期 × 一个 ASIN（或 SKU）。字段（中英文别名均可）：

| 字段 | 说明 |
|---|---|
| date | 日期（最新一天 = 报告日） |
| asin / sku / product_name | 产品标识 |
| sessions / page_views | 会话、浏览量 |
| orders / units / sales | 订单、销量、销售额 |
| ad_spend / ad_sales / ad_orders | 广告花费、广告销售额、广告订单 |
| refunds / refund_amount | 退款数、退款金额 |
| fba_available | 可售库存 |
| price / rating / reviews | 售价、评分、评论数 |

可选 `--actions-log actions.csv`：近 7 日的运营动作记录（日期、ASIN、动作、指标、调整前、调整后），用于“跟踪昨日优化”。

## 3. 指标口径

| 指标 | 公式 |
|---|---|
| CVR | orders ÷ sessions |
| AOV | sales ÷ orders |
| ACOS | ad_spend ÷ ad_sales |
| TACOS | ad_spend ÷ sales |
| 广告销售占比 | ad_sales ÷ sales |
| 退款率 | refund_amount ÷ sales |
| 库存可售天数 | fba_available ÷ 近 7 日日均销量 |

对比基准：**过去 7 天日均（不含今日）**；有昨日数据时也可以看昨日环比。

## 4. 异常规则

| 异常 | 触发条件 | 建议调用 |
|---|---|---|
| 销售额下降 | 较 7 日均值 ≤ −20% | amazon-sales-diagnosis |
| 销售额突增 | 较 7 日均值 ≥ +50% | amazon-replenishment |
| 会话数下降 | 较 7 日均值 ≤ −30% | amazon-sales-diagnosis |
| 转化率下降 | 较 7 日均值 ≤ −20% 且今日会话 ≥20 | amazon-listing-audit |
| ACOS 升高 | 今日 ACOS > max(1.5×目标 ACOS, 1.3×7 日均 ACOS) 且广告销售额>0 | amazon-ads-search-term-analysis |
| 库存不足 | 可售天数 < 7 天 | amazon-replenishment |
| 评分下降 | 较 7 日均值 ≤ −0.2 星 | amazon-review-insights |
| 退款率升高 | 今日退款率 >5%，或 >2×7 日均且 >2% | amazon-review-insights |

## 5. 影响金额与优先级

- 销售额下降：`7 日均销售额 − 今日销售额`
- 会话下降：`(7 日均会话 − 今日会话) × 7 日均 CVR × 7 日均 AOV`
- 转化率下降：`今日会话 × (7 日均 CVR − 今日 CVR) × 7 日均 AOV`
- ACOS 升高：`今日广告花费 − 今日广告销售额 × 目标 ACOS`
- 库存不足：`(7 − 可售天数) × 日均销量 × 售价`
- 退款率升高：`今日退款金额`
- 优先级分 = 影响金额归一化 × 70 + 类型加权（库存不足/销售额下降 +10）

## 6. 老板视角输出

1. 一句话：今日销售额、较 7 日均值变化、异常数量、最优先的一件事。
2. 核心指标表：销售额、订单、销量、会话、CVR、AOV、广告花费、ACOS、TACOS、退款。
3. 今日重点异常 Top 5：ASIN、异常、当前 vs 对比、预估影响金额、建议动作、调用哪个技能。
4. 今日待办：最多 8 条，标注 P0/P1 与“待确认”。
5. 跟踪：近 7 日动作记录（如有）的前后变化。

## 7. 常见坑

- 今日数据不完整就下结论（尤其广告数据通常延迟 1–2 天）。
- 用昨日环比替代 7 日均值：单日波动大，7 日均值更稳。
- 把“库存不足”只当提醒：要给出影响金额和补货/控速建议。
- 销售额下降只看广告：先看会话（流量）和 CVR（转化）哪个先掉。
- 多个 ASIN 混在一行：输入必须是“日期 × ASIN”一行，否则无法定位。
- 广告归因窗口不同：日报用平台回传口径，跨天对比保持同一口径。
