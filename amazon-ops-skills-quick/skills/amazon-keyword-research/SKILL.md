---
name: amazon-keyword-research
description: "把多渠道关键词（前台搜索、广告报告、领星/卖家精灵导出）合并去重，按统一体系分类（核心大词/精准长尾/属性/功能/场景/人群/痛点/竞品品牌/无关/机会词），计算搜索量、相关性、竞争度、转化与ACOS评分，输出标准关键词库 Excel+Markdown。Use when the user uploads 关键词表/搜索词导出 or asks 关键词词库 / 关键词研究 / 拓词 / 关键词分类 / 关键词优先级. Upload-and-analyze."
---

# 关键词词库构建（amazon-keyword-research）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出报表 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。结论先行，先给机会词与金额，明细放 Excel。
- **自动化程度：上传分析**。只分析上传的关键词表；不自动登录领星/亚马逊后台，不改广告。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传关键词表、搜索词报告、领星关键词排名导出，要求“建词库 / 分个类 / 看看哪些词值得投 / 拓词”。
- Listing 文案、广告拓词、竞价优化之前，需要一份统一的关键词库。
- 用户问“哪些是核心词 / 长尾词 / 场景词 / 痛点词 / 竞品词”。

## 2. 输入

一个或多个 `.xlsx` / `.csv`。至少有关键词列；建议带搜索量、曝光、点击、订单、花费、销售额、相关性、竞争度、建议竞价、品牌、ASIN。模板见 `templates/keyword_input_template.csv`，字段别名与规则见 `references/sop.md`。

可选参数：`--own-brand`、`--brands`、`--rules`（品类正则覆盖）、`--target-acos`（默认 0.20）。

## 3. 工作流

1. **确认口径**：关键词来源（前台/广告/工具）、搜索量口径、是否多站点、是否已有人工分类（`type_hint` 列）。
2. **识别字段**：
   ```bash
   python3 scripts/keyword_library.py --input <file1> [file2 ...] --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/keyword_library.py --input <file1> [file2 ...] --outdir <out> \
       --own-brand "<品牌>" --brands "BrandA,BrandB" --target-acos 0.20
   ```
   品类不同时，用 `--rules category_rules.json` 覆盖分类正则（尤其 `unrelated` 与 `attribute`）。
4. **复核分类**：规则是初筛。重点看 `04-否词候选` 是否误伤相关词、`03-拓词候选` 是否与产品实际属性一致。
5. **输出**：按 `templates/report_template.md` 写老板简报；把 `keyword_library.json` 交给 `amazon-listing-writer`、`amazon-bid-optimizer` 等下游技能。

## 4. 分类与评分规则

- 分类优先级：`type_hint` > 无关词 > 竞品品牌 > 痛点 > 功能 > 人群 > 场景 > 属性 > 核心大词（≤2 词）> 精准长尾。
- 机会词：订单≥2 且 ACOS≤0.75×目标；或订单≥1 且点击≥8 且 ACOS≤0.75×目标；或高搜索量+低竞争；或相关性≥4+搜索量≥中位数。
- 综合分：搜索量 25% + 相关性 15% + 转化 25% + ACOS 效率 20% + 竞争度 15%（缺失项自动重加权）。

## 5. 老板视角输出

- 一页纸：关键词总数、机会词数、否词候选数、分类分布、Top 10 拓词候选。
- 明确说“最值得先做的 3 个词”及理由（搜索量/转化/ACOS 效率/竞争度）。
- 提示需要人工复核的分类（无关词、竞品品牌词）和后续动作。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `keyword_library.xlsx` | 01-标准词库、02-分类汇总、03-拓词候选、04-否词候选、05-词根统计、06-说明 |
| `keyword_library.json` | 机器可读词库（供下游） |
| `keyword_library_report.md` | 老板简报草稿 |

## 7. 常见坑

- 场景正则包含 “shower/bathroom” 会把所有词误判为场景词。
- 竞品品牌词直接否定可能损失比价流量，先标注再决策。
- 同名词不同大小写未合并，指标被拆散。
- 搜索量口径不同（卖家精灵/谷歌/亚马逊）直接相加。
- 机会词不等于立即加价，还要看库存、利润、首页竞争。

## 参考

- `references/sop.md`：分类优先级、正则、机会词、评分、输出说明。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/keyword_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
