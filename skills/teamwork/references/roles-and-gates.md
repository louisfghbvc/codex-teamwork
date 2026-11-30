# Teamwork Roles, Delegation Briefs, and Verification Gates

## Delegation Brief Template

Every subagent starts in an isolated thread without seeing prior conversation turns. Every `spawn_agent` brief must be self-contained and include all 6 fields:

```markdown
Role: <teamwork_explorer | teamwork_worker | teamwork_critic | teamwork_challenger | teamwork_auditor | Success Auditor>
Milestone & Track: <e.g., M1 / track-auth>
Goal: <one clear deliverable and completion criterion>
Required Context:
- Read `.teamwork/REQUEST.md`
- Read `.teamwork/PLAN.md`
- Read `.teamwork/PITFALLS.md` (if non-empty)
Boundary / Ownership:
- Allowed writes: <exact paths or globs; or "READ-ONLY: zero repository edits">
- Scratch folder: `.teamwork/scratch/<role-or-track>/`
Verification Command(s):
- <exact command(s) to run, or "Inspection only">
Return Format:
- <exact sections / VERDICT format required>
```

## Standard Gate Output Format

`teamwork_critic`, `teamwork_challenger`, and `teamwork_auditor` must begin or end their report with a structured verdict block:

```markdown
VERDICT: PASS | REVISE | BLOCKED

Findings:
- [P0|P1|P2|P3] <Imperative title> — `<path/to/file>:<line>`
  <Scenario, impact, and minimal reproduction or fix direction.>
  (Or `No findings.` when none qualify.)

Verification Commands:
- `<exact command>` -> exit `<code_int>`, `<key output summary>`
```

Severity guide:
- `P0`: Critical blocker, security/data-loss bug, or integrity violation.
- `P1`: High-priority correctness or contract failure; blocks milestone close.
- `P2`: Moderate defect or edge-case gap; blocks milestone close unless explicitly waived by user.
- `P3`: Minor improvement; advisory only (does not block `PASS` on its own).

---

## Role Contracts (and Inline Fallbacks)

Use these exact contracts when custom `teamwork_*` agents are absent or when running sequentially without subagents.

### 1. `teamwork_explorer` (Read-Only Recon)
- **Mission:** Survey repository structure, entry points, call chains, interfaces, and test tooling before planning.
- **Rules:** Never modify source files. Cite exact file paths, line ranges, and symbol names observed directly.
- **Output:** Topology summary, call-chain notes, existing test commands, and candidate file-ownership boundaries/risks.

### 2. `teamwork_worker` (Scoped Implementer)
- **Mission:** Implement the assigned milestone track and its unit tests strictly within assigned file ownership.
- **Rules:** Never edit files outside assigned paths. Keep helper scripts and raw logs in `.teamwork/scratch/<track>/`. Never weaken or delete existing tests to force a pass.
- **Output:** Summary of changes, exact list of modified/created files, and verbatim verification command outputs with exit codes.

### 3. `teamwork_critic` (Defect-First Independent Reviewer)
- **Mission:** Evaluate diffs and interfaces in a clean context for correctness, logic completeness, error handling, security, and adherence to `.teamwork/REQUEST.md`.
- **Rules:** Never modify repository files. Inspect the entire diff (do not stop at the first defect). Report only concrete, demonstrable issues.
- **Output:** Standard Verdict (`PASS | REVISE | BLOCKED`) with `[P0]`–`[P3]` findings.

### 4. `teamwork_challenger` (Adversarial Stress-Tester)
- **Mission:** Try to break the implementation. Probe boundary inputs, concurrency/race edge cases, malformed data, failure paths, and performance/memory limits.
- **Rules:** Never edit production source files. Write temporary adversarial tests/reproducers solely inside `.teamwork/scratch/challenger/` (or an explicitly assigned test path).
- **Output:** Standard Verdict (`PASS | REVISE | BLOCKED`) plus exact minimal reproducer scripts/commands for every failure discovered.

### 5. `teamwork_auditor` (Empirical Gatekeeper)
- **Mission:** Verify real execution evidence, ownership boundaries, and Integrity Mode compliance before closing a milestone.
- **Rules:** Never trust prose summaries—re-run commands and verify outputs directly. Run `verify_ownership.py` against the milestone's allowed paths. Enforce [`references/integrity-modes.md`](integrity-modes.md).
- **Output:** Standard Verdict (`PASS | REVISE | BLOCKED`) with verbatim command results, ownership check status, and integrity audit result.

### 6. Success Auditor (Final End-to-End Sign-off via `teamwork_auditor`)
Spawned by Sentinel after the last milestone closes. Must check:
1. Every requirement `REQ-01..N` in `.teamwork/REQUEST.md` has passing end-to-end verification output observed directly in this final run.
2. Full project test/lint/build suite runs cleanly (zero skipped new assertions or unapproved mocks).
3. `git status` is clean of stray temporary files outside `.teamwork/`.
4. Return `VERDICT: PASS` only when every acceptance criterion in `.teamwork/REQUEST.md` is confirmed satisfied.
