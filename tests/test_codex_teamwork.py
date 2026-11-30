"""Test suite for codex-teamwork skill, custom agents, scripts, and installers."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "teamwork"
AGENTS_DIR = REPO_ROOT / "agents"
SCRIPTS_DIR = SKILL_DIR / "scripts"
INIT_SCRIPT = SCRIPTS_DIR / "init_workspace.py"
VERIFY_SCRIPT = SCRIPTS_DIR / "verify_ownership.py"
INSTALL_SH = REPO_ROOT / "install.sh"
UNINSTALL_SH = REPO_ROOT / "uninstall.sh"

EXPECTED_AGENT_FILES = {
    "teamwork-explorer.toml": "teamwork_explorer",
    "teamwork-worker.toml": "teamwork_worker",
    "teamwork-critic.toml": "teamwork_critic",
    "teamwork-challenger.toml": "teamwork_challenger",
    "teamwork-auditor.toml": "teamwork_auditor",
}

UNSUPPORTED_AGENT_KEYS = {
    "sandbox_mode",
    "approval_policy",
    "model_provider",
    "mcp_servers",
}


def run_git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def create_temp_git_repo(base_dir: Path) -> Path:
    repo = base_dir / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.name", "Test User")
    run_git(repo, "config", "user.email", "test@example.com")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("print('hello')\n", encoding="utf-8")
    (repo / "src" / "other.py").write_text("print('other')\n", encoding="utf-8")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "initial commit")
    return repo


class SkillAndManifestTests(unittest.TestCase):
    def test_skill_md_frontmatter_and_references(self) -> None:
        skill_md = SKILL_DIR / "SKILL.md"
        self.assertTrue(skill_md.is_file(), "SKILL.md must exist")
        content = skill_md.read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n(.*)$", content, re.DOTALL)
        self.assertIsNotNone(match, "SKILL.md must contain YAML frontmatter")
        assert match is not None

        frontmatter = yaml.safe_load(match.group(1))
        self.assertIsInstance(frontmatter, dict)
        allowed_keys = {"name", "description", "license", "allowed-tools", "metadata"}
        self.assertEqual(set(frontmatter.keys()) - allowed_keys, set())
        self.assertEqual(frontmatter["name"], "teamwork")

        desc = frontmatter["description"].strip()
        self.assertTrue(desc)
        self.assertNotIn("<", desc)
        self.assertNotIn(">", desc)
        self.assertLessEqual(len(desc), 1024)

        body = match.group(2)
        self.assertNotIn("[TODO:", body)
        self.assertLess(len(body.splitlines()), 200)

        refs = set(re.findall(r"(?:references|scripts)/[A-Za-z0-9_.-]+", body))
        self.assertIn("references/patterns.md", refs)
        self.assertIn("references/integrity-modes.md", refs)
        self.assertIn("references/artifacts.md", refs)
        self.assertIn("references/roles-and-gates.md", refs)
        self.assertIn("references/hermes-adapter.md", refs)
        self.assertIn("scripts/init_workspace.py", refs)
        self.assertIn("scripts/verify_ownership.py", refs)
        for rel in refs:
            self.assertTrue((SKILL_DIR / rel).is_file(), f"Missing referenced file: {rel}")

    def test_hermes_adapter_schema_and_frontmatter(self) -> None:
        adapter_path = SKILL_DIR / "references" / "hermes-adapter.md"
        adapter_text = adapter_path.read_text(encoding="utf-8")
        json_match = re.search(r"```json\n(.*?)\n```", adapter_text, re.DOTALL)
        self.assertIsNotNone(json_match, "hermes-adapter.md must include fenced json schema")
        assert json_match is not None

        schema = json.loads(json_match.group(1))
        self.assertEqual(schema.get("type"), "object")
        self.assertEqual(
            set(schema.get("required", [])),
            {"verdict", "findings", "verification_commands"},
        )
        props = schema["properties"]
        self.assertEqual(props["verdict"]["enum"], ["PASS", "REVISE", "BLOCKED"])
        self.assertEqual(props["findings"]["type"], "array")
        self.assertEqual(props["verification_commands"]["type"], "array")

        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        hermes_repo = Path.home() / ".hermes" / "hermes-agent"
        if hermes_repo.is_dir():
            import sys

            sys.path.insert(0, str(hermes_repo))
            try:
                from agent.skill_utils import parse_frontmatter

                fm, body = parse_frontmatter(skill_text)
            finally:
                sys.path.pop(0)
            self.assertEqual(fm.get("name"), "teamwork")
            self.assertTrue(fm.get("description"))
            self.assertTrue(body.strip())

    def test_openai_yaml_valid(self) -> None:
        yaml_path = SKILL_DIR / "agents" / "openai.yaml"
        self.assertTrue(yaml_path.is_file(), "agents/openai.yaml must exist")
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        interface = data["interface"]
        self.assertTrue(interface["display_name"])
        short_desc = interface["short_description"]
        self.assertGreaterEqual(len(short_desc), 25)
        self.assertLessEqual(len(short_desc), 64)
        self.assertIn("$teamwork", interface["default_prompt"])
        self.assertIs(data["policy"]["allow_implicit_invocation"], False)

    def test_custom_agent_tomls_valid(self) -> None:
        found = {p.name for p in AGENTS_DIR.glob("teamwork-*.toml")}
        self.assertEqual(found, set(EXPECTED_AGENT_FILES.keys()))

        for filename, expected_name in EXPECTED_AGENT_FILES.items():
            path = AGENTS_DIR / filename
            parsed = tomllib.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(parsed.get("name"), expected_name)
            self.assertTrue(isinstance(parsed.get("description"), str) and parsed["description"].strip())
            self.assertTrue(
                isinstance(parsed.get("developer_instructions"), str)
                and parsed["developer_instructions"].strip()
            )
            self.assertIn(parsed.get("model_reasoning_effort"), {"low", "medium", "high"})
            self.assertNotIn("model", parsed, f"{filename} should not hardcode model")
            for bad_key in UNSUPPORTED_AGENT_KEYS:
                self.assertNotIn(bad_key, parsed, f"{filename} must not set unsupported key {bad_key}")


class InitWorkspaceTests(unittest.TestCase):
    def test_scaffold_refuse_force_and_git_exclude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = create_temp_git_repo(Path(tmp))
            team_dir = repo / ".teamwork"

            res = subprocess.run(
                [
                    "python3",
                    str(INIT_SCRIPT),
                    "--dir",
                    str(team_dir),
                    "--project",
                    "demo-app",
                    "--pattern",
                    "distributed-coding",
                    "--integrity",
                    "demo",
                    "--exclude-scratch",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            for fname in ("REQUEST.md", "PLAN.md", "PROGRESS.md", "PITFALLS.md"):
                self.assertTrue((team_dir / fname).is_file(), f"Missing {fname}")
            for role in ("explorer", "worker", "critic", "challenger", "auditor"):
                self.assertTrue((team_dir / "scratch" / role).is_dir(), f"Missing scratch/{role}")

            req_text = (team_dir / "REQUEST.md").read_text(encoding="utf-8")
            self.assertIn("demo-app", req_text)
            self.assertIn("`demo`", req_text)

            exclude_file = repo / ".git" / "info" / "exclude"
            exclude_lines = exclude_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(exclude_lines.count(".teamwork/scratch/"), 1)

            # Second run without --force must fail cleanly.
            res_fail = subprocess.run(
                ["python3", str(INIT_SCRIPT), "--dir", str(team_dir), "--exclude-scratch"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res_fail.returncode, 0)
            self.assertIn("--force", res_fail.stderr)

            # Second run with --force overwrites and keeps .git/info/exclude idempotent.
            res_force = subprocess.run(
                [
                    "python3",
                    str(INIT_SCRIPT),
                    "--dir",
                    str(team_dir),
                    "--integrity",
                    "benchmark",
                    "--exclude-scratch",
                    "--force",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_force.returncode, 0, res_force.stderr)
            self.assertIn("`benchmark`", (team_dir / "REQUEST.md").read_text(encoding="utf-8"))
            exclude_lines_after = exclude_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(exclude_lines_after.count(".teamwork/scratch/"), 1)


class VerifyOwnershipTests(unittest.TestCase):
    def test_pass_for_owned_and_teamwork_scratch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = create_temp_git_repo(Path(tmp))
            (repo / ".teamwork" / "scratch" / "worker").mkdir(parents=True)
            (repo / ".teamwork" / "scratch" / "worker" / "note.txt").write_text("ok\n", encoding="utf-8")
            (repo / "src" / "app.py").write_text("print('updated')\n", encoding="utf-8")

            res = subprocess.run(
                [
                    "python3",
                    str(VERIFY_SCRIPT),
                    "--repo",
                    str(repo),
                    "--owned",
                    "src/app.py",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            payload = json.loads(res.stdout)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["violations"], [])

    def test_fail_on_unowned_modification_untracked_and_rename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = create_temp_git_repo(Path(tmp))
            (repo / "src" / "other.py").write_text("print('hijack')\n", encoding="utf-8")
            (repo / "extra.txt").write_text("untracked\n", encoding="utf-8")

            res = subprocess.run(
                [
                    "python3",
                    str(VERIFY_SCRIPT),
                    "--repo",
                    str(repo),
                    "--owned",
                    "src/app.py",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 2)
            self.assertIn("src/other.py", res.stdout)
            self.assertIn("extra.txt", res.stdout)

            # Reset and test staged rename where destination is owned but source is not.
            run_git(repo, "checkout", "--", "src/other.py")
            (repo / "extra.txt").unlink()
            run_git(repo, "mv", "src/other.py", "src/moved.py")

            res_rename = subprocess.run(
                [
                    "python3",
                    str(VERIFY_SCRIPT),
                    "--repo",
                    str(repo),
                    "--owned",
                    "src/moved.py",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_rename.returncode, 2)
            payload = json.loads(res_rename.stdout)
            self.assertFalse(payload["ok"])
            self.assertIn("src/other.py", payload["violations"])

    def test_manifest_and_base_ref(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = create_temp_git_repo(tmp_path)
            run_git(repo, "checkout", "-b", "feat/test")
            (repo / "src" / "app.py").write_text("print('v2')\n", encoding="utf-8")
            run_git(repo, "add", "src/app.py")
            run_git(repo, "commit", "-m", "update app")

            manifest = tmp_path / "owned.json"
            manifest.write_text(json.dumps({"owned": ["src/app.py"]}), encoding="utf-8")

            res_ok = subprocess.run(
                [
                    "python3",
                    str(VERIFY_SCRIPT),
                    "--repo",
                    str(repo),
                    "--manifest",
                    str(manifest),
                    "--base",
                    "main",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout + res_ok.stderr)

            # Committed out-of-bounds change on feature branch should be caught via --base.
            (repo / "src" / "other.py").write_text("print('sneaky')\n", encoding="utf-8")
            run_git(repo, "add", "src/other.py")
            run_git(repo, "commit", "-m", "sneaky commit")

            res_fail = subprocess.run(
                [
                    "python3",
                    str(VERIFY_SCRIPT),
                    "--repo",
                    str(repo),
                    "--manifest",
                    str(manifest),
                    "--base",
                    "main",
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_fail.returncode, 2)
            payload = json.loads(res_fail.stdout)
            self.assertIn("src/other.py", payload["violations"])


class InstallerTests(unittest.TestCase):
    def test_user_copy_force_and_uninstall_preserve_unrelated_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            skills_dir = fake_home / ".agents" / "skills"
            agents_dir = fake_home / ".codex" / "agents"
            (skills_dir / "other-skill").mkdir(parents=True)
            (skills_dir / "other-skill" / "SKILL.md").write_text("keep\n", encoding="utf-8")
            agents_dir.mkdir(parents=True)
            (agents_dir / "custom-other.toml").write_text("name = 'other'\n", encoding="utf-8")

            env = {
                **os.environ,
                "HOME": str(fake_home),
                "AGENTS_SKILLS_DIR": str(skills_dir),
                "CODEX_HOME": str(fake_home / ".codex"),
            }

            res = subprocess.run(
                [str(INSTALL_SH)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue((skills_dir / "teamwork" / "SKILL.md").is_file())
            for filename in EXPECTED_AGENT_FILES:
                self.assertTrue((agents_dir / filename).is_file())

            # Re-install without --force must fail cleanly.
            res_conflict = subprocess.run(
                [str(INSTALL_SH)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res_conflict.returncode, 0)

            # Re-install with --link --force replaces cleanly with symlinks.
            res_link = subprocess.run(
                [str(INSTALL_SH), "--link", "--force"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_link.returncode, 0, res_link.stdout + res_link.stderr)
            self.assertTrue((skills_dir / "teamwork").is_symlink())
            self.assertEqual((skills_dir / "teamwork").resolve(), SKILL_DIR.resolve())
            for filename in EXPECTED_AGENT_FILES:
                self.assertTrue((agents_dir / filename).is_symlink())

            # Uninstall removes only teamwork items and preserves unrelated ones.
            res_uninst = subprocess.run(
                [str(UNINSTALL_SH)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_uninst.returncode, 0, res_uninst.stdout + res_uninst.stderr)
            self.assertFalse((skills_dir / "teamwork").exists())
            self.assertFalse((skills_dir / "teamwork").is_symlink())
            for filename in EXPECTED_AGENT_FILES:
                self.assertFalse((agents_dir / filename).exists())
                self.assertFalse((agents_dir / filename).is_symlink())

            self.assertTrue((skills_dir / "other-skill" / "SKILL.md").is_file())
            self.assertTrue((agents_dir / "custom-other.toml").is_file())

    def test_project_scope_install_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project_dir = Path(tmp) / "proj"
            project_dir.mkdir()

            res = subprocess.run(
                [str(INSTALL_SH), "--scope", "project", "--target", str(project_dir), "--link"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue((project_dir / ".agents" / "skills" / "teamwork").is_symlink())
            for filename in EXPECTED_AGENT_FILES:
                self.assertTrue((project_dir / ".codex" / "agents" / filename).is_symlink())

            res_uninst = subprocess.run(
                [str(UNINSTALL_SH), "--scope", "project", "--target", str(project_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_uninst.returncode, 0, res_uninst.stdout + res_uninst.stderr)
            self.assertFalse((project_dir / ".agents" / "skills" / "teamwork").is_symlink())
            for filename in EXPECTED_AGENT_FILES:
                self.assertFalse((project_dir / ".codex" / "agents" / filename).is_symlink())

    def test_hermes_only_combined_and_project_scope(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            skills_dir = fake_home / ".agents" / "skills"
            agents_dir = fake_home / ".codex" / "agents"
            hermes_home = fake_home / ".hermes"
            hermes_skills = hermes_home / "skills"
            (hermes_skills / "other-hermes-skill").mkdir(parents=True)
            (hermes_skills / "other-hermes-skill" / "SKILL.md").write_text("keep\n", encoding="utf-8")

            env = {
                **os.environ,
                "HOME": str(fake_home),
                "AGENTS_SKILLS_DIR": str(skills_dir),
                "CODEX_HOME": str(fake_home / ".codex"),
                "HERMES_HOME": str(hermes_home),
            }

            bad_combo = subprocess.run(
                [str(INSTALL_SH), "--hermes-only", "--skill-only"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad_combo.returncode, 0)

            res_hermes_only = subprocess.run(
                [str(INSTALL_SH), "--hermes-only", "--link"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_hermes_only.returncode, 0, res_hermes_only.stdout + res_hermes_only.stderr)
            self.assertTrue((hermes_skills / "teamwork").is_symlink())
            self.assertEqual((hermes_skills / "teamwork").resolve(), SKILL_DIR.resolve())
            self.assertFalse((skills_dir / "teamwork").exists())
            self.assertFalse(agents_dir.exists())

            res_both = subprocess.run(
                [str(INSTALL_SH), "--hermes", "--force"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_both.returncode, 0, res_both.stdout + res_both.stderr)
            self.assertTrue((skills_dir / "teamwork" / "SKILL.md").is_file())
            self.assertTrue((hermes_skills / "teamwork" / "SKILL.md").is_file())
            self.assertFalse((hermes_skills / "teamwork").is_symlink())
            for filename in EXPECTED_AGENT_FILES:
                self.assertTrue((agents_dir / filename).is_file())

            res_uninst_hermes = subprocess.run(
                [str(UNINSTALL_SH), "--hermes-only"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_uninst_hermes.returncode, 0, res_uninst_hermes.stdout + res_uninst_hermes.stderr)
            self.assertFalse((hermes_skills / "teamwork").exists())
            self.assertTrue((hermes_skills / "other-hermes-skill" / "SKILL.md").is_file())
            self.assertTrue((skills_dir / "teamwork" / "SKILL.md").is_file())

            project_dir = Path(tmp) / "proj"
            project_dir.mkdir()
            res_proj = subprocess.run(
                [str(INSTALL_SH), "--scope", "project", "--target", str(project_dir), "--hermes", "--link"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_proj.returncode, 0, res_proj.stdout + res_proj.stderr)
            self.assertTrue((project_dir / ".hermes" / "skills" / "teamwork").is_symlink())
            self.assertTrue((project_dir / ".agents" / "skills" / "teamwork").is_symlink())

            res_proj_uninst = subprocess.run(
                [str(UNINSTALL_SH), "--scope", "project", "--target", str(project_dir), "--hermes"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_proj_uninst.returncode, 0, res_proj_uninst.stdout + res_proj_uninst.stderr)
            self.assertFalse((project_dir / ".hermes" / "skills" / "teamwork").is_symlink())
            self.assertFalse((project_dir / ".agents" / "skills" / "teamwork").is_symlink())


if __name__ == "__main__":
    unittest.main()
