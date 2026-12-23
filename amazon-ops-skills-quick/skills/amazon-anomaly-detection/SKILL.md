---
name: amazon-anomaly-detection
description: "经营异常诊断：用时序稳健统计（滚动中位数+MAD 修正 Z 分数）识别每日经营数据中销量、会话、转化率、ACOS、价格、评分、库存、退款的异常波动，估算影响金额并给可能原因与下一步诊断技能。Use when the user uploads 每日经营数据 or asks 异常诊断 / 异常检测 / 哪里出问题了 / 数据异常 / 经营异常 / 波动原因. Upload-and-analyze."
---

# 经营异常诊断（amazon-anomaly-detection）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：最新一天哪些 ASIN 指标异常、影响多少钱、最可能的原因、下一步查什么。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价/改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传按日期的多 ASIN 经营数据，问“哪里数据不对 / 有没有异常 / 昨天怎么回事”。
- 与 `amazon-daily-report` 的区别：日报是“今日 vs 近 7 日均值 + 规则阈值”；本技能是“时序稳健统计（中位数+MAD）+ 多指标 + 原因假设”。

## 2. 输入

一行 = 日期 × ASIN：`date`、`asin`/`sku`、`product_name`、`sessions`、`orders`、`units`、`sales`、`ad_spend`、`ad_sales`、`price`、`rating`、`fba_available`、`refund_amount`。至少需要 7+ 天基线。CLI：`--window 14`（滚动基线天数）、`--z-threshold 3.5`、`--target-acos 0.20`、`--inspect`。模板见 `templates/anomaly_input_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认数据**：最近一天是否为完整日；广告数据是否延迟。
2. **识别字段**：
   ```bash
   python3 scripts/anomaly_detection.py --input daily.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/anomaly_detection.py --input daily.csv --outdir <out> --window 14 --z-threshold 3.5
   ```
4. **读结果**：`anomaly_detection.json` 的 `summary.anomaly_count`、`summary.top_anomaly`、`anomalies`（按影响金额与严重度）。
5. **给结论**：按 `templates/report_template.md` 写异常报告；按“下一步诊断”调用对应技能。
6. **交接**：见下表。

## 4. 异常规则

对最新一天，用前 `--window` 天（不含当天）的中位数作基线，MAD 修正 Z 分数：

```
修正Z = 0.6745 × (当日值 − 中位数) ÷ MAD（MAD=0 时用平均绝对偏差；仍为 0 则跳过）
```

| 指标 | 方向 | 触发条件 | 下一步 |
|---|---|---|---|
| 销售额 | 下降/上升 | |Z|>阈值 且 变化 ≥20% | `amazon-sales-diagnosis` |
| 会话 | 下降/上升 | |Z|>阈值 且 变化 ≥25% | `amazon-sales-diagnosis` / `amazon-ranking-diagnosis` |
| 转化率 | 下降 | |Z|>阈值 且 变化 ≥25% | `amazon-listing-audit` |
| ACOS | 上升 | |Z|>阈值 且 变化 ≥30% 或 高于目标 1.5 倍 | `amazon-ads-search-term-analysis` |
| 价格 | 变化 | ≥3% | `amazon-pricing-strategy` |
| 评分 | 下降 | ≥0.2 星 | `amazon-review-insights` |
| 库存 | 偏低 | 可售天数 <7 天 | `amazon-replenishment` |
| 退款金额 | 上升 | |Z|>阈值 且 变化 ≥50% | `amazon-return-analysis` |

影响金额：销售额差 = 基线 − 当日；会话下降 ≈ (基线会话−当日) × 基线CVR × 基线AOV；转化下降 ≈ 当日会话 × (基线CVR−当日CVR) × 基线AOV；ACOS 升高 ≈ 广告花费 − 广告销售额×目标ACOS；库存不足 ≈ (7−可售天数) × 日均销量 × 售价。

## 5. 老板视角输出

- 一句话结论：异常数量、最严重一条、合计影响金额。
- 异常清单（ASIN / 指标 / 基线→当日 / 变化 / 修正Z / 影响金额 / 可能原因 / 下一步技能）。
- ASIN 最新值 vs 基线表。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `anomaly_detection.xlsx` | 01-异常总览、02-异常清单、03-ASIN最新vs基线、04-说明 |
| `anomaly_detection.json` | 机器可读结果 |
| `anomaly_detection.md` | 老板简报草稿 |

## 7. 常见坑

- 数据太少（<7 天）基线不稳：脚本会提示。
- MAD=0（长期不变）时 Z 无意义：改用相对变化阈值。
- 已知大促/断货会导致“假异常”：报告注明需结合运营日历。
- 广告数据延迟 1–2 天，最新一天 ACOS 可能失真。

## 参考

- `references/sop.md`：指标、Z 分数、影响公式、原因假设。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/anomaly_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
