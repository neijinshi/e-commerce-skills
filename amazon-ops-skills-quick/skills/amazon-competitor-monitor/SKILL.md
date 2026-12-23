---
name: amazon-competitor-monitor
description: "对比两期竞品快照（当前 vs 上期），识别价格、评分、评论、BSR、月销、标题、优惠券、A+/视频等异动，按严重度排序并估算影响，输出竞品异动报告与应对建议。Use when the user uploads 两期竞品数据/快照 or asks 竞品监控 / 竞品异动 / 竞品变化 / 竞品调价 / 竞品动态. Upload-and-analyze."
---

# 竞品动态监控（amazon-competitor-monitor）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪个竞品搞事了、影响多大、要不要跟。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改价、不改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传今天和上周（或上月）的竞品快照表，问“竞品最近有什么变化 / 谁降价了 / 有没有新动作”。
- 每周固定竞品巡检；大促前后监控竞品促销。

## 2. 输入

`--input current.csv`（本期快照）+ `--previous previous.csv`（上期快照，可选）。不传 `--previous` 时，若 `--input` 有 `date`/`snapshot_date` 列且覆盖 ≥2 个日期，脚本自动取最新两个日期对比。

字段：`asin`、`price`、`rating`、`reviews`、`bsr`、`monthly_sales`、`title`、`coupon`、`a_plus`、`video`。模板见 `templates/monitor_current_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认快照时间**：两张表分别是什么日期、是否同站点同币种。
2. **识别字段**：
   ```bash
   python3 scripts/competitor_monitor.py --input current.csv --previous prev.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/competitor_monitor.py --input current.csv --previous prev.csv --outdir <out>
   ```
   可选：`--price-threshold 0.03`、`--bsr-threshold 0.20`、`--rating-threshold 0.2`、`--elasticity 1.5`。
4. **读结果**：`competitor_monitor.json` 的 `summary.top_event`、`events`（按 `severity_score` 降序）。
5. **给结论**：按 `templates/report_template.md` 写竞品异动简报；标注“跟不跟”建议。
6. **交接**：竞品降价 → `amazon-pricing-strategy`；竞品上新/改标题 → `amazon-differentiation` / `amazon-listing-audit`。

## 4. 异动规则

| 异动 | 触发条件 | 严重度 |
|---|---|---|
| 降价 / 涨价 | 价格变化 ≥3% | 3–10% 低(1)；5–10% 中(2)；≥10% 高(3) |
| 评分变化 | 评分变化 ≥0.2 | 0.2 中(2)；≥0.4 高(3) |
| BSR 变化 | ≥20% | 20–40% 中(2)；≥40% 高(3) |
| 月销变化 | ≥30% | 高(3) |
| 新增/更换优惠券 | coupon 文本变化 | 中(2) |
| 新增 A+ / 视频 | 0→1 | 低(1) |
| 标题修改 | 标题文本变化 | 低(1) |
| 评论激增 | 评论数 +≥100 | 中(2) |

## 5. 老板视角输出

- 一句话结论：最需要关注的一个异动（谁、变了什么、影响多大）。
- 异动清单（按严重度）：竞品 / 异动类型 / 上期 → 本期 / 变化 / 预估影响 / 建议。
- 价格与排名变化明细表。
- 对自家影响的应对建议。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `competitor_monitor.xlsx` | 01-异动总览、02-异动清单、03-全量对比明细、04-说明 |
| `competitor_monitor.json` | 机器可读结果 |
| `competitor_monitor.md` | 老板简报草稿 |

## 7. 常见坑

- 两期快照不是同站点/同币种 → 价格变化全是假的。
- 补货、断货会造成 BSR/月销剧烈波动，先排除断货再下结论。
- 促销（coupon/coupon 到期）导致的短期价格变化要单独标注。
- 只看一个竞品会漏掉行业整体动作（全类目同时降价）。

## 参考

- `references/sop.md`：字段、阈值、影响估算、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/monitor_current_template.csv`、`templates/monitor_previous_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
