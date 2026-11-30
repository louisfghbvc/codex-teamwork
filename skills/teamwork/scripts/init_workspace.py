#!/usr/bin/env python3
"""Scaffold a `.teamwork/` artifact workspace for Codex Teamwork."""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

PATTERNS = (
    "distributed-coding",
    "iterative-coding",
    "document-review",
    "research-proof",
)
INTEGRITY_MODES = ("development", "demo", "benchmark")
SCRATCH_ROLES = ("explorer", "worker", "critic", "challenger", "auditor")


def build_request_template(project: str, pattern: str, integrity: str, today: str) -> str:
    return f"""# Teamwork Request: {project}

- **Created:** {today}
- **Pattern:** `{pattern}`
- **Integrity Mode:** `{integrity}`
- **Approval Status:** PENDING_USER_APPROVAL

## Objective
<!-- Describe what must be built, refactored, reviewed, or proved (specify WHAT, not HOW). -->

## Non-Goals / Out of Scope
- <!-- Explicitly list boundaries and features not covered in this run. -->

## Requirements & Verification Oracles
| ID | Requirement | Objective Verification Check | Status |
| --- | --- | --- | --- |
| REQ-01 | <!-- Concrete requirement --> | <!-- Command, test target, benchmark, or rubric --> | pending |

## Constraints
- Workspace: `.`
- Allowed external dependencies / libraries: per Integrity Mode (`{integrity}`)
"""


def build_plan_template(project: str, pattern: str, today: str) -> str:
    return f"""# Teamwork Plan: {project}

- **Updated:** {today}
- **Pattern:** `{pattern}`

## Recon Summary
<!-- Populated after teamwork_explorer maps entry points, call chains, and test commands. -->

## Milestones
| Milestone | Goal | Depends On | Verification Gate Command | Status |
| --- | --- | --- | --- | --- |
| M1 | <!-- Milestone objective --> | - | <!-- Exact command --> | pending |

## Exclusive File Ownership
<!-- No two active workers in the same wave may edit the same file path. -->
| Milestone | Track | Assigned Role | Owned Paths / Globs | Scratch Dir |
| --- | --- | --- | --- | --- |
| M1 | track-1 | teamwork_worker | <!-- e.g. src/module/*, tests/test_module.py --> | `.teamwork/scratch/worker/` |
"""


def build_progress_template(project: str, today: str) -> str:
    return f"""# Teamwork Progress: {project}

- **Initialized:** {today}

## Milestone Log
<!-- Append changed files, verify_ownership.py output, gate verdicts, and verbatim command outputs per milestone. -->
"""


def build_pitfalls_template(project: str, today: str) -> str:
    return f"""# Teamwork Pitfalls Registry: {project}

- **Initialized:** {today}

<!-- Record refuted approaches, Critic/Challenger/Auditor objections, and root causes so subsequent rounds do not repeat dead ends. -->
"""


def ensure_git_exclude(target_dir: Path) -> Path | None:
    """Append the teamwork scratch path to `<git-common-dir>/info/exclude` idempotently."""
    probe_dir = target_dir.resolve()
    while not probe_dir.exists() and probe_dir != probe_dir.parent:
        probe_dir = probe_dir.parent

    rev_top = subprocess.run(
        ["git", "-C", str(probe_dir), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if rev_top.returncode != 0:
        return None

    rev_common = subprocess.run(
        ["git", "-C", str(probe_dir), "rev-parse", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=False,
    )
    if rev_common.returncode != 0:
        return None

    repo_root = Path(rev_top.stdout.strip()).resolve()
    common_dir = Path(rev_common.stdout.strip())
    if not common_dir.is_absolute():
        common_dir = (probe_dir / common_dir).resolve()

    scratch_path = (target_dir.resolve() / "scratch")
    try:
        rel_scratch = scratch_path.relative_to(repo_root).as_posix()
    except ValueError:
        return None

    entry = f"{rel_scratch.rstrip('/')}/"
    exclude_file = common_dir / "info" / "exclude"
    exclude_file.parent.mkdir(parents=True, exist_ok=True)

    existing = exclude_file.read_text(encoding="utf-8") if exclude_file.exists() else ""
    existing_lines = {line.strip() for line in existing.splitlines()}
    if entry not in existing_lines:
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        with exclude_file.open("a", encoding="utf-8") as fh:
            fh.write(f"{prefix}{entry}\n")

    return exclude_file


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scaffold .teamwork artifacts and per-role scratch folders."
    )
    parser.add_argument(
        "--dir",
        default=".teamwork",
        help="Target teamwork workspace directory (default: .teamwork).",
    )
    parser.add_argument(
        "--project",
        default=Path.cwd().name,
        help="Project title recorded in artifact headers (default: cwd name).",
    )
    parser.add_argument(
        "--pattern",
        choices=PATTERNS,
        default="distributed-coding",
        help="Initial Teamwork pattern (default: distributed-coding).",
    )
    parser.add_argument(
        "--integrity",
        choices=INTEGRITY_MODES,
        default="development",
        help="Integrity mode enforced by Auditor (default: development).",
    )
    parser.add_argument(
        "--exclude-scratch",
        action="store_true",
        help="Add scratch/ to .git/info/exclude when inside a git repository.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing artifact markdown files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    target_dir = Path(args.dir)
    today = dt.date.today().isoformat()

    artifacts = {
        "REQUEST.md": build_request_template(args.project, args.pattern, args.integrity, today),
        "PLAN.md": build_plan_template(args.project, args.pattern, today),
        "PROGRESS.md": build_progress_template(args.project, today),
        "PITFALLS.md": build_pitfalls_template(args.project, today),
    }

    if not args.force:
        conflicts = [str(target_dir / name) for name in artifacts if (target_dir / name).exists()]
        if conflicts:
            print(
                "Refusing to overwrite existing artifact(s) without --force:\n  "
                + "\n  ".join(conflicts),
                file=sys.stderr,
            )
            return 1

    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[str] = []

    for name, content in artifacts.items():
        path = target_dir / name
        path.write_text(content, encoding="utf-8")
        created.append(str(path))

    for role in SCRATCH_ROLES:
        scratch_dir = target_dir / "scratch" / role
        scratch_dir.mkdir(parents=True, exist_ok=True)
        created.append(str(scratch_dir))

    if args.exclude_scratch:
        exclude_path = ensure_git_exclude(target_dir)
        if exclude_path is not None:
            print(f"Git exclude updated: {exclude_path}")

    for path_str in created:
        print(f"Created: {path_str}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
