# 部署与使用：领星 ERP（上传分析优先）

本批技能默认**离线分析领星 ERP 导出的报表**：用户在领星导出 Excel/CSV → 上传给 Codex → 技能输出诊断与建议。可选接入**领星 MCP** 做只读补数/核对；不调用任何写入类工具。

## 1. 领星 ERP 导出路径（菜单名以实际版本为准）

| 技能 | 领星导出位置 | 需要的字段 | 输入模板 |
|---|---|---|---|
| `amazon-ads-search-term-analysis` | 广告管理 → 搜索词 → 导出 | 客户搜索词、投放、匹配类型、曝光、点击、花费、7天销售额、订单 | 技能内 `templates/search_term_input_template.csv` |
| `amazon-bid-optimizer` | 广告管理 → 关键词 / 商品投放 → 导出 | 活动、广告组、关键词/ASIN、匹配、曝光、点击、订单、销售额、花费、当前竞价 | `templates/keyword_performance_template.csv` |
| `amazon-profit-calculator` | 财务 → 利润报表 / 成本表 | 售价、采购、头程、FBA 费、佣金、退货率 | `templates/profit_input_template.csv` |
| `amazon-keyword-research` | 关键词排名 / 流量词 / 广告搜索词 | 关键词、搜索量、曝光、点击、订单、花费、销售额 | `templates/keyword_input_template.csv` |
| `amazon-competitor-analysis` | 竞品 / 关键词排名 / 卖家精灵导出 | ASIN、品牌、价格、评分、评论、月销、卖点 | `templates/competitor_input_template.csv` |
| `amazon-review-insights` | 评论管理 → 导出 / 退货报表 | 星级、标题、正文、日期、变体、退货原因 | `templates/review_input_template.csv` |
| `amazon-listing-writer` | 产品档案 / Listing | 产品类型、材质、尺寸、卖点、关键词 | `templates/product_facts_template.csv` |
| `amazon-listing-audit` | Listing / 产品管理 | 标题、五点、描述、搜索词、图片数、价格、评分、评论 | `templates/listing_input_template.csv` |
| `amazon-sales-diagnosis` | 销售 → 销售分析（按 ASIN / 日期） | 日期、ASIN、会话、订单、销量、销售额、广告、库存 | `templates/sales_daily_template.csv` |
| `amazon-replenishment` | 库存 → 库存明细 / 补货建议 | SKU、FBA 可售、待入库、在途、周期、销量、MOQ | `templates/inventory_input_template.csv` |
| `amazon-daily-report` | 销售分析 + 广告 + 库存 + 退款 | 日期、ASIN、会话、订单、销售额、广告、退款、库存 | `templates/daily_input_template.csv` |
| `amazon-operations-manager` | 以上任意组合 | 自然语言 + 多张报表 | `templates/actions_input_template.json` |
| `amazon-market-size` | 竞品 / 关键词排名 / 类目报表 | ASIN、品牌、价格、月销量、销售额、上架日期 | `templates/market_input_template.csv` |
| `amazon-competition-analysis` | 竞品 / 类目报表 | ASIN、品牌、价格、月销量、评论数、评分、上架日期 | `templates/competition_input_template.csv` |
| `amazon-product-opportunity` | 选品 / 关键词 / 类目机会表 | 候选、搜索量、月销量、价格、成本、评论、评分、竞争度、CPC、增长率 | `templates/opportunity_input_template.csv` |
| `amazon-product-assessment` | 产品档案 + 成本表 + 市场数据 | 候选、价格、成本、头程、FBA 费、搜索量、CR3、评论、MOQ、交期、风险 | `templates/assessment_input_template.csv` |
| `amazon-differentiation` | 竞品 / 产品属性导出 | ASIN、品牌、价格、is_own + 属性列（0/1 或分类）+ VOC 痛点 | `templates/differentiation_input_template.csv` |
| `amazon-competitor-monitor` | 竞品快照（两期导出） | ASIN、价格、评分、评论数、BSR、月销量、标题、优惠券、A+、视频 | `templates/monitor_current_template.csv` / `monitor_previous_template.csv` |
| `amazon-keyword-value` | 关键词排名 / 流量词 / 广告关键词 | 关键词、搜索量、CTR、CVR、CPC、竞争度、增长率、相关性、客单价 | `templates/keyword_value_template.csv` |
| `amazon-traffic-reverse` | 关键词排名 / 流量词（竞品反查） | 关键词、竞品 ASIN、搜索量、流量占比、点击量、自然排名、广告排名 | `templates/traffic_reverse_template.csv` |
| `amazon-ranking-diagnosis` | 关键词排名 / 流量词 → 导出（两期） | 关键词、ASIN、搜索量、上期排名、本期排名 | `templates/ranking_input_template.csv` |
| `amazon-image-planner` | 产品档案 | 产品名、材质、尺寸、场景、卖点、关键词 | `templates/image_plan_template.csv` |
| `amazon-aplus-planner` | 产品档案 / 品牌资料 | 品牌、产品、品牌故事、卖点、认证、评价亮点 | `templates/aplus_plan_template.csv` |
| `amazon-ads-architecture` | 产品档案 + 成本 + 关键词 | SKU、售价、CVR、目标 ACOS、阶段、月预算、关键词 | `templates/ads_arch_template.csv` |
| `amazon-negative-targeting` | 广告管理 → 搜索词 → 导出 | 客户搜索词、活动、广告组、匹配、曝光、点击、花费、销售额、订单 | `templates/negative_targeting_template.csv` |
| `amazon-ads-review` | 广告管理 → 广告活动 → 导出 | 活动、类型、投放类型、日预算、曝光、点击、花费、销售额、订单、投放天数 | `templates/ads_review_template.csv` |
| `amazon-launch-plan` | 产品档案 + 成本 + 库存 + 关键词 | SKU、售价、成本、库存、月广告预算、目标日均单量、交期、关键词 | `templates/launch_plan_template.csv` |
| `amazon-launch-review` | 销售分析 + 广告 + 库存（新品每日） | 日期、ASIN、会话、订单、销量、销售额、广告、评分、评论数、库存、退款 | `templates/launch_review_template.csv` |
| `amazon-lifecycle` | 销售分析（多月度按 SKU） | 月份、SKU、销量、销售额、广告、库存、毛利率、上架日期 | `templates/lifecycle_template.csv` |
| `amazon-pricing-strategy` | 成本表 + 竞品价格 | SKU、售价、成本、FBA 费、佣金率、目标利润率、竞品最低/均价/最高价 | `templates/pricing_template.csv` |
| `amazon-promotion-calc` | 活动方案 + 成本表 | SKU、售价、成本、活动类型、折扣、活动费用、日均销量、天数、预估倍数 | `templates/promotion_template.csv` |
| `amazon-deal-planning` | 大促报名表 + 库存 + 成本 | SKU、售价、成本、日均销量、活动价/折扣、活动天数、费用、广告预算、库存、交期 | `templates/deal_plan_template.csv` |
| `amazon-fba-health` | 库存 → FBA 库存 / 库龄报表 | SKU、可售、在途、预留、不可售、181/271/365+ 库龄、近 30 天销量、成本 | `templates/fba_health_template.csv` |
| `amazon-excess-inventory` | 库存 → 库存明细（含库龄） | SKU、库存、成本、售价、近 30 天销量、距上次出单天数、库龄分段 | `templates/excess_template.csv` |
| `amazon-procurement` | 库存 + 采购 / 供应商资料 | SKU、供应商、采购单价、MOQ、整箱、生产/物流天数、库存、在途、销量、账期 | `templates/procurement_template.csv` |
| `amazon-periodic-report` | 销售分析 + 广告 + 退款（多日） | 日期、ASIN、会话、订单、销量、销售额、广告、退款金额 | `templates/periodic_input_template.csv` |
| `amazon-anomaly-detection` | 销售分析 + 广告 + 库存（多日） | 日期、ASIN、会话、订单、销量、销售额、广告、售价、评分、库存、退款 | `templates/anomaly_input_template.csv` |
| `amazon-multi-store` | 多店铺 / 多产品经营汇总 | 店铺、ASIN/SKU、产品、类目、销售额、订单、广告、利润、货币 | `templates/multi_store_template.csv` |
| `amazon-compliance-check` | Listing / 产品管理 | ASIN、标题、五点、描述、Search Terms、主图/图片描述、A+ 文案 | `templates/compliance_input_template.csv` |
| `amazon-return-analysis` | 退货报表 + 销量 + 客诉记录 | 订单号、SKU、退货日期、数量、退款金额、原因、状态、买家评论 | `templates/return_input_template.csv` |

