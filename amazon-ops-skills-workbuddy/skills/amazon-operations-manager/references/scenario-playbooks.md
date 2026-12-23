# 运营总控 · 场景编排手册

每个场景都按「识别场景 → 盘点数据 → 依次调用技能 → 汇总 → 排序 → 老板一页纸」执行。所有技能都是上传分析，不自动改后台。

---

## 场景 1：销量下滑

**触发**：用户说“XX ASIN 销量下滑 / 订单下降 / 掉销量”。

**需要的输入**：每日销售/流量/广告/库存数据（至少 14 天）；可选广告搜索词报告、评论导出、竞品两期快照、关键词排名。

**步骤**：

1. `amazon-sales-diagnosis`：近期 7 天 vs 基期 7 天，输出销售额变化、流量/转化/客单价三效应、异常信号。
2. `amazon-anomaly-detection`（可选）：用稳健统计校验是哪一天、哪个指标先异常（避免只看周均值漏掉拐点）。
3. 按首要归因分支：
   - 流量主导 → `amazon-ranking-diagnosis`（是否掉出首页）+ `amazon-ads-search-term-analysis`（广告曝光/搜索词）。
   - 转化主导 → `amazon-listing-audit`（文案/图片/关键词覆盖）+ `amazon-review-insights`（差评/评分）+ `amazon-return-analysis`（退货原因）。
   - 客单价主导 → `amazon-pricing-strategy` / `amazon-promotion-calc`（价格/促销/变体）。
   - 库存不足 → `amazon-fba-health` → `amazon-replenishment`。
   - 竞品降价/上新 → `amazon-competitor-monitor`（异动）→ `amazon-competitor-analysis`。
   - 合规/下架风险 → `amazon-compliance-check`。
4. 把各技能行动项写入 `actions.json`，运行 `action_plan.py`。
5. 输出：一页纸（销售额变化 + 首要归因 + Top 3 动作 + 待确认 + 数据缺口）。

**决策门**：如果只有销售数据、没有流量/广告数据，只能给出“方向性假设”，先要数据再下结论。

---

## 场景 2：新品开发 / 选品立项

**触发**：用户说“准备上新品 / 这个产品能不能做 / 选品 / 做立项评估”。

**需要的输入**：类目/竞品 ASIN 数据（价格、评分、评论、月销、卖点、上架日期）、候选品成本表、关键词、VOC 痛点。

**步骤**：

1. `amazon-market-size`：市场规模、价格带、集中度、新品占比、增长。
2. `amazon-competition-analysis`：CR3/HHI、评论与评分门槛、竞争难度分、进入建议。
3. `amazon-product-opportunity`：候选品/机会词五维打分与 A/B/C/D 分级。
4. `amazon-competitor-analysis`：竞品价格带、卖点矩阵、Top3 集中度。
5. `amazon-review-insights`：差评痛点、好评卖点、未满足需求。
6. `amazon-differentiation`：属性渗透矩阵 → 空白机会 / 基础项缺口 / 独有卖点 → 定位建议。
7. `amazon-traffic-reverse`（可选）：竞品流量词反查，验证需求与流量入口。
8. `amazon-profit-calculator`：广告前利润、盈亏平衡 ACOS、目标 ACOS、最高 CPC。
9. `amazon-product-assessment`：五维评分 + 首批投入与回本 → 立项 / 观察 / 放弃。
10. 输出：立项决策表 + 差异化方向 + 需老板拍板的投入与首批采购金额。

---

## 场景 3：新品上架 / 准备推广

**触发**：用户说“新品上架 / 写 Listing / 准备推广 / 做 90 天计划”。

**需要的输入**：产品事实资料、关键词、竞品、评论、成本、首批库存、广告预算、交期。

**步骤**：

1. `amazon-keyword-research`：合并关键词，输出词库与拓词候选。
2. `amazon-keyword-value`：按搜索量/转化/成本效率/趋势/相关性排 S/A/B/C/D，给出出价上限。
3. `amazon-listing-writer`：主标题（≤75）+ 副标题（≤125）+ 五点 + 描述 + Search Terms。
4. `amazon-listing-audit`：A9 + COSMO + Alexa for Shopping 三维体检。
5. `amazon-image-planner`：主图合规检查 + 7 张副图分镜 + 拍摄需求单。
6. `amazon-aplus-planner`：A+ 模块规划 + 英文文案草稿 + 素材清单。
7. `amazon-compliance-check`：违规词/侵权/格式合规初筛。
8. `amazon-profit-calculator`：定价、目标 ACOS、最高 CPC。
9. `amazon-pricing-strategy`：定价区间与竞品价位位置。
10. `amazon-ads-architecture`：广告活动结构、预算分配、初始竞价、7 天上线节奏。
11. `amazon-launch-plan`：90 天四阶段路线图、备货节点、里程碑。
12. 输出上架清单：Listing 草稿、图片/A+ 需求、合规问题、定价、广告架构、90 天计划（人工确认后执行）。

---

