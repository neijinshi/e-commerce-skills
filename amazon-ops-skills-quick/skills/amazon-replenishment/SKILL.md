---
name: amazon-replenishment
description: "根据库存、在途、近7/14/30/60/90天销量、采购/物流/入仓周期、安全库存、MOQ与装箱数，计算日均销量、可售天数、预计断货日、建议补货量、建议下单日与下单金额，输出 Excel+Markdown 老板补货计划。Use when the user uploads 库存/销量数据 or asks 该补货了吗 / 补货预测 / 库存够不够 / 什么时候下单 / 补多少. Upload-and-analyze."
---

# 智能补货预测（amazon-replenishment）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 库存明细/FBA 库存/补货建议导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给“哪几个 SKU 要断货、要花多少钱、什么时候下单”，再给明细。
- **自动化程度：上传分析**。只输出补货建议；不自动下采购单、不改库存。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传库存/销量表，问“该补货了吗 / 补多少 / 什么时候下单 / 会不会断货”。
- 日报发现“库存不足”异常后，需要出具补货计划。
- 旺季前/大促前的备货评审。

## 2. 输入

库存表（一行一个 SKU）：FBA 可售、FBA 待入库、采购在途、采购周期、物流天数、入仓天数、安全库存天数、7/14/30/60/90 天销量、断货天数、MOQ、装箱数、采购单价、目标覆盖天数。模板见 `templates/inventory_input_template.csv`，字段与公式见 `references/sop.md`。

也可用 `--sales-daily` 传入每日销量表（date、asin/sku、units）自动计算窗口销量。

## 3. 工作流

1. **确认口径**：今天日期（`--today` 可指定）；总周期是否含采购+物流+入仓；在途是否已发；是否为旺季/促销。
2. **识别字段**：
   ```bash
   python3 scripts/replenishment.py --input <inventory.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/replenishment.py --input <inventory.csv> --outdir <out> --today 2026-12-14 --target-cover-days 60
   ```
4. **读结果**：先看 `01-补货计划` 的紧急度与建议下单日；再看 `02-库存健康` 的可售天数/覆盖天数。
5. **人工复核**：旺季/促销/新品/停售/SKU 组合装要单独说明；不要机械套公式。
6. **输出**：按 `templates/report_template.md` 写老板简报；列出需要拍板的采购金额与加急/空运选项。

## 4. 计算规则（亮线）

```
总周期 = 采购天数 + 物流天数 + 入仓天数
库存位置 = FBA可售 + FBA待入库 + 采购在途
可售天数 = FBA可售 ÷ 日均销量
目标库存 = 日均销量 × 目标覆盖天数
建议补货量 = max(0, 目标库存 − 库存位置)，向上取整到装箱数且 ≥ MOQ
建议下单日 = 今天 + (可售天数 − 总周期 − 安全库存天数)
```

紧急度：断货风险（可售天数 < 总周期）→ 立即下单 → 7天内下单 → 关注 → 充足。

日均销量按 7/14/30/60/90 天加权（35%/25%/25%/10%/5%）；30 天窗口用 `30 − 断货天数` 修正。

## 5. 老板视角输出

- 一句话：几个 SKU 要补货、总下单金额、需立即处理的 SKU。
- 补货计划表：SKU、日均销量、可售、可售天数、总周期、建议下单日、建议补货量、下单金额、紧急度。
- 需要拍板：现在批多少采购金额；是否空运/提价控速；是否跟供应商加急。
- 假设与风险：目标覆盖天数、安全库存、旺季/促销、船期。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `replenishment_plan.xlsx` | 01-补货计划、02-库存健康、03-说明、04-数据提示（可选） |
| `replenishment_plan.json` | 机器可读结果 |
| `replenishment_report.md` | 老板简报草稿 |

## 7. 常见坑

- 断货期间销量为 0 → 用 `stockout_days_30` 修正，否则低估需求。
- 新品/停售品/组合装套公式。
- 旺季/促销前不人工上调；大促后按峰值补货。
- 物流旺季排队、入仓慢；总周期按当前实际。
- 忘记 MOQ/装箱数取整。
- 在途未发却计入可用库存。
- 忽略 FBA 仓容/IPI 限制。

## 参考

- `references/sop.md`：公式、紧急度、老板输出、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/inventory_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
