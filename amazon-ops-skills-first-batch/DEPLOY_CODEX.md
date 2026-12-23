# 部署到 Codex

## 1. 安装技能

Codex 按 Agent Skills 标准发现技能：读取目录里的 `SKILL.md`（YAML frontmatter 的 `name`、`description`），按需加载 `scripts/`、`references/`、`templates/`。

### 方式 A：用户级（推荐，所有项目可用）

```bash
mkdir -p ~/.agents/skills
cp -R amazon-* ~/.agents/skills/
```

旧版 Codex 也识别 `~/.codex/skills/`：

```bash
mkdir -p ~/.codex/skills
cp -R amazon-* ~/.codex/skills/
```

### 方式 B：项目级（只在该仓库可用）

```bash
mkdir -p <你的项目>/.agents/skills
cp -R amazon-* <你的项目>/.agents/skills/
```

> 只复制 `amazon-*` 目录；不要复制 `_shared/`、`README.md`、`run_all_tests.py`（它们不是技能）。

## 2. 安装 Python 依赖

```bash
python3 -m pip install "openpyxl>=3.1"
```

（每个技能目录下有 `requirements.txt`，内容相同。）

## 3. 验证安装

```bash
ls ~/.agents/skills/ | grep '^amazon-'
# 应看到 40 个目录

python3 ~/.agents/skills/amazon-profit-calculator/scripts/profit_calculator.py \
  --input ~/.agents/skills/amazon-profit-calculator/tests/sample_profit_input.csv \
  --outdir /tmp/profit_smoke
```

## 4. 调用方式

- 显式调用：`$amazon-operations-manager`、`$amazon-ads-search-term-analysis`、`$amazon-daily-report` 等。
- 或 `/skills` 选择技能。
- 或直接用自然语言描述任务，Codex 按 description 自动匹配（例如“帮我分析这份搜索词报告”“今天该做什么”“这个 ASIN 销量下滑了”）。
- 每个技能的 `agents/openai.yaml` 提供显示名、默认提示词与 `allow_implicit_invocation: true`。

## 5. 推荐用法：从总控进入

- 日常：`$amazon-operations-manager` + 上传每日数据/报表，让它编排下游技能。
- 广告：直接 `$amazon-ads-search-term-analysis` 上传搜索词报告；需要调竞价时接 `$amazon-bid-optimizer`。
- 单个问题：直接用对应技能（利润、补货、评论、竞品、Listing、销量诊断、日报、市场容量、竞争分析、选品、立项、差异化、竞品监控、关键词价值、流量反查、排名诊断、图片策划、A+ 策划、广告架构、否词拓词、广告结构复盘、新品计划、新品复盘、生命周期、定价、促销测算、大促策划、FBA 健康、滞销库存、采购资金、周报月报、异常诊断、多店铺、合规检查、客诉退货）。

## 6. 可选：接入领星 MCP（只读补数）

领星官方 MCP 支持 Codex 等支持 Streamable HTTP 的 Agent。在 Codex 的 MCP 设置页新增：

- 名称：`lingxing-mcp`
- 传输：`streamableHttp`（流式 HTTP）
- URL：`https://openmcp.lingxing.com/mcp-servers/lingxing-mcp`
- Header：键 `X-Mcp-Key`，值 = 领星【AI助手】→【MCP】→【复制密钥】

或把下面 JSON 发给 Codex 让其添加（注意密钥保密）：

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

> 本批技能是**上传分析**：默认读文件；MCP 仅用于只读补数/核对，不调用任何写入类工具。限速 QPS=1。

## 7. 升级/卸载

- 升级单个技能：用新版 `amazon-<功能>/` 覆盖同名目录，重启会话。
- 卸载：删除 `~/.agents/skills/amazon-<功能>/`。
