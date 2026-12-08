# oh-my-skills

一组面向 AI 编程助手的可复用 skills，覆盖代码流程阅读和按周管理开发文档。每个 skill 独立存放在一个目录中，以 `SKILL.md` 作为入口，可按需安装。

## Skills

| Skill | 用途 | 示例请求 |
| --- | --- | --- |
| [read-code-flow](read-code-flow/SKILL.md) | 梳理业务的完整调用链路，在关键位置添加统一格式、按执行顺序编号的注释 | “带我看一下登录业务的完整流程，并加上流程注释” |
| [week-wiki](week-wiki/SKILL.md) | 按周记录需求、开发计划、决策、实施与验收，维护本周专有名词，附带模板和管理脚本 | “用 week-wiki 为本周的新需求建文档并拆分任务” |

## 目录结构

```text
oh-my-skills/
├── README.md
├── .gitignore
├── .gitattributes
├── read-code-flow/
│   └── SKILL.md
└── week-wiki/
    ├── SKILL.md
    ├── references/       # 操作流程与写作规范
    ├── templates/        # 全局、周（含本周名词表）、任务及片段模板
    ├── scripts/
    │   ├── wiki.py       # 创建周记、需求、任务等
    │   └── check.py      # 检查文档一致性
    └── tests/            # 标准库测试，使用临时目录验证脚本
```

## 安装与使用

需要支持 `SKILL.md` 的 AI 助手。不同工具的技能目录和加载方式可能不同，请以所用工具的说明为准。运行 `week-wiki` 脚本需要 Python 3.9 或更新版本，仅使用 Python 标准库，无需安装第三方依赖。

先克隆仓库：

```bash
git clone https://github.com/qiwanghuang/oh-my-skills.git
cd oh-my-skills
```

以 Codex 的用户级技能目录 `~/.agents/skills/` 为例，在仓库根目录执行以下命令，安装需要的 skill：

```bash
mkdir -p ~/.agents/skills
cp -R read-code-flow ~/.agents/skills/
cp -R week-wiki ~/.agents/skills/
```

如果目标目录已有同名 skill，请先确认是否需要更新或备份，再执行复制。安装时保留完整的 skill 目录，尤其是 `week-wiki` 的参考文档、模板和脚本。

让助手重新加载技能或开启新会话后，可以直接提出对应需求，也可以明确指定 skill 名称。具体操作规范见各自的 `SKILL.md`。

### read-code-flow

```text
使用 read-code-flow，梳理订单创建的完整调用链路，并在关键代码位置添加流程注释。
```

注释格式示例：

```text
// read-code：【订单创建｜入口校验 | 第1步/共5步】校验请求参数，下一步进入订单服务
```

只添加注释，不修改业务逻辑；步骤按实际执行顺序编号。

### week-wiki

```text
使用 week-wiki，将周记放在 docs/weekly，为本周的订单导出需求建立文档并拆分任务。
```

也可以手动运行管理脚本。以下示例从需要记录周记的目标项目根目录执行，假设 skill 已安装到用户级目录：

```bash
# 设置周记目录，并生成全局入口文件
python3 ~/.agents/skills/week-wiki/scripts/wiki.py setup docs/weekly

# 创建本周目录与核心文档
python3 ~/.agents/skills/week-wiki/scripts/wiki.py week

# 新增需求，再为该需求创建任务（R1 为首次创建的需求编号）
python3 ~/.agents/skills/week-wiki/scripts/wiki.py req "订单导出"
python3 ~/.agents/skills/week-wiki/scripts/wiki.py task "导出接口" --req R1

# 检查根目录及本周文档的一致性
python3 ~/.agents/skills/week-wiki/scripts/check.py
```

脚本用于生成文档骨架，内容仍需按实际需求补全；刚生成的文档可能因占位符或待填写内容未通过检查。开发计划按 skill 规定分三步确认后再实施。

每周目录包含六份核心文档，其中 `H-专有名词解释表.md` 固定为“专有名词名 / 白话解释 / 项目关联与使用举例”三列。每周独立维护，只收录本周实际使用的术语；承接任务时按需迁移相关条目，补全本周举例，来源记在本周使用说明的“承接说明”中，不整表复制。新周名词表为空，不自动沿用上周内容。

已有项目运行建周、需求、任务或补充文档命令时，会补建目标周缺少的名词表，已有文件不覆盖。检查器会检查表头、三列结构、重复名称和空字段；空表允许通过，旧周缺表仅提醒，检查过程不修改文档。术语含义和使用举例仍需结合项目事实核对。

维护脚本后，可在本仓库根目录运行标准库测试，无需安装第三方依赖：

```bash
python3 -B -m unittest discover -s week-wiki/tests -v
```

## 维护约定

- 新增 skill 时，新建独立目录，并在 `SKILL.md` 的 YAML 头部填写 `name` 和 `description`。
- 参考文档、模板与脚本放在对应 skill 目录内，避免依赖个人机器的绝对路径。
- 新增或调整 skill 后，同步更新上方的 Skills 列表与使用说明。
- `.gitignore` 忽略系统文件、编辑器本地配置、Python 缓存、虚拟环境、日志及 `.env` 文件；允许提交 `.env.example`。
- `.gitattributes` 自动识别文本文件，并将 Markdown 和 Python 文件统一为 LF 换行。

## 许可证

当前尚未指定开源许可证。如计划允许他人使用、修改或分发，请在明确授权范围后添加合适的 `LICENSE` 文件。
