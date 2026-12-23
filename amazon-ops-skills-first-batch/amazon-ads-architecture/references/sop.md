# 广告架构规划 · SOP

## 1. 目的

把“目标 ACOS + 转化率 + 售价 + 月预算 + 产品阶段”变成一张可直接在广告后台搭建的活动清单。

## 2. 输入字段

| 字段 | 必填 | 默认 | 说明 |
|---|---|---|---|
| sku / asin | 是 | — | 用于活动命名 |
| product_name | 否 | — | 展示 |
| price | 是 | — | 售价 |
| cvr | 否 | 10% | 转化率（用于目标 CPC） |
| target_acos | 否 | 20% | 目标 ACOS（来自 `amazon-profit-calculator`） |
| launch_stage | 否 | 新品期 | 新品期 / 成长期 / 成熟期（或 new/growth/mature） |
| monthly_ad_budget | 否 | `--monthly-budget` | 月广告预算 |
| keywords | 否 | — | 分号分隔核心词；或用 `--keywords` 文件 |

`--keywords kw.csv`：`keyword`、`search_volume`、`cvr`、`relevance`（按搜索量降序取前 N 个进精准）。

## 3. 预算分配

| 层级 | 新品期 | 成长期 | 成熟期 |
|---|---|---|---|
| SP 自动 | 25% | 15% | 10% |
| SP 手动精准 | 30% | 40% | 45% |
| SP 词组/广泛 | 25% | 15% | 10% |
| SP 商品投放 ASIN | 20% | 20% | 20% |
| SB 品牌推广 | 0% | 10% | 15% |

商品投放的 20% 再平分：`Defense`（自家 ASIN/变体防御，10%）+ `Conquest`（竞品 ASIN 进攻，10%）。

## 4. 竞价基准

```
目标CPC = target_acos × price × cvr
自动        0.8 × 目标CPC
手动精准     1.0 × 目标CPC
词组/广泛    0.75 × 目标CPC
商品投放     0.9 × 目标CPC
SB 品牌      1.1 × 目标CPC
```

## 5. 活动命名规范

`{网络}-{投放方式}-{SKU}-{目的}`

- 例：`SP-Auto-SKU-A-Discovery`、`SP-Exact-SKU-A-Core`、`SP-Phrase-SKU-A-Research`、`SP-ASIN-SKU-A-Defense`、`SP-ASIN-SKU-A-Conquest`、`SB-Brand-SKU-A`

## 6. 上线 7 天节奏

| 天 | 动作 |
|---|---|
| D1 | 创建活动，日预算按 70% 起投；确认广告审核通过 |
| D2–3 | 观察曝光/点击，不调价；记录搜索词 |
| D4 | 首次否词（高点击 0 单词）；检查预算是否撞线 |
| D5–6 | 精准词竞价微调 ±15%；自动广告否词 |
| D7 | 周复盘：ACOS / CTR / CVR，对比目标；决定加预算或降竞价 |

## 7. 常见坑

- 未确认品牌备案就开 SB。
- 自动广告 + 广泛 + 精准投同一批词会内部竞争：精准词在词组/广泛里加否定精准。
- 预算太小（日预算 < 目标 CPC × 10）：样本不够无法优化。
- 不看利润目标给竞价：目标 CPC 必须由目标 ACOS 推出。
