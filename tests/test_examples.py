import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "hooks/git_guard.py"


def payload(command, tool_name="Bash"):
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool_name,
                       "tool_input": {"command": command}}).encode()


class DefaultsTests(unittest.TestCase):
    def test_public_config_is_minimal_and_offline(self):
        config = tomllib.loads((ROOT / "config.example.toml").read_text())
        self.assertEqual(config, {"approval_policy": "on-request",
                                  "sandbox_mode": "workspace-write",
                                  "sandbox_workspace_write": {"network_access": False}})
        self.assertFalse((ROOT / ".codex").exists())

    def run_guard(self, raw):
        return subprocess.run([sys.executable, "-I", "-B", str(GUARD)], input=raw,
                              capture_output=True, check=True, timeout=3)

    def assert_denies(self, result):
        self.assertEqual(result.stderr, b"")
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertTrue(output["permissionDecisionReason"])

    def test_direct_destructive_commands_deny_without_echo(self):
        marker = "synthetic-do-not-log"
        for cmd in [f"git reset --hard {marker}", "git reset HEAD --hard",
                    "/usr/bin/git reset '--hard' HEAD", "git clean -fdx",
                    "git clean --force", "git clean -nf"]:
            with self.subTest(cmd=cmd):
                result = self.run_guard(payload(cmd))
                self.assert_denies(result)
                self.assertNotIn(marker.encode(), result.stdout)

    def test_ordinary_commands_produce_no_decision(self):
        for cmd in ["git status", "git reset --soft HEAD~1", "git clean -nd",
                    "git reset -- --hard", "git clean -- -f",
                    "printf '%s' 'git reset --hard'"]:
            with self.subTest(cmd=cmd):
                result = self.run_guard(payload(cmd))
                self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_hook_input_byte_limit(self):
        limit = 65_536
        request = payload("git status")
        at_limit = request + b" " * (limit - len(request))

        for raw in (at_limit[:-1], at_limit):
            with self.subTest(size=len(raw)):
                result = self.run_guard(raw)
                self.assertEqual((result.stdout, result.stderr), (b"", b""))

        self.assert_denies(self.run_guard(at_limit + b" "))

    def test_malformed_input_denies_without_echoing(self):
        marker = b"synthetic-do-not-log"
        cases = {
            "empty input": b"",
            "invalid JSON": b'{"tool_input": "' + marker,
            "invalid encoding": b"\xff",
            "non-object JSON": b"[]",
            "missing event": b'{"tool_name":"Bash","tool_input":{"command":"git status"}}',
            "wrong event": payload("git status").replace(b"PreToolUse", b"PostToolUse"),
            "null tool name": payload("git status", None),
            "empty tool name": payload("git status", ""),
            "non-object tool input": (
                b'{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":["'
                + marker + b'"]}'
            ),
            "null command": payload(None),
            "unclosed quote": payload("git status '"),
            "null byte in command": payload("git\x00 status"),
        }
        for name, raw in cases.items():
            with self.subTest(name=name):
                result = self.run_guard(raw)
                self.assert_denies(result)
                self.assertNotIn(marker, result.stdout)

    def test_other_tool_type_is_not_interpreted_as_shell(self):
        result = self.run_guard(payload("git reset --hard", "apply_patch"))
        self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_hook_example_invocation_from_subdirectory_with_spaces(self):
        config = json.loads((ROOT / "examples/hooks.example.json").read_text())
        choice, = config["hooks"]["PreToolUse"]
        self.assertEqual(choice["matcher"], "Bash")
        handler, = choice["hooks"]
        self.assertEqual(handler["type"], "command")
        with tempfile.TemporaryDirectory(prefix="synthetic repo ") as directory:
            repo = Path(directory)
            subprocess.run(["git", "init", "--quiet", str(repo)], check=True, timeout=3)
            script = repo / ".codex/hooks/git_guard.py"
            script.parent.mkdir(parents=True)
            script.write_bytes(GUARD.read_bytes())
            nested = repo / "nested"
            nested.mkdir()
            env = {**os.environ, "PATH": str(Path(sys.executable).parent) + os.pathsep +
                   os.environ.get("PATH", "")}
            result = subprocess.run(["/bin/sh", "-c", handler["command"]], cwd=nested,
                                    env=env, input=payload("git reset --hard"),
                                    capture_output=True, check=True, timeout=5)
            self.assert_denies(result)


if __name__ == "__main__":
    unittest.main()
