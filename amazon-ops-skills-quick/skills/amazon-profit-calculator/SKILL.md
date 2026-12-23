---
name: amazon-profit-calculator
description: "测算亚马逊单品的真实利润：广告前利润、利润率、盈亏平衡ACOS、目标ACOS、最高CPC、保本价、最低促销价、库存资金占用与ROI，输出 Excel+Markdown 老板简报。Use when the user provides 售价/采购成本/头程/FBA费 or asks 算利润 / 利润测算 / 目标ACOS / 保本价 / 最高CPC / 这个产品能不能做, or before 广告预算/竞价/定价 decisions. Upload-and-analyze; no auto changes."
---

# 产品利润测算（amazon-profit-calculator）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出报表 / 领星 MCP 使用。详见 `references/lingxing-data.md`。
- **使用对象**：老板。结论先行，金额优先，一页纸能看完。
- **自动化程度：上传分析**。只分析用户上传的文件；不自动登录领星/亚马逊后台，不改价、不改广告、不下单。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）（`requirements.txt`）。脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户给出售价、采购成本、头程、FBA 费，问“算一下利润 / 能不能做 / 目标 ACOS 多少 / 保本价多少 / 最高 CPC 多少”。
- 广告、定价、补货类任务开始前，需要先拿到该 SKU 的盈亏平衡 ACOS / 目标 ACOS。
- 用户上传领星利润报表、成本表，要求测算或复核。

## 2. 输入

支持 `.xlsx` / `.csv`，字段可多可少；必填：`sku`、`price`、`cogs`。模板见 `templates/profit_input_template.csv`，完整字段与公式见 `references/sop.md`。

可选但建议提供：头程、包装、FBA 费、仓储费、佣金比例、退货率、退货处理费、转化率、目标 ACOS、目标利润率、库存数量、月销量、goal。

## 3. 工作流

1. **确认口径**：货币是否统一（售价 USD、采购 CNY 时要先换算）；FBA 费是否含旺季附加费；退货率、转化率是实测还是假设。把假设写进报告。
2. **识别字段**：先跑 `--inspect` 看列名识别结果：
   ```bash
   python3 scripts/profit_calculator.py --input <file> --inspect
   ```
   识别不到时，按 `templates/profit_input_template.csv` 改列名或补列。
3. **计算**：
   ```bash
   python3 scripts/profit_calculator.py --input <file> --outdir <out> --goal scale
   ```
   可选 `--goal launch|scale|profit`（默认 scale），`--default-target-acos 0.20`（没有逐 SKU 目标 ACOS 时使用）。
4. **读结果**：看 `profit_model.json` 的 `summary` 与 `warnings`；检查有没有亏损 SKU、漏填成本、目标 ACOS 超过盈亏平衡。
5. **给结论**：按 `templates/report_template.md` 写老板简报；列出需要拍板的事项。
6. **交接**：把 `break_even_acos` / `target_acos` / `max_cpc` 作为下游 `amazon-bid-optimizer`、`amazon-daily-report` 的输入。

## 4. 判断规则

| 情况 | 判断 |
|---|---|
| 广告前利润 ≤ 0 | 亏损（广告前）：先改成本/售价，不要投广告 |
| 目标 ACOS 下利润 < 0 | 目标 ACOS 不可承受：降目标或降本 |
| 目标利润率 < 5% | 利润偏薄 |
| 5%–15% | 健康偏薄 |
| ≥ 15% | 健康 |

目标 ACOS 取值：输入优先；否则 `launch` = 盈亏平衡×100%，`scale` = ×70%，`profit` = ×50%（与内置 `amazon-ads` 的阈值口径一致）。

## 5. 老板视角输出

- 先写“一句话结论”：这个 SKU 赚不赚钱、广告最多能花多少、要不要拍板。
- 拍板表每个 SKU 一行：售价 / 广告前利润 / 盈亏平衡 ACOS / 目标 ACOS / 目标单件利润 / 最高 CPC / 判断。
- 每条建议带影响金额与紧急度；不确定处写“假设 / 需确认”。
- 明细放 Excel 附表，正文只放 Top 结论与 Top 动作。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `profit_model.xlsx` | 01-单品利润模型、02-ACOS 敏感性、03-口径与假设、04-数据提示 |
| `profit_model.json` | 机器可读结果（供下游技能读取） |
| `profit_report.md` | 老板简报草稿 |

## 7. 常见坑

- 把广告前利润率当净利率（它没扣广告费和管理费）。
- 佣金率、FBA 费全类目一刀切；应按站点/类目/尺寸段核对。
- 漏算退货损耗、仓储费、旺季附加费。
- 多币种直接相加。
- 目标 ACOS 当出价用；出价要结合转化率和竞争（见 `amazon-bid-optimizer`）。

## 参考

- `references/sop.md`：字段、公式、判断规则、常见坑。
- `references/lingxing-data.md`：领星报表与领星 MCP 说明。
- `templates/profit_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例输入、预期结果、回归测试 `python3 tests/run_test.py`。
