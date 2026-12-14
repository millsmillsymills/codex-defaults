import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "hooks/git_guard.py"


def git_environment(repo):
    return {
        "PATH": os.pathsep.join((str(Path(sys.executable).parent), os.environ["PATH"])),
        "GIT_CEILING_DIRECTORIES": str(repo.parent),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }


def git(repo, *args):
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo,
        env=git_environment(repo),
        capture_output=True,
        check=False,
        timeout=5,
    )
    if result.returncode:
        raise RuntimeError(f"Git {args[0]} failed in {repo}. Check the checkout and Git metadata.")
    return result.stdout


def check_distribution(repo):
    """Reject a tracked .codex root, including links and files missing from disk."""
    root = git(repo, "rev-parse", "--show-toplevel").removesuffix(b"\n")
    if Path(os.fsdecode(root)) != repo.resolve():
        raise RuntimeError("Run the examples from their own Git checkout")
    # Git silently treats a missing index as empty, including in a linked worktree.
    index = git(repo, "rev-parse", "--git-path", "index").removesuffix(b"\n")
    if not (repo / os.fsdecode(index)).is_file():
        raise RuntimeError("Cannot check tracked paths without the Git index")

    # A tag named HEAD can otherwise stand in for an unborn branch.
    head = git(repo, "show-ref", "--head", "--verify", "--hash", "HEAD").decode("ascii").strip()
    for view, paths in (
        ("index", git(repo, "ls-files", "--cached", "-z")),
        ("HEAD", git(repo, "ls-tree", "-z", "--name-only", head + "^{commit}")),
    ):
        if any(path.partition(b"/")[0].lower() == b".codex" for path in paths.split(b"\0")):
            raise AssertionError(f"Remove tracked .codex configuration from {view}")


def payload(command, tool_name="Bash"):
    return json.dumps(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": tool_name,
            "tool_input": {"command": command},
        }
    ).encode()


class DefaultsTests(unittest.TestCase):
    def test_public_config_is_minimal_and_offline(self):
        config = tomllib.loads((ROOT / "config.example.toml").read_text())
        self.assertEqual(
            config,
            {
                "approval_policy": "on-request",
                "sandbox_mode": "workspace-write",
                "sandbox_workspace_write": {"network_access": False},
            },
        )
        check_distribution(ROOT)

    def run_guard(self, raw):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(GUARD)],
            env=git_environment(ROOT),
            input=raw,
            capture_output=True,
            check=True,
            timeout=3,
        )

    def assert_denies(self, result):
        self.assertEqual(result.stderr, b"")
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertTrue(output["permissionDecisionReason"])

    def test_direct_destructive_commands_deny_without_echo(self):
        marker = "synthetic-do-not-log"
        for cmd in [f"git reset --hard {marker}", "git reset HEAD --hard",
                    "/usr/bin/git reset '--hard' HEAD", "git reset --har HEAD",
                    "git reset --h HEAD", "git clean -fdx", "git clean --force",
                    "git clean --for -dx", "git clean --f -dx", "git clean -nf"]:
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

    def test_malformed_input_denies_without_echoing(self):
        for raw in [b"not JSON", b"[]", b"x" * 65537, payload(None),
                    payload("git reset --hard '"), payload("git\x00 status"),
                    payload("git status", None)]:
            with self.subTest(size=len(raw)):
                self.assert_denies(self.run_guard(raw))

    def test_other_tool_type_is_not_interpreted_as_shell(self):
        result = self.run_guard(payload("git reset --hard", "apply_patch"))
        self.assertEqual((result.stdout, result.stderr), (b"", b""))

    def test_hook_example_invocation_from_subdirectory_with_spaces(self):
        config = json.loads((ROOT / "examples/hooks.example.json").read_text())
        (choice,) = config["hooks"]["PreToolUse"]
        self.assertEqual(choice["matcher"], "Bash")
        (handler,) = choice["hooks"]
        self.assertEqual(handler["type"], "command")
        with tempfile.TemporaryDirectory(prefix="synthetic repo ") as directory:
            repo = Path(directory)
            git(repo, "init", "--quiet", "--template=")
            script = repo / ".codex/hooks/git_guard.py"
            script.parent.mkdir(parents=True)
            script.write_bytes(GUARD.read_bytes())
            nested = repo / "nested"
            nested.mkdir()
            result = subprocess.run(
                ["/bin/sh", "-c", handler["command"]],
                cwd=nested,
                env=git_environment(repo),
                input=payload("git reset --hard"),
                capture_output=True,
                check=True,
                timeout=5,
            )
            self.assert_denies(result)

    def run_handler_command(self, cwd, env):
        config = json.loads((ROOT / "examples/hooks.example.json").read_text())
        (handler,) = config["hooks"]["PreToolUse"][0]["hooks"]
        return subprocess.run(
            ["/bin/sh", "-c", handler["command"]],
            cwd=cwd,
            env=env,
            input=payload("git status"),
            capture_output=True,
            check=False,
            timeout=5,
        )

    def test_hook_example_outside_a_repository_blocks_with_a_reason(self):
        with tempfile.TemporaryDirectory(prefix="synthetic downloads ") as directory:
            plain = Path(directory)
            result = self.run_handler_command(plain, git_environment(plain))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"not inside a Git repository", result.stderr)
        self.assertIn(b"~/.codex/hooks.json", result.stderr)

    def test_hook_example_without_python3_names_it_instead_of_exiting_127(self):
        with tempfile.TemporaryDirectory(prefix="synthetic repo ") as directory:
            repo = Path(directory)
            git(repo, "init", "--quiet", "--template=")
            tools = repo / "tools"
            tools.mkdir()
            real_git = shutil.which("git")
            self.assertIsNotNone(real_git)
            (tools / "git").symlink_to(real_git)
            env = git_environment(repo) | {"PATH": str(tools)}
            result = self.run_handler_command(repo, env)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"python3 is not on the PATH", result.stderr)


if __name__ == "__main__":
    unittest.main()
