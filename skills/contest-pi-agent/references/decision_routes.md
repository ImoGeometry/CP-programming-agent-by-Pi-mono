# Decision Routes

Use this table when upgrading policy or adding LLM-based action selection.

| Signal in state | Preferred interpretation | Next action |
| --- | --- | --- |
| `problem_summary` missing | understanding incomplete | `understand_problem` |
| `active_idea` missing | no committed approach yet | `form_single_idea` |
| `complexity_note` missing | idea not cleared for coding | `check_correctness_and_complexity` |
| compile failed | implementation-level failure | `implement_or_patch_solution` |
| sample failed, no diagnosis yet | evidence insufficient | `diagnose_failure` once it exists |
| sample failed, classified as `implementation_bug` | local logic likely wrong | `implement_or_patch_solution` |
| sample failed, classified as `boundary_issue` | main idea may be okay | `boundary_audit` |
| sample failed, classified as `understanding_issue` | idea may be invalid or misread | `revisit_problem_understanding` |
| sample failed, classified as `invariant_issue` | state meaning or update rule unstable | `invariant_check` |
| samples passed, boundary audit missing | validation still incomplete | `boundary_audit` |
| samples passed, boundary audit clear | current gate cleared | `finalize_answer` |

## Extra Routing Rules

- Prefer patching over rewriting if the failure is local and recent evidence is specific.
- Prefer reinterpreting the problem over patching if multiple patches fail without changing the failure pattern.
- If a later `trace_core_variables` tool is added, use it before escalating from implementation to understanding when the failure source is unclear.
- Do not let `finalize_answer` depend only on confidence. It should depend on cleared validation gates.
