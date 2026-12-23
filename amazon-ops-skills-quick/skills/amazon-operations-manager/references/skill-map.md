# 全套 Skill 清单（40 个技能：第一批 12 + 第二批 28）

> 规格 3.3 `amazon-ads-diagnosis` 与 3.4 `amazon-search-term-analysis` 由 `amazon-ads-search-term-analysis` 统一覆盖；`amazon-operations-manager` 为总控入口。其余 40 个规格槽位全部有对应技能目录。

## 一、总控与第一批（12+1）

| # | 目录 / name | 中文名 | 规格槽位 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|---|
| 0 | `amazon-operations-manager` | 运营总控 | 3.1 | 今天该做什么 / 销量下滑 / 准备上新品 / 运营复盘 | 自然语言 + 上传报表 | 一页纸结论 + 排序行动清单 + 待确认 | 全部下游 |
| 1 | `amazon-profit-calculator` | 产品利润测算 | 3.2 | 算利润 / 目标ACOS / 保本价 / 最高CPC | 售价、采购、头程、FBA费、佣金、退货率 | 单品利润模型 Excel + 老板简报 | 无 |
| 2 | `amazon-ads-search-term-analysis` | 广告搜索词分析 / 广告数据诊断 | 3.3 + 3.4 | 广告诊断 / ACOS优化 / 搜索词报告 | 搜索词报告（搜索词/曝光/点击/订单/花费/销售额） | 诊断报告 + 执行清单（否定/拓词/竞价/预算） | 无（可接利润测算的目标ACOS） |
| 3 | `amazon-bid-optimizer` | 广告竞价与预算优化 | 3.5 | 优化竞价 / 调预算 / 最高CPC | 关键词/投放表现 + 目标ACOS | 竞价建议 + 活动预算建议 | amazon-profit-calculator、ads-search-term-analysis |
| 4 | `amazon-keyword-research` | 关键词词库构建 | 3.6 | 关键词词库 / 拓词 / 关键词分类 | 多来源关键词表 | 标准词库 + 拓词候选 + 否词候选 | 无（供 Listing/广告共用） |
| 5 | `amazon-competitor-analysis` | 竞品深度分析 | 3.7 | 竞品分析 / 对标 / 差异化 | 竞品 ASIN 数据表 | 竞品矩阵 + 价格带 + 差异化机会 | 无（可选 review-insights） |
| 6 | `amazon-review-insights` | Review 评论分析 | 3.8 | 评论分析 / VOC / 差评 | 评论/退货导出 | 好评卖点 + 差评痛点 + 退货原因 | 无（供 Listing/差异化/广告） |
| 7 | `amazon-listing-writer` | Listing 文案生成 | 3.9 | 写 Listing / 文案 | 产品事实 + 关键词 + 竞品/评论 | 主标题(≤75)/副标题(≤125)/五点/描述/ST + 合规检查 | keyword-research、competitor-analysis、review-insights |
| 8 | `amazon-listing-audit` | Listing 诊断优化 | 3.10 | Listing 诊断 / 优化转化 | 现有 Listing + 关键词表 | A9+COSMO+Alexa 三维评分 + 问题清单 + 修改建议 | keyword-research、competitor-analysis、review-insights |
| 9 | `amazon-sales-diagnosis` | 销量下滑诊断 | 3.11 | 销量下滑 / 订单下降 | 每日销售/流量/广告/库存 | 归因报告 + 行动清单 | ads-search-term-analysis、listing-audit、review-insights、competitor-analysis |
| 10 | `amazon-replenishment` | 智能补货预测 | 3.12 | 该补货了吗 / 补多少 | 库存/在途/销量/周期/MOQ | 补货计划表 + 老板简报 | 无 |
| 11 | `amazon-daily-report` | 运营日报分析 | 3.13 | 出日报 / 今天怎么样 | 每日数据 | 每日简报 + 异常清单 + 今日待办 | ads-search-term-analysis、sales-diagnosis、replenishment |

## 二、第二批（28 个，按模块）

