---
name: amazon-pricing-strategy
description: "定价策略分析：按成本底线、目标利润率与竞品价位带计算最低价/建议价/上限价，给价格梯度利润模拟（每档售价的利润与月利润变化）、竞品价位定位与提价/维持/降价建议。Use when the user uploads 成本与竞品价格数据 or asks 定价 / 定价策略 / 卖多少钱 / 要不要降价 / 怎么涨价. Upload-and-analyze."
---

# 定价策略分析（amazon-pricing-strategy）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：每个 SKU 卖多少钱、跟竞品比高还是低、提价/降价能多赚多少。
- **自动化程度：上传分析**。只分析上传数据；不改价、不改促销。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 新品定价；老品要调价（成本涨了/竞品降价/利润太薄），问“定价多少合适 / 要不要降价”。
- `amazon-profit-calculator` 算出成本后，用本技能结合竞品价位带定最终售价；促销前接 `amazon-promotion-calc`。

## 2. 输入

一行 = 一个 SKU：`sku`、`product_name`、`price`（当前售价）、`cogs`、`freight`、`packaging`、`fba_fee`、`referral_rate`（默认 15%）、`target_margin`（默认 15%）、`competitor_min_price`、`competitor_avg_price`、`competitor_max_price`、`monthly_sales`。模板见 `templates/pricing_template.csv`，别名与公式见 `references/sop.md`。

## 3. 工作流

1. **确认成本口径**：汇率统一；FBA 费按尺寸段；竞品价格取同规格/同材质可比款。
2. **识别字段**：
   ```bash
   python3 scripts/pricing_strategy.py --input pricing.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/pricing_strategy.py --input pricing.csv --outdir <out>
   ```
4. **读结果**：`pricing_strategy.json` 的 `summary`、`products`（`suggested_price`、`floor_price`、`ceiling_price`、`action`）。
5. **给结论**：按 `templates/report_template.md` 写定价建议；需老板拍板调价。
6. **交接**：调价后利润复核 → `amazon-profit-calculator`；促销价 → `amazon-promotion-calc`；大促 → `amazon-deal-planning`。

## 4. 公式与规则

```
变动成本 = cogs + freight + packaging + fba_fee
保本价（floor） = 变动成本 ÷ (1 − 佣金率)
目标利润价 = 变动成本 ÷ (1 − 佣金率 − 目标利润率)
竞品参考：min / avg / max
suggested = 目标利润价；若高于竞品均价 × 1.1 → 取 max(保本价, 竞品均价)
ceiling = 有竞品最高价时用竞品最高价，否则 建议价 × 1.2
```

动作：当前价 < 建议价 × 95% → **提价**；当前价 > 建议价 × 105% → **降价/验证溢价**；否则 **维持**。当前价 < 保本价 → **亏损：必须提价或降本**。

## 5. 老板视角输出

- 一句话结论：几个 SKU 建议提价/降价/维持、几个亏损。
- 定价建议表：当前价 / 保本价 / 建议价 / 上限价 / 竞品均价 / 价位位置 / 动作。
- 价格梯度利润模拟（每档售价的利润率与月利润）。
- 假设与风险。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `pricing_strategy.xlsx` | 01-定价建议表、02-价格梯度模拟、03-竞品价位对比、04-说明 |
| `pricing_strategy.json` | 机器可读结果 |
| `pricing_strategy.md` | 老板简报草稿 |

## 7. 常见坑

- 用历史采购成本而忽略头程/FBA/仓储最新费率。
- 竞品价格不可比（尺寸/材质/套装数量不同）。
- 只看利润率不看销量：提价可能导致销量下滑，梯度模拟要用月销量假设。
- 忽略平台佣金最低收费与退货损耗。

## 参考

- `references/sop.md`：公式、价位位置、梯度模拟。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/pricing_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
