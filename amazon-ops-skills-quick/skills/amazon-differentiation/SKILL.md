---
name: amazon-differentiation
description: "基于竞品属性/卖点矩阵做产品差异化分析：计算每个属性的市场渗透率与 Top 竞品渗透率，识别饱和点、空白机会、基础项缺口与自有独有卖点，输出差异化方向、定位建议与 VOC 痛点对照。Use when the user uploads 竞品属性/卖点表 or asks 差异化 / 产品差异化 / 卖点对比 / 找空白点 / 定位. Upload-and-analyze."
---

# 产品差异化分析（amazon-differentiation）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：打哪个差异化点、哪些是基础项必须补、哪些是红海别碰。
- **自动化程度：上传分析**。只分析上传数据；不登录后台、不改 Listing。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传竞品属性/卖点表（ASIN、品牌、价格、评分 + 若干属性列），问“怎么差异化 / 竞品都有什么卖点 / 哪里是空白”。
- 立项评估后确定差异化的具体方向；或 Review 分析 → 差异化方案。

## 2. 输入

`--input competitors.csv`：一行一个竞品（可含自家产品一行，用 `is_own` 列标记）。元数据列：`asin`、`brand`、`price`、`rating`、`reviews`、`monthly_revenue`、`is_own`；其余列自动视为属性列：

- **二元属性列**：取值 0/1、是/否、yes/no、✓/× —— 视为“有无该属性”。
- **分类属性列**（如 material、color）：每个取值拆成一个特征 `列名=取值`。

可选 `--pain-points pain.csv`（字段 `theme` / `mentions`）：VOC 痛点对照，列出痛点并按提及次数排序。

模板见 `templates/differentiation_input_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **准备属性表**：把每个竞品是否有某卖点/属性填成 0/1；分类属性直接填文字（waffle / linen / polyester）。
2. **识别字段**：
   ```bash
   python3 scripts/differentiation.py --input <comp.csv> --inspect
   ```
   若自动识别属性列不符合预期，可用 `--attributes "hookless,mold_resistant,material"` 显式指定。
3. **运行**：
   ```bash
   python3 scripts/differentiation.py --input <comp.csv> --outdir <out> --pain-points <pain.csv> --category "Shower Curtain"
   ```
4. **读结果**：`differentiation.json` 的 `summary.blank_opportunities`、`summary.basic_gaps`、`summary.unique_usp`。
5. **给结论**：按 `templates/report_template.md` 写差异化建议与定位语。
6. **交接**：差异化卖点 → `amazon-listing-writer`（标题/五点主推）；图片 → `amazon-image-planner`。

## 4. 判定规则

| 渗透率（竞品拥有比例） | 含义 | 我方可做？ | 判定 |
|---|---|---|---|
| ≥70% | 饱和点 / 行业标配 | 是 / 否 | 行业标配（必须满足，但不构成差异化） |
| 40%–70% | 常见属性 | 否 | 基础项缺口（必须补） |
| 40%–70% | 常见属性 | 是 | 常见卖点（可讲但不独特） |
| <40% | 稀有属性 | 否 | **空白机会**（竞品少，可切入） |
| <40% | 稀有属性 | 是 | **独有卖点 / 差异化亮点** |

## 5. 老板视角输出

- 一句话结论：最值得打的 1–2 个差异化方向。
- 空白机会（竞品少、我方可做）。
- 基础项缺口（竞品都有、我方没有，必须补）。
- 独有卖点（我方有、竞品少，适合放进标题/主图）。
- 饱和点（不要当卖点讲）。
- 定位建议与 VOC 痛点的对应关系。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `differentiation.xlsx` | 01-差异化总览、02-属性渗透矩阵、03-竞品属性明细、04-VOC痛点（可选）、05-说明 |
| `differentiation.json` | 机器可读结果 |
| `differentiation.md` | 老板简报草稿 |

## 7. 常见坑

- 属性定义要可判定：把“质量好”改成“加厚 260gsm”这种可验证属性。
- 自家行没标 `is_own`：脚本只做市场渗透，不会算“我方缺口/独有”。
- 渗透率是样本（上传的竞品）口径，Top20 和 Top100 结论可能不同。
- 空白机会≠好卖点：还要看用户是否在意（接 `amazon-review-insights` 的 VOC 痛点）。

## 参考

- `references/sop.md`：字段、渗透率公式、判定、常见坑。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/differentiation_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
