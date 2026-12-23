---
name: amazon-image-planner
description: "为主图与副图（6–8 张）做策划：按亚马逊图片合规规则输出主图要求与检查清单、每张副图的分镜（目标/画面内容/文案要点/对应关键词/合规注意），并生成拍摄设计需求单与卖点关键词映射。Use when the user uploads 产品资料 or asks 图片策划 / 主图 / 副图 / 拍摄需求 / 图片设计 / 视觉策划. Upload-and-analyze."
---

# 主图副图策划（amazon-image-planner）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：主图怎么做、7 张副图各拍什么、文案写什么、交给谁拍。
- **自动化程度：上传分析**。只输出图片策划与需求单；不生成图片、不上传后台。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。
- **关于生成图片**：若当前环境提供 `vibe_seller_generate_image` 工具可据本策划生成图片；没有该工具时把需求单交给设计/摄影执行。详见 `references/image-rules.md`。

## 1. 什么时候用

- 新品上架（`amazon-listing-writer` 之后）：有产品资料，需要一套主图 + 副图策划与拍摄需求。
- 老品转化差：`amazon-listing-audit` 建议“换主图/补场景图”后，用本技能出具体分镜。

## 2. 输入

一行 = 一个 SKU：`sku`、`product_name`、`category`、`material`、`size`、`color`、`target_audience`、`pain_points`（分号分隔）、`usage_scenarios`（分号分隔）、`main_usp`（分号分隔）、`brand_tone`、`keywords`（分号分隔）、`accessories`、`care_instructions`、`certifications`。模板见 `templates/image_plan_template.csv`，规则见 `references/sop.md` 与 `references/image-rules.md`。

## 3. 工作流

1. **补齐事实**：产品真实参数/卖点/场景必须来自产品资料，不能编造。
2. **识别字段**：
   ```bash
   python3 scripts/image_planner.py --input <facts.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/image_planner.py --input <facts.csv> --outdir <out>
   ```
   可选 `--shots 7`（副图数量 5–7，默认 7）。
4. **读结果**：`image_plan.json` 的 `summary`、`plans[0].slots`（每张图的画面/文案/关键词）。
5. **给结论**：按 `templates/report_template.md` 写视觉策略；把 `04-拍摄设计需求单` 交给摄影/设计。
6. **交接**：文案定稿 → `amazon-listing-writer`；A+ 用图 → `amazon-aplus-planner`；上线后诊断 → `amazon-listing-audit`。

## 4. 图片规则（脚本内置检查清单）

- **主图**：纯白背景（RGB 255,255,255）；产品占画面 ≥85%；不加文字/水印/logo/边框/拼图/道具；只展示实际售卖物品；清晰、打光均匀。
- **副图**：可含文字但需可读、不夸大；尺寸图标注单位；场景图不误导；不建议盗用竞品素材。
- **规格**：建议 ≥2000px 长边（支持放大镜），最长边 ≤10000px；JPG/PNG；sRGB。

## 5. 老板视角输出

- 一句话结论：视觉核心策略（主图 + 副图主线）。
- 主图要求与合规检查清单。
- 副图分镜表（6–8 张）：目标 / 画面内容 / 英文文案要点 / 对应关键词 / 优先级。
- 拍摄与设计需求单。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `image_plan.xlsx` | 01-图片规划总表、02-主图合规检查、03-关键词与卖点映射、04-拍摄设计需求单、05-说明 |
| `image_plan.json` | 机器可读结果 |
| `image_plan.md` | 老板简报草稿 |

## 7. 常见坑

- 主图放文字/水印/边框/拼图：会被亚马逊下架或降权。
- 主图产品占画面太小（<85%）：点击率低。
- 副图堆满文字：移动端看不清；一张图只讲一件事。
- 尺寸图不标单位（英寸/cm）。
- 场景图与实物不符：引发“与描述不符”退货。

## 参考

- `references/sop.md`：分镜逻辑、字段、常见坑。
- `references/image-rules.md`：亚马逊图片要求与合规清单。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/image_plan_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
