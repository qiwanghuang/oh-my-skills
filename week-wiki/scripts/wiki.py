#!/usr/bin/env python3
"""week-wiki 目录操作（只新建或追加，不覆盖已有文件）。

用法（在项目内任意位置运行）：
  wiki.py where  [--date YYYY-MM-DD]          显示周记目录与本周目录；未设置时退出码 3
  wiki.py setup  <周记目录> [--force]          记住周记目录（写入项目根目录 .week-wiki.json），建 A- 文件
  wiki.py week   [--date YYYY-MM-DD]          建本周目录（6 个 H- 文件 + tasks/），更新 A-索引
  wiki.py req    <需求名> [--date ...]         在本周 H-使用说明 追加需求小节 R<n>
  wiki.py task   <任务名> --req R<n> [--date]  新建 T<nn>-<任务名>.md 与 T<nn>-开发计划.md，登记到清单与索引
  wiki.py extra  <名称> [--req R<n>] [--date]  新建 额外补充-<名称>.md

项目根目录：git 仓库根目录；不在 git 仓库内时为当前目录。
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TPL = SKILL / "templates"
CONFIG = ".week-wiki.json"
GLOSSARY = "H-专有名词解释表"
CORE = ["H-使用说明", GLOSSARY, "H-任务清单", "H-测试与完成标准", "H-方案变更记录", "H-实施记录"]
BAD_NAME = re.compile(r'[\\/:*?"<>|#^\[\]]')


def project_root():
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
        return Path(out.stdout.strip())
    except Exception:
        return Path.cwd()


def load_root(proj):
    path = proj / CONFIG
    if not path.exists():
        return None
    try:
        root = str(json.loads(path.read_text(encoding="utf-8")).get("root", "")).strip()
    except (ValueError, AttributeError):
        sys.exit(f"{path} 不是有效的 JSON，请修正或用 setup --force 重写")
    if not root:
        return None
    root = Path(root)
    return root if root.is_absolute() else proj / root


def week_of(day):
    monday = day - datetime.timedelta(days=day.weekday())
    sunday = monday + datetime.timedelta(days=6)
    return f"{monday.isoformat()}_{sunday:%m-%d}", monday, sunday


def parse_date(text):
    if not text:
        return datetime.date.today()
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        sys.exit(f"日期格式应为 YYYY-MM-DD：{text}")


def render(text, mapping):
    for key, value in mapping.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def create(path, text, quiet=False):
    if path.exists():
        if not quiet:
            print(f"已存在，未修改 {path}")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"创建 {path}")
    return True


def check_name(name, what):
    name = name.strip()
    if not name or BAD_NAME.search(name) or name.startswith("."):
        sys.exit(f"{what}不能为空，且不能包含 \\ / : * ? \" < > | # ^ [ ]：{name!r}")
    return name


def insert_table_row(text, heading, row):
    """在 heading 小节内第一张表格的末尾插入一行。"""
    lines = text.split("\n")
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == heading)
    except StopIteration:
        raise SystemExit(f"找不到小节“{heading}”，请先修复文件结构")
    i = start + 1
    while i < len(lines) and not lines[i].startswith("|"):
        if lines[i].startswith("## "):
            raise SystemExit(f"小节“{heading}”下没有表格")
        i += 1
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    lines.insert(i, row)
    return "\n".join(lines)


def require_root(proj):
    root = load_root(proj)
    if root is None:
        print(f"项目 {proj} 尚未设置周记目录（{CONFIG}）。请先询问用户，再运行：wiki.py setup <周记目录>")
        sys.exit(3)
    return root


def ensure_week(root, day, quiet=True):
    """补建目标周缺少的文件并登记索引，不覆盖已有内容或复制历史周。"""
    name, monday, sunday = week_of(day)
    wdir = root / name
    mapping = {"周": name, "周一": monday.isoformat(), "周日": sunday.isoformat()}
    created = False
    for core in CORE:
        src = TPL / "week" / f"{core}.md"
        created |= create(wdir / f"{core}.md", render(src.read_text(encoding="utf-8"), mapping), quiet)
    (wdir / "tasks").mkdir(parents=True, exist_ok=True)
    index = root / "A-索引.md"
    if not index.exists():
        create(index, (TPL / "root" / "A-索引.md").read_text(encoding="utf-8"))
    text = index.read_text(encoding="utf-8")
    if f"[[{name}/H-使用说明]]" not in text:
        index.write_text(_insert_index_row(text, f"| {name} | — | [[{name}/H-使用说明]] |"), encoding="utf-8")
        print(f"更新 {index}：登记 {name}")
    return wdir, name, created


def _insert_index_row(text, row):
    """索引按时间倒序：新周插在表头分隔线之后。"""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if re.match(r"^\|\s*-+", line) and i > 0 and lines[i - 1].startswith("| 周 |"):
            lines.insert(i + 1, row)
            return "\n".join(lines)
    raise SystemExit("A-索引.md 中找不到“| 周 | 需求 | 入口 |”表格，请先修复")


def cmd_where(args, proj):
    root = load_root(proj)
    name, monday, sunday = week_of(parse_date(args.date))
    print(f"项目根目录：{proj}")
    if root is None:
        print(f"周记目录：未设置（{proj / CONFIG} 不存在或为空）")
        return 3
    print(f"周记目录：{root}")
    wdir = root / name
    print(f"本周目录：{wdir}（{monday} 至 {sunday}）{'已存在' if wdir.is_dir() else '不存在'}")
    weeks = sorted(p.name for p in root.iterdir() if p.is_dir() and re.match(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}$", p.name)) if root.is_dir() else []
    earlier = [w for w in weeks if w < name]
    print(f"上一周目录：{earlier[-1] if earlier else '无'}（默认不读，用户要求时才看）")
    return 0


def cmd_setup(args, proj):
    cfg = proj / CONFIG
    old = load_root(proj)
    target = Path(args.root).expanduser()
    if not target.is_absolute():
        target = (Path.cwd() / target).resolve()
    if old is not None and old.resolve() != target and not args.force:
        print(f"已设置周记目录 {old}；如需更换请加 --force（旧目录不会自动搬迁）")
        return 1
    try:
        stored = str(target.relative_to(proj.resolve()))
    except ValueError:
        stored = str(target)
    cfg.write_text(json.dumps({"root": stored}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"写入 {cfg}：root = {stored}")
    for name in ("A-使用说明.md", "A-索引.md"):
        create(target / name, (TPL / "root" / name).read_text(encoding="utf-8"))
    return 0


def cmd_week(args, proj):
    root = require_root(proj)
    if not (root / "A-使用说明.md").exists():
        create(root / "A-使用说明.md", (TPL / "root" / "A-使用说明.md").read_text(encoding="utf-8"))
    wdir, name, created = ensure_week(root, parse_date(args.date), quiet=False)
    print(f"本周目录：{wdir}" + ("（新建）" if created else "（已存在）"))
    return 0


def next_number(pattern, texts):
    nums = [int(m) for t in texts for m in re.findall(pattern, t)]
    return max(nums, default=0) + 1


def cmd_req(args, proj):
    root = require_root(proj)
    name = check_name(args.name, "需求名")
    wdir, week, _ = ensure_week(root, parse_date(args.date))
    usage = wdir / "H-使用说明.md"
    text = usage.read_text(encoding="utf-8")
    rid = f"R{next_number(r'(?m)^## R(\d+)[：:]', [text])}"
    snippet = render((TPL / "snippets" / "需求小节.md").read_text(encoding="utf-8"),
                     {"需求编号": rid, "需求名": name, "周": week})
    text = insert_table_row(text, "## 本周需求", f"| {rid} | {name} | — | — | 分析中 |")
    text = text.rstrip("\n") + "\n" + snippet
    usage.write_text(text, encoding="utf-8")
    print(f"更新 {usage}：新增 {rid}：{name}")
    index = root / "A-索引.md"
    itext = index.read_text(encoding="utf-8")
    pattern = re.compile(rf"^(\| {re.escape(week)} \| )(.*?)( \| \[\[{re.escape(week)}/H-使用说明\]\] \|)$", re.M)
    m = pattern.search(itext)
    if m:
        cur = m.group(2).strip()
        new = name if cur in ("", "—") else (cur if name in cur.split("、") else f"{cur}、{name}")
        index.write_text(itext[:m.start()] + m.group(1) + new + m.group(3) + itext[m.end():], encoding="utf-8")
        print(f"更新 {index}：{week} 需求列")
    return 0


def cmd_task(args, proj):
    root = require_root(proj)
    name = check_name(args.name, "任务名")
    if name == "开发计划":
        sys.exit("任务名不能叫“开发计划”")
    wdir, week, _ = ensure_week(root, parse_date(args.date))
    usage = (wdir / "H-使用说明.md").read_text(encoding="utf-8")
    reqs = set(re.findall(r"(?m)^## (R\d+)[：:]", usage))
    if args.req not in reqs:
        sys.exit(f"本周 H-使用说明 中没有需求 {args.req}（现有：{', '.join(sorted(reqs)) or '无'}）。先运行 wiki.py req <需求名>")
    tasks = wdir / "tasks"
    existing = [p.name for p in tasks.glob("T*.md")]
    num = next_number(r"^T(\d+)-", existing)
    if num > 99:
        sys.exit("本周任务编号已超过 99")
    tid = f"T{num:02d}"
    mapping = {"周": week, "任务编号": tid, "任务名": name, "需求编号": args.req}
    create(tasks / f"{tid}-{name}.md", render((TPL / "task" / "任务.md").read_text(encoding="utf-8"), mapping))
    create(tasks / f"{tid}-开发计划.md", render((TPL / "task" / "开发计划.md").read_text(encoding="utf-8"), mapping))
    plan = wdir / "H-任务清单.md"
    plan.write_text(insert_table_row(plan.read_text(encoding="utf-8"), "## 任务总览",
                                     f"| {tid} | {args.req} | {name} | 计划中 | 未开始 | 写开发计划 | [[{week}/tasks/{tid}-{name}]] |"),
                    encoding="utf-8")
    print(f"更新 {plan}：登记 {tid}")
    std = wdir / "H-测试与完成标准.md"
    std.write_text(insert_table_row(std.read_text(encoding="utf-8"), "## 通过情况索引",
                                    f"| {tid} | 1 | 0 | 全部未测 |"), encoding="utf-8")
    print(f"更新 {std}：登记 {tid}")
    return 0


def cmd_extra(args, proj):
    root = require_root(proj)
    name = check_name(args.name, "名称")
    wdir, week, _ = ensure_week(root, parse_date(args.date))
    mapping = {"周": week, "名称": name}
    if args.req:
        mapping["需求编号"] = args.req
    create(wdir / f"额外补充-{name}.md", render((TPL / "snippets" / "额外补充.md").read_text(encoding="utf-8"), mapping))
    print(f"提醒：在 {wdir / 'H-使用说明.md'} 的“本周补充文档”中登记 [[{week}/额外补充-{name}]]")
    return 0


def main():
    parser = argparse.ArgumentParser(description="week-wiki 目录操作", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("where"); p.add_argument("--date")
    p = sub.add_parser("setup"); p.add_argument("root"); p.add_argument("--force", action="store_true")
    p = sub.add_parser("week"); p.add_argument("--date")
    p = sub.add_parser("req"); p.add_argument("name"); p.add_argument("--date")
    p = sub.add_parser("task"); p.add_argument("name"); p.add_argument("--req", required=True); p.add_argument("--date")
    p = sub.add_parser("extra"); p.add_argument("name"); p.add_argument("--req"); p.add_argument("--date")
    args = parser.parse_args()
    proj = project_root()
    return {"where": cmd_where, "setup": cmd_setup, "week": cmd_week, "req": cmd_req,
            "task": cmd_task, "extra": cmd_extra}[args.cmd](args, proj)


if __name__ == "__main__":
    sys.exit(main())
