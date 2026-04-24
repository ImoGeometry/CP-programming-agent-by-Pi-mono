# Prompt Contracts

This file defines the structured outputs that future LLM prompts should target.

## `understand_problem`

```json
{
  "problem_summary": "one or two sentence summary",
  "constraints": ["constraint 1", "constraint 2"],
  "samples": [
    {
      "name": "Sample 1",
      "input_text": "sample input\n",
      "expected_output": "sample output\n"
    }
  ]
}
```

## `form_single_idea`

```json
{
  "active_idea": "the only active solution idea",
  "correctness_note": "core correctness reason"
}
```

## `check_correctness_and_complexity`

```json
{
  "complexity_note": "time complexity, space complexity, bottleneck, fit to constraints",
  "complexity_risk": "low | medium | high"
}
```

## `refute_idea`

```json
{
  "refutation_reason": "why the current idea subtree should stop patching",
  "carry_over_constraints": ["constraint for the next idea", "another carry-over requirement"],
  "next_idea_hint": "what the next idea should avoid or prioritize"
}
```

## `implement_or_patch_solution`

```json
{
  "implementation_plan": "short plan for data structures, main loop, edge handling",
  "risk_points": ["risk 1", "risk 2"],
  "code": "full C++17 program"
}
```

## `diagnose_failure`

Planned contract for later policy upgrades:

```json
{
  "failure_classification": "implementation_bug | boundary_issue | understanding_issue | invariant_issue | complexity_risk",
  "evidence": ["evidence 1", "evidence 2"],
  "next_action": "implement_or_patch_solution | boundary_audit | revisit_problem_understanding | invariant_check | trace_core_variables"
}
```

## `boundary_audit`

Planned contract:

```json
{
  "covered_boundaries": ["already handled case 1", "already handled case 2"],
  "uncertain_boundaries": ["unclear case 3"],
  "high_risk_boundaries": ["unhandled risky case 4"],
  "next_action": "finalize_answer | implement_or_patch_solution"
}
```

## `finalize_answer`

```json
{
  "final_answer": "one or two sentence summary"
}
```
