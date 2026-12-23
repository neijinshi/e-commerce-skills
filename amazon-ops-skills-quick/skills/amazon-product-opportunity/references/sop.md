# 选品机会挖掘 · SOP

## 1. 目的

把一堆候选品/机会词变成一张能拍板的排序表：哪些先做、哪些观察、哪些放弃，以及下一步验证什么。

## 2. 输入字段

| 字段 | 必填 | 说明 |
|---|---|---|
| candidate / product_name / keyword | 是 | 候选名 |
| search_volume | 建议 | 月搜索量（主需求指标） |
| monthly_sales | 备选 | 类目/机会月销量（无搜索量时用） |
| price | 建议 | 售价 |
| cogs | 可选 | 采购成本（有它时算毛利率） |
| cpc | 可选 | 广告 CPC（无 cogs 时算 price/CPC 覆盖倍数） |
| competition | 可选 | 竞争度 0–100（越高越难） |
| reviews_avg | 可选 | 头部竞品平均评论数 |
| rating_avg | 可选 | 头部竞品平均评分 |
| growth_rate | 可选 | 增长率（0.15 或 15%） |

## 3. 公式

```
需求分   = percentile_rank(search_volume 或 monthly_sales)           # 0–100
竞争分   = 100 − percentile_rank(competition)
           （无 competition 时：100 − clamp(log10(1+reviews_avg)/4×100)）
利润分   = 有 price & cogs：clamp(((price−cogs)/price − 0.15) / 0.45 × 100)
           有 price & cpc ：clamp(log10(price/cpc) / 2 × 100)
           仅 price       ：percentile_rank(price)
趋势分   = clamp(50 + growth_rate × 250)
差异化分 = 0.6 × clamp((4.6 − rating_avg)/0.8 × 100)
           + 0.4 × clamp(100 − log10(1+reviews_avg)/4 × 100)
总分     = 0.30×需求 + 0.25×竞争 + 0.20×利润 + 0.15×趋势 + 0.10×差异化
```

## 4. 分级与动作

| 总分 | 分级 | 建议动作 |
|---|---|---|
| ≥75 | A 级（优先验证） | 立刻询价/打样，做利润测算与竞品拆解，小批量测款 |
| 60–75 | B 级（值得跟进） | 补数据（成本/评论/竞品），下周复评 |
| 45–60 | C 级（观察） | 跟踪 1–2 个月看趋势，不投入 |
| <45 | D 级（放弃） | 放弃，不占研发与资金 |

## 5. 常见坑

- 百分位排名是相对值：候选数量少时波动大，结合绝对值看。
- 利润分在缺 cogs 时只是代理指标（价格/CPC），不能替代正式利润测算。
- 不同工具搜索量口径差 2–5 倍，全表要用同一来源。
- 差异化分高只说明“有空间”，不代表你能做出来：接 `amazon-review-insights` 与 `amazon-differentiation`。
