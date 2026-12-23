# 广告否词拓词 · SOP

## 1. 目的

用搜索词报告回答两个问题：哪些搜索词在白烧钱（要否定）、哪些搜索词在出单（要拓成精准/词组）。

## 2. 输入字段

| 字段 | 说明 |
|---|---|
| term（客户搜索词） | 必填 |
| campaign / ad_group | 活动/广告组（用于输出到正确位置） |
| match_type / targeting | 投放方式/投放词（参考） |
| impressions / clicks / spend / sales / orders | 表现数据（clicks 必填） |

`--existing-negatives`：`term`、`match_type`（精准/词组 或 exact/phrase）、`campaign`。

## 3. 参数与公式

```
整体 CVR = Σorders ÷ Σclicks
目标 CPC = target_acos × aov × CVR        （--cvr 可覆盖 CVR）
ACOS = spend ÷ sales
```

## 4. 判定规则

| 规则 | 条件 | 输出 |
|---|---|---|
| 否定精准 | orders = 0 且 clicks ≥ min_clicks（默认 10） | negative_type=否定精准；clicks ≥ 1.5×min 或 spend ≥ 2×AOV → P0，否则 P1 |
| 否定词组 | orders = 0 且 clicks ≥ 5 且 spend ≥ AOV（且未命中上一条） | negative_type=否定词组 |
| 高 ACOS（降价优先） | orders > 0 且 ACOS > 2×target 且 clicks ≥ 8 | 降竞价 15–25% 或否定备选 |
| 拓词-精准 | orders ≥ 2 且 ACOS ≤ target | 拓词（精准），出价 = 目标 CPC |
| 拓词-词组 | orders ≥ 2 且 target < ACOS ≤ 1.3×target | 拓词（词组），出价 = 0.8×目标 CPC |
| 观察 | 其他 | 不动 |

## 5. 词根浪费

把 0 订单的搜索词拆成单词与二元词组（n-gram），按包含该词根的 0 单搜索词花费求和，取 Top10。用于发现如 “liner / rod / rings” 这类整类无关词根，一次性在词组层面处理。

## 6. 冲突检查

对每个拓词候选，检查是否被已有否定词屏蔽：

- 已有「否定精准」= 该搜索词 → 冲突
- 已有「否定词组」的每个词都出现在搜索词中 → 冲突

冲突的拓词候选标记 `conflict`，建议“先移除/调整否定词再投放”。

## 7. 常见坑

- 否词窗口太短：至少 7 天、每个词 clicks ≥ 10 再否。
- 把高 ACOS 但有订单的词直接否定：先降竞价。
- 否定词组误伤：只对明显无关词根（如品牌词、配件词）用词组否定。
- 拓词不看冲突：后台明明否定了却投不出去。
