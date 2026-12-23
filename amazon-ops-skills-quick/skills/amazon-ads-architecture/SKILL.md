---
name: amazon-ads-architecture
description: "为产品规划亚马逊广告架构：按新品/成长/成熟阶段把月预算分配到自动、手动精准、词组/广泛、商品投放(ASIN)、品牌广告(SB)，输出广告活动清单（命名、匹配方式、初始竞价、日预算、目标、上线节奏）与竞价基准（目标 CPC）。Use when the user uploads 产品/成本/预算资料 or asks 广告架构 / 广告搭建 / 怎么开广告 / 广告预算分配 / 广告计划. Upload-and-analyze."
---

# 广告架构规划（amazon-ads-architecture）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：开哪几个活动、各投多少预算、初始竞价多少、7 天怎么起量。
- **自动化程度：上传分析**。只输出广告搭建方案；不在后台创建活动、不自动改价。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 新品上架前 / 老品广告结构混乱需要重建，用户给出产品、价格、转化率、月预算，问“广告怎么搭 / 广告架构 / 预算怎么分”。
- `amazon-keyword-research` / `amazon-keyword-value` 出了词表与目标 CPC 后，接本技能落成活动结构；上线后调价接 `amazon-bid-optimizer`。

## 2. 输入

`--input products.csv`：一行一个产品。字段：`sku`、`product_name`、`price`（必填）、`cvr`（转化率，默认 10%）、`target_acos`（默认 20%，来自 `amazon-profit-calculator`）、`launch_stage`（新品期/成长期/成熟期，默认 新品期）、`monthly_ad_budget`（月预算，或用 `--monthly-budget` 统一给）、`keywords`（可选，分号分隔核心词）。

`--keywords kw.csv`（可选）：`keyword`、`search_volume`、`cvr`、`relevance`（用于选词与排序）。

模板见 `templates/ads_arch_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **确认三个数**：目标 ACOS（来自利润测算）、转化率（来自历史/类目）、月预算。
2. **识别字段**：
   ```bash
   python3 scripts/ads_architecture.py --input products.csv --keywords kw.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/ads_architecture.py --input products.csv --keywords kw.csv --monthly-budget 3000 --outdir <out>
   ```
4. **读结果**：`ads_architecture.json` 的 `summary` 与 `campaigns`（每个活动的预算/竞价/目标）。
5. **给结论**：按 `templates/report_template.md` 写搭建方案；上线 7 天按 `05-上线7天节奏` 执行。
6. **交接**：上线后 1–2 周拉搜索词报告 → `amazon-ads-search-term-analysis`；调价 → `amazon-bid-optimizer`；否词 → `amazon-negative-targeting`；结构复盘 → `amazon-ads-review`。

## 4. 核心公式与预算分配

```
目标 CPC = 目标 ACOS × 售价 × 转化率
日预算   = 月预算 × 层级占比 ÷ 30
```

| 层级 | 新品期 | 成长期 | 成熟期 | 初始竞价 |
|---|---|---|---|---|
| SP 自动（Discovery） | 25% | 15% | 10% | 0.8 × 目标CPC |
| SP 手动精准（Core） | 30% | 40% | 45% | 1.0 × 目标CPC |
| SP 词组/广泛（Research） | 25% | 15% | 10% | 0.75 × 目标CPC |
| SP 商品投放 ASIN（Defense+Conquest） | 20% | 20% | 20% | 0.9 × 目标CPC |
| SB 品牌推广（需品牌备案） | 0% | 10% | 15% | 1.1 × 目标CPC |

## 5. 老板视角输出

- 一句话结论：开几个活动、月预算怎么分、预计目标 CPC 区间。
- 广告活动架构表（活动名 / 类型 / 匹配 / 竞价 / 日预算 / 目标 / 启动日）。
- 预算分配表。
- 命名规范与 7 天上线节奏。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `ads_architecture.xlsx` | 01-广告活动架构、02-预算分配、03-竞价基准、04-命名规范、05-上线7天节奏、06-说明 |
| `ads_architecture.json` | 机器可读结果 |
| `ads_architecture.md` | 老板简报草稿 |

## 7. 常见坑

- 目标 ACOS 拍脑袋：必须来自 `amazon-profit-calculator`（盈亏平衡/目标 ACOS）。
- 自动广告不否词：很快烧完预算。上线后每周用 `amazon-negative-targeting` 清理。
- 一上来开十几个活动：样本分散、无法优化；新品期先 4 层以内。
- 预算平均分：应按阶段与层级权重分。
- SB 需要品牌备案，未备案不要放在计划里。

## 参考

- `references/sop.md`：层级占比、竞价、命名、节奏、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/ads_arch_template.csv`、`templates/keywords_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
