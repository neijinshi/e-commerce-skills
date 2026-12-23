# 在 WorkBuddy 上安装「亚马逊运营技能包」

**能用吗？可以。** 本技能包采用 Agent Skills 标准（`SKILL.md` + YAML frontmatter 的 `name` / `description`），WorkBuddy 采用同一标准，40 个技能（第一批 12 + 第二批 28）都可以在 WorkBuddy 中使用，脚本和用法与 Codex 版一致（上传数据 → 说一句话 → 拿报告）。

**但不要直接上传 `amazon-ops-skills-first-batch.zip`：**
WorkBuddy 的「上传技能」一次只识别**一个技能**，要求 zip 解压后第一层就是技能目录（`技能名/SKILL.md`）。原来的整包 zip 是「总目录 → 40 个子技能」两层结构，会被判为找不到技能定义。
下面两种方法任选其一。

---

## 方法 A：上传技能（推荐，逐个安装，共 40 个）

1. 打开 WorkBuddy，左侧点击 **专家·技能·连接器** → **技能**。
2. 点击 **添加技能** → **上传技能**。
3. 选择 `upload-zips/` 里的 zip 文件，**一次一个，共 40 个都要上传**（可先装常用的 12 个，第二批 28 个按需补装）（保持 zip 压缩包状态，不要解压）：
   - `amazon-operations-manager.zip`（运营总控，唯一入口）
   - `amazon-ads-search-term-analysis.zip`（广告搜索词分析/诊断）
   - `amazon-bid-optimizer.zip`（竞价与预算优化）
   - `amazon-keyword-research.zip`（关键词词库）
   - `amazon-competitor-analysis.zip`（竞品分析）
   - `amazon-review-insights.zip`（评论/VOC 分析）
   - `amazon-listing-writer.zip`（Listing 文案）
   - `amazon-listing-audit.zip`（Listing 诊断）
   - `amazon-sales-diagnosis.zip`（销量下滑诊断）
   - `amazon-replenishment.zip`（补货预测）
   - `amazon-daily-report.zip`（运营日报）
   - `amazon-profit-calculator.zip`（利润/保本价测算）
   - **第二批 28 个（按模块，按需上传）**：
     - 选品立项：`amazon-market-size.zip`、`amazon-competition-analysis.zip`、`amazon-product-opportunity.zip`、`amazon-product-assessment.zip`
     - 竞品洞察：`amazon-differentiation.zip`、`amazon-competitor-monitor.zip`
     - 关键词流量：`amazon-keyword-value.zip`、`amazon-traffic-reverse.zip`、`amazon-ranking-diagnosis.zip`
     - Listing 视觉：`amazon-image-planner.zip`、`amazon-aplus-planner.zip`
     - 广告运营：`amazon-ads-architecture.zip`、`amazon-negative-targeting.zip`、`amazon-ads-review.zip`
     - 新品生命周期：`amazon-launch-plan.zip`、`amazon-launch-review.zip`、`amazon-lifecycle.zip`
     - 定价利润：`amazon-pricing-strategy.zip`、`amazon-promotion-calc.zip`、`amazon-deal-planning.zip`
     - 库存供应链：`amazon-fba-health.zip`、`amazon-excess-inventory.zip`、`amazon-procurement.zip`
     - 经营复盘：`amazon-periodic-report.zip`、`amazon-anomaly-detection.zip`、`amazon-multi-store.zip`
     - 合规售后：`amazon-compliance-check.zip`、`amazon-return-analysis.zip`
4. 上传完在 **已安装** 里确认 40 个技能都在，且开关为开启状态。
5. **新开一个会话**（或重启 WorkBuddy）让技能生效。

## 方法 B：整包复制（最快，不用一个个上传）

1. 把 `skills/` 里的 **40 个文件夹**（`amazon-*`）复制到 WorkBuddy 的用户级技能目录：
   - macOS / Linux：`~/.workbuddy/skills/`
   - Windows：`C:\Users\<你的用户名>\.workbuddy\skills\`
   - 目录不存在就自己新建。
2. 重启 WorkBuddy，或新开一个会话。
3. 在 WorkBuddy 的 **专家·技能·连接器 → 技能 → 已安装** 里确认能看到这 40 个技能。

> 40 个技能必须放在**同一个目录**下：总控技能 `amazon-operations-manager` 会按 `../amazon-<功能>/` 找同级的其他技能。

---

## 第一次使用：装依赖（让 WorkBuddy 自己做）

脚本需要 Python 3 和 `openpyxl`（3.1 或更高）。在 WorkBuddy 对话里直接发这句话：

> 请帮我安装 openpyxl（3.1 或更高版本），装好后确认一下能不能正常读写 Excel 文件。

如果 WorkBuddy 弹出是否允许执行命令 / 访问文件的提示，点「允许 / 同意」。它回复已经装好即可。

---

## 怎么用

- **直接说话 + 上传文件**（推荐）：例如上传搜索词报告后说「帮我分析这份搜索词报告」或「广告复盘」，WorkBuddy 会按技能描述自动匹配并调用对应技能。
- **显式调用**：输入 `/amazon-operations-manager` 走总控，或 `/amazon-ads-search-term-analysis` 等单个技能名。
- 所有技能都是**上传分析**模式：只出报告和建议，不会自动登录后台、改价、改广告或下采购单。
- 具体每个技能的话术、报告阅读顺序、领星导出对照，见原手册 `USER_GUIDE.md`（《亚马逊运营 Skill 使用手册》），内容通用。

---

## 和 Codex 版的区别（不影响使用）

| 项目 | Codex | WorkBuddy |
|---|---|---|
| 技能目录 | `~/.agents/skills/`（旧版 `~/.codex/skills/`） | `~/.workbuddy/skills/`（项目级：`<项目>/.workbuddy/skills/`） |
| 安装方式 | 复制技能文件夹 | 「上传技能」逐个上传 zip，或复制技能文件夹 |
| 显式调用 | `$技能名` | `/技能名`（或直接说需求自动触发） |
| 界面配置 `agents/openai.yaml` | 会读取（显示名称、默认提示） | 会被忽略，不影响运行 |
| 领星 MCP（可选只读） | Codex 设置页 / `~/.codex/config.toml` | 「专家·技能·连接器 → 连接器」添加自定义 MCP，URL 和 `X-Mcp-Key` Header 与 `references/lingxing-data.md` 相同 |

其他说明：
- 本文件夹里的 `skills/` 和 `upload-zips/` 已按 WorkBuddy 口径微调了 SKILL.md 里的平台说明，并清掉了 `__pycache__` 缓存文件；功能逻辑与 Codex 版完全一致。
- 40 个技能都通过了回归测试（40/40）。
