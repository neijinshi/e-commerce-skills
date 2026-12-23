---
name: amazon-lifecycle
description: "产品生命周期管理：基于多月度销量/销售额/利润趋势与上架时长，给每个 SKU 判定导入期/成长期/成熟期/衰退期/清仓淘汰，并输出分阶段经营策略（定价、广告、库存、Listing）与重点 SKU 动作。Use when the user uploads 多月度 SKU 经营数据 or asks 生命周期 / 产品阶段 / 哪些品该清仓 / 产品矩阵 / 老品怎么运营. Upload-and-analyze."
---

# 产品生命周期管理（amazon-lifecycle）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：每个 SKU 现在处在什么阶段、该加码还是该收、资源怎么挪。
- **自动化程度：上传分析**。只分析上传数据；不自动改价/改广告/清库存。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传多个月的 SKU 月度数据（销量、销售额、广告、库存、毛利），问“这些产品各自在什么阶段 / 哪些该淘汰 / 怎么分配资源”。
- 季度/年度产品矩阵复盘；接 `amazon-periodic-report` 之后。

## 2. 输入

一行 = SKU × 期间（月）。字段：`period`（或 `date`）、`sku`（必填其一）、`asin`、`product_name`、`units`（或 `sales`）、`sales`、`sessions`、`ad_spend`、`ad_sales`、`price`、`rating`、`reviews`、`fba_available`、`launch_date`、`margin`（毛利率 0–1，可选）。模板见 `templates/lifecycle_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **准备数据**：至少 3–4 个期间（建议 6 个月）；同一 SKU 的期间要连续。
2. **识别字段**：
   ```bash
   python3 scripts/lifecycle.py --input lifecycle.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/lifecycle.py --input lifecycle.csv --outdir <out>
   ```
   可选 `--decline-threshold -0.15`（衰退判定）、`--growth-threshold 0.10`。
4. **读结果**：`lifecycle.json` 的 `summary.stage_counts`、`products`（每个 SKU 的 `stage`/`strategy`/`reason`）。
5. **给结论**：按 `templates/report_template.md` 写产品矩阵与资源分配建议。
6. **交接**：成长期 SKU → `amazon-ads-architecture` / `amazon-replenishment`；衰退/清仓 → `amazon-excess-inventory`；导入期新品 → `amazon-launch-plan`。

## 4. 阶段判定（按顺序）

| 阶段 | 条件 | 核心策略 |
|---|---|---|
| 导入期 | 上架 ≤3 个月（或观测期 ≤2） | 拉曝光、拿首评、跑通转化 |
| 清仓/淘汰 | 衰退 且（毛利率 <0 或 库存可售天数 >120） | 停止投入、清库存 |
| 衰退期 | 连续 2 期下滑 或 近 3 期 vs 前 3 期 ≤ −15% | 降预算、保利润、不补货 |
| 成长期 | 近 3 期 vs 前 3 期 ≥ +10% | 放量、扩词、加大备货 |
| 成熟期 | 其余（稳定） | 控 ACOS、稳价、防积压 |

## 5. 老板视角输出

- 一句话结论：各阶段 SKU 数、该加码的几个、该处理的几个。
- 阶段判定表（SKU / 阶段 / 近期销量趋势 / 依据）。
- 分阶段策略表（定价/广告/库存/Listing/目标）。
- 重点 SKU 动作清单。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `lifecycle.xlsx` | 01-生命周期总览、02-阶段判定明细、03-分阶段经营策略、04-重点SKU动作、05-说明 |
| `lifecycle.json` | 机器可读结果 |
| `lifecycle.md` | 老板简报草稿 |

## 7. 常见坑

- 只有 1–2 期数据无法判断趋势：先提示补数据。
- 断货造成的销量下滑不是衰退：结合库存/缺货标记判断。
- 季节性产品（如浴帘旺季）Q1 下滑不等于衰退：用同比或多年数据。
- 清仓/淘汰要算库存资金占用与仓储费（接 `amazon-excess-inventory`）。

## 参考

- `references/sop.md`：字段、判定、策略矩阵。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/lifecycle_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
