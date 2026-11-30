#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SKILL_SRC="$SCRIPT_DIR/skills/teamwork"
AGENTS_SRC_DIR="$SCRIPT_DIR/agents"

SCOPE="user"
TARGET_DIR=""
MODE="copy"
INSTALL_SKILL=1
INSTALL_AGENTS=1
FORCE=0
DRY_RUN=0

usage() {
  cat <<'EOF'
Install the Codex Teamwork skill and custom subagent TOMLs.

Usage:
  ./install.sh [OPTIONS]

Options:
  --scope <user|project>   Install globally for user (default) or inside a project
  --target <dir>           Project root directory (required when --scope project)
  --link                   Symlink files instead of copying (great for local dev)
  --skill-only             Install only the teamwork skill
  --agents-only            Install only the teamwork-*.toml subagents
  --force                  Overwrite existing teamwork skill/agent files
  --dry-run                Print planned actions without changing files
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
    --link)
      MODE="link"
      shift
      ;;
    --skill-only)
      INSTALL_AGENTS=0
      shift
      ;;
    --agents-only)
      INSTALL_SKILL=0
      shift
      ;;
    --force)
      FORCE=1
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

if [[ "$INSTALL_SKILL" -eq 0 && "$INSTALL_AGENTS" -eq 0 ]]; then
  echo "Error: Cannot combine --skill-only and --agents-only." >&2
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
    CONFIG_TOML="$CODEX_BASE/config.toml"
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
    CONFIG_TOML="$TARGET_ABS/.codex/config.toml"
    ;;
  *)
    echo "Error: --scope must be 'user' or 'project' (got '$SCOPE')." >&2
    exit 1
    ;;
esac

DEST_ITEMS=()
if [[ "$INSTALL_SKILL" -eq 1 ]]; then
  DEST_ITEMS+=("$SKILLS_BASE/teamwork")
fi
if [[ "$INSTALL_AGENTS" -eq 1 ]]; then
  for toml in "$AGENTS_SRC_DIR"/teamwork-*.toml; do
    DEST_ITEMS+=("$AGENTS_BASE/$(basename "$toml")")
  done
fi

if [[ "$FORCE" -eq 0 ]]; then
  CONFLICTS=()
  for dest in "${DEST_ITEMS[@]}"; do
    if [[ -e "$dest" || -L "$dest" ]]; then
      CONFLICTS+=("$dest")
    fi
  done
  if [[ ${#CONFLICTS[@]} -gt 0 ]]; then
    echo "Error: Destination already exists (re-run with --force to replace):" >&2
    for item in "${CONFLICTS[@]}"; do
      echo "  - $item" >&2
    done
    exit 1
  fi
fi

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

install_entry() {
  local src="$1"
  local dest="$2"
  local is_dir="$3"

  if [[ -e "$dest" || -L "$dest" ]]; then
    run_cmd rm -rf "$dest"
  fi

  if [[ "$MODE" == "link" ]]; then
    run_cmd ln -s "$src" "$dest"
  else
    if [[ "$is_dir" -eq 1 ]]; then
      run_cmd cp -R "$src" "$dest"
    else
      run_cmd cp "$src" "$dest"
    fi
  fi
}

if [[ "$INSTALL_SKILL" -eq 1 ]]; then
  run_cmd mkdir -p "$SKILLS_BASE"
  install_entry "$SKILL_SRC" "$SKILLS_BASE/teamwork" 1
  echo "Skill installed ($MODE): $SKILLS_BASE/teamwork"
fi

if [[ "$INSTALL_AGENTS" -eq 1 ]]; then
  run_cmd mkdir -p "$AGENTS_BASE"
  for toml in "$AGENTS_SRC_DIR"/teamwork-*.toml; do
    dest="$AGENTS_BASE/$(basename "$toml")"
    install_entry "$toml" "$dest" 0
    echo "Agent installed ($MODE): $dest"
  done
fi

if [[ "$INSTALL_AGENTS" -eq 1 ]]; then
  needs_tip=1
  if [[ -f "$CONFIG_TOML" ]] && grep -Eq '^\[agents\]' "$CONFIG_TOML" && grep -Eq 'max_concurrent_threads_per_session|max_threads' "$CONFIG_TOML"; then
    needs_tip=0
  fi
  if [[ "$needs_tip" -eq 1 ]]; then
    cat <<EOF

Tip: To support parallel Explorer/Worker + Critic/Challenger/Auditor waves smoothly,
consider ensuring your $CONFIG_TOML includes:

[agents]
max_concurrent_threads_per_session = 8
EOF
  fi
fi
