#!/usr/bin/env python3
"""Verify that git changes stay within assigned exclusive file ownership."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def normalize_rel(raw: str) -> str:
    """Normalize a repository-relative POSIX path or pattern."""
    cleaned = raw.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Compile a path/glob pattern (supporting `**` and dir prefixes) to a regex."""
    norm = normalize_rel(pattern)
    if not norm:
        return re.compile(r"\A\Z")

    # Trailing slash indicates an explicit directory prefix.
    if norm.endswith("/"):
        prefix = re.escape(norm.rstrip("/"))
        return re.compile(rf"\A{prefix}/.+\Z")

    has_glob = any(ch in norm for ch in ("*", "?", "["))
    if not has_glob:
        escaped = re.escape(norm)
        return re.compile(rf"\A{escaped}(?:/.*)?\Z")

    regex_parts: list[str] = [r"\A"]
    i = 0
    n = len(norm)
    while i < n:
        if norm[i : i + 3] == "**/":
            regex_parts.append(r"(?:.*/)?")
            i += 3
        elif norm[i : i + 2] == "**":
            regex_parts.append(r".*")
            i += 2
        elif norm[i] == "*":
            regex_parts.append(r"[^/]*")
            i += 1
        elif norm[i] == "?":
            regex_parts.append(r"[^/]")
            i += 1
        elif norm[i] == "[":
            end = norm.find("]", i + 1)
            if end == -1:
                regex_parts.append(re.escape("["))
                i += 1
            else:
                body = norm[i + 1 : end]
                if body.startswith("!"):
                    body = "^" + body[1:]
                regex_parts.append(f"[{body}]")
                i = end + 1
        else:
            regex_parts.append(re.escape(norm[i]))
            i += 1

    regex_parts.append(r"\Z")
    return re.compile("".join(regex_parts))


def run_git(repo: Path, args: list[str], *, text: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=text,
        check=False,
    )


def resolve_git_root(repo: Path) -> Path:
    res = run_git(repo, ["rev-parse", "--show-toplevel"], text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"{repo} is not inside a git repository.")
    return Path(res.stdout.strip()).resolve()


def collect_working_tree_changes(git_root: Path) -> list[str]:
    """Return all modified, staged, renamed (src+dst), and untracked paths."""
    res = run_git(git_root, ["status", "--porcelain=v1", "-z", "-uall"], text=False)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode("utf-8", errors="replace").strip())

    tokens = res.stdout.split(b"\0")
    changed: list[str] = []
    idx = 0
    while idx < len(tokens):
        token = tokens[idx]
        idx += 1
        if not token:
            continue
        decoded = token.decode("utf-8", errors="surrogateescape")
        if len(decoded) < 4:
            continue
        status = decoded[:2]
        path_part = normalize_rel(decoded[3:])
        if path_part:
            changed.append(path_part)
        if "R" in status or "C" in status:
            if idx < len(tokens) and tokens[idx]:
                orig_path = normalize_rel(tokens[idx].decode("utf-8", errors="surrogateescape"))
                if orig_path:
                    changed.append(orig_path)
            idx += 1
    return changed


def collect_base_diff(git_root: Path, base_ref: str) -> list[str]:
    """Return paths changed between `<base_ref>...HEAD`, including renames as both paths."""
    head_check = run_git(git_root, ["rev-parse", "--verify", "HEAD"], text=True)
    if head_check.returncode != 0:
        raise RuntimeError("Cannot diff against --base because repository has no HEAD commit.")

    res = run_git(
        git_root,
        ["diff", "--name-only", "--no-renames", "-z", f"{base_ref}...HEAD"],
        text=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            res.stderr.decode("utf-8", errors="replace").strip()
            or f"git diff failed for base ref '{base_ref}'."
        )

    paths: list[str] = []
    for raw in res.stdout.split(b"\0"):
        if raw:
            paths.append(normalize_rel(raw.decode("utf-8", errors="surrogateescape")))
    return paths


def load_manifest(manifest_path: Path) -> list[str]:
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")
    raw = manifest_path.read_text(encoding="utf-8")
    stripped = raw.strip()
    if stripped.startswith("{") or stripped.startswith("["):
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            entries = parsed.get("owned")
            if not isinstance(entries, list) or not all(isinstance(x, str) for x in entries):
                raise ValueError("JSON object manifest must contain a string list under 'owned'.")
            return entries
        if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
            return parsed
        raise ValueError("JSON manifest must be a string list or {'owned': [...]}.")

    return [
        line.strip()
        for line in raw.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify changed git paths stay inside assigned exclusive ownership."
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Path inside target git repository (default: .).",
    )
    parser.add_argument(
        "--owned",
        nargs="*",
        default=[],
        help="Owned file paths, directory prefixes, or globs.",
    )
    parser.add_argument(
        "--manifest",
        help="Path to JSON ({'owned': [...]}) or newline-delimited ownership manifest.",
    )
    parser.add_argument(
        "--base",
        help="Optional git ref; checks `<base>...HEAD` diff plus working tree changes.",
    )
    parser.add_argument(
        "--allow-teamwork-dir",
        default=".teamwork",
        help="Teamwork state directory always permitted (default: .teamwork; pass '' to disable).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Emit machine-readable JSON summary.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        repo_path = Path(args.repo).resolve()
        git_root = resolve_git_root(repo_path)

        patterns: list[str] = [normalize_rel(p) for p in args.owned if normalize_rel(p)]
        if args.manifest:
            manifest_entries = load_manifest(Path(args.manifest))
            patterns.extend(normalize_rel(p) for p in manifest_entries if normalize_rel(p))

        allow_dir = normalize_rel(args.allow_teamwork_dir)
        if allow_dir:
            patterns.append(allow_dir)

        changed_set = set(collect_working_tree_changes(git_root))
        if args.base:
            changed_set.update(collect_base_diff(git_root, args.base))

        changed = sorted(changed_set)
        compiled = [glob_to_regex(pat) for pat in patterns]
        violations = [
            path for path in changed if not any(rx.match(path) for rx in compiled)
        ]
    except Exception as exc:  # noqa: BLE001
        if args.json_output:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1

    ok = len(violations) == 0
    payload = {
        "ok": ok,
        "changed": changed,
        "allowed": patterns,
        "violations": violations,
    }

    if args.json_output:
        print(json.dumps(payload, indent=2))
    else:
        if ok:
            print(f"Ownership check PASS ({len(changed)} changed file(s), 0 violations).")
        else:
            print(f"Ownership check FAIL ({len(violations)} violation(s)):")
            for item in violations:
                print(f"  - {item}")

    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
