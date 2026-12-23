# 亚马逊运营 Skill 包 —— Amazon Quick 安装与使用说明

## 能不能用？

**能用。** Amazon Quick 的「Skills（技能）」采用 Agent Skills 标准，和 Codex / WorkBuddy 是同一套 `SKILL.md` 规范（frontmatter 的 `name` / `description` + 说明正文 + 可选脚本/参考文件）。Quick 的官方文档说明了这些创建方式：`Customize → Skills → Create → From file`（上传 `.md` 或 `.zip`）、`From folder`（选一个根目录有 `SKILL.md` 的文件夹）以及 `From chat`。技能附带的 Python 脚本由 Quick 的 **Code Execution** 系统工具执行。

> 说明：按 AWS 官方博客，基于 Agent Skills 标准的 Skills 随 Quick 桌面版（2026-04 预览、2026-09 GA）提供；下面的安装入口与「Try it / Publish / Share」按钮名称均来自 Quick 官方用户指南。不同版本界面可能略有差异，以你账号里看到的为准。

## 本包已为 Quick 做的 4 处适配

1. **一个压缩包 = 一个技能**：`upload-zips/` 里是 40 个单技能 zip（第一批 12 + 第二批 28），解压后第一层就是 `amazon-xxx/SKILL.md`，可直接在 `From file` 上传（总包的两层目录结构 Quick 识别不了，和 WorkBuddy 一样）。
2. **不依赖 `pip install`**：Quick 的代码执行沙盒只能用预装库，不支持 `pip install`。本包每个技能的 `scripts/` 里都内置了纯标准库的 `xlsx_lite.py`：沙盒有 `openpyxl` 时优先用 openpyxl，没有时自动回退到 `xlsx_lite.py`，照样读写 `.xlsx`（表头配色、列宽、冻结窗格、筛选、数字格式都保留）。**你不需要安装任何依赖。**
3. **总控按技能名调用**：Quick 里已安装的技能不在本地同级文件夹，`amazon-operations-manager` 已改为“按技能名加载/调用已安装的 `amazon-<功能>` 技能”，不再读 `../amazon-<功能>/` 路径。
4. **去掉 Codex 专用文件**：`agents/openai.yaml` 已从 Quick 版移除；Quick 里也没有 `$技能名` / `/技能名` 的写法，直接说技能名或描述任务即可。

## 安装（一次性，约 5 分钟）

前提：使用 **Amazon Quick 桌面版**，账号可以创建技能（管理员若在 custom permissions 里限制了 Skills 能力，入口会不可用）。

### 方法 A：上传 zip（推荐）

1. 打开 Quick → **Customize → Skills → Create → From file**。
2. 选择 `upload-zips/` 里的一个 zip，例如先装：
   - `amazon-operations-manager.zip`（总控入口）
   - `amazon-daily-report.zip`（运营日报）
   - `amazon-ads-search-term-analysis.zip`（广告诊断）
3. 上传后按提示 Review and edit → **Save**。
4. 在技能详情面板点 **Try it** 测试（见下方“首次验证”）。
5. 重复第 1–4 步，把 40 个 zip 都装上（可按需先装常用的十几个，其余随时补装）。
6. 测试没问题后点 **Publish**；要给同事用，再点 **Share** 选择分享对象（Publish 和 Share 是两步，发布不会自动分享）。

### 方法 B：从文件夹创建

如果不想用 zip：`Create → From folder`，选择 `skills/` 下对应的 `amazon-xxx` 文件夹（该文件夹根目录里有 `SKILL.md` 和 `scripts/`、`references/` 等）。其余步骤同上。

## 首次验证（1 分钟）

1. 装好 `amazon-daily-report`，点技能详情里的 **Try it**。
2. 上传样例文件 `skills/amazon-daily-report/tests/sample_daily.csv`。
3. 说：**“用 amazon-daily-report 出日报”**。
4. 看到汇总数字、异常清单和生成的 `.xlsx` 文件，就说明代码执行、文件读写和 openpyxl/xlsx_lite 回退都正常。

广告诊断可以再用一份搜索词报告试：“用 amazon-ads-search-term-analysis 分析这份广告数据”。

## 日常使用

- 新开对话 → 直接上传数据文件（`.xlsx` / `.csv`）→ 说需求或点名技能：
  - “用 amazon-daily-report 出今天的日报”
  - “用 amazon-ads-search-term-analysis 分析这份搜索词报告”
  - 更多话术照抄《亚马逊运营 Skill 使用手册（老板版）》。
- **总控**：说“今天该做什么 / 销量下滑怎么办 / 准备上新品 / 帮我安排一下”，Quick 会匹配到 `amazon-operations-manager`，再由它按技能名调度下游技能。
- **数据文件**：优先把文件直接上传到对话里；不要填本机绝对路径（Quick 沙盒访问不到你的电脑路径，除非你把该文件夹授权给 Quick 桌面版）。
- **输出文件**：让 Quick 把结果写到沙盒可写目录（临时目录或你授权的文件夹），生成后用文件卡片下载。

## 常见问题

| 现象 | 处理 |
|---|---|
| 找不到 Skills / 无法 Create | 确认用的是 Quick 桌面版；让管理员检查 Skills 相关 custom permissions |
| 上传 zip 后提示找不到 SKILL.md | 改用 `Create → From folder` 直接选 `skills/amazon-xxx` 文件夹；若要自己重新压缩，确保 zip 第一层就是 `amazon-xxx/SKILL.md` |
| 说了需求但技能没触发 | 在话术里直接点名技能名（如 `amazon-daily-report`）；确认技能已启用（Enable）且已 Publish |
| 提示缺 openpyxl | 本包会自动改用内置 `scripts/xlsx_lite.py`，无需处理；若你改过技能文件，确认 `scripts/xlsx_lite.py` 还在 |
| 运行脚本提示找不到 `scripts/` | 跟 Quick 说“先定位本技能附带的 scripts 目录，再在该目录下运行 `python3 scripts/xxx.py`” |
| `.xlsx` 输出打不开或内容不对 | 先在 Try it 里复测样例；本包回归测试覆盖了 openpyxl 与 xlsx_lite 两条路径。如仍异常，把报错发给维护人 |
| 想接领星 MCP | 在 Quick 的连接器 / MCP 设置中添加自定义 MCP 连接器，URL 与 Header 见各技能 `references/lingxing-data.md` |

## 包内容

```
amazon-ops-skills-quick/
├── QUICK_INSTALL.md            ← 本文件
├── upload-zips/                ← 40 个单技能 zip（From file 上传用）
│   ├── amazon-operations-manager.zip
│   ├── amazon-daily-report.zip
│   ├── amazon-ads-search-term-analysis.zip
│   └── ...（共 40 个）
└── skills/                     ← 40 个技能文件夹（From folder 用）
    └── amazon-xxx/
        ├── SKILL.md
        ├── scripts/            ← 含 xlsx_lite.py（纯标准库回退）
        ├── references/
        ├── templates/
        ├── tests/
        └── requirements.txt    ← Codex/WorkBuddy 环境用；Quick 不需要装
```
