---
name: amazon-ranking-diagnosis
description: "诊断关键词自然排名变化：识别掉出首页、新进首页、大幅下滑、未收录等异常，计算流量损失与优先级分，输出排名优化动作清单（查销量/转化/广告/Listing/竞品）。Use when the user uploads 关键词排名数据/排名监控导出 or asks 排名诊断 / 关键词排名 / 排名下滑 / 掉出首页 / 排名优化. Upload-and-analyze."
---

# 关键词排名诊断（amazon-ranking-diagnosis）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪些词掉出首页、损失多少流量、先救哪几个。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改 Listing/广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传关键词排名表（当前 vs 上期，或按日期的长表），问“排名掉了吗 / 哪些词掉出首页 / 排名诊断”。
- 销量下滑诊断（`amazon-sales-diagnosis`）排查到“自然流量”环节时，用本技能定位具体词。
- 周度排名巡检。

## 2. 输入

一行 = 关键词（× ASIN）。字段：`keyword`、`search_volume`（建议）、`organic_rank`（本期自然排名；0/空 = 未收录）、`prev_rank`（上期排名，可选）、`asin`（可选）、`date`（可选，长表多日期时自动取最新两期）。也可用 `--previous prev.csv` 提供上期表。

模板见 `templates/ranking_input_template.csv`，别名与规则见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：排名是自然排名（不含广告位）；`--page-size 16` 表示首页（默认亚马逊美国站首页约 16 个自然位）。
2. **识别字段**：
   ```bash
   python3 scripts/ranking_diagnosis.py --input <rank.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/ranking_diagnosis.py --input <rank.csv> --outdir <out> --page-size 16
   ```
4. **读结果**：`ranking_diagnosis.json` 的 `summary.lost_first_page_count`、`summary.top_priority`、`keywords`（按 `priority_score` 降序）。
5. **给结论**：按 `templates/report_template.md` 写排名优化计划。
6. **交接**：排名下降先查 `amazon-sales-diagnosis`（销量/断货）、`amazon-ads-search-term-analysis`（广告位）；Listing 相关性查 `amazon-listing-audit`；竞品动作查 `amazon-competitor-monitor`。

## 4. 规则

| 异常 | 条件 |
|---|---|
| 掉出首页 | 上期 ≤ page_size 且 本期 > page_size 或未收录 |
| 新进首页 | 上期 > page_size / 未收录 且 本期 ≤ page_size |
| 大幅下滑 | 排名下降 ≥5 位（本期 − 上期 ≥5） |
| 大幅上升 | 排名上升 ≥5 位 |
| 未收录 | 本期排名为空或 0 |
| 首页底部 | 本期排名 11–16 |
| 稳定头部 | 本期排名 ≤10 |

`可见度 = 搜索量 ÷ 排名`；`流量损失 = max(0, 上期可见度 − 本期可见度)`；
`priority_score = 流量损失归一化×70 + 异常加分（掉出首页 30 / 未收录 20 / 大幅下滑 20）`。

## 5. 老板视角输出

- 一句话结论：掉出首页几个词、流量损失多少、最该救的词。
- 排名变化总览表。
- 掉出首页/大幅下滑清单 + 每个词的动作。
- 新进首页/稳定词（守住）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `ranking_diagnosis.xlsx` | 01-排名总览、02-排名变化明细、03-优化动作清单、04-说明 |
| `ranking_diagnosis.json` | 机器可读结果 |
| `ranking_diagnosis.md` | 老板简报草稿 |

## 7. 常见坑

- 排名数据要同一站点/同一 ASIN/同一时间口径；跨周对比至少间隔 7 天。
- 排名波动 ±2–3 位是正常噪声，不要每周大改 Listing。
- 断货/广告停投会让排名快速下滑，先排查库存再改 Listing。
- 搜索量是估算值：流量损失用于排序，不是精确值。

## 参考

- `references/sop.md`：字段、公式、规则、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/ranking_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
