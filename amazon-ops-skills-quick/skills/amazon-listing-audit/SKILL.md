---
name: amazon-listing-audit
description: "对现有亚马逊 Listing 做 A9 + COSMO + Alexa for Shopping 三维体检：主标题（≤75字符）/副标题（≤125字符）/完整标题（≤200）、Search Terms 字节与关键词覆盖、五点/描述/图片/视频/A+/评分/价格/违规词，并检查 COSMO 语义概念（材质/尺寸/场景/人群/功能痛点/包装/洗护/安装）覆盖与 Alexa for Shopping 智能导购问答可回答性，输出分项评分、问题清单与修改建议 Excel+Markdown。Use when the user uploads 现有 Listing/文案 or asks Listing 诊断 / 优化转化 / 文案体检 / 关键词覆盖 / COSMO / Alexa 智能导购. Upload-and-analyze."
---

# Listing 诊断优化（amazon-listing-audit）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP Listing/关键词导出或领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。先给综合分、A9/COSMO/Alexa 分项分、最该改的 3 项、对转化的影响，再给逐项清单。
- **自动化程度：上传分析**。只诊断与建议；不自动修改 Listing。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 用户上传现有 Listing（主标题/副标题/标题/五点/描述/搜索词/图片数）或说“诊断 Listing / 优化转化 / 文案体检 / 关键词覆盖 / COSMO / Alexa 智能导购”。
- 销量下滑诊断指向“转化下滑”后，进一步定位 Listing 问题。
- 上新前/大促前的 Listing 检查；拿到 `amazon-listing-writer` 草稿后做复核。

## 2. 输入

一行一个 Listing：sku、asin、brand、**main_title（主标题）**、**subtitle（副标题）**、title（完整标题/旧版单标题）、bullets（`||` 或分号分隔，或 bullet_1..5 列）、description、search_terms、images、video、a_plus、price、rating、reviews、category。只给 `title` 时脚本会按分隔符/字数自动拆分主副标题并提示。模板见 `templates/listing_input_template.csv`，规则见 `references/sop.md`。列名支持宽松模糊匹配（中英文别名/单复数/同义词/容错），先跑 `--inspect` 确认。

可选：`--keywords <词库.csv>`、`--competitor-median-price <价格>`。

## 3. 工作流

1. **确认口径**：站点/类目/语言；关键词表来源；竞品价格是否同规格。
2. **识别字段**：
   ```bash
   python3 scripts/listing_audit.py --input <listing.csv> --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/listing_audit.py --input <listing.csv> --keywords <keywords.csv> --competitor-median-price 29.99 --outdir <out>
   ```
4. **读结果**：看 `01-诊断总览` 的综合分/A9 分/COSMO 分/Alexa 导购分/结论/主要问题；`02-问题清单` 按维度+高→中→低；`03-关键词覆盖` 看主标题/副标题缺口；`05-COSMO语义覆盖` 与 `06-Alexa智能导购问答` 看语义与问答缺口。
5. **给优先级**：先改高风险（违规词、超长、缺图、缺五点、Search Terms 违规），再改主标题核心词/关键词覆盖，最后补 COSMO 场景/人群/属性与 Alexa 问答事实。
6. **输出**：按 `templates/report_template.md` 写老板简报；需要改文案时交给 `amazon-listing-writer`。

## 4. 算法逻辑（A9 + COSMO + Alexa for Shopping）

