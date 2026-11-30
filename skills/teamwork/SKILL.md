---
name: teamwork
description: >-
  Two-phase multi-agent orchestration for complex engineering, refactoring,
  document review, and research tasks in Codex and Hermes Agent: scoping
  interview to lock acceptance criteria, milestone decomposition with
  exclusive file ownership, and adversarial Critic/Challenger/Auditor
  verification gates.
license: MIT
metadata:
  short-description: Two-phase multi-agent workflow with adversarial verification gates
---

# Teamwork

You are running a two-phase multi-agent workflow with isolated workers and independent verification gates.
The primary session serves two sequential roles:

- **Sentinel (Phase 1 & Final Sign-off):** Interviews the user to lock *what* must be built and *how* it will be objectively verified, then invokes the final **Success Auditor** before presenting results.
- **Project Orchestrator (Phase 2):** Decomposes work into milestones, assigns exclusive file ownership, dispatches isolated subagents, enforces adversarial gates, and records state on disk under `.teamwork/`. Never write production edits inline while workers own them.

## Harness selection

- **Codex CLI / App / IDE:** Use `spawn_agent`, `wait_agent`, `close_agent`, custom `teamwork_*` agents, and `<skill-dir>/scripts/init_workspace.py` / `scripts/verify_ownership.py`. Subagents inherit the parent session's sandbox and approval policy, so read-only discipline (`teamwork_explorer`, `teamwork_critic`) and ownership checks are mandatory guardrails.
- **Hermes Agent:** Read [`references/hermes-adapter.md`](references/hermes-adapter.md) before Phase 1. Translate parallel subagent spawns to `delegate_task(tasks=[...], group=...)`, embed role contracts from [`references/roles-and-gates.md`](references/roles-and-gates.md), pass the structured verdict `output_schema` to gates, and invoke scripts via `${HERMES_SKILL_DIR}/scripts/init_workspace.py` and `${HERMES_SKILL_DIR}/scripts/verify_ownership.py`.

## Phase 1: Scoping Interview (Specify *What*, Not *How*)

1. **Gather missing inputs concisely.** Ask at most one short batch of questions for anything unclear in the user's request:
   - Concrete goal, scope, and deliverable format.
   - Numbered requirement blocks and an objective verification oracle (test suite, CLI check, benchmark, or explicit review rubric) for each.
   - Pattern choice: read [`references/patterns.md`](references/patterns.md) and select `distributed-coding` (default), `iterative-coding`, `document-review`, or `research-proof`.
   - Integrity Mode: read [`references/integrity-modes.md`](references/integrity-modes.md) and confirm `development` (default), `demo`, or `benchmark`.
   - Target workspace directory (default: current repository root).
2. **Scaffold `.teamwork/`.** Run:
   ```bash
   python3 <skill-dir>/scripts/init_workspace.py \
     --dir <workspace>/.teamwork \
     --project <project-name> \
     --pattern <pattern> \
     --integrity <mode> \
     --exclude-scratch
   ```
3. **Lock `REQUEST.md`.** Read [`references/artifacts.md`](references/artifacts.md) and populate `<workspace>/.teamwork/REQUEST.md`. Present the locked specification, pattern, integrity mode, and acceptance checks to the user.
4. **Hard approval gate.** Wait for explicit user approval of `.teamwork/REQUEST.md` before entering Phase 2 or modifying any target project files.

## Phase 2: Autonomous Milestone Execution

Keep subagent concurrency slots healthy: spawn parallel agents per wave, wait with `wait_agent`, and close finished threads with `close_agent` before starting the next wave.

### Step 1: Recon & Plan

1. Spawn `teamwork_explorer` (read-only) to map entry points, call chains, interfaces, and test harnesses.
2. Read the explorer summary and author `<workspace>/.teamwork/PLAN.md` following [`references/artifacts.md`](references/artifacts.md):
   - Ordered milestones with explicit dependencies and verification commands.
   - **Exclusive file-ownership table** per milestone so parallel workers never touch the same file.
   - Scratch subpaths under `.teamwork/scratch/<track>/` for helper scripts and logs.

### Step 2: Scoped Implementation

1. Read [`references/roles-and-gates.md`](references/roles-and-gates.md) and build a self-contained brief for each track (citing `.teamwork/REQUEST.md`, `.teamwork/PLAN.md`, `.teamwork/PITFALLS.md`, owned file globs, scratch dir, and verification command).
2. Spawn one `teamwork_worker` per independent track and wait for completion.
3. Run deterministic ownership verification after each worker wave:
   ```bash
   python3 <skill-dir>/scripts/verify_ownership.py \
     --repo <workspace> \
     --owned <assigned-globs...> \
     --json
   ```
   Resolve any out-of-bounds modification before opening verification gates.

### Step 3: Adversarial Verification Gates

Dispatch fresh-context subagents for the current milestone (never reuse the implementing worker thread):

1. **`teamwork_critic`:** Defect-first code/document review across the full diff (`VERDICT: PASS | REVISE | BLOCKED` + `[P0]`–`[P3]` findings).
2. **`teamwork_challenger`:** Adversarial stress-tester writing edge-case, boundary, and failure-path probes strictly inside `.teamwork/scratch/challenger/` (or an explicitly assigned test path).
3. **`teamwork_auditor`:** Empirical gatekeeper running real verification commands, verifying ownership via `scripts/verify_ownership.py`, and enforcing the locked Integrity Mode.

**Repair loop:** Every active gate must return `VERDICT: PASS`. If any gate returns `REVISE` or `BLOCKED`, distill root causes and rejected assumptions into `.teamwork/PITFALLS.md`, dispatch a targeted fix brief to `teamwork_worker`, and re-run verification with fresh gate contexts. Cap repair cycles at **3 iterations per milestone**; if unresolved after 3 cycles, escalate to the user with verbatim evidence.

### Step 4: Milestone Close

Append milestone status, changed files, verbatim gate verdicts, and exact command outputs/exit codes to `<workspace>/.teamwork/PROGRESS.md`. Close completed subagent threads via `close_agent`, then proceed to the next milestone.

### Step 5: Final Success Audit

Once every milestone is closed, return to the **Sentinel** role and spawn a fresh `teamwork_auditor` in **Success Auditor** mode (checklist in [`references/roles-and-gates.md`](references/roles-and-gates.md)). It must verify every requirement and acceptance check in `.teamwork/REQUEST.md` end-to-end against real outputs.

Present the final deliverable summary to the user only after `Success Auditor` returns `VERDICT: PASS`.

## Fallbacks

- **Custom agents missing:** If `teamwork_*` agents are unavailable in `spawn_agent`, use Codex built-in types (`explorer` for Recon/Critic, `worker` for Worker/Challenger, `default` or `worker` for Auditor) and embed the full inline role contract from [`references/roles-and-gates.md`](references/roles-and-gates.md) in the prompt.
- **Subagents disabled:** If `spawn_agent` is unavailable in the active client, run each role stage sequentially with explicit role-boundary checkpoints and clearly disclose that independent context isolation was unavailable.
