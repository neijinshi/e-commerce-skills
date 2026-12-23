---
name: amazon-traffic-reverse
description: "竞品流量反查：解析竞品流量词报告（搜索量、流量占比、自然排名、广告排名），拆解每个竞品的流量来源结构，与自家关键词库对比找出流量缺口，输出按「流量价值×覆盖情况」分象限的 P0/P1/P2 抢词清单。Use when the user uploads 竞品流量词/反查数据 or asks 流量反查 / 竞品流量 / 抢词 / 流量机会 / 竞品靠什么词出单. Upload-and-analyze."
---

# 竞品流量反查（amazon-traffic-reverse）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：竞品靠哪些词吃饭、哪些词我们还没打、先抢哪几个。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传竞品流量词反查表（卖家精灵/Helium 10/领星的“流量词/反查”导出），问“竞品流量从哪来 / 我们该抢哪些词”。
- 广告架构前找“竞品出单词”作为投放词候选；`amazon-keyword-value` 前扩大候选池。

## 2. 输入

`--input traffic.csv`：一行 = 竞品 ASIN × 流量词。字段：`keyword`、`asin`（竞品 ASIN）、`search_volume`、`traffic_share`（流量占比 0–1 或 %）、`clicks`（可选）、`organic_rank`（自然排名）、`ad_rank`（广告排名）。模板见 `templates/traffic_reverse_template.csv`，别名见 `references/sop.md`。

可选 `--own own_keywords.csv`：自家已覆盖关键词（至少含 `keyword` 列）。有它才能算“缺口/已覆盖”。

## 3. 工作流

1. **确认口径**：流量占比/搜索量来源；是否同一站点；自然排名与广告排名列含义。
2. **识别字段**：
   ```bash
   python3 scripts/traffic_reverse.py --input traffic.csv --own own.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/traffic_reverse.py --input traffic.csv --own own_keywords.csv --outdir <out>
   ```
4. **读结果**：`traffic_reverse.json` 的 `summary.top_opportunity`、`summary.high_value_gap_count`、`opportunities`（按 `priority_score` 降序）。
5. **给结论**：按 `templates/report_template.md` 写抢词清单。
6. **交接**：P0 词 → `amazon-keyword-value` 打分 → `amazon-ads-architecture` / `amazon-bid-optimizer`；Listing 埋词 → `amazon-listing-writer`。

## 4. 规则

```
流量值 = 搜索量 × 流量占比   （无占比时用 点击量；再无则 搜索量 ÷ 排名）
流量来源 = 自然（有自然排名）/ 广告（有广告排名）/ 自然+广告
价值分   = 流量值的百分位（0–100）
覆盖     = 关键词是否在自家词库中（未提供词库时为空）
象限     = 价值分 ≥60 且 未覆盖 → P0 重点抢占
           价值分 ≥60 且 已覆盖 → P1 守住优化
           价值分 <60 且 未覆盖 → P2 长尾补充
           价值分 <60 且 已覆盖 → P3 低优先
优先级分 = 价值分 × (1.0 未覆盖 / 0.4 已覆盖)
```

## 5. 老板视角输出

- 一句话结论：竞品最依赖的词 + 我们最该抢的词。
- 每个竞品流量总览：流量词数、总流量值、Top1 词依赖度、自然/广告占比。
- 流量缺口清单（P0）：词 / 竞品 / 流量值 / 搜索量 / 来源 / 优先级分。
- P1 守住词清单（已覆盖但价值高）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `traffic_reverse.xlsx` | 01-流量机会总览、02-竞品流量词明细、03-流量缺口清单、04-流量来源结构、05-说明 |
| `traffic_reverse.json` | 机器可读结果 |
| `traffic_reverse.md` | 老板简报草稿 |

## 7. 常见坑

- 竞品流量词里有大量品牌词/无关词：用 `relevance` 或人工先过滤再投放。
- 流量占比是工具估算：用于排序可以，不要当精确值。
- 未传 `--own` 时无法判断覆盖，所有词都是“候选”。
- 广告排名靠前的词说明竞品在砸钱：抢词前先看 `amazon-keyword-value` 的成本效率。

## 参考

- `references/sop.md`：字段、公式、象限、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/traffic_reverse_template.csv`、`templates/own_keywords_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
