---
name: amazon-launch-review
description: "新品推广复盘：按上市天数判断所处阶段（冷启动/爬坡/放量/稳定），对照阶段目标检查日均单量、ACOS、评分、评价数、自然单占比与库存，输出达标/预警/未达标判定、阶段趋势与下一步动作。Use when the user uploads 新品每日数据 or asks 新品复盘 / 新品推广复盘 / 上新复盘 / 新品表现怎么样 / 要不要继续投. Upload-and-analyze."
---

# 新品推广复盘（amazon-launch-review）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：新品现在达标没有、问题在哪、下一步继续加投还是调整/止损。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价/改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 新品上架 2 周 / 30 天 / 60 天 / 90 天复盘，用户上传每日数据，问“新品表现怎么样 / 达标了吗 / 下一步怎么做”。
- 与 `amazon-launch-plan` 配套：plan 定的里程碑在这里对照检查（传 `--target-daily-units`、`--target-acos` 与计划一致）。

## 2. 输入

一行 = 日期 × ASIN 的每日数据：`date`、`asin`/`sku`、`sessions`、`orders`、`units`、`sales`、`ad_spend`、`ad_sales`、`ad_orders`、`price`、`rating`、`reviews`、`fba_available`、`refund_amount`。模板见 `templates/launch_review_template.csv`，规则见 `references/sop.md`。

CLI：`--launch-date 2026-09-01`（默认取数据最早日期）、`--target-daily-units 15`（默认 10）、`--target-acos 0.25`（默认 0.20）、`--inspect`。

## 3. 工作流

1. **对齐计划参数**：把 `amazon-launch-plan` 的目标日均单量与目标 ACOS 传进来。
2. **识别字段**：
   ```bash
   python3 scripts/launch_review.py --input daily.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/launch_review.py --input daily.csv --launch-date 2026-09-01 --target-daily-units 15 --target-acos 0.25 --outdir <out>
   ```
4. **读结果**：`launch_review.json` 的 `summary.stage`、`summary.verdict`、`kpi_results`（达标/预警/未达标）、`issues`。
5. **给结论**：按 `templates/report_template.md` 写复盘；给出“继续/调整/止损”建议。
6. **交接**：流量/转化问题 → `amazon-sales-diagnosis`；广告 → `amazon-ads-search-term-analysis`；评价 → `amazon-review-insights`；库存 → `amazon-replenishment`。

## 4. 阶段目标

| 阶段（上市天数） | 日均单量 | 评价数 | 评分 | ACOS 容忍 | 自然单占比 |
|---|---|---|---|---|---|
| 冷启动 D1–14 | 30% | ≥5 | ≥4.0 | ≤2.0× | — |
| 爬坡 D15–30 | 60% | ≥15 | ≥4.2 | ≤1.5× | ≥10% |
| 放量 D31–60 | 90% | ≥30 | ≥4.3 | ≤1.3× | ≥30% |
| 稳定 D61–90 | 100% | ≥50 | ≥4.4 | ≤1.0× | ≥40% |
| 成熟观察 >90 | 100% | ≥80 | ≥4.4 | ≤1.0× | ≥40% |

单指标：≥目标 达标；达到目标 70–99% 预警；<70% 未达标（ACOS 为超限比例）。综合：0 项未达标 → 达标；1 项 → 预警；≥2 项 → 未达标。

## 5. 老板视角输出

- 一句话结论：处于哪个阶段、综合判定（达标/预警/未达标）、最大问题。
- 阶段 KPI 对照表（实际 vs 目标 vs 判定）。
- 周度趋势表（周销量、广告占比、ACOS、评分）。
- 下一步动作清单。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `launch_review.xlsx` | 01-复盘总览、02-阶段KPI对照、03-周度趋势、04-问题与下一步动作、05-说明 |
| `launch_review.json` | 机器可读结果 |
| `launch_review.md` | 老板简报草稿 |

## 7. 常见坑

- 只看到最近 7 天：新品要看累计趋势（周度）。
- 目标与计划不一致：复盘前先对齐 `amazon-launch-plan` 的目标。
- 广告订单没单独列 → 自然单占比无法算（脚本会提示）。
- 1–2 天数据波动不代表失败：至少看 14 天。

## 参考

- `references/sop.md`：阶段、判定、动作建议。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/launch_review_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
