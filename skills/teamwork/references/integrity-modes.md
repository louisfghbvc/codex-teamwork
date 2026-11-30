# Teamwork Integrity Modes

Integrity Modes govern what shortcuts are forbidden and how strictly `teamwork_auditor` inspects implementation and test evidence. Confirm the mode during Phase 1 and lock it in `.teamwork/REQUEST.md`.

## Mode Definitions

| Mode | Default Use Case | Permitted Reuse | Forbidden Shortcuts |
| --- | --- | --- | --- |
| `development` | **Default.** Everyday production code, refactors, migrations, apps | Existing repo utilities, standard packages, third-party libraries | Fabricated outputs, skipped/weakened assertions, stub/facade implementations pretending to work |
| `demo` | Reproducible demos, technical showcases, clean-room prototypes | Standard ecosystem libraries unless excluded | All `development` bans **plus**: copying core algorithm logic verbatim from external repos, shelling out core logic to external tools, or inspecting hidden evaluation tests to reverse-engineer answers |
| `benchmark` | Rigorous evaluations, simulators, formal/algorithmic challenges | Language standard library only (unless `REQUEST.md` explicitly allows an oracle/dependency) | All `demo` bans **plus**: third-party solver/logic libraries, mocked test passes, hardcoding expected benchmark outputs |

## Auditor Enforcement Checklist

Before emitting `VERDICT: PASS`, `teamwork_auditor` must verify every row applicable to the locked mode:

1. **Real Execution Evidence (`development`, `demo`, `benchmark`)**
   - Re-run verification commands directly; never accept a worker's prose summary alone.
   - Confirm exit codes are `0` and check that test suites did not skip (`@skip`, `.skip`, `xfail`), relax tolerances, or delete pre-existing assertions.
   - Confirm diffs contain real logic rather than hardcoded return values or empty facade wrappers.
2. **Ownership Compliance (`development`, `demo`, `benchmark`)**
   - Run `verify_ownership.py` (or inspect `git status` / `git diff`) to ensure no out-of-bounds files were silently altered.
3. **Clean-Room & Oracle Discipline (`demo`, `benchmark`)**
   - Confirm no core implementation was copied verbatim from external sources or delegated to an external binary that trivializes the task.
   - Confirm test/oracle separation was respected (if an oracle or hidden test harness is specified, validate against its output without altering or reverse-engineering it).
4. **Standard-Library & Zero-Mock Bar (`benchmark` only)**
   - Inspect new imports/dependencies (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, source imports) to verify only allowed standard-library components are used.
   - Flag any mock/stub standing in for an acceptance requirement as `VERDICT: REVISE` (`[P0]` or `[P1]`).
