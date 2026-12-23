---
name: amazon-ads-review
description: "广告结构复盘：按活动做效率分层（明星/高ACOS/僵尸/潜力/未投放）、计算预算集中度、撞预算与浪费占比、结构健康分，输出重构方案（合并/拆分/暂停/新增/预算再分配）与执行动作清单。Use when the user uploads 广告活动报表 or asks 广告结构复盘 / 广告架构复盘 / 广告活动分析 / 重构广告 / 广告预算分配是否合理. Upload-and-analyze."
---

# 广告结构复盘（amazon-ads-review）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：结构哪里有问题、哪些活动该停/该加、预算怎么重新分。
- **自动化程度：上传分析**。只输出复盘与重构建议；不在后台暂停/改预算/改竞价。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传广告活动报表（活动 / 类型 / 预算 / 曝光 / 点击 / 花费 / 销售额 / 订单），问“广告结构有没有问题 / 怎么重构 / 预算分得合不合理”。
- 月度/季度广告复盘；`amazon-ads-search-term-analysis` 诊断完搜索词后，看结构层面的问题。
- 具体调价接 `amazon-bid-optimizer`；否词拓词接 `amazon-negative-targeting`。

## 2. 输入

一行 = 一个广告活动。字段：`campaign`（必填）、`campaign_type`（SP/SB/SD）、`targeting_type`（auto/manual/品牌/商品投放…）、`budget`（日预算）、`impressions`、`clicks`、`spend`、`sales`、`orders`、`days_active`（可选，默认 `--days 30`）。模板见 `templates/ads_review_template.csv`，规则见 `references/sop.md`。

CLI：`--target-acos 0.20`、`--days 30`、`--inspect`。

## 3. 工作流

1. **确认口径**：时间窗与 `days_active` 一致；`budget` 是日预算；目标 ACOS 来自 `amazon-profit-calculator`。
2. **识别字段**：
   ```bash
   python3 scripts/ads_review.py --input campaigns.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/ads_review.py --input campaigns.csv --outdir <out> --target-acos 0.20 --days 30
   ```
4. **读结果**：`ads_review.json` 的 `summary.structure_score`、`summary.top_action`、`campaigns`（`layer`/`action`）、`restructure_plan`。
5. **给结论**：按 `templates/report_template.md` 写重构方案与执行清单。
6. **交接**：搜索词层面 → `amazon-ads-search-term-analysis` / `amazon-negative-targeting`；调价 → `amazon-bid-optimizer`；新建活动 → `amazon-ads-architecture`。

## 4. 分层与结构分

| 分层 | 条件 | 建议动作 |
|---|---|---|
| 明星活动 | ACOS ≤ 目标 且 花费 ≥ 5% 总花费 | 若撞预算（利用率≥95%）加预算 20–30%，否则维持 |
| 潜力活动 | ACOS ≤ 目标 且 花费 < 5% | 逐步加预算/提竞价放量 |
| 高 ACOS | ACOS > 1.5× 目标 | 查搜索词、降竞价 20%、否词 |
| 观察 | 目标 < ACOS ≤ 1.5× 目标 | 小步优化 Listing/竞价 |
| 僵尸活动 | 订单 = 0 且 花费 ≥ 20 | 暂停并复盘 |
| 未投放 | 花费 = 0 | 检查状态/预算/审核 |

`structure_score`（0–100，越高越健康）= 100 − 集中度扣分 − 浪费占比扣分 − 高ACOS扣分 − 结构单一扣分 − 撞预算错失扣分。

## 5. 老板视角输出

- 一句话结论：结构分 + 最大问题 + 第一动作。
- 活动效率分层表（每个活动一行）。
- 预算集中度、撞预算、浪费占比。
- 重构方案（现状 → 建议）与执行动作清单（含优先级）。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `ads_review.xlsx` | 01-结构总览、02-活动效率分层、03-预算集中度与撞预算、04-重构方案、05-执行动作清单、06-说明 |
| `ads_review.json` | 机器可读结果 |
| `ads_review.md` | 老板简报草稿 |

## 7. 常见坑

- 预算与时间窗不匹配（日预算 × 天数 ≠ 花费）导致利用率误判。
- 把新活动（上线 <7 天）当僵尸：样本不足先观察。
- 只看 ACOS 不看花费规模：小花费高 ACOS 优先级低。
- 集中度过高（单活动 >50% 花费）风险大：一停全停。

## 参考

- `references/sop.md`：分层、评分、重构逻辑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/ads_review_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
