---
name: amazon-bid-optimizer
description: "根据关键词/投放表现与目标 ACOS（可来自 amazon-profit-calculator 的盈亏平衡/目标 ACOS），按目标 CPC = 目标 ACOS × AOV × CVR 计算建议竞价，按 ACOS 偏离给加价/降价/暂停建议，并按活动给出预算再分配，输出 Excel+Markdown。Use when the user uploads 关键词/广告表现 + 目标ACOS or asks 优化竞价 / 调预算 / 出价建议 / 最高CPC. Upload-and-analyze."
---

# 广告竞价与预算优化（amazon-bid-optimizer）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 关键词/投放报表或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给“哪些词加/减、省多少钱、哪些活动加预算”，再看明细。
- **自动化程度：上传分析**。只输出竞价/预算建议；不自动改后台竞价、预算、活动状态。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。可读取 `amazon-profit-calculator` 的 `profit_model.json`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传关键词/投放表现表，问“怎么调竞价 / 调预算 / 最高 CPC / 哪些词降价”。
- `amazon-ads-search-term-analysis` 或 `amazon-daily-report` 发现 ACOS 异常后，需要生成具体竞价调整表。
- 需要把 `amazon-profit-calculator` 的目标 ACOS 落到每个关键词的出价。

## 2. 输入

关键词/投放层表（一行一个关键词/投放）：活动、广告组、关键词/投放、匹配类型、曝光、点击、订单、销售额、花费、当前竞价、售价/AOV、目标 ACOS（可选）、日预算、样本天数。模板见 `templates/keyword_performance_template.csv`，字段与规则见 `references/sop.md`。

参数：`--target-acos 0.20`（默认目标）、`--profit-json profit_model.json`（按 SKU 取目标 ACOS）、`--min-clicks 10`、`--waste-aov-multiple 1.5`。

## 3. 工作流

1. **确认目标 ACOS 来源**：优先 `amazon-profit-calculator` 的目标 ACOS；没有则用用户给定值或默认 0.20，并在报告声明。
2. **识别字段**：
   ```bash
   python3 scripts/bid_optimizer.py --input <keywords.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/bid_optimizer.py --input <keywords.csv> --outdir <out> --target-acos 0.20 --profit-json <profit_model.json>
   ```
4. **复核**：看置信度（低=样本不足）、看是否有断货/新品/归因延迟等上下文；不要把低置信度建议直接执行。
5. **输出**：按 `templates/report_template.md` 写老板简报；把动作分为“可直接执行 / 观察 / 需确认（暂停/否定）”。

## 4. 计算与动作规则

```
目标 CPC = 目标 ACOS × AOV × CVR（订单/点击）
兜底     = 当前 CPC × 目标 ACOS ÷ 实际 ACOS
```

- 点击 <10 → 观察（样本不足）。
- 0 单且花费 ≥1.5×AOV → 降价/暂停/否定候选（当前×0.7）。
- ACOS >1.5×目标 → 降价 15-20%；1.1–1.5×目标 → 降价 10%；<0.7×目标 → 加价 10-15%；其余维持。
- 单次调整上限 ±25%；7 天后复盘，曝光跌 >20% 回调一半。
- 预算：ACOS ≤目标 且 使用率≥85% → 加 20-30%；ACOS >1.5×目标 → 降 20%；使用率<50% → 先查曝光/竞价。

## 5. 老板视角输出

- 一句话：加价/降价/观察各多少词，哪些活动该加预算，预计省/增多少。
- Top 15 关键词表：点击、订单、ACOS、当前竞价、建议竞价、动作、原因。
- 活动预算表：花费、ACOS、日均花费、日预算、使用率、建议。
- 需拍板：加预算的活动与金额；暂停/否定清单。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `bid_optimizer.xlsx` | 01-竞价建议、02-活动预算建议、03-说明 |
| `bid_optimizer.json` | 机器可读结果 |
| `bid_optimizer_report.md` | 老板简报草稿 |

## 7. 常见坑

- 把目标 CPC 直接当出价：还要看当前竞价，单次 ±25%。
- 用 1 天数据或 <10 次点击判断。
- 忽略 7 天归因延迟：昨天高 ACOS 可能只是订单未回传。
- 目标 ACOS 不来自利润测算。
- 预算没花完还加预算。
- 断货/新品期/大促期机械套阈值。

## 参考

- `references/sop.md`：公式、动作表、预算规则、业务上下文、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/keyword_performance_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
