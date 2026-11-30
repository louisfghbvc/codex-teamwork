# Teamwork Patterns

Orchestration steps in `SKILL.md` are decoupled from the selected **Pattern**. Pick one pattern during Phase 1 based on task structure and user signals, record it in `.teamwork/REQUEST.md`, and apply its role mix and gate bar throughout Phase 2.

## Selection Matrix

| Pattern | Trigger / Best For | Task Decomposition | Active Roles | Gate Pass Bar |
| --- | --- | --- | --- | --- |
| `distributed-coding` | **Default.** Multi-file features, migrations, refactors, systems engineering | Multi-milestone; parallel non-overlapping tracks | `explorer`, `worker` (1..N), `critic`, `challenger`, `auditor` | Exclusive ownership clean + `Critic`, `Challenger`, `Auditor` all `PASS` per milestone + `Success Auditor` `PASS` |
| `iterative-coding` | Tightly coupled bug fix, optimization, or single-module change ("keep it small", "keep it focused") | **None.** Single milestone, single track | `explorer` (optional), `worker` (1), `challenger`, `auditor` (`critic` optional) | Tight implement → break → fix loop; `Challenger` + `Auditor` `PASS` |
| `document-review` | Critiquing RFCs, design docs, papers, specs, or architecture proposals | Split by review angle (correctness, ops/security, clarity/consistency) | `explorer` (read-only evidence gatherers), `critic` (multi-angle), `challenger` (counterexamples), `auditor` (citation/claim check) | Every claim traced to file/line or source; `Critic` + `Challenger` + `Auditor` synthesized into final review |
| `research-proof` | Open-ended algorithms, formal proofs, conjecture search, comparative benchmarks | Competitive strategy branches + dependency subproblems | `explorer`, `worker` (candidate branches), `challenger` (falsifier), `auditor` (oracle/verifier) | Refuted branches recorded with objections in `PITFALLS.md`; surviving solution passes `Challenger` falsification + `Auditor` ground-truth check |

## Pattern Rules

### `distributed-coding`
- Divide each milestone into tracks with **strictly disjoint file ownership**.
- If two tracks share a new contract/interface, sequence interface creation in Milestone 1 before fanning out consumers in Milestone 2.
- Run `verify_ownership.py` after every worker wave before invoking verification gates.

### `iterative-coding`
- Keep changes contained to the single problem domain; avoid speculative refactors or extra milestones.
- Emphasize `Challenger` stress testing against the exact failure mode or performance bottleneck before closing.

### `document-review`
- Treat all target documents as read-only unless the user explicitly requested edits.
- Write individual review angles and counterexamples under `.teamwork/scratch/<role>/`, then synthesize one unified deliverable.
- `Auditor` verifies that every cited symbol, path, line number, and benchmark claim actually exists.

### `research-proof`
- Generate 2–4 distinct candidate approaches in parallel (`worker` tracks) using separate scratch folders (`.teamwork/scratch/candidate-a/`, etc.).
- Pair candidates with `Challenger` acting as a ruthless falsifier seeking counterexamples, complexity blowups, or invalid assumptions.
- Preserve rejected routes and their exact failure reasons in `.teamwork/PITFALLS.md` so later rounds synthesize stronger candidates without repeating dead ends.
