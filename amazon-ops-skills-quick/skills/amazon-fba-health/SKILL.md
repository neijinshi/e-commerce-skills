---
name: amazon-fba-health
description: "FBA 库存健康分析：计算可售天数 FOS、断货风险、冗余/积压、库龄（181/271/365 天）风险与长期仓储费预估、IPI 预估分，并给每个 SKU 补货/控速/降价/移除动作。Use when the user uploads FBA 库存报表 or asks 库存健康 / FBA库存 / 断货风险 / 库龄 / 长期仓储费 / IPI / 库存积压. Upload-and-analyze."
---

# FBA 库存健康分析（amazon-fba-health）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪些 SKU 会断货、哪些积压占钱、库龄费风险多少、先处理谁。
- **自动化程度：上传分析**。只分析上传数据；不下采购单、不创建移除单。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传 FBA 库存报表（可售、在途、库龄、近 30 天销量、单价），问“库存健康吗 / 会不会断货 / 有没有积压 / 库龄费多少”。
- 每周例行库存巡检；接 `amazon-replenishment`（补货量）与 `amazon-excess-inventory`（清货方案）之前先做健康分诊。

## 2. 输入

一行 = 一个 SKU：`sku`、`asin`、`product_name`、`fba_available`（可售）、`inbound`（在途/待入库）、`reserved`、`unsellable`、`aged_181_270`、`aged_271_365`、`aged_365_plus`、`units_30`（近 30 天销量）或 `daily_sales`、`price`、`cogs`、`lead_time_days`。CLI：`--target-days 45`（目标可售天数）、`--lead-time 45`（默认交期）、`--ltsf-271-rate 0.5`、`--ltsf-365-rate 1.0`（每件每月长期仓储费估算）、`--inspect`。模板见 `templates/fba_health_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：`fba_available` 是“可售”还是“总库存”；`units_30` 是近 30 天还是 90 天；库龄字段口径（亚马逊库龄分段）。
2. **识别字段**：
   ```bash
   python3 scripts/fba_health.py --input fba.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/fba_health.py --input fba.csv --outdir <out> --target-days 45 --lead-time 45
   ```
4. **读结果**：`fba_health.json` 的 `summary`（断货风险 / 积压 / 库龄风险数、平均 IPI 预估）与 `skus`（`status`/`action`）。
5. **给结论**：按 `templates/report_template.md` 写库存健康简报；需老板拍板补货/清货/移除。
6. **交接**：补货 → `amazon-replenishment`；滞销 → `amazon-excess-inventory`；采购资金 → `amazon-procurement`。

## 4. 判定规则

```
日均销量 = units_30 ÷ 30（或 daily_sales）
可售天数 FOS = fba_available ÷ 日均销量
含在途天数 = (fba_available + inbound) ÷ 日均销量
断货日期 ≈ 今天 + FOS
冗余库存 = max(0, fba_available + inbound − 日均销量 × target_days)
库龄件数 = aged_181_270 + aged_271_365 + aged_365_plus
预估长期仓储费 = aged_271_365 × ltsf_271 + aged_365_plus × ltsf_365
```

| 状态 | 条件 | 动作 |
|---|---|---|
| 断货风险 | FOS < 7 天 | 紧急补货/空运/提价控速 |
| 库存偏低 | 7 ≤ FOS < 交期（或 < target_days×0.5） | 尽快下单补货 |
| 库龄风险 | aged_365_plus > 0 或 aged_271_365 > 0 | 优先清库龄/促销/移除 |
| 积压 | 含在途天数 > target_days×2.5 或 库龄占比 > 30% | 降价促销/清货/停止补货 |
| 滞销/无销量 | 日均销量 = 0 且 可售 > 0 | 按 `amazon-excess-inventory` 处理 |
| 健康 | 其余 | 正常按计划补货 |

IPI 预估（0–100）：售出率 30% + 冗余占比 30% + 不可售占比 20% + 库龄占比 20%。

## 5. 老板视角输出

- 一句话结论：断货风险几个、积压几个、库龄费多少、最紧急的 SKU。
- 健康总览（断货/偏低/健康/积压/库龄/滞销数、总可售、总在途、IPI 预估）。
- SKU 明细表（FOS / 含在途天数 / 断货日期 / 冗余 / 库龄 / 费用 / 状态 / 动作）。
- 动作清单按紧急度排序。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `fba_health.xlsx` | 01-库存健康总览、02-SKU健康明细、03-库龄风险、04-动作清单、05-说明 |
| `fba_health.json` | 机器可读结果 |
| `fba_health.md` | 老板简报草稿 |

## 7. 常见坑

- 把“在途”算进可售：在途没入仓前不计可售，只用于判断是否要补。
- 用近 7 天销量估算：波动大，默认用近 30 天。
- 忽略库龄分段：271+ / 365+ 天的仓储费贵很多，优先清。
- 断货期间销量失真：FOS 会越算越长，需人工判断。

## 参考

- `references/sop.md`：字段、公式、状态、动作、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/fba_health_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
