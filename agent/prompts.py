from __future__ import annotations

import json
from textwrap import dedent

from agent.state import ProblemState


def _tree_context_block(state: ProblemState) -> str:
    return json.dumps(state.prompt_tree_context(), ensure_ascii=False, indent=2)


def problem_text_prompt(problem_text: str) -> str:
    return dedent(
        f"""
        你是一个竞赛题求解 agent 的题意分析器。
        请阅读下面的题面，并严格输出 JSON，字段如下：
        {{
          "problem_summary": "一句到两句的简明题意摘要",
          "constraints": ["约束1", "约束2"],
          "samples": [
            {{
              "name": "Sample 1",
              "input_text": "原样例输入，保留换行，末尾可带换行",
              "expected_output": "原样例输出，保留换行，末尾可带换行"
            }}
          ]
        }}

        题面如下：
        {problem_text}
        """
    ).strip()


def idea_prompt(state: ProblemState) -> str:
    refutation_block = ""
    if state.latest_refutation_summary:
        refutation_block = (
            "上一条思路被否定后的回写信息：\n"
            f"- refutation_summary: {state.latest_refutation_summary}\n"
            f"- next_idea_hint: {state.latest_refutation_hint}\n"
            f"- feedback_log: {json.dumps(state.idea_feedback_log[-6:], ensure_ascii=False)}\n"
        )
    return dedent(
        f"""
        你是一个竞赛题 solver。基于下面这道题的信息，给出唯一一个主思路。
        严格输出 JSON：
        {{
          "active_idea": "只保留一个主思路，简洁但明确",
          "correctness_note": "最核心的正确性依据"
        }}

        题意摘要：
        {state.problem_summary}

        约束：
        {chr(10).join("- " + item for item in state.constraints)}

        {refutation_block}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def refute_prompt(state: ProblemState) -> str:
    return dedent(
        f"""
        你是一个竞赛题 agent 的思路否定与回写器。
        当前旧思路已经触发了硬约束或高层失败信号，请基于现有证据输出严格 JSON：
        {{
          "refutation_reason": "一句中文，说明为什么当前思路/当前实现子树不值得继续 patch",
          "carry_over_constraints": ["下一条思路必须继续满足的要求1", "要求2"],
          "next_idea_hint": "下一条思路应该优先避免什么坑，或者优先寻找什么结构"
        }}

        要求：
        - 只能输出 JSON
        - 不要直接给新代码
        - 不要展开多个候选解法
        - `refutation_reason` 必须引用当前失败证据，而不是空泛描述

        题意摘要：
        {state.problem_summary}

        当前思路：
        {state.active_idea}

        正确性说明：
        {state.correctness_note}

        复杂度说明：
        {state.complexity_note}

        最近反馈：
        - failure_classification: {state.failure_classification}
        - failure_diagnosis: {state.failure_diagnosis}
        - boundary_audit_result: {json.dumps(state.boundary_audit_result, ensure_ascii=False)}
        - idea_feedback_log: {json.dumps(state.idea_feedback_log[-6:], ensure_ascii=False)}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def complexity_prompt(state: ProblemState) -> str:
    return dedent(
        f"""
        你是一个竞赛题复杂度审计器。请基于当前主思路输出复杂度结论。
        严格输出 JSON：
        {{
          "complexity_note": "一段完整说明，包含时间复杂度、空间复杂度、瓶颈以及是否满足约束",
          "complexity_risk": "low | medium | high"
        }}

        题意摘要：
        {state.problem_summary}

        约束：
        {chr(10).join("- " + item for item in state.constraints)}

        当前主思路：
        {state.active_idea}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def implementation_prompt(state: ProblemState) -> str:
    previous_feedback = ""
    if state.sample_result:
        previous_feedback = (
            "最近一次样例反馈：\n"
            f"{state.sample_result}\n"
            f"失败诊断：{state.failure_diagnosis}\n"
        )
    compile_feedback = ""
    if state.compile_result and not state.compile_result.get("success"):
        compile_feedback = (
            "最近一次编译失败信息：\n"
            f"{state.compile_result.get('stderr', '')}\n"
        )

    return dedent(
        f"""
        你是一个 C++17 竞赛代码实现器。
        请基于题意、主思路和复杂度说明，输出一个严格 JSON：
        {{
          "implementation_plan": "关键数据结构、主循环、边界处理的简短计划",
          "risk_points": ["可能出错点1", "可能出错点2"],
          "code": "完整的 C++17 代码字符串"
        }}

        要求：
        - 只能输出 JSON
        - 代码必须是完整可编译的 C++17 程序
        - 尽量贴近竞赛风格
        - 如果当前是修补阶段，应根据样例反馈修复问题，而不是换另一个思路
        - 当前编译器是 MinGW GCC 6.3，请使用保守、兼容的 C++17 子集
        - 不要使用 structured bindings、过新的 STL 特性或依赖高版本编译器的语法
        - 尽量使用显式类型、普通 for 循环、`it.first` / `it.second` 风格

        题意摘要：
        {state.problem_summary}

        约束：
        {chr(10).join("- " + item for item in state.constraints)}

        当前主思路：
        {state.active_idea}

        正确性说明：
        {state.correctness_note}

        复杂度说明：
        {state.complexity_note}

        {previous_feedback}
        {compile_feedback}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def diagnose_failure_prompt(state: ProblemState) -> str:
    return dedent(
        f"""
        你是一个竞赛 agent 的失败诊断器。
        请基于当前题目信息、主思路、复杂度说明和最近一次样例反馈，严格输出 JSON：
        {{
          "failure_classification": "implementation_bug | boundary_issue | understanding_issue | invariant_issue | complexity_risk",
          "evidence": ["证据1", "证据2"],
          "next_action": "implement_or_patch_solution | boundary_audit | revisit_problem_understanding | invariant_check | trace_core_variables",
          "failure_diagnosis": "一句简短中文诊断"
        }}

        要求：
        - 只能输出 JSON
        - 如果证据不足，优先保守地判断为 `implementation_bug`
        - 不要发明新的动作名

        题意摘要：
        {state.problem_summary}

        约束：
        {chr(10).join("- " + item for item in state.constraints)}

        当前主思路：
        {state.active_idea}

        复杂度说明：
        {state.complexity_note}

        最近一次样例反馈：
        {state.sample_result}

        当前 revision_count：
        {state.revision_count}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def boundary_audit_prompt(state: ProblemState, solution_code: str) -> str:
    return dedent(
        f"""
        你是一个竞赛 agent 的边界条件审计器。
        请基于题意、约束、主思路和当前代码，严格输出 JSON：
        {{
          "covered_boundaries": ["已覆盖边界1", "已覆盖边界2"],
          "uncertain_boundaries": ["不确定边界1"],
          "high_risk_boundaries": ["高风险边界1"],
          "next_action": "finalize_answer | implement_or_patch_solution",
          "audit_summary": "一句简短中文总结"
        }}

        要求：
        - 只能输出 JSON
        - 优先检查最小规模、重复值、自配对、边界初始化、多测清空、溢出等常见问题
        - `covered_boundaries` 只放已经被当前代码正确覆盖的边界
        - `uncertain_boundaries` 放还不能完全确定是否安全的边界
        - `high_risk_boundaries` 只放当前代码尚未妥善覆盖、且确实需要修改代码处理的高风险边界
        - 如果 `high_risk_boundaries` 非空，`next_action` 应为 `implement_or_patch_solution`

        题意摘要：
        {state.problem_summary}

        约束：
        {chr(10).join("- " + item for item in state.constraints)}

        当前主思路：
        {state.active_idea}

        样例结果：
        {state.sample_result}

        当前代码：
        {solution_code}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()


def finalize_prompt(state: ProblemState) -> str:
    return dedent(
        f"""
        你是一个竞赛 agent 的运行总结器。请基于当前状态生成一句到两句中文总结。

        题意摘要：
        {state.problem_summary}

        主思路：
        {state.active_idea}

        编译结果：
        {state.compile_result}

        样例结果：
        {state.sample_result}

        当前 context tree：
        {_tree_context_block(state)}
        """
    ).strip()