### 市场调研选品

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 12 | `amazon-market-size` | 市场容量分析 | 市场容量 / 市场调研 / 类目多大 | 类目 ASIN 数据（价格/月销/品牌/上架日期） | 市场规模、价格带、集中度、新品占比、判断 | 无 |
| 13 | `amazon-competition-analysis` | 市场竞争分析 | 竞争分析 / 红海蓝海 / 好不好进 | 类目/竞品 ASIN 数据 | CR3/HHI、评论评分门槛、竞争难度分、进入建议 | 无（可接 market-size） |
| 14 | `amazon-product-opportunity` | 选品机会挖掘 | 选品 / 选品机会 / 选什么品 | 候选品/关键词数据 | 五维机会评分、A/B/C/D 分级排行 | 可接 market-size、competition-analysis |
| 15 | `amazon-product-assessment` | 产品立项评估 | 立项评估 / 要不要做这个产品 | 候选品成本 + 市场/竞争/运营/风险字段 | 五维评分、单品经济模型、首批投入与回本、立项决策 | amazon-profit-calculator、product-opportunity |

### 竞品洞察

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 16 | `amazon-differentiation` | 产品差异化分析 | 差异化 / 空白点 / 定位 | 竞品属性表（二元/分类属性 + is_own）+ 可选 VOC 痛点 | 属性渗透矩阵、空白机会、基础项缺口、独有卖点、定位建议 | competitor-analysis、review-insights |
| 17 | `amazon-competitor-monitor` | 竞品动态监控 | 竞品监控 / 竞品异动 | 两期竞品快照 | 异动清单（价格/评分/评论/BSR/月销/优惠券/A+/视频/标题）、应对建议 | competitor-analysis |

### 关键词流量

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 18 | `amazon-keyword-value` | 关键词价值分析 | 关键词价值 / 哪些词值得投 | 关键词表（搜索量/CVR/CPC/趋势/相关性/客单价） | S/A/B/C/D 优先级、出价上限、预估订单 | amazon-profit-calculator（目标 ACOS） |
| 19 | `amazon-traffic-reverse` | 竞品流量反查 | 流量反查 / 抢词 / 竞品流量 | 竞品流量词报表 + 自家词库 | 流量来源结构、流量缺口、P0/P1/P2 抢词清单 | keyword-research、keyword-value |
| 20 | `amazon-ranking-diagnosis` | 关键词排名诊断 | 排名诊断 / 掉出首页 | 两期关键词排名 | 排名异常标签、流量损失、优化动作清单 | sales-diagnosis、ads-search-term-analysis |

### Listing 视觉

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 21 | `amazon-image-planner` | 主图副图策划 | 图片策划 / 主图副图 / 拍摄需求 | 产品资料（材质/尺寸/场景/卖点/关键词） | 主图合规检查、副图分镜、关键词映射、拍摄设计需求单 | listing-writer |
| 22 | `amazon-aplus-planner` | A+ 品牌内容策划 | A+ 策划 / 品牌故事 / A+ 模块 | 品牌/产品资料 | A+ 模块规划、英文文案草稿、素材清单、合规检查 | listing-writer、image-planner |

### 广告运营

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 23 | `amazon-ads-architecture` | 广告架构规划 | 广告架构 / 广告怎么搭 / 预算分配 | 产品价格/CVR/目标ACOS/阶段/预算/关键词 | 活动清单、预算分配、竞价基准、命名规范、7 天上线节奏 | profit-calculator、keyword-research |
| 24 | `amazon-negative-targeting` | 广告否词拓词 | 否词 / 拓词 / 词根浪费 | 搜索词报告 + 已有否定词 | 否定精准/词组清单、拓词清单、词根浪费、冲突检查 | ads-search-term-analysis |
| 25 | `amazon-ads-review` | 广告结构复盘 | 广告结构复盘 / 重构广告 | 广告活动报表 | 活动分层、集中度/撞预算、结构健康分、重构方案 | ads-search-term-analysis、bid-optimizer |

