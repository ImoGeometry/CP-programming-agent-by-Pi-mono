from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from agent.actions import Action, ActionType
from agent.prompts import (
    boundary_audit_prompt,
    complexity_prompt,
    diagnose_failure_prompt,
    finalize_prompt,
    idea_prompt,
    implementation_prompt,
    problem_text_prompt,
    refute_prompt,
)
from agent.state import ProblemState, SampleCase
from tools.compiler import compile_cpp
from tools.files import read_text, write_text
from tools.llm_client import LLMClient
from tools.runner import run_binary


def _extract_section(lines: List[str], header: str) -> List[str]:
    collected: List[str] = []
    capture = False
    for line in lines:
        if line.startswith("## "):
            capture = line.strip() == header
            continue
        if capture:
            if line.startswith("- "):
                collected.append(line[2:].strip())
            elif line.strip():
                collected.append(line.strip())
    return collected


class ActionExecutor:
    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self.llm_client = llm_client

    def run(self, state: ProblemState, action: Action) -> Dict[str, object]:
        handlers = {
            ActionType.UNDERSTAND_PROBLEM: self._understand_problem,
            ActionType.FORM_SINGLE_IDEA: self._form_single_idea,
            ActionType.REFUTE_IDEA: self._refute_idea,
            ActionType.CHECK_CORRECTNESS_AND_COMPLEXITY: self._check_complexity,
            ActionType.IMPLEMENT_OR_PATCH_SOLUTION: self._implement_or_patch,
            ActionType.COMPILE_SOLUTION: self._compile_solution,
            ActionType.RUN_SAMPLES: self._run_samples,
            ActionType.DIAGNOSE_FAILURE: self._diagnose_failure,
            ActionType.BOUNDARY_AUDIT: self._boundary_audit,
            ActionType.FINALIZE_ANSWER: self._finalize_answer,
        }
        return handlers[action.type](state, action)

    def _understand_problem(self, state: ProblemState, action: Action) -> Dict[str, object]:
        text = read_text(state.problem_path)
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是严谨的竞赛题结构化解析器，只能输出合法 JSON。",
                user_prompt=problem_text_prompt(text),
            )
            state.problem_summary = str(parsed["problem_summary"]).strip()
            state.constraints = [str(item).strip() for item in parsed.get("constraints", [])]
            state.samples = [
                SampleCase(
                    name=str(item["name"]).strip(),
                    input_text=str(item["input_text"]),
                    expected_output=str(item["expected_output"]),
                )
                for item in parsed.get("samples", [])
            ]
            result = {
                "summary": state.problem_summary,
                "constraints": state.constraints,
                "sample_count": len(state.samples),
                "source": "llm",
            }
            state.update_node_data(
                state.root_node_id,
                {
                    "problem_summary": state.problem_summary,
                    "constraints": list(state.constraints),
                    "sample_count": len(state.samples),
                },
            )
            return result

        lines = text.splitlines()
        summary_lines = _extract_section(lines, "## Summary")
        constraint_lines = _extract_section(lines, "## Constraints")
        state.problem_summary = " ".join(summary_lines).strip()
        state.constraints = constraint_lines
        state.samples = self._parse_samples(lines)
        result = {
            "summary": state.problem_summary,
            "constraints": state.constraints,
            "sample_count": len(state.samples),
            "source": "local_parser",
        }
        state.update_node_data(
            state.root_node_id,
            {
                "problem_summary": state.problem_summary,
                "constraints": list(state.constraints),
                "sample_count": len(state.samples),
            },
        )
        return result

    def _parse_samples(self, lines: List[str]) -> List[SampleCase]:
        samples: List[SampleCase] = []
        current_name = ""
        current_input: List[str] = []
        current_output: List[str] = []
        mode = ""

        for raw_line in lines:
            line = raw_line.rstrip("\n")
            if line.startswith("### Sample"):
                if current_name:
                    samples.append(
                        SampleCase(
                            name=current_name,
                            input_text="\n".join(current_input).strip() + "\n",
                            expected_output="\n".join(current_output).strip() + "\n",
                        )
                    )
                current_name = line.strip("# ").strip()
                current_input = []
                current_output = []
                mode = ""
                continue
            if line.strip() == "Input:":
                mode = "input"
                continue
            if line.strip() == "Output:":
                mode = "output"
                continue
            if line.startswith("```"):
                continue
            if mode == "input" and line.strip():
                current_input.append(line)
            elif mode == "output" and line.strip():
                current_output.append(line)

        if current_name:
            samples.append(
                SampleCase(
                    name=current_name,
                    input_text="\n".join(current_input).strip() + "\n",
                    expected_output="\n".join(current_output).strip() + "\n",
                )
            )
        return samples

    def _form_single_idea(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是竞赛题解法设计器，只输出合法 JSON，并且只保留一个主思路。",
                user_prompt=idea_prompt(state),
            )
            state.active_idea = str(parsed["active_idea"]).strip()
            state.correctness_note = str(parsed["correctness_note"]).strip()
            result = {
                "active_idea": state.active_idea,
                "correctness_note": state.correctness_note,
                "source": "llm",
            }
            idea_node = state.add_trunk_node(
                node_type="idea",
                title=f"idea_v{state.count_nodes('idea', category='trunk') + 1}",
                parent_id=state.active_refutation_node_id or state.root_node_id,
                data={
                    "active_idea": state.active_idea,
                    "correctness_note": state.correctness_note,
                    "inherited_feedback": list(state.idea_feedback_log[-6:]),
                    "from_refutation": state.latest_refutation_summary,
                },
            )
            return {**result, "tree_node_id": idea_node.node_id}

        state.active_idea = (
            "Use a hash set to store all numbers, then scan the array and count how many values "
            "have a corresponding complement equal to target - value."
        )
        state.correctness_note = (
            "The answer only depends on whether each value's complement exists in the array. "
            "A hash set supports constant-time membership checks."
        )
        idea_node = state.add_trunk_node(
            node_type="idea",
            title=f"idea_v{state.count_nodes('idea', category='trunk') + 1}",
            parent_id=state.active_refutation_node_id or state.root_node_id,
            data={
                "active_idea": state.active_idea,
                "correctness_note": state.correctness_note,
                "inherited_feedback": list(state.idea_feedback_log[-6:]),
                "from_refutation": state.latest_refutation_summary,
            },
        )
        return {
            "active_idea": state.active_idea,
            "correctness_note": state.correctness_note,
            "source": "fallback",
            "tree_node_id": idea_node.node_id,
        }

    def _check_complexity(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是竞赛复杂度审计器，只输出合法 JSON。",
                user_prompt=complexity_prompt(state),
            )
            state.complexity_note = str(parsed["complexity_note"]).strip()
            state.complexity_risk = str(parsed.get("complexity_risk", "")).strip()
            result = {
                "complexity_note": state.complexity_note,
                "complexity_risk": state.complexity_risk,
                "source": "llm",
            }
            state.update_node_data(
                state.active_idea_node_id,
                {
                    "complexity_note": state.complexity_note,
                    "complexity_risk": state.complexity_risk,
                },
            )
            return result

        state.complexity_note = (
            "Time complexity is O(n) because we build one hash set and scan the array once. "
            "Space complexity is O(n) for the set. This fits n up to 2e5."
        )
        state.complexity_risk = "low"
        result = {
            "complexity_note": state.complexity_note,
            "complexity_risk": state.complexity_risk,
            "source": "fallback",
        }
        state.update_node_data(
            state.active_idea_node_id,
            {
                "complexity_note": state.complexity_note,
                "complexity_risk": state.complexity_risk,
            },
        )
        return result

    def _refute_idea(self, state: ProblemState, action: Action) -> Dict[str, object]:
        current_idea_id = state.active_idea_node_id
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是竞赛 agent 的思路否定与状态回写器，只输出合法 JSON。",
                user_prompt=refute_prompt(state),
            )
            refutation_reason = str(parsed.get("refutation_reason", "")).strip()
            carry_over_constraints = [str(item).strip() for item in parsed.get("carry_over_constraints", [])]
            next_idea_hint = str(parsed.get("next_idea_hint", "")).strip()
            source = "llm"
        else:
            trigger = str(action.payload.get("trigger", "hard_limit")).strip()
            refutation_reason = (
                f"当前实现子树在 {trigger} 下继续 patch 的性价比过低，"
                "需要把现有反馈回写到思路层，重新形成下一条单一主思路。"
            )
            carry_over_constraints = [
                "保留题意与约束不变",
                "下一条思路应避免当前子树暴露出的高风险点",
            ]
            next_idea_hint = str(action.payload.get("hint", "优先降低重复边界 patch 的成本")).strip()
            source = "fallback"

        if current_idea_id:
            state.set_node_status(current_idea_id, "refuted")
            state.update_node_data(
                current_idea_id,
                {
                    "refutation_reason": refutation_reason,
                    "carry_over_constraints": list(carry_over_constraints),
                    "next_idea_hint": next_idea_hint,
                    "feedback_log": list(state.idea_feedback_log[-8:]),
                },
            )

        refutation_node = state.add_trunk_node(
            node_type="refutation",
            title=f"refutation_v{state.count_nodes('refutation', category='trunk') + 1}",
            parent_id=state.active_validation_node_id or state.active_implementation_node_id or current_idea_id or state.root_node_id,
            data={
                "refutation_reason": refutation_reason,
                "carry_over_constraints": list(carry_over_constraints),
                "feedback_log": list(state.idea_feedback_log[-8:]),
                "trigger": action.payload.get("trigger", ""),
            },
            status="closed",
        )

        state.latest_refutation_summary = refutation_reason
        state.latest_refutation_hint = next_idea_hint
        state.reset_for_new_idea()

        return {
            "refutation_reason": refutation_reason,
            "carry_over_constraints": carry_over_constraints,
            "next_idea_hint": next_idea_hint,
            "source": source,
            "tree_node_id": refutation_node.node_id,
        }

    def _implement_or_patch(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是严谨的 C++17 竞赛实现器，只输出合法 JSON。",
                user_prompt=implementation_prompt(state),
            )
            code = str(parsed["code"])
            state.implementation_plan = str(parsed.get("implementation_plan", "")).strip()
            state.risk_points = [str(item).strip() for item in parsed.get("risk_points", [])]
            result = {
                "solution_path": str(state.solution_path),
                "revision_count": state.revision_count,
                "implementation_plan": state.implementation_plan,
                "risk_points": state.risk_points,
                "source": "llm",
            }
        else:
            code = self._build_solution_code(state.revision_count)
            state.implementation_plan = (
                "Count matching positions by storing frequencies, then check whether target - value exists."
            )
            state.risk_points = ["self-pair handling", "duplicate values"]
            result = {
                "solution_path": str(state.solution_path),
                "revision_count": state.revision_count,
                "implementation_plan": state.implementation_plan,
                "risk_points": state.risk_points,
                "source": "fallback",
            }

        write_text(state.solution_path, code)
        state.implementation_status = "implemented"
        state.compile_result = {}
        state.sample_result = {}
        state.failure_diagnosis = ""
        state.failure_classification = ""
        state.failure_evidence = []
        state.next_action_hint = ""
        state.boundary_audit_result = {}
        if not state.active_implementation_node_id:
            implementation_node = state.add_trunk_node(
                node_type="implementation",
                title=f"implementation_v{state.count_nodes('implementation', category='trunk') + 1}",
                parent_id=state.active_idea_node_id or state.root_node_id,
                data={
                    "implementation_plan": state.implementation_plan,
                    "risk_points": list(state.risk_points),
                    "solution_path": str(state.solution_path),
                    "revision_count": state.revision_count,
                },
            )
            return {**result, "tree_node_id": implementation_node.node_id, "tree_node_kind": "trunk"}

        patch_node = state.add_branch_node(
            node_type="patch_attempt",
            title=f"patch_attempt_{len(state.branch_snapshots(state.active_implementation_node_id, last_n=0)) + 1}",
            parent_id=state.active_implementation_node_id,
            data={
                "reason": action.reason,
                "payload": dict(action.payload),
                "implementation_plan": state.implementation_plan,
                "risk_points": list(state.risk_points),
                "revision_count": state.revision_count,
            },
        )
        state.update_node_data(
            state.active_implementation_node_id,
            {
                "implementation_plan": state.implementation_plan,
                "risk_points": list(state.risk_points),
                "solution_path": str(state.solution_path),
                "revision_count": state.revision_count,
            },
        )
        return {**result, "tree_node_id": patch_node.node_id, "tree_node_kind": "branch"}

    def _build_solution_code(self, revision_count: int) -> str:
        if revision_count == 0:
            return """#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;
    vector<int> a(n);
    for (int i = 0; i < n; ++i) cin >> a[i];

    int answer = 0;
    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < n; ++j) {
            if (i != j && a[i] + a[j] == target) {
                ++answer;
            }
        }
    }
    cout << answer << "\\n";
    return 0;
}
"""
        return """#include <iostream>
#include <unordered_map>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;
    vector<int> a(n);
    unordered_map<int, int> freq;
    for (int i = 0; i < n; ++i) {
        cin >> a[i];
        ++freq[a[i]];
    }

    int answer = 0;
    for (int value : a) {
        int need = target - value;
        if (need != value && freq.count(need)) {
            ++answer;
        } else if (need == value && freq[value] >= 2) {
            ++answer;
        }
    }
    cout << answer << "\\n";
    return 0;
}
"""

    def _compile_solution(self, state: ProblemState, action: Action) -> Dict[str, object]:
        result = compile_cpp(state.solution_path, state.binary_path)
        state.compile_result = result
        if not result.get("success"):
            state.append_idea_feedback(
                source="compile_attempt",
                summary="当前实现未通过编译，需要局部修补后再判断是否继续保留该思路。",
                details={"stderr": result.get("stderr", "")[:500]},
                severity="warning",
            )
        compile_node = state.add_branch_node(
            node_type="compile_attempt",
            title=f"compile_attempt_{len(state.branch_snapshots(state.active_implementation_node_id, ['compile_attempt'], last_n=0)) + 1}",
            parent_id=state.active_implementation_node_id,
            data=result,
            status="success" if result.get("success") else "failed",
        )
        if result.get("success"):
            state.set_node_status(state.active_implementation_node_id, "compiled")
        else:
            state.set_node_status(state.active_implementation_node_id, "compile_failed")
        return {**result, "tree_node_id": compile_node.node_id}

    def _run_samples(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if not state.active_validation_node_id:
            validation_node = state.add_trunk_node(
                node_type="validation",
                title=f"validation_v{state.count_nodes('validation', category='trunk') + 1}",
                parent_id=state.active_implementation_node_id or state.root_node_id,
                data={"validation_target": "sample_and_boundary_checks"},
            )
        else:
            validation_node = state.get_node(state.active_validation_node_id)

        sample_runs = []
        all_passed = True
        for sample in state.samples:
            run_result = run_binary(state.binary_path, sample.input_text)
            actual = (run_result["stdout"] or "").strip()
            expected = sample.expected_output.strip()
            passed = run_result["exit_code"] == 0 and actual == expected
            all_passed = all_passed and passed
            sample_runs.append(
                {
                    "name": sample.name,
                    "passed": passed,
                    "expected": expected,
                    "actual": actual,
                    "stderr": run_result["stderr"].strip(),
                }
            )

        state.sample_result = {"all_passed": all_passed, "cases": sample_runs}
        if not all_passed:
            failed_case_names = [item["name"] for item in sample_runs if not item["passed"]]
            state.failure_diagnosis = ""
            state.failure_classification = ""
            state.failure_evidence = []
            state.next_action_hint = ""
            state.boundary_audit_result = {}
            state.append_idea_feedback(
                source="sample_run",
                summary=f"样例未通过：{', '.join(failed_case_names)}。",
                details={"failed_cases": failed_case_names},
                severity="warning",
            )
            state.set_node_status(state.active_validation_node_id, "failed")
        else:
            state.set_node_status(state.active_validation_node_id, "samples_passed")
        state.update_node_data(
            state.active_validation_node_id,
            {
                "sample_result": dict(state.sample_result),
            },
        )
        sample_node = state.add_branch_node(
            node_type="sample_run",
            title=f"sample_run_{len(state.branch_snapshots(state.active_validation_node_id, ['sample_run'], last_n=0)) + 1}",
            parent_id=state.active_validation_node_id,
            data=state.sample_result,
            status="success" if all_passed else "failed",
        )
        return {**state.sample_result, "tree_node_id": sample_node.node_id}

    def _diagnose_failure(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是竞赛 agent 的失败诊断器，只输出合法 JSON。",
                user_prompt=diagnose_failure_prompt(state),
            )
            state.failure_classification = str(parsed.get("failure_classification", "implementation_bug")).strip()
            state.failure_evidence = [str(item).strip() for item in parsed.get("evidence", [])]
            state.next_action_hint = str(parsed.get("next_action", "implement_or_patch_solution")).strip()
            state.failure_diagnosis = str(parsed.get("failure_diagnosis", "")).strip()
            result = {
                "failure_classification": state.failure_classification,
                "evidence": state.failure_evidence,
                "next_action": state.next_action_hint,
                "failure_diagnosis": state.failure_diagnosis,
                "source": "llm",
            }
            state.append_idea_feedback(
                source="diagnosis",
                summary=state.failure_diagnosis or f"失败被归类为 {state.failure_classification}。",
                details={
                    "failure_classification": state.failure_classification,
                    "next_action": state.next_action_hint,
                    "evidence": list(state.failure_evidence),
                },
                severity="warning" if state.failure_classification != "implementation_bug" else "info",
            )
            diagnose_node = state.add_branch_node(
                node_type="diagnosis",
                title=f"diagnosis_{len(state.branch_snapshots(state.active_validation_node_id, ['diagnosis'], last_n=0)) + 1}",
                parent_id=state.active_validation_node_id,
                data=result,
            )
            return {**result, "tree_node_id": diagnose_node.node_id}

        state.failure_classification = "implementation_bug"
        state.failure_evidence = ["sample output differs from expected output"]
        state.next_action_hint = "implement_or_patch_solution"
        state.failure_diagnosis = "当前更像是实现层面的错误，先局部修补代码。"
        result = {
            "failure_classification": state.failure_classification,
            "evidence": state.failure_evidence,
            "next_action": state.next_action_hint,
            "failure_diagnosis": state.failure_diagnosis,
            "source": "fallback",
        }
        state.append_idea_feedback(
            source="diagnosis",
            summary=state.failure_diagnosis,
            details={
                "failure_classification": state.failure_classification,
                "next_action": state.next_action_hint,
                "evidence": list(state.failure_evidence),
            },
            severity="info",
        )
        diagnose_node = state.add_branch_node(
            node_type="diagnosis",
            title=f"diagnosis_{len(state.branch_snapshots(state.active_validation_node_id, ['diagnosis'], last_n=0)) + 1}",
            parent_id=state.active_validation_node_id,
            data=result,
        )
        return {**result, "tree_node_id": diagnose_node.node_id}

    def _boundary_audit(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            parsed = self.llm_client.chat_json(
                system_prompt="你是竞赛 agent 的边界审计器，只输出合法 JSON。",
                user_prompt=boundary_audit_prompt(state, read_text(state.solution_path)),
            )
            state.boundary_audit_result = {
                "covered_boundaries": [str(item).strip() for item in parsed.get("covered_boundaries", [])],
                "uncertain_boundaries": [str(item).strip() for item in parsed.get("uncertain_boundaries", [])],
                "high_risk_boundaries": [str(item).strip() for item in parsed.get("high_risk_boundaries", [])],
                "next_action": str(parsed.get("next_action", "finalize_answer")).strip(),
                "audit_summary": str(parsed.get("audit_summary", "")).strip(),
            }
            result = {**state.boundary_audit_result, "source": "llm"}
            boundary_node = state.add_branch_node(
                node_type="boundary_audit",
                title=f"boundary_audit_{len(state.branch_snapshots(state.active_validation_node_id, ['boundary_audit'], last_n=0)) + 1}",
                parent_id=state.active_validation_node_id,
                data=result,
                status="needs_patch" if state.boundary_audit_result.get("next_action") == "implement_or_patch_solution" else "clear",
            )
            if state.boundary_audit_result.get("next_action") == "implement_or_patch_solution":
                state.set_node_status(state.active_validation_node_id, "boundary_risky")
            else:
                state.set_node_status(state.active_validation_node_id, "boundary_cleared")
            state.append_idea_feedback(
                source="boundary_audit",
                summary=state.boundary_audit_result.get("audit_summary", "") or "边界审计已完成。",
                details={
                    "high_risk_boundaries": list(state.boundary_audit_result.get("high_risk_boundaries", [])),
                    "next_action": state.boundary_audit_result.get("next_action", ""),
                },
                severity="warning" if state.boundary_audit_result.get("next_action") == "implement_or_patch_solution" else "info",
            )
            state.update_node_data(
                state.active_validation_node_id,
                {"boundary_audit_result": dict(state.boundary_audit_result)},
            )
            return {**result, "tree_node_id": boundary_node.node_id}

        state.boundary_audit_result = {
            "covered_boundaries": ["duplicate values", "self-pair handling", "answer = 0 case"],
            "uncertain_boundaries": [],
            "high_risk_boundaries": [],
            "next_action": "finalize_answer",
            "audit_summary": "当前实现没有发现明显高风险边界。",
        }
        result = {**state.boundary_audit_result, "source": "fallback"}
        boundary_node = state.add_branch_node(
            node_type="boundary_audit",
            title=f"boundary_audit_{len(state.branch_snapshots(state.active_validation_node_id, ['boundary_audit'], last_n=0)) + 1}",
            parent_id=state.active_validation_node_id,
            data=result,
            status="clear",
        )
        state.set_node_status(state.active_validation_node_id, "boundary_cleared")
        state.append_idea_feedback(
            source="boundary_audit",
            summary=state.boundary_audit_result.get("audit_summary", "边界审计已完成。"),
            details={
                "high_risk_boundaries": list(state.boundary_audit_result.get("high_risk_boundaries", [])),
                "next_action": state.boundary_audit_result.get("next_action", ""),
            },
            severity="info",
        )
        state.update_node_data(
            state.active_validation_node_id,
            {"boundary_audit_result": dict(state.boundary_audit_result)},
        )
        return {**result, "tree_node_id": boundary_node.node_id}

    def _finalize_answer(self, state: ProblemState, action: Action) -> Dict[str, object]:
        if self.llm_client is not None:
            state.final_answer = self.llm_client.chat_text(
                system_prompt="你是竞赛 agent 的运行总结器，请用简洁中文总结。",
                user_prompt=finalize_prompt(state),
            )
            state.set_node_status(state.active_validation_node_id, "finalized")
            state.update_node_data(
                state.active_validation_node_id,
                {"final_answer": state.final_answer},
            )
            return {"final_answer": state.final_answer, "source": "llm"}

        state.final_answer = (
            "MVP loop completed. The agent understood the problem, formed one idea, checked "
            "complexity, wrote code, compiled it, and validated it on samples."
        )
        state.set_node_status(state.active_validation_node_id, "finalized")
        state.update_node_data(
            state.active_validation_node_id,
            {"final_answer": state.final_answer},
        )
        return {"final_answer": state.final_answer, "source": "fallback"}
