---
name: amazon-return-analysis
description: "客诉退货分析：汇总退货原因帕累托与根因分类、SKU 退货率与退款损失、退货月度趋势、买家评论/客诉主题，生成回复话术草稿与产品/Listing/包装改进动作。Use when the user uploads 退货报表/客诉记录 or asks 退货分析 / 客诉分析 / 退货率 / 退货原因 / 退款损失 / 售后分析 / 回复话术. Upload-and-analyze."
---

# 客诉退货分析（amazon-return-analysis）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：退货率多少、最大退货原因、损失多少钱、怎么回复、怎么改。
- **自动化程度：上传分析**。只分析上传数据、生成回复草稿；不发送站内信/不发起退款。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传退货报表（原因、数量、退款金额、买家评论）与销量表，问“为什么退货这么多 / 退货损失多少 / 怎么写回复”。
- `amazon-review-insights` 关注好评差评 VOC；本技能关注退货原因、退货率与售后回复。

## 2. 输入

- `--input returns.csv`：`order_id`、`sku`/`asin`、`return_date`、`quantity`、`refund_amount`、`reason`、`condition`（可选：new/unsellable/defective）、`buyer_comment`（可选）。
- 可选 `--sales sales.csv`：`sku`/`asin`、`units_sold`（用于算 SKU 退货率）。
- 可选 `--complaints complaints.csv`：`sku`、`comment`/`text`、`date`（客诉/站内信/差评文本）。
- CLI：`--outdir --return-shipping 5 --min-return-rate 0.05 --inspect`。模板见 `templates/return_input_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：退货数量按“件”还是“单”；退款金额是否含运费；退货日期口径。
2. **识别字段**：
   ```bash
   python3 scripts/return_analysis.py --input returns.csv --sales sales.csv --complaints complaints.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/return_analysis.py --input returns.csv --sales sales.csv --complaints complaints.csv --outdir <out>
   ```
4. **读结果**：`return_analysis.json` 的 `summary`（`top_reason`、`total_loss`、`high_return_rate_skus`）与 `reasons`、`skus`、`complaints`、`replies`。
5. **给结论**：按 `templates/report_template.md` 写售后分析；回复话术需人工确认后发送。
6. **交接**：Listing 描述问题 → `amazon-listing-audit`；质量问题 → `amazon-review-insights`；产品改良 → `amazon-differentiation`。

## 4. 规则

- 根因分类：质量/做工、尺码不符、描述不符、损坏/瑕疵、物流/包装、不喜欢/无需、发错/漏发、其他（按 `reason` + 评论关键词匹配）。
- 帕累托：按原因金额降序，累计占比 ≥80% 的前几项为核心原因。
- SKU 退货率 = 退货件数 ÷ 销量（需销量表）；> `--min-return-rate`（默认 5%）标“高退货率”。
- 损失 = 退款金额 + 退货件数 × 退货处理成本（默认 5/件）。
- 客诉主题：按关键词统计（漏/渗水、发霉、太短、尺寸、颜色、挂钩、破/裂、异味、破损、少件、错发、质量、薄），给原文摘录。

## 5. 老板视角输出

- 一句话结论：退货件数、退款金额、总损失、最大原因、哪个 SKU 退货率最高。
- 退货原因帕累托表。
- SKU 退货率表。
- 客诉主题与原文摘录。
- 回复话术草稿与改进动作表。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `return_analysis.xlsx` | 01-退货总览、02-退货原因帕累托、03-SKU退货率、04-客诉主题、05-回复话术与改进、06-说明 |
| `return_analysis.json` | 机器可读结果 |
| `return_analysis.md` | 老板简报草稿 |

## 7. 常见坑

- 只看退货数量不看退款金额：金额更反映损失。
- 退货率不看分母（销量）：不同 SKU 销量差异大。
- 买家评论里有可归因的根因（如 “too short” → 尺寸描述不清），要回写到 Listing 与尺寸图。
- 回复话术需遵守亚马逊站内信规则（14 天内、不索评、不站外引流）。

## 参考

- `references/sop.md`：字段、分类、公式、回复模板。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/return_input_template.csv`、`templates/sales_template.csv`、`templates/complaints_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
