---
name: amazon-aplus-planner
description: "策划亚马逊 A+ 品牌内容：按品牌故事、核心卖点三栏、对比表、场景、规格、口碑、认证等标准模块输出模块结构、每个模块的文案要点与英文文案草稿、素材清单和合规检查。Use when the user uploads 品牌/产品资料 or asks A+ 策划 / A+ 内容 / 品牌故事 / A+ 模块 / 详情页设计. Upload-and-analyze."
---

# A+ 品牌内容策划（amazon-aplus-planner）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：A+ 用几个模块、每个模块讲什么、要准备什么素材、文案初稿。
- **自动化程度：上传分析**。只输出 A+ 策划与文案草稿；不上传后台、不生成图片。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 新品上架准备详情页（做完 `amazon-listing-writer` 与 `amazon-image-planner` 之后）。
- 老品转化差：`amazon-listing-audit` 指出“A+ 缺失/信息不足”后，用本技能重做 A+ 方案。
- 品牌备案完成后首次搭 A+ 模板。

## 2. 输入

一行 = 一个产品/品牌。字段：`brand_name`、`product_name`、`category`、`brand_story`、`target_audience`、`pain_points`、`differentiators`（核心卖点，分号分隔）、`keywords`、`material`、`size`、`certifications`、`review_highlights`、`competitor_aplus_notes`、`video_available`。模板见 `templates/aplus_plan_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **补齐事实**：品牌故事、卖点、认证必须真实；没有认证就不写认证。
2. **识别字段**：
   ```bash
   python3 scripts/aplus_planner.py --input <brand.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/aplus_planner.py --input <brand.csv> --outdir <out>
   ```
4. **读结果**：`aplus_plan.json` 的 `summary`、`modules`（模块/布局/文案要点/尺寸）、`copy_drafts`（英文初稿）、`compliance`。
5. **给结论**：按 `templates/report_template.md` 写 A+ 方案；文案草稿交人工润色后上后台。
6. **交接**：素材拍摄接 `amazon-image-planner` 的需求单；合规疑问按 `amazon-compliance-check` 复核；文案与 Listing 对齐 `amazon-listing-writer`。

## 4. 模块与合规

默认 7 个标准模块（可增减）：

| # | 模块 | 亚马逊模块类型 | 讲什么 |
|---|---|---|---|
| 1 | 品牌故事 Banner | Standard Image Header with Text / Standard Logo | brand_story + 品牌调性 |
| 2 | 核心卖点三栏 | Standard Three Images & Text | differentiators 1–3 |
| 3 | 产品对比表 | Standard Comparison Chart | 自家 vs 普通款/系列 |
| 4 | 场景/人群 | Standard Single Image & Sidebar | target_audience + 痛点 |
| 5 | 规格/材质 | Standard Technical Specifications | material/size/care |
| 6 | 口碑/评价 | Standard Product Description Text | review_highlights / 痛点解决 |
| 7 | 认证/包装清单 | Standard Image Header with Text | certifications / accessories |

**合规红线**：不得出现价格/促销/免运费/折扣码；不得出现联系方式、网址、二维码；不得使用“best / #1 / best seller / 100% / guarantee / FDA approved / cure / treat”等绝对化或医疗宣称；不得贬低竞品或使用他人商标；认证必须真实。

## 5. 老板视角输出

- 一句话结论：A+ 结构策略（主推哪个模块/卖点）。
- 模块规划表：模块 / 类型 / 目的 / 文案要点 / 素材 / 尺寸 / 优先级。
- 英文文案草稿（Headline / Subhead / Body）。
- 合规检查结果与待确认项。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `aplus_plan.xlsx` | 01-A+模块规划、02-文案草稿(英文)、03-合规检查、04-素材清单、05-说明 |
| `aplus_plan.json` | 机器可读结果 |
| `aplus_plan.md` | 老板简报草稿 |

## 7. 常见坑

- A+ 里写价格/促销/免运费：审核不通过或流量受限。
- 套模板不改文案：A+ 没转化。
- 图片文字太小、移动端看不清（一屏只讲一个点）。
- 认证/专利无依据地写。
- 品牌故事假大空：用真实品牌起源 + 用户场景。

## 参考

- `references/sop.md`：模块库、文案框架、合规清单。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/aplus_plan_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
