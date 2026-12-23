---
name: amazon-listing-writer
description: "基于产品事实资料（参数、材质、尺寸、卖点、关键词）生成符合亚马逊规则的 Listing 文案：主标题（≤75字符）+ 副标题（≤125字符，拼接≤200字符）、五点（【Header】+事实）、描述、Search Terms（≤250字节），兼顾 A9 搜索词、COSMO 语义概念与 Alexa for Shopping 智能导购问答，并做敏感词/违规词/关键词覆盖检查，输出 Excel+Markdown 草稿供人工确认。Use when the user uploads 产品资料/卖点/关键词 or asks 写Listing / Listing文案 / 标题优化 / 主副标题 / 五点 / Search Terms. Upload-and-analyze; never auto-upload."
---

# Listing 文案生成（amazon-listing-writer）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 产品档案/关键词库导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板/运营主管。给的是“能直接审阅的草稿 + 合规检查 + 需要确认的事实清单”。
- **自动化程度：上传分析**。基于上传的产品事实生成草稿；**不自动上传/修改 Listing**，必须人工确认后再执行。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传产品资料、卖点、关键词，说“写 Listing / 写标题 / 写主副标题 / 写五点 / 写 Search Terms”。
- 新品上架、老品文案重写、竞品对标后优化文案。
- 需要检查现有文案是否含违规词、关键词是否覆盖。

## 2. 输入

产品事实表（一行一个产品）：product_type（类目核心词）必填；建议提供 material、size、color、pack_count、key_features（`小标题: 描述`，分号分隔）、specs、care、packaging、keywords、claims、certifications。可选：main_title（主标题草稿）、subtitle（副标题草稿）、title_seed（旧版完整标题，脚本会自动拆成主/副标题）、include_brand。模板见 `templates/product_facts_template.csv`，规则见 `references/sop.md`。

可选：`--keywords <词库.csv>`（按搜索量排序选取 Search Terms）、`--competitor-brands "BrandA,BrandB"`。

## 3. 工作流

1. **核对事实**：只使用用户资料里的事实；缺失的字段在报告里标“待确认”，不要补造。
2. **识别字段**：
   ```bash
   python3 scripts/listing_writer.py --input <product_facts.csv> --inspect
   ```
   列名不需要和模板一致：脚本做了宽松模糊匹配（中英文别名、单复数、包含关系、常见同义词、错别字容错）；识别不到时看 `--inspect` 的 `-> None` 并补列。
3. **生成草稿**：
   ```bash
   python3 scripts/listing_writer.py --input <product_facts.csv> --keywords <keywords.csv> --outdir <out>
   ```
4. **审阅检查**：看 `03-合规检查` 的高/中/低问题；看 `02-关键词覆盖` 哪些高搜索量词没覆盖（主标题/副标题分别列示）。
5. **人工润色**：按 `templates/report_template.md` 输出给老板；把待确认事实列出来；**上传前必须用户确认**。
6. **交接**：草稿 JSON 可交给 `amazon-listing-audit` 复核（含 A9 + COSMO + Alexa for Shopping 体检）。

## 4. 文案规则（亮线）

- **标题拆成主标题 + 副标题**：
  - **主标题 ≤75 字符**：核心类目词前置（A9 相关性），后接人群/材质/尺寸/颜色/核心卖点；
  - **副标题 ≤125 字符**：补充卖点小标题、规格、洗护、包装清单（COSMO 属性/场景/人群 + Alexa 智能导购可直接引用的事实）；
  - 用 ` - ` 拼接成完整标题时合计 ≤200 字符。
  - 不写品牌词（除非 `include_brand`）；同一词在完整标题中最多 2 次（超出的会从副标题去掉）；无促销/绝对化词。
  - 可用输入列 `main_title` / `subtitle` 直接提供草稿；只给旧版 `title` / `title_seed` 时脚本按分隔符和字数自动拆分。
- 五点固定 5 条，`【小标题】事实 + 意义`，建议 120–300 字符；每条尽量能直接回答一个买家问题（材质/尺寸/洗护/安装/包装）。
- 描述由事实句组成，建议 ≥600 字符。
- Search Terms ≤250 字节，空格分隔，不含品牌/ASIN，不重复主副标题已覆盖的词。
- 禁止无依据的认证/功效/绝对化/促销词；不写竞品品牌名；具体可量化（尺寸、重量、数量）优于空泛形容词。

## 5. 老板视角输出

- 一句话：这份文案的定位、核心卖点、是否有合规风险。
- 文案草稿（主标题/副标题/完整标题/五点/描述/Search Terms）与字符数（主标题 N/75、副标题 N/125）。
- 合规检查与关键词覆盖缺口。
- 待确认事项：缺失事实、认证/功效依据、人工确认后才上传。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `listing_draft.xlsx` | 01-Listing文案、02-关键词覆盖、03-合规检查、04-事实清单 |
| `listing_draft.json` | 机器可读草稿（main_title / subtitle / title / bullets / description / search_terms） |
| `listing_draft.md` | 草稿 + 检查项 |

## 7. 常见坑

- 补造功能/材质/认证；主标题堆词或把核心词埋到后面；品牌词进标题；主标题超 75 / 副标题超 125；五点无小标题；Search Terms 重复标题/含品牌/超字节；未人工确认就上传。
- 只写“premium/high quality”这类空话，Alexa for Shopping / COSMO 无法引用；应写可量化事实与具体场景。

## 参考

- `references/sop.md`：文案规则、主副标题拆分、合规红线、常见坑。
- `references/image-rules.md`：亚马逊主图/副图要求（来自内置 amazon-image-studio）。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/product_facts_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
