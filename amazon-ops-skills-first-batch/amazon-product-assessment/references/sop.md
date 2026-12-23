# 产品立项评估 · SOP

## 1. 目的

把“这个产品能不能做”变成一页纸决策：五维评分 + 单件利润 + 首批投入 + 回本周期。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| candidate | 是 | — | 候选名 |
| price / cogs | 是 | — | 售价、采购成本（同币种） |
| freight / packaging | 否 | 0 | 头程、包装 |
| fba_fee | 否 | 0 | FBA 配送费 |
| referral_rate | 否 | 15% | 佣金率（最低 0.30） |
| return_rate | 否 | 5% | 退货率 |
| target_acos | 否 | 盈亏平衡×70% | 目标 ACOS |
| cvr | 否 | 10% | 转化率（算最高 CPC） |
| target_margin | 否 | 10% | 目标利润率 |
| search_volume | 否 | — | 月搜索量 |
| growth_rate | 否 | — | 增长率（0.15 或 15%） |
| cr3 | 否 | — | 前 3 品牌份额（0–1 或 %） |
| reviews_avg / rating_avg | 否 | — | 头部竞品平均评论 / 评分 |
| target_monthly_units | 否 | — | 目标月销量（算月利润与回本） |
| moq | 否 | 2×目标月销量 | 起订量 |
| lead_time_days | 否 | — | 生产 + 物流总交期 |
| launch_cost | 否 | 0 | 首批一次性投入（拍摄/认证/包装设计等） |
| ad_budget_first_month | 否 | 0 | 首月广告预算 |
| ip_risk / compliance_risk | 否 | 中 | 低 / 中 / 高 |
| diff_score | 否 | 3 | 差异化可行性 1–5 |

## 3. 单品经济模型

```
佣金 = max(price × referral_rate, 0.30)
退货损耗 = return_rate × (cogs + freight + fba_fee)
广告前利润 = price − 佣金 − cogs − freight − packaging − fba_fee − 退货损耗
盈亏平衡 ACOS = 广告前利润 ÷ price
目标 ACOS = 输入值，否则 盈亏平衡 × 0.70
目标单件利润 = 广告前利润 − price × 目标 ACOS
最高 CPC = 目标 ACOS × price × cvr
```

## 4. 五维评分（0–100）

| 维度 | 权重 | 计算 |
|---|---|---|
| 市场 | 25% | 0.7×clamp(log10(1+search_volume)/5×100) + 0.3×clamp(50+growth×250)；缺数据记 50 |
| 竞争 | 15% | 100 − (0.55×clamp(cr3×100/0.8) + 0.45×clamp(log10(1+reviews_avg)/4×100))；缺数据记 50 |
| 利润 | 30% | 目标利润率 ≥25% → 100；=0 → 0（clamp(target_profit/price/0.25×100)）；广告前利润 ≤0 → 0 |
| 运营 | 15% | 0.6×交期分 + 0.4×起订量分：交期 30 天→100、60→55、90→10；起订金额 0→100、2 万→0 |
| 风险 | 15% | IP/合规：低 100 / 中 60 / 高 20；差异化 1–5 → 0/25/50/75/100；缺数据记 60 |

总分 = 0.25×市场 + 0.15×竞争 + 0.30×利润 + 0.15×运营 + 0.15×风险。

## 5. 首批投入与回本

```
首批发货量 = moq（缺失时用 目标月销量 × 2）
首批货款 = 首批发货量 × (cogs + freight)
首批总投入 = 首批货款 + launch_cost + ad_budget_first_month
月利润预估 = target_monthly_units × 目标单件利润
回本月数 = 首批总投入 ÷ 月利润预估（月利润 ≤0 时不回本）
```

## 6. 决策

- 立项：总分 ≥ min_score（默认 60）且广告前利润 > 0 且目标单件利润 > 0。
- 观察（利润不达标）：总分 ≥ min_score 但目标单件利润 ≤ 0。
- 观察：总分 50 – min_score。
- 放弃：总分 < 50 或广告前利润 ≤ 0。

## 7. 常见坑

- 首批投入漏项：认证、拍摄、包装设计、头程、首月广告。
- 风险维度别忽略：IP/合规高风险的品，其他分再高也应“放弃/观察”。
- 回本月数依赖目标月销量假设，写清假设。
