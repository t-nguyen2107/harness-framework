#!/usr/bin/env bash
# Local CI: run the repo's gates on this machine and post the result as the
# commit status branch protection waits for, instead of paying for a hosted run.
#
#   tools/ci_local.sh                every gate; posts the status
#   tools/ci_local.sh --fast         skip [slow] gates; never posts
#   tools/ci_local.sh --no-post      every gate, report only
#   tools/ci_local.sh --allow-dirty  uncommitted work (implies --no-post)
#   tools/ci_local.sh --context X    status name (default: ci)
#   tools/ci_local.sh --list         show the gates and exit
#
# Gates come from the file `.ci-local` in the repo root, one per line, in order:
#   lint: ruff check .
#   test: pytest -q
#   build [slow]: docker build .
# Without that file, a Node project runs the package scripts it has:
# install, format:check, lint, typecheck, test, build.
#
# Works with bash 3.2 (macOS). Needs git; gh only for posting.
set -uo pipefail

FAST=0 POST=1 ALLOW_DIRTY=0 LIST=0 CONTEXT=ci
while [ $# -gt 0 ]; do
  case "$1" in
    --fast) FAST=1 POST=0 ;;
    --no-post) POST=0 ;;
    --allow-dirty) ALLOW_DIRTY=1 POST=0 ;;
    --list) LIST=1 ;;
    --context) shift; CONTEXT=${1:?--context needs a name} ;;
    -h | --help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown flag: $1" >&2; exit 2 ;;
  esac
  shift
done

say() { printf '%s\n' "$*"; }
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || { say "Not inside a git repository."; exit 2; }
cd "$ROOT" || exit 2

# ── Gates ───────────────────────────────────────────────────────────────────
NAMES=() CMDS=() SLOW=()
add() { NAMES+=("$1"); CMDS+=("$2"); SLOW+=("$3"); }

if [ -f .ci-local ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    line=${line%$'\r'}
    case "$line" in '' | '#'*) continue ;; esac
    name=${line%%: *} cmd=${line#*: } slow=0
    if [ "$name" = "$line" ] || [ -z "$cmd" ]; then
      say ".ci-local: expected 'name: command', got: $line"; exit 2
    fi
    case "$name" in *' [slow]') slow=1; name=${name% \[slow\]} ;; esac
    add "$name" "$cmd" "$slow"
  done < .ci-local
elif [ -f package.json ]; then
  if [ -f pnpm-lock.yaml ]; then PM=pnpm; add install "pnpm install --frozen-lockfile --prefer-offline" 0
  elif [ -f yarn.lock ]; then PM=yarn; add install "yarn install --frozen-lockfile" 0
  elif [ -f bun.lock ] || [ -f bun.lockb ]; then PM=bun; add install "bun install --frozen-lockfile" 0
  elif [ -f package-lock.json ]; then PM=npm; add install "npm ci" 0
  else say "package.json without a lockfile: add one, or write .ci-local."; exit 2
  fi
  for s in format:check lint typecheck test build; do
    if node -e 'process.exit((require("./package.json").scripts||{})[process.argv[1]]?0:1)' "$s"; then
      if [ "$s" = build ]; then add "$s" "$PM run $s" 1; else add "$s" "$PM run $s" 0; fi
    fi
  done
  [ ${#NAMES[@]} -gt 1 ] || { say "No gate scripts in package.json: nothing would be checked."; exit 2; }
fi
[ ${#NAMES[@]} -gt 0 ] || { say "No gates. Create .ci-local with lines like 'test: make test'."; exit 2; }

if [ "$LIST" = 1 ]; then
  for i in "${!NAMES[@]}"; do
    if [ "${SLOW[$i]}" = 1 ]; then tag=' [slow]'; else tag=''; fi
    say "${NAMES[$i]}$tag: ${CMDS[$i]}"
  done
  exit 0
fi

# ── A status is only honest for a clean, pushed commit ──────────────────────
if [ "$ALLOW_DIRTY" = 0 ] && [ -n "$(git status --porcelain)" ]; then
  say "Working tree is dirty. Commit first, or use --allow-dirty (report only)."
  git status --short
  exit 2
fi
SHA=$(git rev-parse HEAD)
BRANCH=$(git rev-parse --abbrev-ref HEAD)
REPO=""
if [ "$POST" = 1 ]; then
  REPO=$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null) || REPO=""
  if [ -z "$REPO" ]; then
    say "gh is not signed in or there is no GitHub remote: running without posting."; POST=0
  elif ! git fetch -q origin "$BRANCH" 2>/dev/null || [ "$(git rev-parse FETCH_HEAD)" != "$SHA" ]; then
    say "HEAD ${SHA:0:7} is not the head of origin/$BRANCH: push first. Running without posting."; POST=0
  fi
fi

DONE=0
post() { # state description
  [ "$POST" = 1 ] || return 0
  if gh api -X POST "repos/$REPO/statuses/$SHA" -f state="$1" -f context="$CONTEXT" \
    -f description="$(printf '%.140s' "$2")" >/dev/null; then
    say "→ posted $CONTEXT=$1 on ${SHA:0:7}"
  else
    say "Could not post $CONTEXT=$1 on ${SHA:0:7}."; return 1
  fi
}
# An interrupted run must not leave the commit pending forever.
finish() { [ "$DONE" = 1 ] || post error "local: interrupted" || true; }
trap finish EXIT
trap 'exit 130' INT TERM
fail() { say ""; say "✗ $1"; DONE=1; post failure "local: $1" || true; exit 1; }

# ── Run ─────────────────────────────────────────────────────────────────────
export CI=true # test runners run once instead of watching
START=$(date +%s) RAN=0 SKIPPED=""
post pending "local: running" || true
for i in "${!NAMES[@]}"; do
  if [ "$FAST" = 1 ] && [ "${SLOW[$i]}" = 1 ]; then SKIPPED="$SKIPPED ${NAMES[$i]}"; continue; fi
  say ""; say "▶ ${NAMES[$i]}"
  T=$(date +%s)
  bash -c "${CMDS[$i]}" </dev/null || fail "${NAMES[$i]} failed"
  say "  ${NAMES[$i]}: $(($(date +%s) - T))s"
  RAN=$((RAN + 1))
done
[ "$RAN" -gt 0 ] || fail "no gate ran"

# Generated files that were not committed, or a commit made meanwhile.
if [ "$ALLOW_DIRTY" = 0 ]; then
  [ -z "$(git status --porcelain)" ] || { git status --short; fail "a gate changed files: commit them"; }
  [ "$(git rev-parse HEAD)" = "$SHA" ] || fail "HEAD moved during the run"
fi

SECS=$(($(date +%s) - START))
DONE=1
say ""; say "✓ $RAN gates passed in ${SECS}s"
[ -z "$SKIPPED" ] || say "  skipped (--fast):$SKIPPED"
post success "local: $RAN gates passed in ${SECS}s"
