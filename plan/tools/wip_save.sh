#!/usr/bin/env bash
# Save one package's work in progress on finalized (contract 8.1 step 3) and push it.
# Usage: plan/tools/wip_save.sh <package> [main checkout]
# Commits plan/wip/<package>.bundle (git bundle of finalized..obj/<package>) and plan/notes/<package>.md, nothing else.
# Restore after a lost container:
#   git fetch plan/wip/<package>.bundle obj/<package>:obj/<package>
set -u
PKG="$1"
MAIN="${2:-/home/user/Tahoe100-PseudoManual}"
LOCK="${TMPDIR:-/tmp}/tahoemap_git.lock"
exec 9>"$LOCK"
flock 9
cd "$MAIN" || exit 1
HOOK="$(git rev-parse --git-common-dir)/hooks/commit-msg"
cmp -s plan/tools/commit-msg "$HOOK" || { cp plan/tools/commit-msg "$HOOK" && chmod +x "$HOOK"; }
if [ "$(git rev-parse --abbrev-ref HEAD)" != finalized ]; then
  echo "wip_save: $MAIN is not on finalized" >&2
  exit 1
fi
mkdir -p plan/wip plan/notes
paths=()
if git rev-parse --verify -q "obj/$PKG" >/dev/null && [ -n "$(git rev-list "finalized..obj/$PKG")" ]; then
  git bundle create -q "plan/wip/$PKG.bundle" "finalized..obj/$PKG" || exit 1
  paths+=("plan/wip/$PKG.bundle")
fi
[ -f "plan/notes/$PKG.md" ] && paths+=("plan/notes/$PKG.md")
if [ ${#paths[@]} -eq 0 ]; then
  echo "wip_save: nothing to save for $PKG"
  exit 0
fi
git add -- "${paths[@]}"
if git diff --cached --quiet -- "${paths[@]}"; then
  echo "wip_save: no change since the last save of $PKG"
else
  git commit -q -m "Objectivity plan: work in progress of $PKG" \
    -m "Claude-Session: https://claude.ai/code/session_016Xx4Rykvh3xALKCvjhP8Mg" -- "${paths[@]}" || exit 1
fi
for wait in 0 5 10 20 40; do
  sleep "$wait"
  if git push -q origin finalized 2>/tmp/wip_push_err.$$; then
    echo "wip_save: $PKG saved and pushed at $(git rev-parse --short HEAD)"
    rm -f /tmp/wip_push_err.$$
    exit 0
  fi
  if grep -q -e "rejected" -e "fetch first" -e "non-fast-forward" /tmp/wip_push_err.$$; then
    git pull -q --no-rebase --no-edit origin finalized || exit 1
  fi
done
cat /tmp/wip_push_err.$$ >&2
rm -f /tmp/wip_push_err.$$
echo "wip_save: push failed for $PKG (committed locally)" >&2
exit 1
