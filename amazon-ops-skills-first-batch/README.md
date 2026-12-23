# 亚马逊运营 Skill 全量包（40 个技能：第一批 12 + 第二批 28）

按《亚马逊跨境电商运营 Skill 体系 · 生成规格说明书》全量生成：**10 大业务模块、40 个规格槽位全部覆盖**（第一批 12 个 + 第二批 28 个，另含运营总控 `amazon-operations-manager`）。面向 **Codex / WorkBuddy / Amazon Quick + 领星 ERP**，使用对象 **老板**，自动化程度 **上传分析**。

## 1. 这一套包含什么

### 第一批（12 个，总控 + 核心高频）

| # | 技能目录 | 中文名 | 说明 |
|---|---|---|---|
| 1 | `amazon-operations-manager` | 运营总控 | 唯一入口：识别场景 → 编排下游 → 汇总按影响排序的行动清单 |
| 2 | `amazon-profit-calculator` | 产品利润测算 | 广告前利润、盈亏平衡 ACOS、目标 ACOS、最高 CPC、保本价、库存 ROI |
| 3 | `amazon-ads-search-term-analysis` | 广告搜索词分析 / 广告数据诊断 | 搜索词报告诊断 + 否定/拓词/竞价/预算执行清单（统一覆盖规格 3.3 + 3.4） |
| 4 | `amazon-bid-optimizer` | 广告竞价与预算优化 | 目标 CPC = 目标 ACOS × AOV × CVR；竞价与预算调整表 |
| 5 | `amazon-keyword-research` | 关键词词库构建 | 多来源合并去重、统一分类、机会词评分、拓词/否词候选 |
| 6 | `amazon-competitor-analysis` | 竞品深度分析 | 价格带、评论/销量门槛、属性卖点矩阵、差异化机会 |
| 7 | `amazon-review-insights` | Review 评论分析 | 好评卖点、差评痛点、退货原因、VOC 老板简报 |
| 8 | `amazon-listing-writer` | Listing 文案生成 | 主标题(≤75)/副标题(≤125)/五点/描述/Search Terms + 合规检查 |
| 9 | `amazon-listing-audit` | Listing 诊断优化 | A9 + COSMO + Alexa 智能导购三维体检评分 + 问题清单 + 修改建议 |
| 10 | `amazon-sales-diagnosis` | 销量下滑诊断 | 销售额 = 会话 × CVR × AOV 三效应分解 + 异常信号 |
| 11 | `amazon-replenishment` | 智能补货预测 | 日均销量、可售天数、建议补货量/下单日/金额 |
| 12 | `amazon-daily-report` | 运营日报分析 | 每日简报 + 异常 ASIN（按影响金额）+ 今日待办 |

### 第二批（28 个，全链路补齐）

| 模块 | 技能目录 | 中文名 |
|---|---|---|
| 市场调研选品 | `amazon-market-size` | 市场容量分析 |
| 市场调研选品 | `amazon-competition-analysis` | 市场竞争分析 |
| 市场调研选品 | `amazon-product-opportunity` | 选品机会挖掘 |
| 市场调研选品 | `amazon-product-assessment` | 产品立项评估 |
| 竞品洞察 | `amazon-differentiation` | 产品差异化分析 |
| 竞品洞察 | `amazon-competitor-monitor` | 竞品动态监控 |
| 关键词流量 | `amazon-keyword-value` | 关键词价值分析 |
| 关键词流量 | `amazon-traffic-reverse` | 竞品流量反查 |
| 关键词流量 | `amazon-ranking-diagnosis` | 关键词排名诊断 |
| Listing 视觉 | `amazon-image-planner` | 主图副图策划 |
| Listing 视觉 | `amazon-aplus-planner` | A+ 品牌内容策划 |
| 广告运营 | `amazon-ads-architecture` | 广告架构规划 |
| 广告运营 | `amazon-negative-targeting` | 广告否词拓词 |
| 广告运营 | `amazon-ads-review` | 广告结构复盘 |
| 新品生命周期 | `amazon-launch-plan` | 新品推广计划 |
| 新品生命周期 | `amazon-launch-review` | 新品推广复盘 |
| 新品生命周期 | `amazon-lifecycle` | 产品生命周期管理 |
| 定价利润 | `amazon-pricing-strategy` | 定价策略分析 |
| 定价利润 | `amazon-promotion-calc` | 促销活动测算 |
| 定价利润 | `amazon-deal-planning` | 大促运营策划 |
| 库存供应链 | `amazon-fba-health` | FBA 库存健康分析 |
| 库存供应链 | `amazon-excess-inventory` | 滞销库存处理 |
| 库存供应链 | `amazon-procurement` | 采购与资金规划 |
| 经营复盘 | `amazon-periodic-report` | 周报月报 |
| 经营复盘 | `amazon-anomaly-detection` | 经营异常诊断 |
| 经营复盘 | `amazon-multi-store` | 多店铺多产品分析 |
| 合规售后 | `amazon-compliance-check` | 合规风险检查 |
| 合规售后 | `amazon-return-analysis` | 客诉退货分析 |

