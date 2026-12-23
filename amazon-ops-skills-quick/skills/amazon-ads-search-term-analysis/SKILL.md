---
name: amazon-ads-search-term-analysis
description: "分析亚马逊商品推广（Sponsored Products）搜索词报告，产出广告诊断报告与可执行优化清单：否定词、拓词收割、竞价调整、预算再分配。This skill should be used when the user uploads an Amazon Ads search term report (.xlsx/.csv) and asks for 广告分析 / 广告诊断 / 广告优化建议 / ACOS 优化 / 搜索词报告分析 / 否词 / 拓词 / 广告复盘, or when a task needs a search-term-level audit before changing campaigns. Works offline on the exported report."
---

# Amazon 广告搜索词报告分析

## 安装与调用（Codex / WorkBuddy / Amazon Quick）

- 将整个 `amazon-ads-search-term-analysis/` 目录放到以下任一位置：
  - WorkBuddy 用户级：`~/.workbuddy/skills/`；项目级：`<项目>/.workbuddy/skills/`
  - Codex 用户级：`~/.agents/skills/`（旧版 Codex 也识别 `~/.codex/skills/`）
  - Codex 项目级：`<repo>/.agents/skills/`（旧版也识别 `<repo>/.codex/skills/`）
  - WorkBuddy 也可在「专家·技能·连接器 → 技能 → 添加技能 → 上传技能」上传本技能的单技能 zip 包。
  - Amazon Quick：桌面版 → 「Customize → Skills → Create → From file」上传本技能的单技能 zip（或 From folder 选择本技能文件夹）。
- 重启会话/应用（WorkBuddy 新开会话即可生效），或运行 `/skills` 刷新技能列表。
- 显式调用：WorkBuddy 用 `/amazon-ads-search-term-analysis`，Codex 用 `$amazon-ads-search-term-analysis`，Amazon Quick 说技能名 `amazon-ads-search-term-analysis` 或直接描述任务；也可以直接描述任务，按 description 自动匹配。
- 首次使用安装依赖（Codex / WorkBuddy）：`python3 -m pip install -r requirements.txt`（或 `uv pip install openpyxl`）；在 WorkBuddy 中可直接让它协助安装。Amazon Quick 沙盒不支持 pip install 时，脚本自动回退到内置 `scripts/xlsx_lite.py`（纯标准库），无需安装。
- 输出写到 `--outdir` 指定的目录，建议放在项目内，如 `./analysis/<date>/`。

## 用途

把一份搜索词报告变成两份东西：

1. **诊断报告**（Markdown）：整体表现、结构诊断、核心发现、优化方案、执行节奏、目标测算。
2. **执行清单**（Excel）：活动诊断、否定词、拓词、竞价、预算、词根、全量搜索词、零成交词。

适用于商品推广（Sponsored Products）的搜索词报告；品牌推广/展示型推广的报表结构不同，需要调整列映射。

## 输入

搜索词报告（中文或英文导出），至少包含：

- 客户搜索词
- 广告活动名称、广告组名称、投放、匹配类型
- 展示量、点击量、花费
- 7 天总销售额、7 天总订单数
- 7 天内广告 SKU 销售额、7 天内其他 SKU 销售额

列名中英文映射见 `references/analysis-playbook.md`。

可选上下文：目标 ACOS、毛利率、产品颜色/尺寸/材质卖点、当前出价/预算。没有就在报告里声明假设。

## 工作流

### 1. 确认口径（先做，不要跳过）

- 打开文件，确认 sheet、表头行、日期范围、国家/地区、货币、归因窗口（通常 7 天）。
- 行数 vs 去重搜索词数；检查 `(活动, 广告组, 投放, 匹配, 搜索词)` 是否唯一。有重复先合并，否则花费/销售额会重复计算。
- 判断日期列是“按天”还是“按词汇总后的首末日期”：同一词×活动×广告组只有一行时，日期列是首末曝光日，不要按日期再拆。
- 记录缺失列：没有广告位、日预算、竞价策略、否定词现状时，竞价建议只能给相对幅度，并在报告里声明。

### 2. 跑脚本

```bash
python3 scripts/analyze_search_terms.py \
  --input <report.xlsx|report.csv> \
  --outdir <out> \
  --target-acos 0.20
```

产出：

- `analysis.json`：所有表的机器可读版本；
- `search_term_analysis.xlsx`：总览、活动诊断、匹配方式、词根分析、ACOS 分布、ASIN 定投、搜索词明细、零成交词、否定候选、拓词候选。

脚本只做机械计算和候选筛选，**不替你做意图判断**。脚本优先使用 `openpyxl`（见 `requirements.txt`），没有 openpyxl 的环境（如 Amazon Quick 沙盒）自动改用内置 `scripts/xlsx_lite.py`（纯标准库）；不需要 pandas。

### 3. 读数据，形成判断

按顺序看：

1. **总览**：花费、销售额、ACOS、ROAS、订单、CVR、CPC、AOV。
2. **两种 ACOS 口径**：总销售额 vs 广告 SKU 销售额。其他 SKU 占比高说明交叉销售强，也可能是广告 SKU 断货/变体绑定错误。
3. **集中度**：head term 花费占比、Top 10 搜索词占比。一个词超过 40% 花费就是结构性风险。
4. **活动层**：谁花钱最多、谁效率最高、谁在重复。用“花费占比 vs 销售占比”看错配。
5. **匹配方式**：EXACT / PHRASE / BROAD / ASIN 定投 / 自动的 ACOS、CVR、CPC。PHRASE/BROAD 的 CVR 低是正常的，它们负责拓词。
6. **词根/需求维度**：白/米色、尺寸、材质、风格、功能、内衬、颜色、酒店等。找“低 ACOS + 高 CVR + 低花费占比”的维度。
7. **ACOS 分布**：≤0.5×目标 是利润池；0.75–1.25×目标 是主力；>2×目标 是拖累；无成交要拆成“1 点击探路词”和“≥5 点击真浪费”。
8. **零成交**：1 点击词的总体回报通常为正，不要大面积否定；只看 ≥5 点击且 0 单的词。
9. **ASIN 定投**：每个 ASIN 的 ACOS/CVR；同一 ASIN 是否被多个活动重复定投。

