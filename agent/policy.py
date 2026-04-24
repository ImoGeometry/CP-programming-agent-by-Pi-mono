from __future__ import annotations

from agent.actions import Action, ActionType
from agent.state import ProblemState


class SkillAwarePolicy:
    def _should_force_refute(self, state: ProblemState) -> tuple[bool, str, str]:
        patch_count = state.implementation_branch_count(["patch_attempt"])
        boundary_patch_rounds = state.validation_branch_count(["boundary_audit"])
        total_branch_count = state.implementation_branch_count() + state.validation_branch_count()

        if patch_count >= state.max_patch_attempts_per_idea:
            return True, "patch_limit", "当前思路下的 patch 次数已经达到硬上限。"
        if (
            state.boundary_audit_result.get("next_action") == "implement_or_patch_solution"
            and boundary_patch_rounds >= state.max_boundary_patch_rounds_per_idea
        ):
            return True, "boundary_limit", "边界审计多次要求继续 patch，说明应该把反馈抬升到思路层。"
        if total_branch_count >= state.max_total_branch_attempts_per_idea:
            return True, "branch_budget_limit", "当前思路子树分支过多，继续局部修补的收益过低。"
        return False, "", ""

    def choose(self, state: ProblemState) -> Action:
        if state.final_answer is not None:
            return Action(ActionType.FINALIZE_ANSWER, "Final answer already prepared.")

        if not state.problem_summary:
            return Action(ActionType.UNDERSTAND_PROBLEM, "Need a structured understanding of the problem.")

        if not state.active_idea_node_id:
            return Action(ActionType.FORM_SINGLE_IDEA, "Need one active idea before implementation.")

        should_refute, trigger, hint = self._should_force_refute(state)
        if should_refute:
            return Action(
                ActionType.REFUTE_IDEA,
                "Hard constraint says the current idea subtree should stop looping and return feedback to the idea layer.",
                {"trigger": trigger, "hint": hint, "tree_parent": state.active_validation_node_id or state.active_idea_node_id},
            )

        if not state.complexity_note:
            return Action(
                ActionType.CHECK_CORRECTNESS_AND_COMPLEXITY,
                "Need correctness and complexity checks before coding.",
            )

        if not state.active_implementation_node_id:
            return Action(
                ActionType.IMPLEMENT_OR_PATCH_SOLUTION,
                "Need a trunk implementation node under the current idea.",
            )

        if state.compile_result and not state.compile_result.get("success"):
            return Action(
                ActionType.IMPLEMENT_OR_PATCH_SOLUTION,
                "Compilation branch failed; patch within the current implementation subtree before compiling again.",
                {"decision_source": "skill_route", "tree_parent": state.active_implementation_node_id},
            )

        if not state.compile_result:
            return Action(
                ActionType.COMPILE_SOLUTION,
                "Need a compile branch under the current implementation node.",
                {"decision_source": "tree_route", "tree_parent": state.active_implementation_node_id},
            )

        if not state.active_validation_node_id or not state.sample_result:
            return Action(
                ActionType.RUN_SAMPLES,
                "Need a validation trunk node and a sample-run branch.",
                {"decision_source": "tree_route", "tree_parent": state.active_implementation_node_id},
            )

        if state.sample_result.get("all_passed"):
            if not state.boundary_audit_result:
                return Action(
                    ActionType.BOUNDARY_AUDIT,
                    "Samples passed; attach a boundary-audit branch under the validation node before finalizing.",
                    {"decision_source": "skill_route", "tree_parent": state.active_validation_node_id},
                )

            if state.boundary_audit_result.get("next_action") == "implement_or_patch_solution":
                should_refute, trigger, hint = self._should_force_refute(state)
                if should_refute:
                    return Action(
                        ActionType.REFUTE_IDEA,
                        "Boundary branch has pushed this subtree far enough; escalate feedback back to the idea layer.",
                        {
                            "trigger": trigger,
                            "hint": hint,
                            "tree_parent": state.active_validation_node_id,
                        },
                    )
                return Action(
                    ActionType.IMPLEMENT_OR_PATCH_SOLUTION,
                    "Boundary branch found high-risk cases; patch the current implementation node.",
                    {
                        "decision_source": "llm_audit",
                        "audit_summary": state.boundary_audit_result.get("audit_summary", ""),
                        "tree_parent": state.active_implementation_node_id,
                    },
                )

            return Action(
                ActionType.FINALIZE_ANSWER,
                "Validation trunk and its branches are clear enough to finalize.",
                {"decision_source": "skill_route", "tree_parent": state.active_validation_node_id},
            )

        if not state.failure_classification:
            return Action(
                ActionType.DIAGNOSE_FAILURE,
                "Samples failed; attach a diagnosis branch before choosing the next subtree action.",
                {"decision_source": "skill_route", "tree_parent": state.active_validation_node_id},
            )

        if state.next_action_hint == "boundary_audit":
            return Action(
                ActionType.BOUNDARY_AUDIT,
                "Diagnosis branch suggests a boundary branch.",
                {"decision_source": "llm_diagnosis", "tree_parent": state.active_validation_node_id},
            )

        if state.failure_classification in {"understanding_issue", "complexity_risk"}:
            return Action(
                ActionType.REFUTE_IDEA,
                "Diagnosis says the problem is above the implementation layer; refute the current idea and carry feedback upward.",
                {
                    "trigger": state.failure_classification,
                    "hint": state.failure_diagnosis or "下一条思路应直接规避当前高层问题。",
                    "tree_parent": state.active_validation_node_id,
                },
            )

        if state.next_action_hint in {
            "revisit_problem_understanding",
            "invariant_check",
            "trace_core_variables",
        }:
            should_refute, trigger, hint = self._should_force_refute(state)
            if should_refute or state.next_action_hint == "revisit_problem_understanding":
                return Action(
                    ActionType.REFUTE_IDEA,
                    "Diagnosis points above the current implementation subtree, so the idea layer should absorb the feedback.",
                    {
                        "trigger": trigger or state.next_action_hint,
                        "hint": state.failure_diagnosis or hint or "下一条思路应响应新的高层反馈。",
                        "tree_parent": state.active_validation_node_id,
                    },
                )
            return Action(
                ActionType.IMPLEMENT_OR_PATCH_SOLUTION,
                "Diagnosis points to a missing branch capability; keep the trunk idea but patch the implementation subtree for now.",
                {
                    "decision_source": "llm_diagnosis",
                    "missing_capability": state.next_action_hint,
                    "tree_parent": state.active_implementation_node_id,
                },
            )

        return Action(
            ActionType.IMPLEMENT_OR_PATCH_SOLUTION,
            "Diagnosis keeps the current trunk idea and routes back into the implementation subtree.",
            {
                "decision_source": "llm_diagnosis" if state.failure_classification else "skill_route",
                "failure_classification": state.failure_classification,
                "tree_parent": state.active_implementation_node_id,
            },
        )