## 场景 4：每日运营

**触发**：用户说“今天该做什么 / 出日报 / 今天怎么样”。

**需要的输入**：每日数据（销售、流量、广告、库存、退款）；可选近 7 日动作记录。

**步骤**：

1. `amazon-daily-report`：核心指标、异常 ASIN、影响金额、今日待办。
2. `amazon-anomaly-detection`（可选，数据 ≥7 天）：稳健统计异常 + 原因假设。
3. 对 Top 异常逐个调用：
   - 销售额/会话/CVR 异常 → `amazon-sales-diagnosis`。
   - ACOS 异常 → `amazon-ads-search-term-analysis` / `amazon-negative-targeting`。
   - 库存不足 → `amazon-replenishment`。
   - 退款/评分 → `amazon-review-insights` / `amazon-return-analysis`。
4. 汇总所有行动项 → `action_plan.py` → 今日必做（≤3 件）。
5. 跟踪昨日优化：读取 `actions-log` 的前后指标；有效则保持，无效则回滚/换动作。

---

## 场景 5：广告复盘（周/月）

**触发**：用户说“广告复盘 / ACOS 优化 / 搜索词分析 / 调竞价 / 广告结构乱”。

**步骤**：

1. `amazon-ads-review`（活动层）：分层（明星/高ACOS/僵尸）、集中度、撞预算、结构健康分、重构方向。
2. `amazon-ads-search-term-analysis`（搜索词层）：搜索词报告 → 诊断报告 + 执行清单。
3. `amazon-negative-targeting`：否词/拓词清单 + 词根浪费 + 冲突检查。
4. `amazon-profit-calculator`（若没有目标 ACOS）：盈亏平衡/目标 ACOS。
5. `amazon-bid-optimizer`：按目标 CPC 给出竞价调整表与预算再分配。
6. `amazon-ads-architecture`（若需重建）：新活动结构、预算、初始竞价。
7. 汇总为行动清单，标注需确认项。

---

## 场景 6：定价 / 促销 / 大促

**触发**：用户说“要不要降价 / 定价多少 / 这个促销划不划算 / Prime Day 怎么准备”。

**步骤**：

1. `amazon-profit-calculator`：成本与盈亏平衡。
2. `amazon-pricing-strategy`：保本价 / 建议价 / 上限价、竞品价位位置、梯度利润模拟。
3. `amazon-promotion-calc`：单个促销方案盈亏、盈亏平衡增量、敏感性。
4. `amazon-deal-planning`（多 SKU 大促）：倒排时间表、备货与缺口、活动盈亏、广告预算、风险清单。
5. 输出：定价/促销/大促计划 + 需拍板的折扣、预算、备货金额。

---

## 场景 7：库存与供应链

**触发**：用户说“该补货了吗 / 库存健康吗 / 哪些滞销 / 采购资金要多少”。

**步骤**：

1. `amazon-fba-health`：FOS、断货/偏低/积压/库龄风险、IPI 预估。
2. `amazon-replenishment`：补货量、下单日、到货日。
3. `amazon-excess-inventory`（积压/滞销/库龄）：方案对比（继续卖/降价/清货/移除）、推荐与时间表。
4. `amazon-procurement`：MOQ/整箱取整、采购金额、月度付款计划、资金缺口与优先级。
5. 输出：库存健康报告 + 补货/清货/采购资金计划。

---

## 场景 8：周报月报 / 经营复盘 / 多店铺

**触发**：用户说“出周报 / 月报 / 多店铺对比 / 产品矩阵 / 哪些产品该淘汰”。

**步骤**：

1. `amazon-periodic-report`：核心指标环比、ASIN 增长/下滑榜、每日趋势。
2. `amazon-multi-store`：店铺对比、产品四象限、类目汇总、集中度风险、资源分配建议。
3. `amazon-lifecycle`：按月度趋势判导入/成长/成熟/衰退/清仓，配分阶段策略。
4. `amazon-launch-review`（新品）：阶段 KPI 对照与达标判定。
5. 输出：经营复盘报告 + 资源分配与下期关注。

---

## 场景 9：合规与售后

**触发**：用户说“查违规词 / 有没有侵权 / 退货为什么这么多 / 怎么写回复”。

**步骤**：

1. `amazon-compliance-check`：Listing 文案/图片描述的风险分级、问题清单、替换词库。
2. `amazon-return-analysis`：退货原因帕累托、SKU 退货率、客诉主题、回复话术草稿与改进动作。
3. `amazon-review-insights`（如需）：好评卖点 + 差评痛点。
4. 输出：合规整改清单 + 售后改进与回复草稿（人工确认后使用）。

---

## 汇总输出模板

见 `templates/action_plan_template.md`。核心结构：

1. 一句话结论（今天最该做的一件事 + 影响金额）。
2. 今日必做 ≤3 件（ASIN / 动作 / 影响金额 / 置信度 / 调用技能 / 需拍板）。
3. 本周、观察。
4. 需要老板拍板。
5. 数据缺口与下一步。
