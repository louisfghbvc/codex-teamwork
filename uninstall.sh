#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
AGENTS_SRC_DIR="$SCRIPT_DIR/agents"

SCOPE="user"
TARGET_DIR=""
REMOVE_SKILL=1
REMOVE_AGENTS=1
REMOVE_HERMES=0
SKILL_ONLY=0
AGENTS_ONLY=0
HERMES_ONLY=0
WITH_HERMES=0
DRY_RUN=0

usage() {
  cat <<'EOF'
Uninstall the Teamwork skill and custom subagent TOMLs from Codex and Hermes Agent.

Usage:
  ./uninstall.sh [OPTIONS]

Options:
  --scope <user|project>   Uninstall globally for user (default) or from a project
  --target <dir>           Project root directory (required when --scope project)
  --skill-only             Remove only the Codex teamwork skill
  --agents-only            Remove only the Codex teamwork-*.toml subagents
  --hermes                 Also remove the Hermes Agent teamwork skill
  --hermes-only            Remove only the Hermes Agent teamwork skill
  --dry-run                Print planned removals without modifying files
  -h, --help               Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scope)
      [[ $# -ge 2 ]] || { echo "Error: --scope requires a value." >&2; exit 1; }
      SCOPE="$2"
      shift 2
      ;;
    --target)
      [[ $# -ge 2 ]] || { echo "Error: --target requires a value." >&2; exit 1; }
      TARGET_DIR="$2"
      shift 2
      ;;
    --skill-only)
      SKILL_ONLY=1
      shift
      ;;
    --agents-only)
      AGENTS_ONLY=1
      shift
      ;;
    --hermes)
      WITH_HERMES=1
      shift
      ;;
    --hermes-only)
      HERMES_ONLY=1
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option '$1'" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ "$HERMES_ONLY" -eq 1 ]]; then
  if [[ "$SKILL_ONLY" -eq 1 || "$AGENTS_ONLY" -eq 1 ]]; then
    echo "Error: Cannot combine --hermes-only with --skill-only or --agents-only." >&2
    exit 1
  fi
  REMOVE_SKILL=0
  REMOVE_AGENTS=0
  REMOVE_HERMES=1
elif [[ "$SKILL_ONLY" -eq 1 && "$AGENTS_ONLY" -eq 1 ]]; then
  echo "Error: Cannot combine --skill-only and --agents-only." >&2
  exit 1
else
  [[ "$SKILL_ONLY" -eq 1 ]] && REMOVE_AGENTS=0
  [[ "$AGENTS_ONLY" -eq 1 ]] && REMOVE_SKILL=0
  [[ "$WITH_HERMES" -eq 1 ]] && REMOVE_HERMES=1
fi

if [[ "$REMOVE_SKILL" -eq 0 && "$REMOVE_AGENTS" -eq 0 && "$REMOVE_HERMES" -eq 0 ]]; then
  echo "Error: Nothing selected to uninstall." >&2
  exit 1
fi

case "$SCOPE" in
  user)
    if [[ -n "$TARGET_DIR" ]]; then
      echo "Error: --target is only valid with --scope project." >&2
      exit 1
    fi
    SKILLS_BASE="${AGENTS_SKILLS_DIR:-$HOME/.agents/skills}"
    CODEX_BASE="${CODEX_HOME:-$HOME/.codex}"
    AGENTS_BASE="$CODEX_BASE/agents"
    HERMES_BASE="${HERMES_HOME:-$HOME/.hermes}"
    HERMES_SKILLS_BASE="$HERMES_BASE/skills"
    ;;
  project)
    if [[ -z "$TARGET_DIR" ]]; then
      echo "Error: --target <dir> is required with --scope project." >&2
      exit 1
    fi
    if [[ ! -d "$TARGET_DIR" ]]; then
      echo "Error: Target directory does not exist: $TARGET_DIR" >&2
      exit 1
    fi
    TARGET_ABS="$(cd "$TARGET_DIR" && pwd -P)"
    SKILLS_BASE="$TARGET_ABS/.agents/skills"
    AGENTS_BASE="$TARGET_ABS/.codex/agents"
    HERMES_SKILLS_BASE="$TARGET_ABS/.hermes/skills"
    ;;
  *)
    echo "Error: --scope must be 'user' or 'project' (got '$SCOPE')." >&2
    exit 1
    ;;
esac

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

remove_entry() {
  local dest="$1"
  if [[ -e "$dest" || -L "$dest" ]]; then
    run_cmd rm -rf "$dest"
    echo "Removed: $dest"
  else
    echo "Already absent: $dest"
  fi
}

if [[ "$REMOVE_SKILL" -eq 1 ]]; then
  remove_entry "$SKILLS_BASE/teamwork"
fi

if [[ "$REMOVE_AGENTS" -eq 1 ]]; then
  for toml in "$AGENTS_SRC_DIR"/teamwork-*.toml; do
    remove_entry "$AGENTS_BASE/$(basename "$toml")"
  done
fi

if [[ "$REMOVE_HERMES" -eq 1 ]]; then
  remove_entry "$HERMES_SKILLS_BASE/teamwork"
fi
