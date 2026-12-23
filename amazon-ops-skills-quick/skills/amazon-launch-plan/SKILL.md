---
name: amazon-launch-plan
description: "为新品的 90 天推广做计划：拆成冷启动/爬坡/放量/稳定四阶段，给出阶段目标与里程碑、分阶段广告投放与预算分配、关键词与竞价基准、90 天备货与补货节点，以及单品盈亏测算。Use when the user uploads 新品资料/成本/预算 or asks 新品推广计划 / 90天计划 / 新品怎么推 / 上新计划 / 推广节奏. Upload-and-analyze."
---

# 新品推广计划（amazon-launch-plan）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：90 天分几段、每段目标、广告投多少、什么时候补货、要不要备货。
- **自动化程度：上传分析**。只输出计划；不在后台建活动、不下采购单。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 新品上架前：给出 90 天推广路线图（与 `amazon-ads-architecture` 的搭建细节互补，本技能是阶段节奏）。
- 用户提供产品价格、成本、库存、月广告预算，问“新品怎么推 / 90 天计划”。

## 2. 输入

`--input product.csv`：一行一个新品。字段：`sku`、`product_name`、`price`、`cogs`（必填）；`freight`、`packaging`、`fba_fee`、`referral_rate`、`return_rate`、`cvr`、`target_acos`、`inventory_units`、`monthly_ad_budget`、`target_daily_units`、`lead_time_days`、`launch_date`、`keywords`（分号分隔）。可选 `--keywords kw.csv`。

CLI：`--start-date 2026-12-17`（不传用 launch_date / 当天）、`--target-daily-units 10`（未填时使用）、`--inspect`。模板见 `templates/launch_plan_template.csv`，阶段与里程碑见 `references/sop.md`。

## 3. 工作流

1. **确认三个数**：目标 ACOS（利润测算）、目标日均单量、月广告预算；库存与交期。
2. **识别字段**：
   ```bash
   python3 scripts/launch_plan.py --input product.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/launch_plan.py --input product.csv --start-date 2026-12-17 --outdir <out>
   ```
4. **读结果**：`launch_plan.json` 的 `summary`：`max_cpc`、`target_acos`、四阶段 `phases`、`reorder_date`、`inventory_gap`。
5. **给结论**：按 `templates/report_template.md` 写 90 天路线图；需老板拍板首批备货与广告预算。
6. **交接**：广告搭建细节 → `amazon-ads-architecture`；Listing → `amazon-listing-writer`；图片 → `amazon-image-planner`；补货 → `amazon-replenishment`；到期复盘 → `amazon-launch-review`。

## 4. 四阶段

| 阶段 | 天数 | 日均单量目标 | 广告预算占比 | 重点 | 里程碑 |
|---|---|---|---|---|---|
| 冷启动 | D1–14 | 30% × 目标 | 30% | Listing 完整、首评（Vine/站内）、自动+精准核心词+ASIN 防御 | 评价 ≥5、评分 ≥4.0、核心词收录 |
| 爬坡 | D15–30 | 60% | 25% | 加词组/广泛拓词、Coupon 5–10% | 评价 ≥15、核心词进前 3 页、ACOS ≤1.5× |
| 放量 | D31–60 | 90% | 30% | 精准放量 + ASIN 进攻 + 否词、冲排名 | 日均 ≥90%、自然单 ≥30%、ACOS ≤1.3× |
| 稳定盈利 | D61–90 | 100% | 15% | 砍低效词、SB 品牌防守、提利润 | 自然单 ≥40%、ACOS ≤ 目标、核心词首页 |

## 5. 老板视角输出

- 一句话结论：90 天打法 + 最关键的一个节点（补货日或预算）。
- 四阶段路线图表。
- 分阶段广告预算与活动。
- 补货节点与备货缺口。
- 里程碑与复盘指标。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `launch_plan.xlsx` | 01-90天路线图、02-广告投放计划、03-预算与目标、04-关键词与竞价、05-库存与补货节点、06-里程碑与复盘指标、07-说明 |
| `launch_plan.json` | 机器可读结果 |
| `launch_plan.md` | 老板简报草稿 |

## 7. 常见坑

- 没算盈亏平衡就定目标 ACOS：广告越投越亏。
- 备货未考虑 90 天爬坡曲线：只按首月日均备货会断货，按成熟日均备货会积压。
- 交期没算进补货节点：下单日晚于断货日就是空运/断货。
- 阶段目标一刀切：每个阶段日均目标、评论、ACOS 容忍度不同。
- 库存不足还在猛投广告。

## 参考

- `references/sop.md`：阶段定义、公式、里程碑、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/launch_plan_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
