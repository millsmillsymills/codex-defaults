"""Inspect the Codex PreToolUse payload without running or recording commands."""

import json
import posixpath
import re
import shlex
import sys

MAX_PAYLOAD_BYTES = 65536
DENY_MALFORMED = "Git guard could not read the expected Bash hook input."
DENY_RESET = "Git guard blocked a direct git reset --hard command."
DENY_CLEAN = "Git guard blocked a direct force option to git clean."
DIRECT_GIT = re.compile(r"^[ \t]*(?:/[^\s'\";&|]+/)?git(?:[ \t]|$)")
CLEAN_SHORT_FLAGS = re.compile(r"-[dfinqxX]+")


def matches_long_option(arg, option):
    return len(arg) > 2 and arg.startswith("--") and option.startswith(arg)


def reason(command):
    try:
        args = shlex.split(command, comments=False, posix=True)
    except ValueError:
        return DENY_MALFORMED if DIRECT_GIT.match(command) else None

    if len(args) < 2 or posixpath.basename(args[0]) != "git":
        return None
    opts = args[2:]
    if "--" in opts:
        opts = opts[:opts.index("--")]
    if args[1] == "reset" and any(
        matches_long_option(opt, "--hard") for opt in opts
    ):
        return DENY_RESET
    if args[1] == "clean" and any(
        matches_long_option(opt, "--force")
        or (CLEAN_SHORT_FLAGS.fullmatch(opt) and "f" in opt)
        for opt in opts
    ):
        return DENY_CLEAN
    return None


def verdict(raw):
    if len(raw) > MAX_PAYLOAD_BYTES:
        return DENY_MALFORMED
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return DENY_MALFORMED
    if not isinstance(payload, dict):
        return DENY_MALFORMED
    if payload.get("hook_event_name") != "PreToolUse":
        return DENY_MALFORMED
    tool_name = payload.get("tool_name")
    if not isinstance(tool_name, str) or not tool_name:
        return DENY_MALFORMED
    if tool_name != "Bash":
        return None
    value = payload.get("tool_input")
    command = value.get("command") if isinstance(value, dict) else None
    if not isinstance(command, str) or "\x00" in command:
        return DENY_MALFORMED
    return reason(command)


if __name__ == "__main__":
    block = verdict(sys.stdin.buffer.read(MAX_PAYLOAD_BYTES + 1))
    if block:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": block,
        }}))