> 规格 3.3 `amazon-ads-diagnosis` 与 3.4 `amazon-search-term-analysis` 由 `amazon-ads-search-term-analysis` 统一覆盖（用户要求：广告数据诊断用前面生成的技能）。

## 2. 统一约定

- **使用对象：老板** — 每个技能先给一句话结论 + 金额/影响 + 需拍板事项；明细放 Excel。
- **自动化程度：上传分析** — 只分析上传文件；不自动登录领星/亚马逊后台，不改价、不改广告、不下采购单、不上传 Listing。所有动作输出为“建议 + 待确认”。
- **部署：Codex / WorkBuddy / Amazon Quick** — 每个技能符合 Agent Skills 标准：`SKILL.md` 的 `name` 与目录名一致；`description` ≤500 字符；`agents/openai.yaml` 提供显示名与默认提示（Quick 版不含）。
- **ERP：领星** — 支持领星导出报表（中文列名别名匹配 + 宽松模糊列名映射）；可选领星 MCP 只读补数（见 `DEPLOY_LINGXING.md`）。
- **默认业务假设（规格 §6，未确认项）**：精品运营、美国站、家居类目、手动上传报表。脚本按上传文件的货币/站点/列名自动识别，站点和类目可替换。
- **缺可选列不崩溃** — 只用必需列即可运行，缺的维度记默认分并在报告“数据提示”中说明；先跑 `--inspect` 看列名映射。

## 3. 每个技能的标准结构

```
amazon-<功能>/
├── SKILL.md            业务指令（SOP、判断逻辑、输入输出、老板视角）
├── agents/openai.yaml  Codex 显示名、默认提示、隐式调用策略（Quick 版移除）
├── requirements.txt    openpyxl>=3.1
├── references/         SOP、指标定义、规则、领星数据说明
├── scripts/            可执行 Python（common.py + 主脚本）
├── templates/          输入模板 + 报告模板
└── tests/              样例数据 + 预期结果 + run_test.py
```

## 4. 快速开始

```bash
# 1) 安装依赖
python3 -m pip install "openpyxl>=3.1"

# 2) 跑单个技能（示例：利润测算）
python3 amazon-profit-calculator/scripts/profit_calculator.py \
  --input amazon-profit-calculator/tests/sample_profit_input.csv --outdir ./out/profit

# 3) 跑全部回归测试（40 个）
python3 run_all_tests.py
```

## 5. 验证结果

- 40 个技能结构校验通过（name=目录名、description ≤500、references/scripts/templates/tests 齐全）。
- 40 个回归测试全部 PASS（`python3 run_all_tests.py`）。
- 第二批 28 个技能另通过“极简列 / 中文列名 / 缺可选列”健壮性冒烟测试（28/28）。

## 6. 部署

- Codex：见 `DEPLOY_CODEX.md`（复制 40 个 `amazon-*` 目录到 `~/.agents/skills/` 或 `<repo>/.agents/skills/`；不要复制 `_shared/`）。
- WorkBuddy：`amazon-ops-skills-workbuddy.zip`（`upload-zips/` 40 个单技能 zip + `skills/` 40 个文件夹 + `WORKBUDDY_INSTALL.md`）。
- Amazon Quick：`amazon-ops-skills-quick.zip`（`upload-zips/` 40 个单技能 zip + `skills/` + `QUICK_INSTALL.md`，内置 `xlsx_lite.py` 纯标准库回退）。
- 领星 ERP / 领星 MCP：见 `DEPLOY_LINGXING.md`。
- 老板版说明：`USER_GUIDE.md`。

## 7. 边界与已知限制

- 竞品销量、搜索量为第三方估算口径（卖家精灵/Helium 10/Keepa/领星），不同工具差异大。
- 搜索词/关键词报告的竞价是相对调整（按当前 CPC 推算），不是后台真实出价。
- 评分为规则/权重模型（机会评分、竞争难度、结构健康分、IPI 预估等），用于相对比较与排序，不是官方算法。
- 合规检查为关键词规则初筛，商标/专利/类目特殊法规需人工或专业检索确认。
- 领星不同版本列名可能略有差异；每个脚本支持 `--inspect` 查看列名识别结果。
- 所有技能只做离线分析；真实改广告/改价/上架/采购需人工在后台执行。
