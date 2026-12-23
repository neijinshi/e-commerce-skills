---
name: amazon-negative-targeting
description: "从搜索词报告产出否词与拓词清单：识别高点击/高花费 0 单的浪费词（否定精准/否定词组）、高 ACOS 词、可收割的出单词（拓词精准/词组 + 建议出价），做词根浪费分析与已有否定词冲突检查。Use when the user uploads 搜索词报告 or asks 否词 / 否定词 / 拓词 / 词根分析 / 广告浪费 / 否定关键词. Upload-and-analyze."
---

# 广告否词拓词（amazon-negative-targeting）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：要否哪些词、能省多少、要拓哪些词、出价上限多少。
- **自动化程度：上传分析**。只输出否词/拓词清单与出价建议；不在后台执行否定或新建投放。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传广告搜索词报告，说“帮我否词 / 拓词 / 看看哪些词浪费钱”。
- `amazon-ads-search-term-analysis` 出了诊断后，需要可执行、可复制到后台的否词/拓词清单。
- 每周例行广告优化；大促后清理浪费词。

## 2. 输入

`--input terms.csv`：一行 = 搜索词（× 活动）。字段：`term`（客户搜索词）、`campaign`、`ad_group`、`match_type`、`impressions`、`clicks`、`spend`、`sales`、`orders`。可选 `--existing-negatives neg.csv`（`term`、`match_type`/`negative_type`、`campaign`）。

CLI：`--target-acos 0.20`、`--aov 30`（客单价，用于目标 CPC 与花费阈值）、`--min-clicks 10`、`--cvr 0`（默认用报告整体 CVR）、`--inspect`。模板见 `templates/negative_targeting_template.csv`、`templates/existing_negatives_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：报告时间窗、归因窗口（7 天/14 天）、目标 ACOS 来源。
2. **识别字段**：
   ```bash
   python3 scripts/negative_targeting.py --input terms.csv --existing-negatives neg.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/negative_targeting.py --input terms.csv --existing-negatives neg.csv --outdir <out> --target-acos 0.20 --aov 30 --min-clicks 10
   ```
4. **读结果**：`negative_targeting.json` 的 `summary`、`negatives`、`harvest`、`root_waste`、`conflicts`。
5. **给结论**：按 `templates/report_template.md` 写优化清单；在后台按“否定精准 / 否定词组”分别录入。
6. **交接**：拓词进 `amazon-bid-optimizer` / `amazon-ads-architecture`；整体诊断用 `amazon-ads-search-term-analysis`；结构复盘用 `amazon-ads-review`。

## 4. 规则

| 情况 | 判定 |
|---|---|
| 0 订单 且 点击 ≥ `--min-clicks`（默认 10） | **否定精准**（点击 ≥1.5× 或 花费 ≥2×AOV → P0） |
| 0 订单 且 点击 ≥5 且 花费 ≥ AOV | **否定词组**（保护预算） |
| 有订单 且 ACOS > 2× 目标 ACOS 且 点击 ≥8 | 高 ACOS：**降竞价优先，否定备选** |
| 订单 ≥2 且 ACOS ≤ 目标 ACOS | **拓词（精准）**，建议出价 = 目标 CPC |
| 订单 ≥2 且 ACOS ≤ 1.3× 目标 ACOS | **拓词（词组）**，建议出价 = 0.8× 目标 CPC |
| 其他 | 观察 |

`目标 CPC = 目标 ACOS × AOV × 报告整体 CVR`。词根浪费 = 0 单词按单词/二元词组聚合花费，取 Top10。

## 5. 老板视角输出

- 一句话结论：否多少词、预计省多少钱、拓多少词。
- 否定词清单（否定类型 / 活动 / 点击 / 花费 / 原因 / 优先级）。
- 拓词清单（订单 / ACOS / 建议匹配 / 建议出价）。
- 词根浪费 Top10 与已有否定词冲突。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `negative_targeting.xlsx` | 01-否定词清单、02-拓词清单、03-词根浪费、04-已有否定词冲突、05-说明 |
| `negative_targeting.json` | 机器可读结果 |
| `negative_targeting.md` | 老板简报草稿 |

## 7. 常见坑

- 样本太小就否词：点击 <5 的 0 单词先观察。
- 否得太狠：高相关、有转化的词不要否定；只否定无关/高花费 0 单。
- 否定词组会屏蔽所有包含该词组的搜索词，谨慎使用。
- 拓词直接照搬出单词：要检查是否已被已有否定词屏蔽（脚本会检查冲突）。
- 否定后 1–2 周复查曝光与花费变化。

## 参考

- `references/sop.md`：字段、规则、词根、冲突检查。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/negative_targeting_template.csv`、`templates/existing_negatives_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
