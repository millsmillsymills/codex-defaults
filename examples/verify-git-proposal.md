# Verify a Git proposal in a disposable repository

Run these blocks in order in a fresh POSIX shell with Git and Python 3.11+.
The check is named **route references**. Every route must name a service in
`services.json`.

```sh
set -eu
demo=$(mktemp -d)
cd "$demo"
demo=$(pwd -P)
git init -q repo
cd repo
git config user.name 'Example Author'
git config user.email 'example@example.invalid'

check_routes() {
  python3 -I -B - <<'PYTHON'
import json
from pathlib import Path

services = json.loads(Path("services.json").read_text())
routes = json.loads(Path("routes.json").read_text())
missing = sorted(set(routes.values()) - set(services))
if missing:
    raise SystemExit(f"route references: missing services: {', '.join(missing)}")
print("route references: OK")
PYTHON
}

printf '%s\n' '["blue"]' >services.json
printf '%s\n' '{"primary":"blue"}' >routes.json
printf '%s\n' 'Notes' >notes.txt
git add services.json routes.json notes.txt
git commit -qm 'Create service and route'
base=$(git rev-parse HEAD)

git switch -qc proposal
printf '%s\n' '["green"]' >services.json
printf '%s\n' '{"primary":"green"}' >routes.json
git commit -qam 'Rename blue service to green'
proposal=$(git rev-parse HEAD)
check_routes

git switch -qc overlap "$base"
printf '%s\n' '{"primary":"blue","backup":"blue"}' >routes.json
git commit -qam 'Add backup route'
overlap=$(git rev-parse HEAD)
check_routes
```

The merge conflicts on `routes.json`. Keeping the destination's routes
produces valid JSON with no conflict markers. The route references check fails
because the merged service list contains only `green`.

```sh
test "$(git merge-base "$overlap" "$proposal")" = "$base"
for revision in "$base" "$proposal" "$overlap"; do
  git show "$revision:routes.json"
done
if git merge --no-commit "$proposal"; then
  printf '%s\n' 'Expected a route conflict' >&2
  exit 1
fi
test -n "$(git ls-files -u -- routes.json)"

git checkout --ours -- routes.json
git add routes.json
git diff --cached --check
git diff --cached --no-ext-diff --no-textconv "$overlap"
git diff --cached --no-ext-diff --no-textconv "$proposal"
if check_routes; then
  printf '%s\n' 'Expected a missing service' >&2
  exit 1
fi

printf '%s\n' '{"primary":"green","backup":"green"}' >routes.json
git add routes.json
git diff --cached --check
git diff --cached --no-ext-diff --no-textconv "$overlap"
git diff --cached --no-ext-diff --no-textconv "$proposal"
check_routes
git commit -qm 'Resolve routes against renamed service'
```

For application, the preflight checks both committed changes since the
proposal's base and local changes in its two affected paths. It rejects
`overlap` because that branch changed `routes.json`. A destination with
independent edits to `notes.txt` passes. Compare the applied patch and verify
that both the staged and unstaged notes edits survive.

```sh
can_apply_here() {
  git diff --quiet "$base" HEAD -- services.json routes.json &&
    affected_status=$(git status --porcelain --untracked-files=all -- services.json routes.json) &&
    test -z "$affected_status"
}

git switch -q --detach "$overlap"
if can_apply_here; then
  printf '%s\n' 'Expected an overlapping destination' >&2
  exit 1
fi
printf '%s\n' 'Stop for review: destination changed routes.json'

git switch -qc disjoint "$base"
printf '%s\n' 'Destination notes' >>notes.txt
git commit -qam 'Expand notes'
printf '%s\n' 'Staged note' >>notes.txt
git add notes.txt
printf '%s\n' 'Unstaged note' >>notes.txt
destination=$(git rev-parse HEAD)
test "$(git rev-parse --show-toplevel)" = "$demo/repo"
check_routes

git diff --cached --binary -- notes.txt >"$demo/staged.before"
git diff --binary -- notes.txt >"$demo/unstaged.before"
git diff --binary --no-ext-diff --no-textconv "$base" "$proposal" >"$demo/proposal.patch"
can_apply_here
git apply --check "$demo/proposal.patch"
git apply "$demo/proposal.patch"

git diff --binary --no-ext-diff --no-textconv "$destination" -- services.json routes.json \
  >"$demo/applied.patch"
cmp "$demo/proposal.patch" "$demo/applied.patch"
git diff --cached --binary -- notes.txt >"$demo/staged.after"
git diff --binary -- notes.txt >"$demo/unstaged.after"
cmp "$demo/staged.before" "$demo/staged.after"
cmp "$demo/unstaged.before" "$demo/unstaged.after"
check_routes
```
