# codex-teamwork

A lightweight port of Google Antigravity's `/teamwork` workflow for OpenAI Codex and Hermes Agent. It ships one shared skill (`teamwork`), 5 Codex custom subagents (`Explorer`, `Worker`, `Critic`, `Challenger`, `Auditor`), a Hermes `delegate_task` adapter, and deterministic artifact and ownership scripts.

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

## Quick start

### Option 1: Install for Codex and Hermes together

```bash
git clone https://github.com/louisfghbvc/codex-teamwork.git
cd codex-teamwork

# Install Codex skill, 5 Codex subagents, and Hermes skill
./install.sh --hermes

# Or symlink for instant local updates
./install.sh --hermes --link
```

### Option 2: Install per runtime

```bash
# Codex only (skill + 5 subagents)
./install.sh --link

# Hermes Agent only (~/.hermes/skills/teamwork)
./install.sh --hermes-only --link
```

### Option 3: Skill-only install via Codex `$skill-installer`

Inside Codex CLI or the desktop app, invoke:

```text
$skill-installer --repo louisfghbvc/codex-teamwork --path skills/teamwork
```

When the 5 `teamwork-*.toml` custom agents are absent, `$teamwork` falls back to Codex built-in subagents (`explorer`, `worker`, `default`) with inline role contracts from [`roles-and-gates.md`](skills/teamwork/references/roles-and-gates.md).

### Option 4: Project-scoped install

Install directly into one repository's `.agents/skills/`, `.codex/agents/`, and `.hermes/skills/`:

```bash
./install.sh --scope project --target /path/to/your-repo --hermes
```

To uninstall later:

```bash
./uninstall.sh --hermes
# Or remove only Hermes:
./uninstall.sh --hermes-only
```

## Recommended configuration

### Codex (`~/.codex/config.toml`)

`install.sh` never edits your configuration files automatically. For parallel Explorer/Worker and verification gate waves, ensure `~/.codex/config.toml` allows enough concurrent subagent threads:

```toml
[agents]
max_concurrent_threads_per_session = 8
default_subagent_reasoning_effort = "medium"
```

### Hermes Agent (`~/.hermes/config.yaml` + `advanced-delegation`)

Hermes does not read `~/.codex/agents/*.toml`. When `teamwork` runs in Hermes, it loads [`hermes-adapter.md`](skills/teamwork/references/hermes-adapter.md) and dispatches subagents with `delegate_task(tasks=[...], group=...)` plus the structured gate verdict `output_schema`.

If you use `advanced-delegation` in `model_map` mode, configure the 4-tier monotonic ladder (`fast` on Luna `low` -> `standard` on Luna `high` -> `deep` on Terra `medium` -> `strong` on Sol `high`, with `default: standard`) so routine execution stays cheap while `Challenger`, `Critic`, and `Success Auditor` scale cleanly with cross-model review (see [`hermes-adapter.md`](skills/teamwork/references/hermes-adapter.md) for the full snippet).

## Usage examples

In Codex, invoke with `$teamwork`:

```text
$teamwork Refactor our Express REST service to Fastify across routes/, preserve API contracts, and verify with the full integration test suite.
```

In Hermes Agent, invoke `/teamwork` or mention the `teamwork` skill:

```text
/teamwork Keep it focused: fix the race condition in session_cache.py and prove it with stress tests.
```

```text
/teamwork Review docs/rfc-auth-v2.md for security gaps, missing failure modes, and factual accuracy against src/auth/.
```

Phase 1 pauses for your approval of `.teamwork/REQUEST.md` before Phase 2 modifies any project files.

## Execution patterns

| Pattern | Best For | Decomposition | Active Gates |
| --- | --- | --- | --- |
| `distributed-coding` | **Default.** Multi-file features, refactors, migrations | Milestones + exclusive file ownership tracks | `Critic` + `Challenger` + `Auditor` per milestone + `Success Auditor` |
| `iterative-coding` | Tightly coupled bug fix or single-module tuning | None (single focused track) | `Challenger` + `Auditor` loop |
| `document-review` | RFCs, design docs, architecture critiques, papers | By review angle | Multi-angle `Critic` + `Challenger` counterexamples + `Auditor` fact check |
| `research-proof` | Open-ended algorithms, proofs, comparative experiments | Competitive strategy branches | `Challenger` falsifier + `.teamwork/PITFALLS.md` + `Auditor` oracle check |

## Roles and verification gates

| Role | Codex Type | Hermes Equivalent | Responsibility |
| --- | --- | --- | --- |
| **Sentinel** | Main session | Main session | Phase 1 scoping interview (`REQUEST.md`), final sign-off via `Success Auditor` |
| **Project Orchestrator** | Main session | Main session | Milestone planning (`PLAN.md`), exclusive file ownership, wave dispatch, `PROGRESS.md` logging |
| **Explorer** | `teamwork_explorer` | `delegate_task` (`option: fast`) | Read-only codebase reconnaissance, call-chain tracing, test discovery |
| **Worker** | `teamwork_worker` | `delegate_task` (`option: standard` or `deep`) | Scoped edits strictly inside assigned paths + unit tests + `.teamwork/scratch/<track>/` |
| **Critic** | `teamwork_critic` | `delegate_task` (`option: strong`) | Clean-context defect-first code/document review (`VERDICT` + `[P0]` to `[P3]`) |
| **Challenger** | `teamwork_challenger` | `delegate_task` (`option: deep`) | Adversarial stress-testing and reproducers inside `.teamwork/scratch/challenger/` |
| **Auditor / Success Auditor** | `teamwork_auditor` | `delegate_task` (`option: standard` / `strong`) | Empirical command verification, `verify_ownership.py` checks, Integrity Mode enforcement |

## Integrity modes

| Mode | Reuse Policy | Verification Bar |
| --- | --- | --- |
| `development` | Standard repo utilities and ecosystem libraries permitted | Default. Blocks fabricated outputs, skipped/weakened tests, and empty stubs |
| `demo` | Ecosystem libraries allowed unless excluded | Adds bans on copying core logic verbatim, delegating core logic to external tools, or reverse-engineering hidden tests |
| `benchmark` | Language standard library only (unless explicitly permitted) | Strictest. Independent from-scratch code, zero mocks on acceptance checks, real oracle output required |

## Helper scripts

- `skills/teamwork/scripts/init_workspace.py`: Scaffolds `.teamwork/` (`REQUEST.md`, `PLAN.md`, `PROGRESS.md`, `PITFALLS.md`, and per-role `scratch/` folders) and optionally adds `.teamwork/scratch/` to `.git/info/exclude`.
- `skills/teamwork/scripts/verify_ownership.py`: Verifies via `git status` (and optional `--base <ref>`) that every modified, staged, renamed, or untracked file belongs to the assigned `--owned` / `--manifest` globs or `.teamwork/`.

## How this compares to Antigravity `/teamwork`

1. **Inherited sandbox and approval policies:** In Codex, custom agent TOMLs inherit the parent session's `sandbox_mode`, `approval_policy`, provider, and MCP servers. In Hermes, `delegate_task` spawns isolated child sessions with the same workspace tools. Read-only discipline (`Explorer`, `Critic`) is enforced by role instructions and verified deterministically via `verify_ownership.py`.
2. **Single-session orchestration (v1):** Antigravity `/teamwork` includes cross-session *Self-Succession* for multi-day runs. This lightweight v1 package runs inside a single Codex or Hermes session while storing clean state in `.teamwork/` (`REQUEST.md`, `PLAN.md`, `PROGRESS.md`, `PITFALLS.md`).

## Development and tests

```bash
python3 -m unittest discover -s tests -v
```