### 4. 生成行动清单

#### 否定词

- **只用精准否定**，保护仍能转化的长尾变体。
- 分两层：
  - **P1 可直接执行**：明确不相关（纯内衬、酒店款、透明/薄纱、非在售颜色、配件、泛装饰）。
  - **P2 需确认**：套装、带内衬、带挂钩、可拆内衬——先确认产品结构。
- **不要否定**拼写/标点变体（`shower curtain'`、`shower+curtain`）：亚马逊忽略标点，否定它们等于否定主词。
- **不要用词组否定 `liner`**：会误伤 `shower curtain and liner`、`shower curtain no liner needed` 等真正转化的词。
- 每条否定词记录：点击、花费、订单、理由、应用范围。

#### 拓词收割

- 规则：订单 ≥2 且 ACOS ≤ 0.75×目标；或订单 ≥1 且点击 ≥8 且 ACOS ≤ 0.75×目标。
- 排除：已经是 EXACT 关键词的词、ASIN 词（`^b0[a-z0-9]{8}$` 走 ASIN 定投）。
- 按主题分组（尺寸、材质颜色、功能结构、风格），每个词一个广告组（沿用单关键词广告组）。
- 新建“精准-收割”活动，预算 6–10 单位/天，初始竞价 = `clamp(当前 CPC × 1.2, 0.55, 0.68)`（按市场调整）。
- 说明重叠风险：新活动会与现有词组/广泛活动抢量，实际增量需 2 周验证。

#### 竞价调整

- ACOS > 目标 +5pp：降价 10%–15%。
- ACOS < 目标 −5pp：加价 10%–15%。
- 同词同匹配多活动：合并或明确分工（TOS vs 低价承接）。
- 同 ASIN 多活动：保留效率高的那个，暂停另一个。
- 所有调整 7 天后复盘；曝光跌 >20% 回调一半。

#### 预算再分配

- 总预算基本持平（±5%），从高 ACOS 活动挪向低 ACOS 活动。
- 主力活动降价释放的预算，优先给 ASIN 定投、自动活动、新增收割活动。
- 低效新色/新链接单独收缩，不要混在主力活动里。

### 5. 出报告

报告结构固定：

1. 一句话结论
2. 总体表现（KPI + 两种 ACOS 口径 + 盈利敏感性）
3. 结构诊断（活动 / 匹配 / 词根 / ACOS 分布 / 交叉销售）
4. 核心发现（5–8 条，按重要性）
5. 优化方案（P0 否定、P0 拓词、P0 竞价、P1 预算、P1 结构、P1 商品/Listing）
6. 30 天执行节奏
7. 目标与测算（保守/基准/进取）
8. 附录：口径与假设

Excel 执行清单至少包含：活动诊断、否定词、拓词、竞价、预算、词根、全量搜索词、零成交词。

## 决策阈值（亮线）

| 场景 | 阈值 |
|---|---|
| 集中度风险 | 单词花费占比 > 40% |
| 利润池 | ACOS ≤ 0.5×目标 |
| 主力 | 0.75–1.25×目标 |
| 拖累 | ACOS > 2×目标 |
| 真浪费 | 点击 ≥5 且 7 天 0 单 |
| 否定 | 只精准否定；P1/P2 分层 |
| 拓词 | 订单 ≥2 且 ACOS ≤0.75×目标 |
| 竞价 | ACOS 偏离目标 ±5pp 才动，幅度 10–15% |
| 复盘 | 任何调整 7 天后看，曝光跌 >20% 回调一半 |

## 常见坑

- **把“0 成交”当浪费**：1 点击长尾词整体通常盈利，大面积否定会砍掉发现能力。
- **把广告 SKU 口径 ACOS 当唯一指标**：其他 SKU 占比高时，按总销售额评估；但也要查广告 SKU 库存/变体。
- **把搜索词报告的“开始/结束日期”当日报**：先确认每个词只有一行，日期是首末曝光日。
- **把 CPC 当出价**：搜索词报告没有后台出价，竞价建议只能给相对幅度，并标注“参考 CPC”。
- **忽略归因窗口**：7 天归因会漏掉更晚的购买，0 单不等于永远 0 单。
- **用词组否定宽泛词**：会误伤长尾；优先精准否定。

## 参考

- `references/analysis-playbook.md`：列名映射、指标公式、词根正则、否定/拓词/竞价规则、报告模板。
- `references/diagnosis-rules.md`：活动/关键词层诊断规则（漏斗定位、8 条诊断规则、样本量与目标 ACOS 来源）。
- `references/lingxing-data.md`：领星报表/领星 MCP。
- `scripts/analyze_search_terms.py`：通用分析脚本（优先 openpyxl，无 openpyxl 时回退内置 `scripts/xlsx_lite.py`；无 pandas 依赖）。
- 本技能只做离线报表分析；登录广告后台、改活动不在范围内，按当前环境（WorkBuddy / Codex 等）的浏览器/MCP 工具执行。
