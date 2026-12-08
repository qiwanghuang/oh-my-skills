"""验证每周名词表的生成、只读检查及历史文档兼容性。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
DATE = "2026-12-08"
WEEK = "2026-12-07_12-13"
PREVIOUS_DATE = "2026-12-01"
PREVIOUS_WEEK = "2026-11-30_12-06"
GLOSSARY = "H-专有名词解释表.md"
HEADER = "| 专有名词名 | 白话解释 | 项目关联与使用举例 |"
TABLE = HEADER + "\n| --- | --- | --- |\n"


class GlossaryTests(unittest.TestCase):
    """通过实际命令在临时项目内验证名词表行为。"""

    def setUp(self):
        """为每个用例创建独立周记，避免触及真实项目。"""
        temporary = tempfile.TemporaryDirectory(prefix="week-wiki-test-")
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.root = self.project / "weekly"
        self.run_script("wiki.py", "setup", "weekly")
        self.run_script("wiki.py", "week", "--date", DATE)
        self.glossary = self.root / WEEK / GLOSSARY

    def run_script(self, script, *args, expected=0):
        """运行真实 CLI 并核对退出码，同时禁用字节码写入。"""
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), *args],
            cwd=self.project, capture_output=True, text=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def check(self, *args, expected=0):
        """默认只检查固定日期所在周，确保用例不依赖系统日期。"""
        return self.run_script("check.py", "--date", DATE, *args, expected=expected)

    def write_glossary(self, rows="", table=TABLE):
        """写入用例表格，可替换表头以验证错误输入。"""
        self.glossary.write_text(
            "# 本周专有名词解释表\n\n## 专有名词表\n\n" + table + rows,
            encoding="utf-8",
        )

    def snapshot(self, directory):
        """保存目录中文件的字节内容，检查后据此核对只读和保留行为。"""
        return {str(p.relative_to(directory)): p.read_bytes()
                for p in directory.rglob("*") if p.is_file()}

    def test_new_week_has_six_core_files_and_valid_empty_glossary(self):
        """新周含六份核心文档，空名词表及入口链接有效。"""
        week = self.root / WEEK
        self.assertEqual(len(list(week.glob("H-*.md"))), 6)
        text = self.glossary.read_text(encoding="utf-8")
        self.assertIn(TABLE, text)
        self.assertEqual(sum(line.startswith("|") for line in text.splitlines()), 2)
        self.assertNotIn("{{", text)
        self.assertIn(f"[[{WEEK}/{Path(GLOSSARY).stem}]]",
                      (week / "H-使用说明.md").read_text(encoding="utf-8"))
        self.assertIn("全部通过", self.check())

    def test_repeated_generation_preserves_existing_files(self):
        """重复建周不覆盖已填写的名词及其他周文档。"""
        self.write_glossary("| 回归测试 | 确认原有功能仍然正常 | 修改检查器后重跑既有用例 |\n")
        before = self.snapshot(self.root)
        self.run_script("wiki.py", "week", "--date", DATE)
        self.assertEqual(self.snapshot(self.root), before)
        self.assertIn("全部通过", self.check())

    def test_existing_generation_commands_restore_only_missing_glossary(self):
        """建周、需求、任务和补充文档入口均能补建缺失的名词表。"""
        self.run_script("wiki.py", "req", "测试需求", "--date", DATE)
        commands = [("week",), ("req", "另一需求"),
                    ("task", "测试任务", "--req", "R1"), ("extra", "测试说明")]
        for command in commands:
            with self.subTest(command=command):
                self.glossary.unlink()
                self.run_script("wiki.py", *command, "--date", DATE)
                self.assertIn(TABLE, self.glossary.read_text(encoding="utf-8"))

    def test_wrong_header_is_an_error(self):
        """表头必须为用户确定的三个字段。"""
        self.write_glossary(table=TABLE.replace("白话解释", "定义"))
        self.assertIn("表头", self.check(expected=1))

    def test_missing_table_is_an_error(self):
        """已有名词表文件缺少表格时给出明确错误。"""
        self.glossary.write_text("# 本周专有名词解释表\n", encoding="utf-8")
        self.assertIn("表头", self.check(expected=1))

    def test_missing_table_separator_is_an_error(self):
        """表头下缺少 Markdown 分隔行时不误判为有效空表。"""
        self.write_glossary(table=HEADER + "\n")
        self.assertIn("分隔行", self.check(expected=1))

    def test_wrong_column_counts_are_errors(self):
        """条目缺列或多列均返回错误。"""
        for row in ("| 测试 | 解释 |\n", "| 测试 | 解释 | 举例 | 多余字段 |\n"):
            with self.subTest(row=row):
                self.write_glossary(row)
                self.assertIn("3 列", self.check(expected=1))

    def test_empty_cells_are_errors(self):
        """三个字段中任意一个为空都会指出缺失字段。"""
        for index, name in enumerate(("专有名词名", "白话解释", "项目关联与使用举例")):
            with self.subTest(field=name):
                cells = ["回归测试", "确认原有功能正常", "修改后重跑已有用例"]
                cells[index] = " "
                self.write_glossary("| " + " | ".join(cells) + " |\n")
                output = self.check(expected=1)
                self.assertIn("不能为空", output)
                self.assertIn(name, output)

    def test_duplicate_names_are_errors(self):
        """同周重复名称在去除单元格首尾空格后仍能识别。"""
        self.write_glossary("| 回归测试 | 解释 | 项目举例 |\n|  回归测试  | 另一解释 | 另一举例 |\n")
        self.assertIn("名称重复", self.check(expected=1))

    def test_legacy_week_without_glossary_only_warns_and_stays_unchanged(self):
        """旧版五文件周记仅收到缺表提醒，检查本身不补建文件。"""
        self.run_script("wiki.py", "week", "--date", PREVIOUS_DATE)
        previous = self.root / PREVIOUS_WEEK
        (previous / GLOSSARY).unlink()
        usage = previous / "H-使用说明.md"
        usage.write_text("\n".join(line for line in usage.read_text(encoding="utf-8").splitlines()
                                   if f"/{Path(GLOSSARY).stem}]]" not in line) + "\n", encoding="utf-8")
        before = self.snapshot(self.root)
        output = self.check("--all")
        self.assertIn(f"警告 [{PREVIOUS_WEEK}] 缺少 {GLOSSARY}", output)
        self.assertNotIn("错误", output)
        self.assertEqual(self.snapshot(self.root), before)

    def test_new_week_starts_empty_and_can_define_same_name_differently(self):
        """来源周有五个术语，新周空表仅按需填两个，且允许不同周词义变化。"""
        self.write_glossary(
            "| 客户端 | 手机应用 | 本周排查手机端登录 |\n"
            "| 会话 | 一段连续交互 | 本周排查手机端消息记录 |\n"
            "| 视频轮询 | 反复查询视频结果 | 已结束的视频生成功能 |\n"
            "| 计费快照 | 请求时保存的价格依据 | 已结束的计费核对工作 |\n"
            "| CDN | 就近分发内容的网络 | 已结束的静态文件部署工作 |\n"
        )
        before = self.snapshot(self.root / WEEK)
        next_week = "2026-12-14_12-20"
        self.run_script("wiki.py", "week", "--date", "2026-12-15")
        next_glossary = self.root / next_week / GLOSSARY
        text = next_glossary.read_text(encoding="utf-8")
        self.assertEqual(sum(line.startswith("|") for line in text.splitlines()), 2)
        self.assertNotIn("客户端", text)
        next_glossary.write_text(
            text + "| 客户端 | 桌面应用 | 本周维护桌面端配置 |\n"
            "| 会话 | 一段连续交互 | 本周维护桌面端消息记录 |\n", encoding="utf-8",
        )
        self.assertIn("全部通过", self.check("--all"))
        self.assertEqual(self.snapshot(self.root / WEEK), before)

    def test_default_check_does_not_validate_historical_glossary(self):
        """历史周表格错误不影响本周检查，显式全量检查时才报告。"""
        self.run_script("wiki.py", "week", "--date", PREVIOUS_DATE)
        previous = self.root / PREVIOUS_WEEK
        (previous / GLOSSARY).write_text(
            "# 上周名词表\n\n## 专有名词表\n\n"
            "| 旧版字段 |\n| --- |\n", encoding="utf-8",
        )
        before = self.snapshot(previous)
        self.assertIn("全部通过", self.check())
        self.assertIn(f"[{PREVIOUS_WEEK}] {GLOSSARY} 表头", self.check("--all", expected=1))
        self.assertEqual(self.snapshot(previous), before)


if __name__ == "__main__":
    unittest.main()
