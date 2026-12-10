# Who owns a Codex hook?

This starter ships an opt-in [Git guard](../README.md#optional-git-guard).
Its [example definition](../examples/hooks.example.json) registers a
`PreToolUse` handler for Bash and calls the example Python script. The
repository has no installer and registers no event for public pull request
review.

A separately managed profile can supply its own hooks and scripts. Its
maintainer owns their installation and updates. Use the affected client's
hook list to see which definitions it found and where they came from. In the
Codex CLI, open `/hooks`. Use the profile's own documentation
for its setup and the client's [hook documentation](https://learn.chatgpt.com/docs/hooks)
for discovery and trust.

## Check a missing executable

Start with the definition the affected client lists. Read the command as text.
Identify the executable, any script passed to it, and the base directory used
for relative paths. Resolve paths using the affected session's working
directory and environment. A terminal started separately can have a different
`PATH`. Keep the command, resolved paths, and environment values local.

Use `command -v` to check how the shell resolves a command name. For an
explicit path, use `test -f` to check for a file and `test -x` if the command
runs that file directly. For a script passed to an interpreter, check the
interpreter separately and use `test -r` to check whether the script is
readable. These checks leave the hook command unrun.

For the Git guard example, run these checks from the same directory as the
affected session:

```sh
command -v python3
root=$(git rev-parse --show-toplevel) &&
  test -f "$root/.codex/hooks/git_guard.py" &&
  test -r "$root/.codex/hooks/git_guard.py"
```

A failed first line means the shell could not resolve `python3`. A nonzero
status from the second check means Git could not find a checkout root or the
script was missing or unreadable from that shell. If both checks pass, check
the hook's trust status and report the result to the owner of its definition.
File checks alone cannot establish that the client ran the hook.

For a profile-owned hook, ask the profile maintainer which package or setup
step provides the missing file for that client. Hook definitions and their
dependencies depend on the client and the profile that supplies them.