> 领星不同版本、不同店铺的列名可能略有差异。脚本按中英文别名“包含匹配”；先运行 `--inspect` 看识别结果：
> `python3 <技能>/scripts/<脚本>.py --input <领星导出.xlsx> --inspect`

## 2. 领星 MCP（可选，只读）

官方说明：领星 MCP 是基于 MCP 协议的官方服务，可让 AI 助手查询领星 ERP 的库存、Listing、销售、利润、关键词排名、竞品、跟卖等数据。

### 2.1 开通与配置

1. 超级管理员在领星【业务配置】→【开放接口】→【MCP】中启用（仅限付费用户）。
2. 在【AI助手】→【MCP】/【管理MCP】复制服务器 URL 和鉴权密钥。
3. 在 Codex（或其他支持 Streamable HTTP 的 Agent）里添加 MCP 服务器：
   - URL：`https://openmcp.lingxing.com/mcp-servers/lingxing-mcp`
   - 传输：`streamableHttp`（流式 HTTP）
   - Header：键 `X-Mcp-Key`，值 = 你的密钥
4. URL 与当前领星账号的数据权限绑定；密钥只放本地 MCP 配置，不写进技能文件、不分享。

```json
{
  "mcpServers": {
    "lingxing-mcp": {
      "type": "streamableHttp",
      "url": "https://openmcp.lingxing.com/mcp-servers/lingxing-mcp",
      "headers": { "X-Mcp-Key": "<你的领星 MCP 密钥>" }
    }
  }
}
```

