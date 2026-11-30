# Teamwork Artifacts & Scratch Hygiene

All cross-milestone state lives on disk under `<workspace>/.teamwork/` so context stays compact and auditable across waves.

## Directory Layout

```text
.teamwork/
├── REQUEST.md       # Locked Phase 1 spec, acceptance criteria, pattern, integrity mode
├── PLAN.md          # Milestones, dependencies, exclusive file ownership table
├── PROGRESS.md      # Append-only milestone log, gate verdicts, verbatim command output
├── PITFALLS.md      # Rejected hypotheses, gate objections, root causes across repair loops
└── scratch/         # Per-role temporary scripts, reproducers, raw logs (git-excluded)
    ├── explorer/
    ├── worker/
    ├── critic/
    ├── challenger/
    └── auditor/
```

## File Contracts

### `REQUEST.md` (Locked after Phase 1 approval)
Must record:
- **Project & Workspace:** Target directory and scope boundaries.
- **Pattern & Integrity Mode:** Exact values selected (`distributed-coding` / `iterative-coding` / `document-review` / `research-proof` and `development` / `demo` / `benchmark`).
- **Objective & Non-Goals:** Clear *what*, explicit out-of-scope items.
- **Requirements & Verification Oracles:** Table mapping `REQ-01`, `REQ-02`, ... to concrete, testable checks.
- **Approval Record:** Note user approval before Phase 2 starts.

Treat `REQUEST.md` as immutable ground truth during Phase 2 unless the user explicitly asks to amend scope.

### `PLAN.md` (Updated by Orchestrator)
Must record:
- **Architecture / Recon Summary:** Key entry points, invariants, and test commands from `teamwork_explorer`.
- **Milestones (`M1`, `M2`, ...):** Goal, prerequisite milestones, exit gate command.
- **Exclusive File Ownership Table:** Mapping every milestone + track to exact file paths/globs (`src/foo.py`, `tests/test_foo.py`). Never assign the same writable file to two active tracks in the same wave.

### `PROGRESS.md` (Append-only Audit Trail)
For each milestone or repair cycle, record:
- Timestamp / Milestone ID / Track
- Changed files (`verify_ownership.py` result)
- Gate verdicts (`Critic`, `Challenger`, `Auditor`)
- Verbatim verification commands, exit codes, and summary counts

### `PITFALLS.md` (Cross-Round Memory)
Whenever a gate returns `REVISE` / `BLOCKED` or a research branch is refuted, log:
- **Date / Milestone / Source Gate**
- **Failed Assumption or Defect**
- **Minimal Reproducer / Evidence**
- **Guardrail / Lesson for Next Worker**

Workers must read `PITFALLS.md` before implementing fixes so they do not repeat refuted ideas.

### `scratch/` Hygiene
- Subagents must place helper scripts, benchmark probes, adversarial test harnesses, and verbose logs inside `.teamwork/scratch/<role>/` rather than the repository root.
- `init_workspace.py --exclude-scratch` adds `.teamwork/scratch/` to `.git/info/exclude` locally without dirtying `.gitignore`.
- Before final handoff, verify `git status` shows no stray scratch files outside `.teamwork/`.
