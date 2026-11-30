# codex-teamwork

A lightweight, Codex-native port of Google Antigravity's `/teamwork` workflow as an installable Codex Skill (`$teamwork`) plus 5 specialized custom subagents (`Explorer`, `Worker`, `Critic`, `Challenger`, `Auditor`) and deterministic artifact/ownership scripts.

## Architecture

```mermaid
flowchart LR
    U["User"] --> S["Phase 1: Sentinel<br/>(Scoping Interview → .teamwork/REQUEST.md)"]
    S -->|"Explicit User Approval"| O["Phase 2: Project Orchestrator<br/>(.teamwork/PLAN.md & File Ownership)"]
    O --> E["teamwork_explorer<br/>(Read-only Recon)"]
    O --> W["teamwork_worker<br/>(Disjoint File Ownership)"]
    W -->|"verify_ownership.py"| G["Adversarial Verification Gates<br/>Critic + Challenger + Auditor"]
    G -->|"REVISE / BLOCKED → PITFALLS.md"| W
    G -->|"PASS → PROGRESS.md"| SA["Success Auditor<br/>(End-to-End Acceptance Audit)"]
    SA -->|"VERDICT: PASS"| U
```

## Quick Start

### Option 1: Full Install (Recommended — Skill + 5 Custom Subagents)

```bash
git clone https://github.com/louisfghbvc/codex-teamwork.git
cd codex-teamwork

# Copy into ~/.agents/skills/teamwork and ~/.codex/agents/teamwork-*.toml
./install.sh

# Or symlink for instant local updates
./install.sh --link
```

### Option 2: Skill-Only Install via Codex `$skill-installer`

Inside Codex CLI / App, invoke:

```text
$skill-installer --repo louisfghbvc/codex-teamwork --path skills/teamwork
```

When the 5 `teamwork-*.toml` custom agents are absent, `$teamwork` automatically falls back to Codex built-in subagents (`explorer`, `worker`, `default`) with inline role contracts from `references/roles-and-gates.md`.

### Option 3: Project-Scoped Install

Install directly into a single repository's `.agents/skills/` and `.codex/agents/`:

```bash
./install.sh --scope project --target /path/to/your-repo
```

To uninstall later:

```bash
./uninstall.sh
# Or for a project-scoped install:
./uninstall.sh --scope project --target /path/to/your-repo
```

## Recommended `~/.codex/config.toml` Tuning

`install.sh` never edits your Codex configuration automatically. For smooth parallel waves (for example, `Critic` + `Challenger` + `Auditor` running alongside active tracks), ensure `~/.codex/config.toml` allows enough concurrent subagent threads:

```toml
[agents]
max_concurrent_threads_per_session = 8
default_subagent_reasoning_effort = "medium"
```

## Usage Examples

Invoke `$teamwork` explicitly in Codex CLI, the ChatGPT desktop app, or the IDE extension:

```text
$teamwork Refactor our Express REST service to Fastify across routes/, preserve API contracts, and verify with the full integration test suite.
```

```text
$teamwork Keep it focused: fix the race condition in session_cache.py and prove it with stress tests.
```

```text
$teamwork Review docs/rfc-auth-v2.md for security gaps, missing failure modes, and factual accuracy against src/auth/.
```

Phase 1 pauses for your approval of `.teamwork/REQUEST.md` before Phase 2 modifies any project files.

## Execution Patterns

| Pattern | Best For | Decomposition | Active Gates |
| --- | --- | --- | --- |
| `distributed-coding` | **Default.** Multi-file features, refactors, migrations | Milestones + exclusive file ownership tracks | `Critic` + `Challenger` + `Auditor` per milestone + `Success Auditor` |
| `iterative-coding` | Tightly coupled bug fix or single-module tuning | None (single focused track) | `Challenger` + `Auditor` loop |
| `document-review` | RFCs, design docs, architecture critiques, papers | By review angle | Multi-angle `Critic` + `Challenger` counterexamples + `Auditor` fact check |
| `research-proof` | Open-ended algorithms, proofs, comparative experiments | Competitive strategy branches | `Challenger` falsifier + `.teamwork/PITFALLS.md` + `Auditor` oracle check |

## Roles & Adversarial Verification Gates

| Role | Codex Type | Responsibility |
| --- | --- | --- |
| **Sentinel** | Main session | Phase 1 scoping interview (`REQUEST.md`), final sign-off via `Success Auditor` |
| **Project Orchestrator** | Main session | Milestone planning (`PLAN.md`), exclusive file ownership, wave dispatch, `PROGRESS.md` logging |
| **Explorer** | `teamwork_explorer` | Read-only codebase reconnaissance, call-chain tracing, test discovery |
| **Worker** | `teamwork_worker` | Scoped edits strictly inside assigned paths + unit tests + `.teamwork/scratch/<track>/` |
| **Critic** | `teamwork_critic` | Clean-context defect-first code/document review (`VERDICT` + `[P0]`–`[P3]`) |
| **Challenger** | `teamwork_challenger` | Adversarial stress-testing and reproducers inside `.teamwork/scratch/challenger/` |
| **Auditor / Success Auditor** | `teamwork_auditor` | Empirical command verification, `verify_ownership.py` checks, Integrity Mode enforcement |

## Integrity Modes

| Mode | Reuse Policy | Verification Bar |
| --- | --- | --- |
| `development` | Standard repo utilities and ecosystem libraries permitted | Default. Blocks fabricated outputs, skipped/weakened tests, and empty stubs |
| `demo` | Ecosystem libraries allowed unless excluded | Adds bans on copying core logic verbatim, delegating core logic to external tools, or reverse-engineering hidden tests |
| `benchmark` | Language standard library only (unless explicitly permitted) | Strictest. Independent from-scratch code, zero mocks on acceptance checks, real oracle output required |

## Helper Scripts

- `skills/teamwork/scripts/init_workspace.py`: Scaffolds `.teamwork/` (`REQUEST.md`, `PLAN.md`, `PROGRESS.md`, `PITFALLS.md`, and per-role `scratch/` folders) and optionally adds `.teamwork/scratch/` to `.git/info/exclude`.
- `skills/teamwork/scripts/verify_ownership.py`: Verifies via `git status` (and optional `--base <ref>`) that every modified, staged, renamed, or untracked file belongs to the assigned `--owned` / `--manifest` globs or `.teamwork/`.

## How This Compares to Antigravity `/teamwork`

`codex-teamwork` translates Antigravity `/teamwork`'s core architecture into pure Codex-native primitives, with two honest differences to keep in mind:

1. **Inherited sandbox & approval policies:** In Codex, custom agent TOMLs (`~/.codex/agents/*.toml`) inherit the parent session's `sandbox_mode`, `approval_policy`, provider, and MCP servers—they cannot enforce a stricter OS sandbox per subagent. Read-only discipline (`teamwork_explorer`, `teamwork_critic`) is enforced by role instructions and verified deterministically via `verify_ownership.py`.
2. **Single-session orchestration (v1):** Antigravity `/teamwork` includes cross-session *Self-Succession* for multi-day runs. This lightweight v1 package runs inside a single interactive Codex session while storing clean state in `.teamwork/` (`REQUEST.md`, `PLAN.md`, `PROGRESS.md`, `PITFALLS.md`). An external `codex exec` milestone runner for automated multi-session succession can layer directly onto those `.teamwork/` artifacts in a future version.

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```
