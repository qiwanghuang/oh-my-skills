#!/usr/bin/env python3
"""week-wiki 自检（只读，不修改文件）。

用法：
  check.py                         检查根目录 + 本周
  check.py --week 2026-10-19_10-25 检查根目录 + 指定周
  check.py --all                   检查根目录 + 所有周
  check.py --root <周记目录>       不读 .week-wiki.json，直接指定周记目录
  check.py --date YYYY-MM-DD       以该日期所在周为“本周”
  check.py --stale 旧词1,旧词2     检查已废弃说法残留（删除线、代码块内不算）

退出码：有错误为 1；只有警告或全部通过为 0；未设置周记目录为 3。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wiki import CONFIG, CORE, GLOSSARY, load_root, project_root, week_of, parse_date  # noqa: E402

WEEK_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}$")
WEEK_PAT = r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}"
TEST_ID = r"T\d{2}-[A-Z]\d{2}"
TASK_STATUS = {"计划中", "进行中", "阻塞", "已完成", "已转入下周"}
PLAN_STATUS = {"未开始", "开发设计待确认", "测试设计待确认", "文档纪要待确认", "已确认"}
RESULTS = {"未测", "通过", "失败", "暂缓", "不适用"}
STEPS = [("一、开发设计", "开发设计"), ("二、测试设计", "测试设计"), ("三、文档纪要", "文档纪要")]
GLOSSARY_HEADER = ["专有名词名", "白话解释", "项目关联与使用举例"]

errors, warnings = [], []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def strip_code(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def section(text, heading, level=2):
    """返回某个标题下的正文（到同级或更高级标题为止）。"""
    marks = "#" * level
    m = re.search(rf"^{marks}\s*{re.escape(heading)}\s*$(.*?)(?=^#{{1,{level}}}\s|\Z)", text, flags=re.M | re.S)
    return m.group(1) if m else None


def table_rows(body):
    rows = []
    for line in (body or "").splitlines():
        if not line.startswith("|") or re.match(r"^\|\s*:?-{3,}", line):
            continue
        rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:] if rows else []


def unstrike(cell):
    m = re.fullmatch(r"~~(.*)~~", cell.strip())
    return (m.group(1).strip(), True) if m else (cell.strip(), False)


class Week:
    def __init__(self, root, name):
        self.root, self.name, self.dir = root, name, root / name
        self.notes = {}
        for p in sorted(self.dir.rglob("*.md")):
            if ".obsidian" in p.parts:
                continue
            self.notes[str(p.relative_to(self.dir).with_suffix(""))] = p.read_text(encoding="utf-8")
        usage = self.notes.get("H-使用说明", "")
        self.reqs = set(re.findall(r"(?m)^## (R\d+)[：:]", usage))
        self.decisions = re.findall(r"(?m)^#{3,4}\s*(?:~~)?(F\d+)[：:]", usage)
        self.tasks = {}   # T01 -> 任务文件名（不含 tasks/）
        self.plans = {}   # T01 -> 开发计划文件名
        self.tests = {}   # T01-U01 -> dict
        for n in self.notes:
            if not n.startswith("tasks/"):
                continue
            base = n.split("/", 1)[1]
            m = re.match(r"^(T\d{2})-(.+)$", base)
            if not m:
                continue
            target = self.plans if m.group(2) == "开发计划" else self.tasks
            target.setdefault(m.group(1), []).append(base)
        for tid, files in self.tasks.items():
            for f in files:
                body = section(self.notes[f"tasks/{f}"], "测试矩阵")
                for row in table_rows(body):
                    if not row:
                        continue
                    cid, struck = unstrike(row[0])
                    if not re.fullmatch(TEST_ID, cid):
                        continue
                    self.tests.setdefault(cid, []).append({"file": f, "row": row, "struck": struck})


def check_root(root, weeks):
    for name in ("A-使用说明.md", "A-索引.md"):
        if not (root / name).exists():
            err(f"[根目录] 缺少 {name}（运行 wiki.py setup 或 week 补建）")
    for p in sorted(root.iterdir()):
        if p.name.startswith("."):
            continue
        if p.is_dir() and not WEEK_RE.match(p.name):
            warn(f"[根目录] 非周目录：{p.name}/（周目录应命名为 YYYY-MM-DD_MM-DD）")
        if p.is_file() and not p.name.startswith("A-"):
            warn(f"[根目录] 根目录只放 A- 文件：{p.name}")
    for w in weeks:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}", w):
            continue
        try:
            import datetime
            monday = datetime.date.fromisoformat(w[:10])
            expect, _, _ = week_of(monday)
            if monday.weekday() != 0 or expect != w:
                err(f"[周目录] {w} 不是“周一日期_周日月-日”（应为 {expect}）")
        except ValueError:
            err(f"[周目录] {w} 日期无效")
    index = root / "A-索引.md"
    if index.exists():
        text = index.read_text(encoding="utf-8")
        for w in weeks:
            if f"[[{w}/H-使用说明]]" not in text:
                err(f"[索引] A-索引.md 未登记 {w}")
        for w in re.findall(rf"\[\[({WEEK_PAT})/H-使用说明\]\]", text):
            if w not in weeks:
                err(f"[索引] A-索引.md 登记了不存在的周 {w}")
        for line in text.splitlines():
            if line.startswith("|") and "[[" in line:
                for link in re.findall(r"\[\[([^\]|#]+)", line):
                    if not re.fullmatch(rf"{WEEK_PAT}/H-使用说明", link.strip()):
                        warn(f"[索引] A-索引.md 只应链接到各周 H-使用说明：[[{link}]]")


def resolve_link(root, all_notes, wk, target):
    target = target.strip().removesuffix(".md")
    if target in all_notes:
        return "ok"
    if "/" in target:
        hits = [n for n in all_notes if n.endswith("/" + target)]
        return "ok" if len(hits) == 1 else ("ambiguous" if hits else "missing")
    hits = [n for n in all_notes if n.split("/")[-1] == target]
    if not hits:
        return "missing"
    if len(hits) > 1:
        return "ambiguous"
    return "ok"


def load_week(root, cache, name):
    if name not in cache:
        cache[name] = Week(root, name) if (root / name).is_dir() else None
    return cache[name]


def check_glossary(wk):
    """核对本周名词表的三列结构与条目，不比较历史周的词义。"""
    text = wk.notes.get(GLOSSARY)
    if text is None:
        return
    body = section(text, "专有名词表") or ""
    lines = [line.strip() for line in body.splitlines() if line.lstrip().startswith("|")]
    tag = f"[{wk.name}] {GLOSSARY}.md"
    if not lines or [c.strip() for c in lines[0][1:-1].split("|")] != GLOSSARY_HEADER:
        err(f"{tag} 表头应为 | {' | '.join(GLOSSARY_HEADER)} |（放在“## 专有名词表”下）")
        return
    if len(lines) < 2 or not re.fullmatch(r"\|(?:\s*:?-{3,}:?\s*\|){3}", lines[1]):
        err(f"{tag} 表头下缺少有效的三列 Markdown 分隔行")
        return
    names = set()
    for number, line in enumerate(lines[2:], 1):
        cells = [c.strip() for c in line[1:-1].split("|")]
        if not line.endswith("|") or len(cells) != 3:
            err(f"{tag} 第{number}条应有 3 列，现有内容：{line}")
            continue
        empty = [field for field, cell in zip(GLOSSARY_HEADER, cells) if not cell]
        if empty:
            err(f"{tag} 第{number}条的 {'、'.join(empty)} 不能为空")
        name = cells[0]
        if name and name in names:
            err(f"{tag} 名称重复：{name}")
        names.add(name)


def check_week(root, wk, all_notes, cache, stale):
    """检查周记结构、名词表、计划确认和真实结果，允许共用测试执行方式。"""
    tag = wk.name
    # 1. 文件与命名
    for core in CORE:
        if core not in wk.notes:
            if core == GLOSSARY:
                warn(f"[{tag}] 缺少 {core}.md（兼容旧版周记；明确维护该周时用 wiki.py week --date {tag[:10]} 补建）")
            else:
                err(f"[{tag}] 缺少 {core}.md")
    check_glossary(wk)
    for p in sorted(wk.dir.iterdir()):
        if p.name.startswith("."):
            continue
        if p.is_dir():
            if p.name != "tasks":
                warn(f"[{tag}] 周目录下只应有 tasks/ 子目录：{p.name}/")
            continue
        stem = p.stem
        if p.suffix != ".md":
            warn(f"[{tag}] 非 Markdown 文件：{p.name}")
        elif stem.startswith("H-"):
            if stem not in CORE:
                err(f"[{tag}] H- 只用于 {len(CORE)} 个核心文件：{p.name}（按需文档请用“额外补充-”）")
        elif not stem.startswith("额外补充-"):
            err(f"[{tag}] 文件名应以 H- 或 额外补充- 开头：{p.name}")
    tdir = wk.dir / "tasks"
    if tdir.is_dir():
        for p in sorted(tdir.iterdir()):
            if p.is_dir() or p.name.startswith("."):
                continue
            if not re.match(r"^T\d{2}-.+\.md$", p.name):
                err(f"[{tag}] tasks/ 下文件应为 T01-<任务名>.md 或 T01-开发计划.md：{p.name}")
    for tid in sorted(set(wk.tasks) | set(wk.plans)):
        if len(wk.tasks.get(tid, [])) != 1:
            err(f"[{tag}] {tid} 应有且只有一个任务文件，现有：{wk.tasks.get(tid, [])}")
        if len(wk.plans.get(tid, [])) != 1:
            err(f"[{tag}] {tid} 缺少开发计划 tasks/{tid}-开发计划.md")
    nums = sorted(int(t[1:]) for t in wk.tasks)
    if nums and nums != list(range(1, len(nums) + 1)):
        warn(f"[{tag}] 任务编号不连续（每周从 T01 开始）：{', '.join(f'T{n:02d}' for n in nums)}")

    # 2. wikilink
    for name, text in wk.notes.items():
        for m in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", strip_code(text)):
            state = resolve_link(root, all_notes, wk, m.group(1))
            if state == "missing":
                err(f"[{tag}] 断链 {name}.md -> [[{m.group(1)}]]")
            elif state == "ambiguous":
                err(f"[{tag}] 歧义链接 {name}.md -> [[{m.group(1)}]]（请写成 [[{tag}/...]]）")

    # 3. 任务清单
    plan_text = wk.notes.get("H-任务清单", "")
    listed = {}
    for row in table_rows(section(plan_text, "任务总览")):
        if row and re.fullmatch(r"T\d{2}", row[0]):
            listed[row[0]] = row
    for tid in sorted(set(listed) - set(wk.tasks)):
        err(f"[{tag}] H-任务清单 列出了 {tid}，但 tasks/ 下没有任务文件")
    for tid in sorted(set(wk.tasks) - set(listed)):
        err(f"[{tag}] tasks/ 下有 {tid}，但 H-任务清单 任务总览未列出")
    task_status = {}
    for tid, files in wk.tasks.items():
        if len(files) != 1:
            continue
        text = wk.notes[f"tasks/{files[0]}"]
        m = re.search(r"(?m)^状态：(\S+)", text)
        status = m.group(1) if m else ""
        task_status[tid] = status
        if status not in TASK_STATUS:
            err(f"[{tag}] {files[0]} 状态“{status}”不在 {sorted(TASK_STATUS)} 中")
        m = re.search(r"(?m)^需求：(R\d+)", text)
        if not m:
            err(f"[{tag}] {files[0]} 缺少“需求：R<n>”行")
        elif m.group(1) not in wk.reqs:
            err(f"[{tag}] {files[0]} 所属需求 {m.group(1)} 在 H-使用说明 中不存在")
        row = listed.get(tid)
        if row and len(row) >= 5:
            if row[1] not in wk.reqs:
                err(f"[{tag}] H-任务清单 {tid} 的需求 {row[1]} 在 H-使用说明 中不存在")
            if status and row[3] != status:
                warn(f"[{tag}] {tid} 状态不一致：任务文件“{status}”，任务清单“{row[3]}”")
            if row[4] not in PLAN_STATUS:
                warn(f"[{tag}] H-任务清单 {tid} 开发计划列“{row[4]}”不在 {sorted(PLAN_STATUS)} 中")

    # 4. 开发计划三步
    for tid, files in wk.plans.items():
        if len(files) != 1:
            continue
        text = wk.notes[f"tasks/{files[0]}"]
        confirmed = []
        for heading, label in STEPS:
            body = section(text, heading)
            if body is None:
                err(f"[{tag}] {files[0]} 缺少小节“## {heading}”")
                confirmed.append(False)
                continue
            box = re.search(rf"^- \[( |x|X)\] 用户已确认{label}(.*)$", body, flags=re.M)
            if not box:
                err(f"[{tag}] {files[0]} “{heading}”缺少确认框“- [ ] 用户已确认{label}”")
                confirmed.append(False)
                continue
            ok = box.group(1).lower() == "x"
            confirmed.append(ok)
            if ok and not re.search(r"\d{4}-\d{2}-\d{2}", box.group(2)):
                warn(f"[{tag}] {files[0]} “{heading}”已勾选但未写确认日期")
        for i in range(1, len(confirmed)):
            if confirmed[i] and not confirmed[i - 1]:
                err(f"[{tag}] {files[0]} 第 {i + 1} 步已确认，但第 {i} 步未确认（三步须依次确认）")
        all_ok = all(confirmed)
        status = task_status.get(tid, "")
        if status in ("进行中", "已完成") and not all_ok:
            err(f"[{tag}] {tid} 状态为“{status}”，但开发计划三步未全部确认（先计划后开发）")
        row = listed.get(tid)
        if row and len(row) >= 5:
            expect = "已确认" if all_ok else (["开发设计待确认", "测试设计待确认", "文档纪要待确认"][confirmed.index(False)]
                                            if any(confirmed) else None)
            if expect and row[4] != expect:
                warn(f"[{tag}] H-任务清单 {tid} 开发计划列应为“{expect}”，现为“{row[4]}”")
        task_file = wk.tasks.get(tid, [None])[0]
        if task_file:
            ttext = wk.notes[f"tasks/{task_file}"]
            box = re.search(r"^- \[( |x|X)\] 开发计划三步已确认", ttext, flags=re.M)
            if box and box.group(1).lower() == "x" and not all_ok:
                err(f"[{tag}] {task_file} 勾选了“开发计划三步已确认”，但开发计划未全部确认")
        if len(confirmed) > 1 and confirmed[1]:
            exec_rows = set()
            for row in table_rows(section(text, "测试执行方式", 3)):
                if len(row) >= 2 and row[1] and not re.search(r"\{\{[^}]+\}\}", row[1]):
                    # 同一已有套件可覆盖多个明确编号，避免复制相同命令。
                    ids = re.sub(r"~~.*?~~", "", row[0])
                    exec_rows.update(re.findall(rf"\b{TEST_ID}\b", ids))
            for cid, defs in wk.tests.items():
                requires_execution = any(
                    len(d["row"]) == 6 and d["row"][2] == "是" and not d["struck"]
                    and not d["row"][5].startswith("不适用") for d in defs
                )
                if cid.startswith(tid + "-") and requires_execution \
                        and cid not in exec_rows:
                    warn(f"[{tag}] {files[0]} 已确认测试设计，但必须测试 {cid} 没有执行方式")

    # 5. 测试矩阵
    for cid, defs in sorted(wk.tests.items()):
        if len(defs) > 1:
            err(f"[{tag}] 测试 ID 重复：{cid}（{', '.join(d['file'] for d in defs)}）")
        d = defs[0]
        if not d["file"].startswith(cid[:3] + "-"):
            err(f"[{tag}] 测试 {cid} 定义在 {d['file']}，编号与任务不符")
        row = d["row"]
        if len(row) != 6:
            err(f"[{tag}] {d['file']} 测试矩阵 {cid} 应有 6 列（测试 ID | 类型 | 必须 | 测试点 | 通过标准 | 结果），现为 {len(row)} 列")
            continue
        if not d["struck"]:
            if row[2] not in ("是", "否", "条件"):
                err(f"[{tag}] {cid} “必须”列只能是 是/否/条件：{row[2]}")
            result = row[5].split("，")[0].split("（")[0].strip()
            if result not in RESULTS:
                err(f"[{tag}] {cid} “结果”列应为 {sorted(RESULTS)} 之一：{row[5]}")
            if result == "不适用" and not re.search(r"F\d+", row[5]):
                warn(f"[{tag}] {cid} 结果为“不适用”但没有写决策依据（见 Fx）")
    for tid, files in wk.tasks.items():
        if len(files) != 1:
            continue
        text = wk.notes[f"tasks/{files[0]}"]
        if section(text, "测试矩阵") is None:
            err(f"[{tag}] {files[0]} 缺少“## 测试矩阵”")
            continue
        header = next((l for l in section(text, "测试矩阵").splitlines() if l.startswith("|")), "")
        if [c.strip() for c in header.strip().strip("|").split("|")] != ["测试 ID", "类型", "必须", "测试点", "通过标准", "结果"]:
            err(f"[{tag}] {files[0]} 测试矩阵表头应为 | 测试 ID | 类型 | 必须 | 测试点 | 通过标准 | 结果 |")
        must = [c for c, ds in wk.tests.items() if c.startswith(tid + "-") and not ds[0]["struck"]
                and len(ds[0]["row"]) == 6 and ds[0]["row"][2] == "是"]
        passed = [c for c in must if wk.tests[c][0]["row"][5].startswith("通过")]
        na = [c for c in must if wk.tests[c][0]["row"][5].startswith("不适用")]
        box = re.search(r"^- \[( |x|X)\] 必须测试全部通过", text, flags=re.M)
        if box and box.group(1).lower() == "x" and len(passed) + len(na) < len(must):
            pending = [c for c in must if c not in passed and c not in na]
            err(f"[{tag}] {files[0]} 勾选了“必须测试全部通过”，但 {', '.join(pending)} 未通过")
        if task_status.get(tid) == "已完成":
            unchecked = re.findall(r"^- \[ \] (.+)$", section(text, "完成状态") or "", flags=re.M)
            if unchecked:
                err(f"[{tag}] {tid} 状态为“已完成”，但完成状态仍有未勾选项：{'；'.join(unchecked)}")
        # 通过情况索引
        std = wk.notes.get("H-测试与完成标准", "")
        idx = {r[0]: r for r in table_rows(section(std, "通过情况索引")) if r}
        row = idx.get(tid)
        if not row:
            warn(f"[{tag}] H-测试与完成标准 通过情况索引缺少 {tid}")
        elif len(row) >= 3:
            if row[1] != str(len(must)) or row[2] != str(len(passed)):
                warn(f"[{tag}] 通过情况索引 {tid} 应为 必须 {len(must)} / 已通过 {len(passed)}，现为 {row[1]} / {row[2]}")

    # 6. 引用
    for name, text in wk.notes.items():
        body = strip_code(text)
        # 跨周引用
        for m in re.finditer(rf"({WEEK_PAT})/({TEST_ID}|T\d{{2}}|F\d+|R\d+|C\d+)\b", body):
            other_name, ref = m.group(1), m.group(2)
            other = load_week(root, cache, other_name)
            if other is None:
                err(f"[{tag}] {name}.md 引用了不存在的周目录 {other_name}")
                continue
            ok = (ref in other.tests if "-" in ref else
                  ref in other.tasks if ref.startswith("T") else
                  ref in other.decisions if ref.startswith("F") else
                  ref in other.reqs if ref.startswith("R") else
                  re.search(rf"^\|\s*{ref}\s*\|", other.notes.get("H-方案变更记录", ""), flags=re.M) is not None)
            if not ok:
                err(f"[{tag}] {name}.md 引用了 {other_name}/{ref}，但该周没有定义")
        local = re.sub(r"~~.*?~~", "", body)  # 删除线内为已废弃内容，不做引用检查
        local = re.sub(rf"{WEEK_PAT}/\S+", "", local)
        local = re.sub(r"\[\[[^\]]*\]\]", "", local)
        for cid in sorted(set(re.findall(rf"(?<![\w/-]){TEST_ID}\b", local))):
            if cid not in wk.tests:
                err(f"[{tag}] {name}.md 引用了未定义的测试 ID {cid}（其他周请写 <周目录>/{cid}）")
        for tid in sorted(set(re.findall(r"(?<![\w/-])(T\d{2})(?![\w-])", local))):
            if tid not in wk.tasks:
                err(f"[{tag}] {name}.md 引用了本周不存在的任务 {tid}（其他周请写 <周目录>/{tid}）")
        for rid in sorted(set(re.findall(r"(?<![\w/-])(R[1-9]\d*)(?![\w-])", local))):
            if rid not in wk.reqs:
                warn(f"[{tag}] {name}.md 提到 {rid}，但 H-使用说明 没有该需求")
        for fid in sorted(set(re.findall(r"(?<![\w/-])(F[1-9]\d*)(?![\w-])", local))):
            if fid not in wk.decisions:
                warn(f"[{tag}] {name}.md 提到 {fid}，但 H-使用说明 没有该决策")
    dup_f = {f for f in wk.decisions if wk.decisions.count(f) > 1}
    for f in sorted(dup_f):
        err(f"[{tag}] 决策编号重复：{f}")

    # 7. 待决策
    usage = wk.notes.get("H-使用说明", "")
    for rid in sorted(wk.reqs):
        req_body = section(usage, next(h for h in re.findall(rf"(?m)^## ({rid}[：:].*)$", usage)))
        pend = section(req_body or "", "待决策", 3)
        if pend is None:
            warn(f"[{tag}] H-使用说明 {rid} 缺少“### 待决策”小节（没有就写“无”）")
            continue
        for line in pend.splitlines():
            if not re.match(r"^\s*\d+\.\s", line):
                continue
            for f in re.findall(r"见\s*(F\d+)", line):
                if f not in wk.decisions:
                    err(f"[{tag}] 待决策项引用了不存在的 {f}：{line.strip()[:80]}")
                elif "~~" not in line:
                    warn(f"[{tag}] 已确定（见 {f}）但未用删除线划掉：{line.strip()[:80]}")
            if "~~" not in line and "已确定" not in line and "默认" not in line:
                warn(f"[{tag}] 待决策项没有写未决期间的默认做法：{line.strip()[:80]}")

    # 8. 实施记录
    if "H-实施记录" in wk.notes and section(wk.notes["H-实施记录"], "本周遗留") is None:
        warn(f"[{tag}] H-实施记录 缺少“## 本周遗留”小节")

    # 9. 占位符与旧口径
    for name, text in wk.notes.items():
        found = sorted(set(re.findall(r"\{\{[^}]+\}\}", strip_code(text))))
        if found:
            sample = "、".join(found[:3]) + ("……" if len(found) > 3 else "")
            warn(f"[{tag}] {name}.md 仍有 {len(found)} 个未填写的占位符：{sample}")
    for word in stale:
        for name, text in wk.notes.items():
            body = re.sub(r"~~.*?~~", "", strip_code(text))
            for ln, line in enumerate(body.splitlines(), 1):
                if word in line:
                    warn(f"[{tag}] 旧口径 {name}.md（去掉删除线和代码后第 {ln} 行）含“{word}”：{line.strip()[:80]}")


def main():
    parser = argparse.ArgumentParser(description="week-wiki 自检", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("--week")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--root")
    parser.add_argument("--date")
    parser.add_argument("--stale", default="")
    args = parser.parse_args()
    proj = project_root()
    root = Path(args.root) if args.root else load_root(proj)
    if root is None:
        print(f"项目 {proj} 尚未设置周记目录（{CONFIG}）；先运行 wiki.py setup <周记目录>")
        return 3
    if not root.is_dir():
        print(f"周记目录不存在：{root}")
        return 3
    weeks = sorted(p.name for p in root.iterdir() if p.is_dir() and WEEK_RE.match(p.name))
    if args.all:
        targets = weeks
    elif args.week:
        if args.week not in weeks:
            print(f"周目录不存在：{root / args.week}")
            return 1
        targets = [args.week]
    else:
        current, _, _ = week_of(parse_date(args.date))
        targets = [current] if current in weeks else []
        if not targets:
            warn(f"[根目录] 本周目录 {current} 不存在（需要时运行 wiki.py week）")
    all_notes = set()
    for p in root.rglob("*.md"):
        if ".obsidian" not in p.parts:
            all_notes.add(str(p.relative_to(root).with_suffix("")))
    check_root(root, weeks)
    cache = {}
    stale = [w for w in args.stale.split(",") if w]
    for name in targets:
        wk = load_week(root, cache, name)
        check_week(root, wk, all_notes, cache, stale)
    print(f"检查目录：{root}（周：{', '.join(targets) or '无'}）")
    for m in errors:
        print("错误 " + m)
    for m in warnings:
        print("警告 " + m)
    if not errors and not warnings:
        print("全部通过")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
