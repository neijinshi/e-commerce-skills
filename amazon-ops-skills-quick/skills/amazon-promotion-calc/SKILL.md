---
name: amazon-promotion-calc
description: "促销活动测算：针对 Coupon / 秒杀 / 专享折扣 / 满减等促销，计算促销价单件利润、活动期间盈亏、盈亏平衡需要多少销量增量、不同增量情景的敏感性，并给出划算/谨慎/亏本判定与活动规则建议。Use when the user uploads 促销方案/成本数据 or asks 促销测算 / 活动划不划算 / 折扣 / 促销预算 / 秒杀值不值 / 要卖多少单回本. Upload-and-analyze."
---

# 促销活动测算（amazon-promotion-calc）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：这个活动划不划算、要卖多少单才回本、最多能让多少折扣。
- **自动化程度：上传分析**。只分析上传数据；不创建活动、不改价。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户给出促销方案（折扣率/直降/费用/天数/预估增量），问“这个活动划不划算 / 秒杀值不值 / 亏不亏”。
- 报名秒杀/Deal/大促前测盈亏；`amazon-pricing-strategy` 定价后测算促销价；`amazon-deal-planning` 的大促单 SKU 测算可复用本技能。

## 2. 输入

一行 = 一个促销方案（SKU × 活动类型）。字段：`sku`、`product_name`、`price`、`cogs`、`freight`、`packaging`、`fba_fee`、`referral_rate`（默认 15%）、`promo_type`、`discount_rate`（折扣率 0–1 或 20%）或 `discount_amount`（直降金额）、`promo_fee`（活动固定费用）、`per_unit_fee`（单件额外费用）、`baseline_daily_units`、`duration_days`、`expected_lift`（预估销量倍数，默认 2.0）、`extra_ad_spend`。模板见 `templates/promotion_template.csv`，公式见 `references/sop.md`。

## 3. 工作流

1. **确认口径**：促销价是否叠加优惠券；活动费用是否含报名费/佣金；预估增量来自历史活动/同类活动。
2. **识别字段**：
   ```bash
   python3 scripts/promotion_calc.py --input promo.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/promotion_calc.py --input promo.csv --outdir <out>
   ```
4. **读结果**：`promotion_calc.json` 的 `summary`、`promos`（`verdict`、`break_even_lift`、`profit_delta`、`sensitivity`）。
5. **给结论**：按 `templates/report_template.md` 写活动测算表与建议。
6. **交接**：活动期广告预算 → `amazon-bid-optimizer`；大促整体作战 → `amazon-deal-planning`；活动后复盘 → `amazon-periodic-report`。

## 4. 公式与判定

```
变动成本 = cogs + freight + packaging + fba_fee
平时单件利润 = price − max(price×佣金率, 0.30) − 变动成本
促销价 = price − discount_amount（或 price × (1 − discount_rate)）
促销单件利润 = 促销价 − max(促销价×佣金率, 0.30) − 变动成本 − per_unit_fee
基准销量 = baseline_daily_units × duration_days
预估销量 = 基准销量 × expected_lift
活动总费用 = promo_fee + extra_ad_spend
基准利润 = 基准销量 × 平时单件利润
活动利润 = 预估销量 × 促销单件利润 − 活动总费用
利润变化 = 活动利润 − 基准利润
盈亏平衡倍数 = (基准利润 + 活动总费用) ÷ (基准销量 × 促销单件利润)
```

判定：利润变化 ≥ 0 → **划算**；利润变化 > −5%×基准利润 → **谨慎**；否则 **亏本**（或促销单件利润 ≤ 0 且预估销量下仍亏 → 亏本）。

## 5. 老板视角输出

- 一句话结论：几个活动划算/谨慎/亏本、总利润变化多少。
- 活动盈亏测算表：SKU / 促销价 / 促销单件利润 / 基准利润 / 活动利润 / 变化 / 盈亏平衡倍数 / 判定。
- 敏感性分析（1.0× / 1.5× / 2× / 3× / 5× 增量）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `promotion_calc.xlsx` | 01-活动盈亏测算、02-盈亏平衡增量、03-敏感性分析、04-说明 |
| `promotion_calc.json` | 机器可读结果 |
| `promotion_calc.md` | 老板简报草稿 |

## 7. 常见坑

- 忘记算活动固定费用（报名费/服务费）与额外广告费。
- 用“折扣前利润”对比“折扣后利润”时没算增量：折扣亏的钱要靠增量补回来（看盈亏平衡倍数）。
- 预估增量过于乐观：用同类活动历史提升倍数。
- 促销价低于成本还上：每单都亏，越卖越亏。

## 参考

- `references/sop.md`：字段、公式、情景、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/promotion_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
