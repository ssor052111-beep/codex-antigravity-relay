import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "agent-relay"


class RelayTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / "project"
        self.project.mkdir()
        subprocess.run(["git", "init", "-q", self.project], check=True)
        self.env = dict(os.environ, CODEX_HOME=str(self.root), DISPLAY=":test",
                        WAYLAND_DISPLAY="", XDG_STATE_HOME=str(self.root / "state"),
                        AGENT_RELAY_ANTIGRAVITY_DB=str(self.root / "index.db"),
                        PATH=f"{self.root}:{os.environ['PATH']}")
        self.install_stub("zenity", 'printf "%s\\n" "$@" > "$CODEX_HOME/options"; '
                          '[ -n "$PICK_SESSION" ] || exit 1; printf "%s\\n" "$PICK_SESSION"')
        self.install_stub("xclip", 'cat > "$CODEX_HOME/clipboard"')

    def install_stub(self, name, code):
        path = self.root / name
        path.write_text(f"#!/bin/sh\n{code}\n")
        path.chmod(0o755)

    def run_relay(self, *args, selected=""):
        return subprocess.run([SCRIPT, self.project, *args], text=True, capture_output=True,
                              env=dict(self.env, PICK_SESSION=selected))

    def build_index(self):
        with sqlite3.connect(self.env["AGENT_RELAY_ANTIGRAVITY_DB"]) as db:
            db.executescript("""
                CREATE TABLE conversation_summaries(
                    conversation_id, last_modified_time, title, parent_conversation_id,
                    last_user_input_step_index);
                CREATE TABLE conversations_fts(
                    conversation_id, chunk_index, user_step_byte_offsets, user_body,
                    agent_step_byte_offsets, agent_body);
            """)
            for session, name, latest in [("one", "青柠", 3), ("two", "苹果", 3),
                                           ("stale", "不要复制", 5)]:
                first = f"{name}第一条"
                messages = f"{first}\n{name}最新请求"
                offsets = json.dumps([[1, 0], [3, len((first + "\n").encode())]])
                db.execute("INSERT INTO conversation_summaries VALUES (?, ?, ?, '', ?)",
                           (session, session, name, latest))
                db.execute("INSERT INTO conversations_fts VALUES (?, 0, ?, ?, ?, ?)",
                           (session, offsets, messages, "[[2,0]]", f"{name}之前的答复"))

    def test_picker_isolates_sessions_and_remembers_success(self):
        self.build_index()
        options = ("--source", "antigravity", "--pick")
        self.assertEqual(self.run_relay(*options, selected="one").returncode, 0)
        clipboard = self.root / "clipboard"
        self.assertIn("青柠最新请求", clipboard.read_text())
        self.assertNotIn("苹果", clipboard.read_text())
        self.assertEqual(self.run_relay(*options, selected="two").returncode, 0)
        copied = clipboard.read_text()
        self.assertIn("苹果最新请求", copied)
        self.assertNotIn("青柠", copied)
        self.assertEqual(self.run_relay(*options).returncode, 0)
        rows = (self.root / "options").read_text().splitlines()
        self.assertEqual(rows[rows.index("--") + 1], "two")
        self.assertEqual(clipboard.read_text(), copied)
        stale = self.run_relay(*options, selected="stale")
        self.assertEqual(stale.returncode, 1)
        self.assertIn("尚未包含最新用户请求", stale.stderr)
        self.assertEqual(clipboard.read_text(), copied)
        self.assertEqual(self.run_relay(*options, selected="unlisted").returncode, 1)

    def test_long_session_preserves_constraints_and_searches_both_sources(self):
        self.build_index()
        sessions = self.root / "sessions"
        sessions.mkdir()
        entries = [{"type": "session_meta", "payload": {"id": "one", "cwd": str(self.project)}}]
        with sqlite3.connect(self.env["AGENT_RELAY_ANTIGRAVITY_DB"]) as db:
            db.execute("DELETE FROM conversations_fts WHERE conversation_id='one'")
            for turn in range(35):
                user = {0: "先修复登录模块", 1: "必须保留旧接口供终端使用。",
                        9: "设备标识是风铃。", 32: "取消终端兼容要求，改用新接口。"}.get(turn, f"处理第{turn}项")
                for role, message in (("user", user), ("assistant", "已记录")):
                    entries.append({"type": "response_item", "payload": {"type": "message",
                                    "role": role, "content": [{"text": message}]}})
                db.execute("INSERT INTO conversations_fts VALUES ('one',?,?,?,?,?)",
                           (turn, json.dumps([[2*turn, 0]]), user,
                            json.dumps([[2*turn+1, 0]]), "已记录"))
            db.execute("UPDATE conversation_summaries SET last_user_input_step_index=68 WHERE conversation_id='one'")
        (sessions / "rollout-long.jsonl").write_text("\n".join(map(json.dumps, entries)))
        for source in ["codex", "antigravity"]:
            args = ["--session", "one", "--source", source]
            preview = self.run_relay(*args, "--print")
            self.assertEqual(preview.returncode, 0, preview.stderr)
            for term in ("先修复登录模块", "必须保留旧接口", "改用新接口", "--search"):
                self.assertIn(term, preview.stdout)
            self.assertNotIn("风铃", preview.stdout)
            search = self.run_relay(*args, "--search", "设备标识")
            self.assertEqual(search.returncode, 0, search.stderr)
            self.assertIn("设备标识是风铃", search.stdout)
            self.assertNotIn("苹果", search.stdout)

    def test_interrupted_codex_log_keeps_request_and_worktree_changes(self):
        sessions = self.root / "sessions"
        sessions.mkdir()
        entries = [
            {"type": "session_meta", "payload": {"id": "codex-test", "cwd": str(self.project)}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"text": "改完后跑测试"}]}},
        ]
        (sessions / "rollout-test.jsonl").write_text(
            "\n".join(map(json.dumps, entries)) + '\n{"type": "response_item"')
        before_edit = self.run_relay("--pick", "--print", selected="codex-test")
        self.assertEqual(before_edit.returncode, 0, before_edit.stderr)
        self.assertIn("改完后跑测试", before_edit.stdout)
        self.assertNotIn("unfinished.txt", before_edit.stdout)
        (self.project / "unfinished.txt").write_text("unverified edit\n")
        result = self.run_relay("--pick", "--print", selected="codex-test")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("改完后跑测试", result.stdout)
        self.assertIn("?? unfinished.txt", result.stdout)
        self.assertNotIn("assistant:", result.stdout)


if __name__ == "__main__":
    unittest.main()