- **A9（搜索相关性 + 转化基础）**：核心类目词前置在主标题；关键词在主标题/副标题/五点/描述/Search Terms 的覆盖；Search Terms ≤250 字节、不含品牌/ASIN、不与标题大量重复；五点 5 条、描述长度、图片/视频/A+/评分/评论/价格/违规词。
- **COSMO（亚马逊语义常识知识图谱）**：不只看关键词字面，而是看“产品—属性—场景—人群—功能/意图”的概念与关系。Listing 可见文案要明确写出：材质、尺寸/规格、颜色、数量/包装清单、洗护、使用场景、适用人群、功能/痛点解决、安装/兼容、可量化参数；对应 COSMO 关系（USED_WITH / USED_IN_LOCATION / USED_FOR_EVENT / USED_FOR_AUD / USED_BY / CAPABLE_OF / USED_FOR_FUNC 等）。Search Terms 是后台索引，**不计入** COSMO/Alexa 语义覆盖。
- **Alexa for Shopping（智能导购/对话式购物助手）**：买家可以直接问“什么材质/多大/能机洗吗/包含什么/适合谁/怎么装/有什么参数”。诊断 10 类核心问题的可回答性，要求可见文案里有明确、具体、带单位的事实句（功能 → 收益），少用空泛形容词。

## 5. 评分规则

```
综合分 = A9分×45% + COSMO分×30% + Alexa导购分×25%
A9分   = 100 − A9维度 高×10 − 中×5 − 低×2（下限 0）
COSMO分 = 语义概念加权覆盖率（材质15、尺寸15、场景15、功能痛点15、人群10、包装10、洗护10、颜色5、安装5）
Alexa分 = 10 类买家问题中可被可见文案直接回答的比例
≥90 良好；80–89 基本合格；60–79 需优化；<60 需大改
```

标题规则：主标题 ≤75 字符（>75 高、<25 低）、副标题 ≤125 字符（>125 高、缺失低）、主标题 - 副标题合计 ≤200 字符（超长高）、促销/绝对化词高、重复词>2 中、含品牌词中；有词库时 Top 关键词未进主标题中；Top5 关键词未覆盖中。

其他 A9 检查：五点（<4 条高、≠5 中、<100 或 >350 中、无【小标题】中）；五点偏短/偏长；描述（<150 高、<300 中、<600 低）；Search Terms（>250 字节高、含品牌/ASIN 高、含逗号低、与标题重复>30%中）；图片（<5 高、5–6 中）；无视频低；无 A+ 中；评分<4.0 中；评论<50 低；价格高于竞品中位>10% 中；违规词高。

## 6. 老板视角输出

- 一句话：综合分、结论、最该改的 3 项。
- 分项分：A9 / COSMO / Alexa 智能导购，以及总览表 + 问题清单（维度/级别/证据/修改建议）。
- 关键词覆盖缺口（主标题/副标题分别标注）。
- COSMO 语义覆盖缺口与 Alexa 智能导购问答缺口。
- 修改优先级（先合规/高风险，再主标题与关键词覆盖，再 COSMO/Alexa 语义与问答）。

## 7. 输出文件

| 文件 | 内容 |
|---|---|
| `listing_audit.xlsx` | 01-诊断总览、02-问题清单、03-关键词覆盖、04-文案明细、05-COSMO语义覆盖、06-Alexa智能导购问答、07-说明 |
| `listing_audit.json` | 机器可读结果（含 scores / issues / cosmo_coverage / alexa_qa / coverage） |
| `listing_audit_report.md` | 老板简报草稿 |

## 8. 常见坑

- 只看标题不看五点/图片/A+；只看关键词覆盖率不看语义概念覆盖。
- 把“描述里出现过”当关键词已覆盖（主标题/副标题/Search Terms 权重更高）。
- 用 Search Terms 里的词充当 COSMO/Alexa 语义覆盖（后台词不是买家可见文案）。
- 忽略违规词下架风险、评分/评论门槛、价格对比不同规格。
- 建议添加无依据的认证/功效；只写“premium/high quality”这类不可引用空话。

## 参考

- `references/sop.md`：阈值、评分、A9/COSMO/Alexa 检查、覆盖口径、常见坑。
- `references/image-rules.md`：亚马逊主图/副图要求（来自内置 amazon-image-studio）。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `templates/listing_input_template.csv`、`templates/keywords_template.csv`、`templates/report_template.md`。
- `tests/`：样例、预期结果、`python3 tests/run_test.py`。
