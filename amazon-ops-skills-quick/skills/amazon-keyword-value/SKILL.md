---
name: amazon-keyword-value
description: "评估关键词价值：按需求(搜索量)、转化(CVR)、成本效率(目标CPC/实际CPC)、趋势、相关性五维打分，输出 S/A/B/C/D 优先级表、预估月点击/订单/广告成本与出价上限（目标 CPC）。Use when the user uploads 关键词表/搜索词数据 or asks 关键词价值 / 关键词优先级 / 哪些词值得投 / 关键词分析 / 出价上限. Upload-and-analyze."
---

# 关键词价值分析（amazon-keyword-value）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪些词值得砸钱、每个词最多出多少钱、能带来多少单。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传关键词表（含搜索量、CPC、CVR/点击、竞争度等），问“哪些词值得投 / 关键词优先级 / 关键词价值分析”。
- 广告架构规划（`amazon-ads-architecture`）前，先给关键词排优先级与出价上限。
- 关键词词库（`amazon-keyword-research`）建好后，用本技能做“打哪些词”的决策。

## 2. 输入

一行 = 一个关键词。字段：`keyword`（必填）、`search_volume`、`ctr`、`cvr`、`cpc`、`competition`、`growth_rate`、`relevance`（0–1 或 高/中/低）、`price`（客单价 AOV）。模板见 `templates/keyword_value_template.csv`，别名与公式见 `references/sop.md`。

CLI：`--target-acos 0.20`（算目标 CPC 用）、`--default-ctr 0.005`、`--default-cvr 0.10`、`--inspect`。

## 3. 工作流

1. **确认口径**：搜索量/CPC 来自哪个工具；目标 ACOS 来自 `amazon-profit-calculator` 或老板给定。
2. **识别字段**：
   ```bash
   python3 scripts/keyword_value.py --input <kw.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/keyword_value.py --input <kw.csv> --outdir <out> --target-acos 0.20
   ```
4. **读结果**：`keyword_value.json` 的 `summary.tier_counts`、`summary.top_keyword`；每个词的 `total_score`、`tier`、`target_cpc`、`est_monthly_orders`。
5. **给结论**：按 `templates/report_template.md` 写建议；S/A 级给投放方式与出价上限。
6. **交接**：S/A 级 → `amazon-ads-architecture` / `amazon-bid-optimizer`；Listing 埋词 → `amazon-listing-writer`。

## 4. 评分规则

| 维度 | 权重 | 计算 |
|---|---|---|
| 需求 | 25% | `clamp(log10(1+搜索量)/5×100)`（1 万→80，10 万→100） |
| 转化 | 25% | `clamp(CVR/20%×100)`；缺失记 50 |
| 成本效率 | 25% | `clamp(50 × 目标CPC ÷ 实际CPC)`；目标 CPC = 目标ACOS×售价×CVR |
| 趋势 | 15% | `clamp(50 + 增长率×250)`；缺失记 50 |
| 相关性 | 10% | 高 100 / 中 60 / 低 30；或 0–1 数值×100；缺失记 60 |

分级：**S ≥78（核心必投）**、**A 65–78（重点投放）**、**B 52–65（补充测试）**、**C 40–52（观察）**、**D <40（放弃）**。

预估：`月点击 = 搜索量×CTR`；`月订单 = 月点击×CVR`；`月广告成本 = 月点击×CPC`；`ACOS = 广告成本 ÷ (订单×售价)`。

## 5. 老板视角输出

- 一句话结论：几个 S/A 词、第一优先词、整体目标 CPC 区间。
- 优先级表：关键词 / 总分 / 分级 / 搜索量 / CPC / 目标CPC（出价上限）/ 预估月订单 / 建议。
- 观察/放弃词清单与原因。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `keyword_value.xlsx` | 01-关键词优先级、02-预估业绩、03-分级说明、04-说明 |
| `keyword_value.json` | 机器可读结果 |
| `keyword_value.md` | 老板简报草稿 |

## 7. 常见坑

- 搜索量高≠值得投：转化差或 CPC 超过目标 CPC 的词投了也亏。
- 缺 CVR 时用 `--default-cvr` 估算，报告要写明假设。
- 目标 ACOS 必须来自利润模型（接 `amazon-profit-calculator`），不要拍脑袋 20%。
- 相关性低的词（如竞品品牌词、无关词）直接降权或放弃。

## 参考

- `references/sop.md`：字段、公式、分级、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/keyword_value_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
