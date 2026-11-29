#!/usr/bin/env bash
# Weekly NoBoredGames run: Claude Code builds the batch, then etsy_publish.py puts it live.
# Scheduled by cron or launchd (see README.md). Safe to run by hand too.
#
# Environment overrides:
#   PUBLISH_MODE=live|draft|dry   (default live)
#   MAX_LISTINGS=7                (cap on listings published per run)
#   CLAUDE_BIN=claude
#   CLAUDE_PERMS="--permission-mode auto"   (see README for the alternative)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_DIR"

# cron and launchd start with a bare PATH; add the usual install locations for claude and python
export PATH="$HOME/.local/bin:$HOME/.claude/local:/opt/homebrew/bin:/usr/local/bin:$PATH"

PUBLISH_MODE="${PUBLISH_MODE:-live}"
MAX_LISTINGS="${MAX_LISTINGS:-7}"
CLAUDE_BIN="${CLAUDE_BIN:-claude}"
CLAUDE_PERMS="${CLAUDE_PERMS:---permission-mode auto}"

WEEK="$(TZ=America/New_York date +%F)"
OUT="$REPO_DIR/outbox/$WEEK"
LOGS="$REPO_DIR/logs"
mkdir -p "$OUT/rejected" "$LOGS"
LOG="$LOGS/$WEEK.log"
exec > >(tee -a "$LOG") 2>&1

notify() {
  local msg="$1"
  if command -v osascript >/dev/null; then
    osascript -e "display notification \"${msg//\"/\'}\" with title \"NoBoredGames\"" || true
  elif command -v notify-send >/dev/null; then
    notify-send "NoBoredGames" "$msg" || true
  fi
}

# one run at a time
LOCK="$REPO_DIR/.run.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another run is in progress ($LOCK exists); exiting"
  exit 0
fi
trap 'rmdir "$LOCK"' EXIT

echo "=== $(date) NoBoredGames weekly run: $OUT (publish mode: $PUBLISH_MODE)"

# 1. Build the batch with Claude Code (skipped if this week's zips already exist, e.g. a rerun
#    after a publish failure)
if ls "$OUT"/*.zip >/dev/null 2>&1; then
  echo "zips already in $OUT; skipping the build step"
else
  PROMPT="$(python3 - "$REPO_DIR/weekly_prompt.md" "$OUT" "$REPO_DIR" <<'PY'
import sys
text = open(sys.argv[1], encoding="utf-8").read()
print(text.replace("{{OUTPUT_DIR}}", sys.argv[2]).replace("{{REPO_DIR}}", sys.argv[3]))
PY
)"
  # shellcheck disable=SC2086
  if ! "$CLAUDE_BIN" -p "$PROMPT" \
      $CLAUDE_PERMS --permission-prompts none \
      --disallowedTools "Read(~/.config/noboredgames/**)" \
      --output-format json > "$LOGS/$WEEK-claude.json"; then
    echo "Claude run failed; see $LOGS/$WEEK-claude.json"
    notify "Weekly build failed - see logs/$WEEK.log"
    exit 1
  fi
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("result","")); print("cost (est.): $%.2f" % d.get("total_cost_usd",0))' \
    "$LOGS/$WEEK-claude.json" || true
fi

shopt -s nullglob
ZIPS=("$OUT"/*.zip)
if [ ${#ZIPS[@]} -eq 0 ]; then
  echo "no zips were produced"
  notify "No products were built this week - see logs/$WEEK.log"
  exit 1
fi

# 2. Publish (only zips in the week folder itself; rejected/ is never published)
case "$PUBLISH_MODE" in
  live)  FLAGS=() ;;
  draft) FLAGS=(--draft-only) ;;
  dry)   FLAGS=(--dry-run) ;;
  *) echo "unknown PUBLISH_MODE $PUBLISH_MODE"; exit 2 ;;
esac
set +e
python3 "$REPO_DIR/etsy_publish.py" publish "${ZIPS[@]}" "${FLAGS[@]}" \
  --max "$MAX_LISTINGS" --report "$OUT/publish_report.md"
STATUS=$?
set -e

LIVE=$(grep -c '\*\*PUBLISHED\*\*' "$OUT/publish_report.md" || true)
BAD=$(grep -cE '\*\*(FAILED|REJECTED)\*\*' "$OUT/publish_report.md" || true)
notify "$LIVE listing(s) published, $BAD problem(s). Report: outbox/$WEEK/publish_report.md"
echo "=== done: $LIVE published, $BAD problems (exit $STATUS)"
exit $STATUS
