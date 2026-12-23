---
name: amazon-compliance-check
description: "扫描亚马逊 Listing 合规风险：检测绝对化用语、医疗/功效宣称、侵权品牌词、联系方式/站外引流、促销价格信息、主图违规描述、标题/Search Terms 格式违规与缺失字段，输出风险分级、问题清单（位置/原文/规则/建议）、替换词与自查清单。Use when the user uploads Listing 文案/产品资料 or asks 合规检查 / 违规词 / 违禁词 / 侵权检查 / Listing 审核 / 下架风险. Upload-and-analyze."
---

# 合规风险检查（amazon-compliance-check）

## 0. 部署与边界

- **适用平台**：Agent Skills 标准（Codex / WorkBuddy / Amazon Quick 通用）；可配合领星 ERP 导出 / 领星 MCP。详见 `references/lingxing-data.md`。
- **使用对象**：老板。一页纸：哪些 Listing 有合规风险、最严重的问题、怎么改。
- **自动化程度：上传分析**。只输出合规检查与修改建议；不修改 Listing、不提交申诉。
- **依赖**：Python 3 + `openpyxl`（Amazon Quick 沙盒未预装时自动回退到内置纯标准库 `xlsx_lite.py`，无需 pip install）；脚本在 `scripts/`。
- **Amazon Quick 用法**：在 Quick 中从「Customize → Skills → Create → From file」上传本技能的单技能 zip（或「From folder」选择本技能文件夹）；用技能名或描述任务触发；无需 pip install。若当前工作目录不是技能目录，先定位本技能附带的 `scripts/` 目录再运行脚本。

## 1. 什么时候用

- 写/改 Listing 之后、上架或更新前做合规自查（`amazon-listing-writer` 之后）。
- 收到绩效通知/被下架风险/怀疑侵权，问“有没有违规词 / 有没有侵权风险”。
- `amazon-aplus-planner` 的 A+ 文案合规复核。

## 2. 输入

一行 = 一个 Listing：`asin`/`sku`、`title`、`bullet_1`…`bullet_5`（或 `bullets` 分号分隔）、`description`、`search_terms`、可选 `main_image_text`（主图上的文字描述）、`image_notes`、`aplus_content`、`brand`。模板见 `templates/compliance_input_template.csv`，规则见 `references/sop.md`。

## 3. 工作流

1. **准备数据**：把要检查的文案字段都放进去（标题/五点/描述/ST/A+）。
2. **识别字段**：
   ```bash
   python3 scripts/compliance_check.py --input listings.csv --inspect
   ```
3. **运行**：
   ```bash
   python3 scripts/compliance_check.py --input listings.csv --outdir <out>
   ```
4. **读结果**：`compliance_check.json` 的 `summary`（`high_risk_count`、`issue_count`）与 `listings`（`risk_level`、`issues`）。
5. **给结论**：按 `templates/report_template.md` 写合规整改清单；高风险项先改再上架。
6. **交接**：文案重写 → `amazon-listing-writer`；A+ 合规 → `amazon-aplus-planner`；侵权法务确认需人工。

## 4. 检查规则（内置）

| 规则 | 例子 | 严重度 |
|---|---|---|
| 绝对化/排名 | best, best seller, #1, top rated, 100%, guaranteed, 最/第一 | 高 |
| 医疗/功效宣称 | cure, treat, FDA approved, antibacterial, kills 99%, 治疗, 杀菌 | 高 |
| 侵权/品牌词 | velcro, teflon, keurig, iphone, disney, lego 等 | 高 |
| 联系方式/站外引流 | 邮箱、电话、网址、二维码、whatsapp、contact us | 高 |
| 促销/价格/物流承诺 | free shipping, discount, % off, best price, 包邮, 秒杀 | 中–高 |
| 农药/EPA 管控宣称 | pesticide, insecticide, repellent, flea, mold killer | 高 |
| 环保/有机无依据 | eco-friendly, biodegradable, 100% organic（未写认证） | 中 |
| 主图违规 | 主图含文字/水印/边框/拼图 | 中 |
| 标题格式 | >200 字符、全大写、emoji/特殊符号、重复堆砌 | 中 |
| Search Terms 格式 | 逗号分隔、超 250 字节、含品牌词 | 低–中 |
| 字段缺失 | 五点不足 5 条、描述为空 | 低 |

风险分级：任一“高” → 高风险；无高但 ≥2 个“中” → 中风险；仅有低 → 低风险；无问题 → 通过。

## 5. 老板视角输出

- 一句话结论：几个 Listing 高风险、最严重的问题、建议先改哪条。
- 问题清单（ASIN / 字段 / 原文片段 / 规则 / 严重度 / 修改建议）。
- 替换词建议表。
- 合规自查清单。

## 6. 输出文件

| 文件 | 内容 |
|---|---|
| `compliance_check.xlsx` | 01-合规总览、02-问题清单、03-逐Listing风险分级、04-替换建议词库、05-检查规则与说明 |
| `compliance_check.json` | 机器可读结果 |
| `compliance_check.md` | 老板简报草稿 |

## 7. 常见坑

- 规则库只是初筛：商标/专利侵权需人工或专业检索确认。
- 不同类目有特殊限制（农药、食品、化妆品、医疗器械、玩具）。
- “compatible with iPhone” 类兼容性写法仍可能被系统误判，尽量用 “for iPhone”。
- 图片文字（主图/副图）也要检查，不能只看文案。

## 参考

- `references/sop.md`：规则库、严重度、替换建议。
- `references/lingxing-data.md`：领星报表 / MCP。
- `templates/compliance_input_template.csv`、`templates/report_template.md`。
- `tests/`：样例数据、预期结果、`python3 tests/run_test.py`。
