---
name: amazon-daily-report
description: "分析亚马逊每日运营数据（销售/流量/广告/库存/退款），生成老板版每日简报：核心指标表、异常 ASIN 清单（按影响金额排序）、今日待办与建议调用的诊断技能。Use when the user uploads 每日数据 or asks 出日报 / 运营日报 / 每日简报 / 今天有什么异常 / 今天该做什么. Upload-and-analyze."
---

# 运营日报分析（amazon-daily-report）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 销售/广告/库存导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。3 分钟看完：一句话结论 → 核心指标 → 今日异常（带影响金额）→ 今日待办。
- **自动化程度：上传分析**。只分析上传的每日数据；不自动登录后台、不改价/改广告/下采购单。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传每日销售/流量/广告/库存数据，说“出日报 / 今天怎么样 / 有什么异常 / 今天该做什么”。
- 每天早上固定生成老板简报；或异常发生后的快速体检。

## 2. 输入

一行 = 日期 × ASIN，含日期、ASIN/SKU、会话、订单、销量、销售额、广告花费、广告销售额、退款金额、FBA 可售库存、售价、评分。模板见 `templates/daily_input_template.csv`，字段别名与规则见 `references/sop.md`。

可选：`--target-acos`（默认 0.20）、`--actions-log actions.csv`（近 7 日动作记录）。

## 3. 工作流

1. **确认数据完整**：最新一天是否为“今天/昨天”；广告数据可能延迟 1–2 天，若缺失要注明。
2. **识别字段**：
   ```bash
   python3 scripts/daily_report.py --input <daily.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/daily_report.py --input <daily.csv> --outdir <out> --target-acos 0.20 --actions-log <actions.csv>
   ```
4. **读异常**：看 `02-异常清单` 的优先级与预估影响金额；抽查 `03-ASIN明细` 确认不是数据缺失。
5. **给行动**：按 `templates/report_template.md` 写老板简报；Top 异常附上“调用哪个技能继续诊断”。
6. **跟踪**：如有 `05-近7日动作跟踪`，对比调整前后指标，判断上次动作是否有效。

## 4. 异常规则（亮线）

| 异常 | 条件 | 调用技能 |
|---|---|---|
| 销售额下降 | ≤ −20% vs 7 日均值 | amazon-sales-diagnosis |
| 销售额突增 | ≥ +50% | amazon-replenishment |
| 会话数下降 | ≤ −30% | amazon-sales-diagnosis |
| 转化率下降 | ≤ −20% 且会话 ≥20 | amazon-listing-audit |
| ACOS 升高 | > max(1.5×目标, 1.3×7 日均) | amazon-ads-search-term-analysis |
| 库存不足 | 可售天数 <7 天 | amazon-replenishment |
| 评分下降 | ≤ −0.2 星 | amazon-review-insights |
| 退款率升高 | >5% 或 >2×7 日均且 >2% | amazon-review-insights |

## 5. 老板视角输出

- 一句话：今日销售额、较 7 日均值变化、异常数、最优先一件事。
- 核心指标表（今日 / 7 日均值 / 变化）。
- 今日重点异常 Top 5（ASIN、异常、当前 vs 对比、预估影响金额、建议）。
- 今日待办 ≤8 条，P0/P1，标注“待确认”。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `daily_report.xlsx` | 01-每日简报、02-异常清单、03-ASIN明细、04-今日待办、05-近7日动作跟踪（可选）、06-说明 |
| `daily_report.json` | 机器可读结果 |
| `daily_report.md` | 老板简报草稿 |

## 7. 常见坑

- 今日数据不完整（广告延迟）就下结论。
- 用昨日环比代替 7 日均值。
- 只报异常不给影响金额。
- 销售额下降只看广告，不先看会话/转化。
- 输入不是“日期 × ASIN”一行，无法定位。
- 跨天对比口径不一致（广告归因窗口/时区）。

## 参考

- `references/sop.md`：指标口径、异常规则、影响金额、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/daily_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
