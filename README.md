# 亚马逊运营 Skills 仓库

本仓库提供 40 个亚马逊跨境电商运营 Skills，覆盖市场调研、竞品洞察、关键词、Listing、广告、定价、库存、经营复盘与合规售后。同一套技能按不同软件的安装规范做了适配，克隆后即可安装到对应工具。

## 目录结构

| 软件 | 技能源目录 | 说明 |
| --- | --- | --- |
| Codex | `amazon-ops-skills-first-batch/amazon-*` | 40 个技能目录，含 `agents/openai.yaml` |
| WorkBuddy | `amazon-ops-skills-workbuddy/skills/amazon-*` | 40 个技能目录，另含 `upload-zips/` 单技能 zip |
| Amazon Quick | `amazon-ops-skills-quick/skills/amazon-*` | 40 个技能目录，另含 `upload-zips/` 单技能 zip |

## 快速安装

```bash
git clone https://github.com/neijinshi/e-commerce-skills.git
cd e-commerce-skills
```

### Codex

```bash
./install-codex.sh
```

脚本会把 40 个 `amazon-*` 技能目录复制到 `~/.codex/skills/` 和 `~/.agents/skills/`，并安装 Python 依赖 `openpyxl>=3.1`。

手动安装等价命令：

```bash
mkdir -p ~/.codex/skills ~/.agents/skills
cp -R amazon-ops-skills-first-batch/amazon-* ~/.codex/skills/
cp -R amazon-ops-skills-first-batch/amazon-* ~/.agents/skills/
python3 -m pip install "openpyxl>=3.1"
```

> 只复制 `amazon-*` 目录；不要复制 `_shared/`、`README.md`、`run_all_tests.py`。

### WorkBuddy

```bash
./install-workbuddy.sh
```

脚本会把 40 个 `amazon-*` 技能目录复制到 `~/.workbuddy/skills/`，并安装 Python 依赖 `openpyxl>=3.1`。

手动安装等价命令：

```bash
mkdir -p ~/.workbuddy/skills
cp -R amazon-ops-skills-workbuddy/skills/amazon-* ~/.workbuddy/skills/
python3 -m pip install "openpyxl>=3.1"
```

也可以按 WorkBuddy 界面逐个上传 `amazon-ops-skills-workbuddy/upload-zips/*.zip`。

### Amazon Quick

Amazon Quick 通过界面安装，不提供命令行脚本。打开 Quick 的 Skills 功能，逐个上传 `amazon-ops-skills-quick/upload-zips/*.zip`，或从文件夹选择 `amazon-ops-skills-quick/skills/amazon-*`。

详细步骤见 [QUICK_INSTALL.md](amazon-ops-skills-quick/QUICK_INSTALL.md)。

## 安装后验证

```bash
ls ~/.codex/skills | grep -c '^amazon-'   # 期望 40
ls ~/.agents/skills | grep -c '^amazon-'  # 期望 40
ls ~/.workbuddy/skills | grep -c '^amazon-' # 期望 40
```

Codex 可跑一个技能做冒烟测试：

```bash
python3 ~/.codex/skills/amazon-profit-calculator/scripts/profit_calculator.py \
  --input ~/.codex/skills/amazon-profit-calculator/tests/sample_profit_input.csv \
  --outdir /tmp/profit_smoke
```

## 使用说明

- 老板版使用手册：[亚马逊运营Skill使用手册.md](亚马逊运营Skill使用手册.md)
- Codex 部署说明：[DEPLOY_CODEX.md](amazon-ops-skills-first-batch/DEPLOY_CODEX.md)
- WorkBuddy 安装说明：[WORKBUDDY_INSTALL.md](amazon-ops-skills-workbuddy/WORKBUDDY_INSTALL.md)
- Amazon Quick 安装说明：[QUICK_INSTALL.md](amazon-ops-skills-quick/QUICK_INSTALL.md)
- 技能总览：[README.md](amazon-ops-skills-first-batch/README.md)

所有技能均为上传分析模式：只读取上传的报表并给出建议，不会自动登录后台、改价、改广告或下单。