### 2.2 广告类工具（工具名以实际工具清单为准）

| 工具 | 用途 | 对应技能 |
|---|---|---|
| `ad_campaign_report` | 广告活动报告 | `amazon-ads-search-term-analysis` / `amazon-bid-optimizer` |
| `ad_campaign_group_report` | 广告组报告 | 同上 |
| `ad_campaign_keyword_report` | 关键词报告 | `amazon-bid-optimizer` |
| `ad_campaign_targeting_report` | 商品投放（ASIN 定投）报告 | `amazon-bid-optimizer` |
| `ad_campaign_search_term_report` | 搜索词报告 | `amazon-ads-search-term-analysis` |
| `ad_campaign_product_report` | 推广商品报告 | 广告诊断 |

- 限速：每秒 1 次（QPS=1），每分钟 100 次；分页逐页请求，不要并发。
- 只调用只读查询类工具；不调用任何写入/修改类工具。
- 其他模块（销售、利润、库存、补货、关键词排名、竞品）的工具名在 MCP 工具清单中按名称发现。

## 3. 推荐工作流（上传分析）

1. 老板/运营在领星导出对应报表（一个站点/币种一个文件，避免混币）。
2. 在 Codex 调用对应技能（或 `$amazon-operations-manager`），上传文件。
3. 技能先 `--inspect` 识别列名 → 运行脚本 → 输出 Excel + Markdown。
4. 老板看“一句话结论 + 影响金额 + 待确认事项”；运营按清单在领星/亚马逊后台执行。
5. 7 天后复盘（可在 `amazon-daily-report` 用 `--actions-log` 跟踪动作）。

## 4. 常见问题

| 问题 | 处理 |
|---|---|
| 列名识别不到 | 运行 `--inspect` 看哪个字段为 `None`；按 `templates/` 的列名改表头或补列 |
| 金额/百分比格式 | 支持千分位、货币符号、`15%` 或 `0.15`；同一文件不要混币种 |
| 多店铺/多站点 | 按店铺/站点拆文件分别分析；或确认货币一致后再合并 |
| 广告数据延迟 | 日报/销量诊断中注明“广告数据可能延迟 1–2 天” |
| 领星 MCP 鉴权失败 | 检查 `X-Mcp-Key` 是否配置、密钥是否完整、MCP 是否已启用、账号权限、URL 是否 https |
| 工具太多选不准 | 只保留必要 MCP 工具；提示词写具体（如“查 ASIN B0XXXX 的广告活动报告”） |

## 5. 安全

- 领星 MCP URL 与密钥和账号数据权限绑定，不要提交到 Git、不要写进技能目录。
- 本批技能不自动登录、不自动改后台；所有写操作由人工在领星/亚马逊后台完成。
