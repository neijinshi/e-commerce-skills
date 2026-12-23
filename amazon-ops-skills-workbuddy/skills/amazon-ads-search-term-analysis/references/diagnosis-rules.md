# 广告数据诊断规则（补充：活动/关键词层）

本文件补充规格 3.3 的广告诊断规则。搜索词/关键词/活动报表都可以用 `scripts/analyze_search_terms.py` 的字段跑出指标，再按下面规则判断。
阈值以本店自身数据为基准：CTR/CVR 中位数取所有有足够样本的活动（CVR 用点击>50 的活动，ACOS 用订单>0 的活动）。

## 1. 漏斗定位

```
曝光 → CTR → 点击 → CVR → 订单 → ACOS/ROAS
```

| 现象 | 判断 | 优先动作 | 调用 |
|---|---|---|---|
| 高曝光、低点击（CTR < 店铺中位×0.5） | Listing 主图/标题/价格/相关性/广告位问题，不是出价问题 | 换主图/改标题/核对价格与相关性；暂缓加价 | amazon-listing-audit |
| 高点击、低转化（CVR < 店铺中位×0.5，且点击≥50） | Listing/评价/价格/流量精准度问题 | 查差评、价格、A+、流量词是否跑偏 | amazon-review-insights / amazon-listing-audit |
| 高 ACOS（> 目标 ACOS） | CPC 高 / CVR 低 / 目标利润不匹配 | 先看漏斗：漏斗健康才降价；否则修 Listing | amazon-bid-optimizer |
| 低 ACOS、低曝光 | 预算/竞价限制，可放量 | 加预算、加价 10–15% | amazon-bid-optimizer |
| 高花费、不出单（0 单且花费≥1.5×AOV） | 相关性差/样本不足/需要否词 | 先看搜索词意图；不相关否定，相关降价 | 搜索词分析 |
| 有订单、低利润 | 实际广告承受能力不足 | 用利润模型重算盈亏平衡/目标 ACOS | amazon-profit-calculator |
| 广告增长、总销量不涨 | 广告增量挤占自然订单，或自然流量下滑 | 对比广告销售额增速 vs 总销售额增速；看自然位/排名 | amazon-sales-diagnosis |
| 广告订单占比过高（>70%） | 自然流量依赖度低，抗风险弱 | 查自然排名/关键词排名，不能只靠广告 | amazon-sales-diagnosis / amazon-keyword-research |

## 2. 样本量与归因

- 点击 <10 或新活动 <14 天：先观察，不下结论。
- 7 天归因会漏掉更晚的订单；0 单不等于永远 0 单。
- 广告“增长”要对比总销售额：只看广告销售额会高估增量。

## 3. 目标 ACOS 来源

- 优先用 `amazon-profit-calculator` 输出的目标 ACOS（盈亏平衡 ACOS × goal 系数：launch 100%、scale 70%、profit 50%）。
- 没有利润模型时，用用户给定目标或默认 0.20，并在报告声明。

## 4. 与搜索词分析的关系

- 搜索词报告（`scripts/analyze_search_terms.py`）负责“词级”诊断：否定、拓词、竞价、预算。
- 本文件的“活动/关键词级”规则用于先判断问题在漏斗哪一层（Listing 还是广告），再决定是否动用广告杠杆。
