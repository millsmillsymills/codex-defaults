# Codex defaults starter

A small, opt-in starting point for local Codex. It ships examples only. There
is no installer, active hook configuration, endpoint, or project trust entry.

- Review `config.example.toml` and copy only the settings you want into your
  existing Codex configuration. The example uses workspace-write, approval
  prompts for operations outside the sandbox, and no sandbox network access.
  It is not a complete security policy.
- Adapt `AGENTS.example.md` to a repository's actual conventions rather than
  overwriting an existing `AGENTS.md`.

## Optional Git guard

Review the example and script first. In a trusted repository, copy
`hooks/git_guard.py` to `.codex/hooks/git_guard.py` and merge
`examples/hooks.example.json` into `.codex/hooks.json`. Do not overwrite an
existing hook file or preapprove a hook you have not reviewed. The example
uses Python 3 and Git on a POSIX shell. Use Codex's normal hook trust controls.

The hook returns an explicit denial for directly tokenized `git reset --hard`
and `git clean` with a supported force flag, including Git's long-option
abbreviations. It conservatively denies force even if a dry-run flag is also
present; use `git clean -nd` to preview. The hook executes none of the submitted
commands and stores no requests or output. Its text parsing is not a shell
interpreter. This example does not cover wrappers, Git global options, aliases,
composite commands, other tool or execution paths, or changes outside Codex. A
failed or untrusted hook may not block execution. Use sandbox controls and
repository protections for policy.

## Optional verification for agent-proposed Git changes

Record the proposal's base and head, and confirm the destination checkout and
its current head. For a conflict, inspect the raw diff against both parents
and run a check for the behavior the resolution must preserve. A syntax-aware
diff can help you navigate the changes. When applying a reviewed proposal,
check the actual destination diff and compare unrelated staged, unstaged, and
untracked changes with their pre-apply state. If the destination changed in a
path the proposal affects, stop and review the proposal against that state.

Run the [disposable Git example](examples/verify-git-proposal.md) with Git
and Python to try both outcomes and verify that local edits survive.

## Validate without Codex or a provider

From the root of a Git checkout, use Python 3.11+, Git and a POSIX shell.

```sh
python3 -I -B -m unittest discover -s tests -v
python3 -I -B tests/_check_examples.py
```

The advisory workflow runs both commands on pull requests and pushes to
`main`. The second run requires a passing result for each of the six starter
examples. Missing or skipped examples fail that check.

Keep `.codex` out of the index and `HEAD`. The tests check tracked paths
in both places and leave untracked local settings alone.

The tests check the examples and replay synthetic hook payloads, including
one command-hook invocation in a disposable local Git repository. They do not
call a model or verify that a particular Codex client loaded the hook.

See [configuration](https://learn.chatgpt.com/docs/config-file/config-basic)
and [hook coverage and trust](https://learn.chatgpt.com/docs/hooks).
