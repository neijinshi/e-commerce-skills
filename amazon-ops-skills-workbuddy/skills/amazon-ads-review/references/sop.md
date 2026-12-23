# 广告结构复盘 · SOP

## 1. 目的

从活动层面判断广告结构是否健康：预算是否过度集中、有没有僵尸活动、高效活动是否被预算卡住、下一步怎么重构。

## 2. 输入字段

| 字段 | 必填 | 说明 |
|---|---|---|
| campaign | 是 | 活动名 |
| campaign_type | 建议 | SP / SB / SD |
| targeting_type | 建议 | auto / manual / 品牌 / 商品投放 |
| budget | 建议 | 日预算 |
| impressions / clicks / spend / sales / orders | 是 | 表现 |
| days_active | 可选 | 投放天数（默认 `--days 30`） |

## 3. 指标

```
CTR = clicks ÷ impressions
CVR = orders ÷ clicks
CPC = spend ÷ clicks
ACOS = spend ÷ sales（无销售额记 —）
ROAS = sales ÷ spend
日均花费 = spend ÷ days_active
预算利用率 = 日均花费 ÷ budget
花费占比 = spend ÷ 总花费
```

## 4. 分层

| 分层 | 条件 | 动作 |
|---|---|---|
| 明星活动 | ACOS ≤ target 且 花费占比 ≥ 5% | 撞预算（利用率 ≥ 95%）→ 加预算 20–30%；否则维持 |
| 潜力活动 | ACOS ≤ target 且 花费占比 < 5% | 加预算 / 提竞价，逐步放量 |
| 高 ACOS | ACOS > 1.5 × target | 拉搜索词，降竞价 20%，否词 |
| 观察 | target < ACOS ≤ 1.5 × target | 优化 Listing / 小幅降价 |
| 僵尸活动 | orders = 0 且 spend ≥ 20 | 暂停并复盘 |
| 未投放 | spend = 0 | 检查状态/预算/审核 |
| 样本不足 | days_active < 7 | 继续观察，先不调整 |

## 5. 结构健康分（0–100）

```
集中度扣分 = clamp((top1花费占比 − 40%) × 100, 0, 30)
浪费扣分   = clamp(僵尸花费占比 × 100 × 0.5, 0, 25)
高ACOS扣分 = clamp(高ACOS活动花费占比 × 100 × 0.3, 0, 20)
结构单一扣分 = 仅 1 种活动类型 −15；自动活动花费占比 > 60% −10
撞预算错失 = −5 × 撞预算的明星活动数（最多 −15）
结构分 = clamp(100 − 以上扣分)
```

≥80 健康；60–80 需优化；<60 需重构。

## 6. 重构方案生成

按类型聚合当前花费与占比，对比目标占比（SP 自动 ≤25%、SP 手动 ≥40% 成长期以上、SB ≥10% 有品牌备案时），给出“现状 → 建议”的调整方向，并列出每个活动的动作与优先级。

## 7. 常见坑

- 新活动（<7 天）不要直接判僵尸。
- 花费很小的高 ACOS 活动不必优先处理。
- 撞预算判断依赖 budget（日预算）字段；没有 budget 时跳过。
