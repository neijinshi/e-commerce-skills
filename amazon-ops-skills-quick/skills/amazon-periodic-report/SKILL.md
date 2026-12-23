---
name: amazon-periodic-report
description: "周报月报分析：按周或自然月汇总销售/流量/订单/广告/退款核心指标并对比上期，输出变化率、增长与下滑 Top ASIN、每日趋势，生成老板版经营复盘报告（Excel+Markdown）。Use when the user uploads 每日经营数据 or asks 周报 / 月报 / 周报月报 / 经营复盘 / 这周怎么样 / 这个月怎么样. Upload-and-analyze."
---

# 周报月报（amazon-periodic-report）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：本期卖了多少、比上期好坏、谁涨谁跌、下期看什么。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价/改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传多日经营数据（日期 × ASIN），说“出周报 / 月报 / 经营复盘”。
- 周一的周会、每月 1 号的月会；与 `amazon-daily-report`（每日简报）互补。

## 2. 输入

一行 = 日期 × ASIN：`date`、`asin`/`sku`、`product_name`、`sessions`、`orders`、`units`、`sales`、`ad_spend`、`ad_sales`、`ad_orders`、`refund_amount`。模板见 `templates/periodic_input_template.csv`，规则见 `references/sop.md`。

CLI：`--period weekly|monthly`（默认 weekly）、`--end-date 2026-11-30`（默认数据最新日期）、`--target-acos 0.20`、`--inspect`。

## 3. 工作流

1. **确认期间口径**：weekly = 以 `--end-date` 结尾的最近 7 天；monthly = `--end-date` 所在自然月（对比上一个自然月）。
2. **识别字段**：
   ```bash
   python3 scripts/periodic_report.py --input daily.csv --period monthly --end-date 2026-11-30 --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/periodic_report.py --input daily.csv --period monthly --end-date 2026-11-30 --outdir <out> --target-acos 0.20
   ```
4. **读结果**：`periodic_report.json` 的 `summary`（`sales_change`、`top_gainer`、`top_loser`）与 `asin_changes`。
5. **给结论**：按 `templates/report_template.md` 写经营复盘；下钻问题接对应技能。
6. **交接**：下滑 ASIN → `amazon-sales-diagnosis`；广告异常 → `amazon-ads-search-term-analysis`；补货 → `amazon-replenishment`。

## 4. 指标与对比

`销售额 / 订单 / 销量 / 会话 / CVR / AOV / 广告花费 / 广告销售额 / ACOS / TACOS / 退款金额 / 退款率` 均给“本期 / 上期 / 变化率”。ASIN 按销售额变化额排序，列增长 Top5 与下滑 Top5。

## 5. 老板视角输出

- 一句话结论：本期销售额、环比变化、最大增长与下滑 ASIN。
- 核心指标对比表（本期 vs 上期 vs 变化）。
- ASIN 变动榜（增长/下滑 Top）。
- 每日趋势表与下期关注。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `periodic_report.xlsx` | 01-核心指标对比、02-ASIN变动榜、03-每日趋势、04-广告与退款、05-说明 |
| `periodic_report.json` | 机器可读结果 |
| `periodic_report.md` | 老板简报草稿 |

## 7. 常见坑

- 月度对比用“本月前 15 天”对比“上月整月”：口径不一致，脚本会提示。
- 广告数据延迟 1–2 天：最近 1–2 天广告可能不完整。
- 缺日期行被当成 0：确保数据按日连续。
- 只报整体不看结构：涨跌由哪几个 ASIN 贡献要列出来。

## 参考

- `references/sop.md`：期间口径、指标、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/periodic_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
