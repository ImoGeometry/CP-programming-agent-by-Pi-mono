---
name: contest-pi-agent
description: Use when solving competitive programming problems with this repo's PI-style runtime, or when editing its prompts and policy. Enforces one active idea, a mandatory correctness/complexity gate before coding, sample-first validation, and structured failure routing from samples back to patching, boundary review, or problem reinterpretation.
---

# Contest PI Agent

Use this skill when working on the competitive programming runtime in this repo.

It is especially relevant when:

- editing [agent/policy.py](../../../agent/policy.py)
- editing [agent/prompts.py](../../../agent/prompts.py)
- deciding what the LLM should output into runtime state
- routing sample failures to the right next step

Read [references/prompt_contracts.md](references/prompt_contracts.md) when changing prompt outputs.

Read [references/decision_routes.md](references/decision_routes.md) when changing policy or adding new actions.

## Core Intent

The runtime is not a one-shot solver. It is a loop that reduces uncertainty.

The skill should bias the agent toward:

- one active idea at a time
- explicit state updates
- strict JSON outputs for stateful LLM calls
- cheap validation before expensive exploration
- diagnosis before rewriting

## Hard Rules

1. Keep exactly one `active_idea`.
2. Do not write or patch code before producing `correctness_note` and `complexity_note`.
3. Do not reason about sample outputs before successful compilation.
4. When samples fail, do not jump straight to a new idea. First classify the failure.
5. If expected core behavior and actual behavior diverge early, prefer revisiting understanding or invariants over blind patching.
6. If samples pass, the long-term target is still to run boundary and complexity review before finalization.
7. After repeated ineffective patches, escalate to problem reinterpretation instead of continuing local edits forever.
8. Do not assume stress testing or brute-force oracles exist in the MVP.

## Phase Guidance

### `understand`

Produce:

- concise `problem_summary`
- normalized `constraints`
- structured `samples`

### `idea`

Produce:

- one `active_idea`
- one `correctness_note`

Do not branch into multiple candidate solutions.

### `audit`

Produce:

- `complexity_note`
- main risk note if complexity or correctness is fragile

This is the gate before implementation.

### `implement`

Produce:

- `implementation_plan`
- `risk_points`
- complete C++ code

Prefer patching over full rewrites when evidence says the failure is local.

### `validate`

Compile first, then run samples.

Record enough detail to support later diagnosis:

- which sample failed
- expected output
- actual output
- stderr if any

### `diagnose`

Route failures using evidence, not intuition alone.

The preferred routes are:

- patch implementation
- check boundaries
- revisit problem understanding
- check invariants
- later, trace core variables

### `finalize`

Summaries come last.

Do not finalize because the code merely looks reasonable. Finalize because the loop cleared the current validation gate.

## Decision Priorities

When choosing the next action, prefer the move that removes the highest uncertainty at the lowest cost.

Order of preference:

1. use existing evidence already in state
2. run the cheapest reliable validation step
3. patch locally if the bug looks local
4. revisit understanding only when evidence points above the implementation layer

## Output Discipline

All LLM calls that write into runtime state should return strict JSON matching [references/prompt_contracts.md](references/prompt_contracts.md).

Keep fields short, typed, and machine-usable.

Do not hide routing advice inside free-form prose.

## Missing Tool Guidance

If the runtime lacks a tool that the decision logic wants, keep the rule anyway and surface the missing capability explicitly in the result.

Examples:

- `trace_core_variables` missing
- `boundary_audit` missing
- `invariant_check` missing

The skill should preserve the correct reasoning path even before every tool exists.
