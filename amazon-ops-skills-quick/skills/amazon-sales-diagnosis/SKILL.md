---
name: amazon-sales-diagnosis
description: "诊断亚马逊 ASIN 销量下滑：对比近期与基期的会话、转化率、客单价，分解销售额变化（流量/转化/客单价三效应），结合广告、价格、Buy Box、评分、竞品价格、库存信号，输出归因报告与行动清单 Excel+Markdown。Use when the user says 销量下滑 / 订单下降 / 掉销量 / 流量下跌 or uploads 每日销售数据要求归因. Upload-and-analyze."
---

# 销量下滑诊断（amazon-sales-diagnosis）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 销售/广告/库存导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给“掉了多少、为什么、今天做什么”，金额优先。
- **自动化程度：上传分析**。只分析上传的每日数据；不自动登录后台、不改价/改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户说“XX ASIN 销量下滑 / 订单下降 / 流量掉了 / 掉销量了”。
- 日报发现销售额下降异常，需要进一步归因。
- 大促后/改价后/断货后复盘。

## 2. 输入

一行 = 日期 × ASIN，至少 14 天（近期 7 天 + 基期 7 天）。必填：date、asin/sku、sales；建议带 sessions、orders、units、price；可选 ad 指标、buy_box_pct、fba_available、rating、competitor_price、refund_amount。模板见 `templates/sales_daily_template.csv`，字段与规则见 `references/sop.md`。

## 3. 工作流

1. **确认窗口与口径**：数据是否连续、是否含断货日、是否同一站点/币种；默认近期 7 天 vs 此前 7 天（可用 `--recent/--baseline` 调整）。
2. **识别字段**：
   ```bash
   python3 scripts/sales_diagnosis.py --input <daily.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/sales_diagnosis.py --input <daily.csv> --outdir <out> --recent 7 --baseline 7
   ```
4. **读归因**：看 `01-诊断总览` 的销售额变化、首要归因、异常信号；看 `03-归因分解` 的三效应金额。
5. **给行动**：按 `templates/report_template.md` 写老板简报；每个结论附证据与“调用哪个技能继续查”。
6. **补充验证**：需要时调用 `amazon-ads-search-term-analysis`（广告）、`amazon-review-insights`（差评）、`amazon-listing-audit`（转化）、`amazon-replenishment`（库存）。

## 4. 分解与阈值

```
销售额 = 会话 × CVR × AOV
流量效应   = (近期会话 − 基期会话) × 基期CVR × 基期AOV
转化率效应 = 近期会话 × (近期CVR − 基期CVR) × 基期AOV
客单价效应 = 近期会话 × 近期CVR × (近期AOV − 基期AOV)
```

阈值：销售额 ≤−10%、会话 ≤−20%、CVR ≤−15%、AOV ≤−10%、售价 ±5%、Buy Box −5pp、评分 −0.2、竞品降价 −5%、广告花费/销售额 −30%、广告 CTR/CVR −20%、库存 <7 天。

## 5. 老板视角输出

- 一句话：哪个 ASIN 掉了多少、首要归因、预估窗口损失。
- 归因分解表：流量 / 转化 / 客单价各贡献多少金额。
- 异常信号与证据。
- 行动清单（按影响排序，标注调用技能与待确认）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `sales_diagnosis.xlsx` | 01-诊断总览、02-指标对比、03-归因分解、04-异常信号、05-行动清单、06-说明 |
| `sales_diagnosis.json` | 机器可读结果 |
| `sales_diagnosis_report.md` | 老板简报草稿 |

## 7. 常见坑

- 只看销售额下降就降价；先分清流量还是转化。
- 单日对比波动大；用 7 天窗口。
- orders 与 units 不一致导致 AOV 混入件单价变化。
- 把广告花费下降当好事；它可能是流量下滑原因。
- 断货日未标注：会话/销量断崖可能只是缺货。
- 竞品价格缺失时强行比较。

## 参考

- `references/sop.md`：窗口、分解、阈值、结论映射、常见坑。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/sales_daily_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