### 新品生命周期

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 26 | `amazon-launch-plan` | 新品推广计划 | 新品推广计划 / 90天计划 | 新品成本/库存/预算/关键词/交期 | 90 天四阶段路线图、广告计划、备货节点、里程碑 | profit-calculator、ads-architecture |
| 27 | `amazon-launch-review` | 新品推广复盘 | 新品复盘 / 上新复盘 | 新品每日数据 + 目标参数 | 阶段 KPI 对照、达标判定、周度趋势、下一步动作 | launch-plan |
| 28 | `amazon-lifecycle` | 产品生命周期管理 | 生命周期 / 哪些该清仓 | 多月度 SKU 数据 | 阶段判定（导入/成长/成熟/衰退/清仓）、分阶段策略 | multi-store、excess-inventory |

### 定价利润

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 29 | `amazon-pricing-strategy` | 定价策略分析 | 定价 / 要不要降价 | 成本 + 竞品价格 + 月销量 | 保本价/建议价/上限价、价格梯度模拟、调价建议 | profit-calculator |
| 30 | `amazon-promotion-calc` | 促销活动测算 | 促销测算 / 活动划不划算 | 促销方案 + 成本 | 活动盈亏、盈亏平衡增量、敏感性、判定 | profit-calculator |
| 31 | `amazon-deal-planning` | 大促运营策划 | 大促策划 / Prime Day / 黑五 | 大促 SKU 方案 | 倒排时间表、备货测算、活动盈亏、广告预算、风险清单 | replenishment、promotion-calc |

### 库存供应链

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 32 | `amazon-fba-health` | FBA 库存健康分析 | 库存健康 / 库龄 / IPI | FBA 库存报表 | FOS、断货/积压/库龄风险、IPI 预估、动作清单 | replenishment、excess-inventory |
| 33 | `amazon-excess-inventory` | 滞销库存处理 | 滞销 / 清库存 | 库存 + 库龄 + 销量 + 成本 | 滞销判定、方案对比（继续卖/降价/清货/移除）、推荐与时间表 | pricing-strategy、promotion-calc |
| 34 | `amazon-procurement` | 采购与资金规划 | 采购计划 / 采购资金 | 库存/在途/销量/交期/MOQ/账期 | 采购计划、月度资金计划、资金缺口与优先级 | replenishment |

### 经营复盘

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 35 | `amazon-periodic-report` | 周报月报 | 周报 / 月报 / 经营复盘 | 多日经营数据 | 核心指标对比、ASIN 变动榜、每日趋势 | daily-report、ads-search-term-analysis |
| 36 | `amazon-anomaly-detection` | 经营异常诊断 | 异常诊断 / 数据异常 | 多日经营数据 | 稳健统计异常清单、影响金额、原因假设、下一步技能 | sales-diagnosis、ads-search-term-analysis |
| 37 | `amazon-multi-store` | 多店铺多产品分析 | 多店铺 / 多产品 / 产品矩阵 | 多店铺/多产品汇总表 | 店铺对比、产品四象限、类目汇总、资源分配建议 | lifecycle、pricing-strategy |

### 合规售后

| # | 目录 / name | 中文名 | 触发 | 输入 | 输出 | 依赖 |
|---|---|---|---|---|---|---|
| 38 | `amazon-compliance-check` | 合规风险检查 | 合规检查 / 违规词 / 侵权 | Listing 文案/图片描述 | 风险分级、问题清单（规则/原文/建议）、替换词库 | listing-writer、aplus-planner |
| 39 | `amazon-return-analysis` | 客诉退货分析 | 退货 / 客诉 / 回复话术 | 退货报表 + 销量 + 客诉文本 | 原因帕累托、SKU 退货率、客诉主题、回复话术、改进动作 | review-insights、listing-audit |

## 说明

- 所有技能：上传分析、只读建议、不自动改后台（不改价/不改广告/不下采购单/不上传 Listing）。
- 下游技能的 `SKILL.md` 位于同级目录 `../amazon-<功能>/SKILL.md`（脚本在 `../amazon-<功能>/scripts/`）。
- 广告数据诊断统一走 `amazon-ads-search-term-analysis`，不重复建技能。
