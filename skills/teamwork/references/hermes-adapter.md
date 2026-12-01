# Hermes Agent adapter

Load this reference when running Teamwork inside Hermes Agent. Core milestones, exclusive file ownership, integrity modes, and verification gates stay identical to `SKILL.md`. Only the subagent dispatch mechanism and script paths change.

## Tool mapping

| Teamwork concept | Codex CLI tool | Hermes Agent equivalent |
| --- | --- | --- |
| Spawn parallel tracks | Multiple `spawn_agent` calls + `wait_agent` | Single `delegate_task(tasks=[...])` call with one item per track |
| Synchronize one wave | `wait_agent` on the active wave IDs | Set identical `group` on sibling tasks (for example `"m1-workers"`, `"m1-gates"`) so all tasks return in one message |
| Inspect, steer, or stop | Native thread controls / `close_agent` | `delegate_task(action="list" \| "steer" \| "stop" \| "continue", subagent_id=...)` |
| Role definitions | `~/.codex/agents/teamwork-*.toml` | Embed the role contract from [`roles-and-gates.md`](roles-and-gates.md) directly inside each task's `goal` and `context` |
| Helper scripts | `python3 <skill-dir>/scripts/...` | `terminal` with `python3 "${HERMES_SKILL_DIR}/scripts/..."` (if `skills.template_vars` is off, substitute the `skill_dir` returned by `skill_view`) |

## Wave dispatch and fresh-context gates

- Give every entry in `delegate_task(tasks=[...])` a self-contained `goal` and `context` pointing to `.teamwork/REQUEST.md`, `.teamwork/PLAN.md`, `.teamwork/PITFALLS.md`, owned paths, and `.teamwork/scratch/<track>/`.
- Use `group` to barrier each wave cleanly before advancing. Do not mix dependent phases into one `tasks` array because `group` only batches result delivery and does not order execution.
- Dispatch `Critic`, `Challenger`, `Auditor`, and final `Success Auditor` as fresh `delegate_task` spawns. Never call `delegate_task(action="continue")` on an implementing worker to review or audit its own edits.

## Structured gate verdict schema

Pass this JSON Schema as `output_schema` on `Critic`, `Challenger`, `Auditor`, and `Success Auditor` tasks so Hermes validates the verdict shape at the tool boundary:

```json
{
  "type": "object",
  "required": ["verdict", "findings", "verification_commands"],
  "properties": {
    "verdict": {
      "type": "string",
      "enum": ["PASS", "REVISE", "BLOCKED"]
    },
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["severity", "title", "location", "details"],
        "properties": {
          "severity": {
            "type": "string",
            "enum": ["P0", "P1", "P2", "P3"]
          },
          "title": { "type": "string" },
          "location": { "type": "string" },
          "details": { "type": "string" }
        }
      }
    },
    "verification_commands": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["command", "exit_code", "summary"],
        "properties": {
          "command": { "type": "string" },
          "exit_code": { "type": "integer" },
          "summary": { "type": "string" }
        }
      }
    }
  }
}
```

## Model routing with `advanced-delegation`

When `delegate_task` exposes an `option` enum from `delegation.backend: model_map`, select each task's `option` name rather than embedding raw provider or model identifiers (if a named tier is absent, fall back cleanly to the closest cheapest or strongest route in your `option` enum):

- **Explorer:** pick the cheapest fast route (`fast`, e.g. `gpt-6-luna` at `low`).
- **Scoped Worker and per-milestone Auditor:** pick the standard execution route (`standard`, e.g. `gpt-6-luna` at `high`).
- **Complex Worker and Challenger:** pick the deeper integration route (`deep`, e.g. `gpt-6.1-terra` at `medium`).
- **Critic and final Success Auditor:** pick the strongest cross-model review route (`strong`, e.g. `gpt-6.1-sol` at `high`).

Recommended `~/.hermes/config.yaml` 4-tier monotonic ladder (ordered cheapest to strongest in `options`):

```yaml
delegation:
  backend: model_map
  backends:
    model_map:
      options:
        - name: fast
          description: Read-only repo recon, call-chain tracing, summaries, and formatting (Explorer).
          provider: openai-codex
          model: gpt-6-luna
          reasoning_effort: low
        - name: standard
          description: Scoped single-module implementation, unit tests, and routine empirical checks (Worker, Auditor).
          provider: openai-codex
          model: gpt-6-luna
          reasoning_effort: high
        - name: deep
          description: Multi-file edits, UI/docs integration, and adversarial stress testing (complex Worker, Challenger).
          provider: openai-codex
          model: gpt-6.1-terra
          reasoning_effort: medium
        - name: strong
          description: Complex debugging, architecture decisions, cross-model code review, and final verification (Critic, Success Auditor).
          provider: openai-codex
          model: gpt-6.1-sol
          reasoning_effort: high
      default: standard
```
