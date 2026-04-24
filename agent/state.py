from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class SampleCase:
    name: str
    input_text: str
    expected_output: str


@dataclass
class ContextNode:
    node_id: str
    parent_id: Optional[str]
    node_type: str
    category: str
    title: str
    status: str = "active"
    data: Dict[str, Any] = field(default_factory=dict)
    children: List[str] = field(default_factory=list)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "parent_id": self.parent_id,
            "node_type": self.node_type,
            "category": self.category,
            "title": self.title,
            "status": self.status,
            "data": dict(self.data),
            "children": list(self.children),
        }


@dataclass
class ProblemState:
    workspace_dir: Path
    problem_path: Path
    solution_path: Path
    binary_path: Path
    problem_summary: str = ""
    constraints: List[str] = field(default_factory=list)
    samples: List[SampleCase] = field(default_factory=list)
    active_idea: str = ""
    correctness_note: str = ""
    complexity_note: str = ""
    complexity_risk: str = ""
    implementation_plan: str = ""
    risk_points: List[str] = field(default_factory=list)
    implementation_status: str = "not_started"
    compile_result: Dict[str, Any] = field(default_factory=dict)
    sample_result: Dict[str, Any] = field(default_factory=dict)
    trace_result: Dict[str, Any] = field(default_factory=dict)
    failure_diagnosis: str = ""
    failure_classification: str = ""
    failure_evidence: List[str] = field(default_factory=list)
    next_action_hint: str = ""
    boundary_audit_result: Dict[str, Any] = field(default_factory=dict)
    idea_feedback_log: List[Dict[str, Any]] = field(default_factory=list)
    latest_refutation_summary: str = ""
    latest_refutation_hint: str = ""
    phase: str = "understand"
    revision_count: int = 0
    step_budget: int = 12
    max_patch_attempts_per_idea: int = 2
    max_boundary_patch_rounds_per_idea: int = 2
    max_total_branch_attempts_per_idea: int = 6
    history: List[str] = field(default_factory=list)
    debug_events: List[Dict[str, Any]] = field(default_factory=list)
    final_answer: Optional[str] = None
    context_nodes: Dict[str, ContextNode] = field(default_factory=dict)
    node_counter: int = 0
    root_node_id: str = ""
    active_trunk_leaf_id: str = ""
    active_idea_node_id: str = ""
    active_implementation_node_id: str = ""
    active_validation_node_id: str = ""
    active_refutation_node_id: str = ""
    active_focus_branch_id: str = ""

    def __post_init__(self) -> None:
        self.ensure_root_node()

    def record(self, message: str) -> None:
        self.history.append(message)

    def add_debug_event(self, event: Dict[str, Any]) -> None:
        self.debug_events.append(event)

    def ensure_root_node(self) -> None:
        if self.root_node_id:
            return
        root = self._create_node(
            parent_id=None,
            node_type="problem_root",
            category="root",
            title="problem_root",
            data={},
        )
        self.root_node_id = root.node_id
        self.active_trunk_leaf_id = root.node_id

    def _next_node_id(self) -> str:
        node_id = f"node_{self.node_counter}"
        self.node_counter += 1
        return node_id

    def _create_node(
        self,
        parent_id: Optional[str],
        node_type: str,
        category: str,
        title: str,
        data: Optional[Dict[str, Any]] = None,
        status: str = "active",
    ) -> ContextNode:
        node = ContextNode(
            node_id=self._next_node_id(),
            parent_id=parent_id,
            node_type=node_type,
            category=category,
            title=title,
            status=status,
            data=data or {},
        )
        self.context_nodes[node.node_id] = node
        if parent_id and parent_id in self.context_nodes:
            self.context_nodes[parent_id].children.append(node.node_id)
        return node

    def add_trunk_node(
        self,
        node_type: str,
        title: str,
        data: Optional[Dict[str, Any]] = None,
        parent_id: Optional[str] = None,
        status: str = "active",
    ) -> ContextNode:
        self.ensure_root_node()
        resolved_parent = parent_id or self.active_trunk_leaf_id or self.root_node_id
        node = self._create_node(
            parent_id=resolved_parent,
            node_type=node_type,
            category="trunk",
            title=title,
            data=data,
            status=status,
        )
        self.active_trunk_leaf_id = node.node_id
        if node_type == "idea":
            self.active_idea_node_id = node.node_id
            self.active_implementation_node_id = ""
            self.active_validation_node_id = ""
            self.active_focus_branch_id = ""
        elif node_type == "implementation":
            self.active_implementation_node_id = node.node_id
            self.active_validation_node_id = ""
            self.active_focus_branch_id = ""
        elif node_type == "validation":
            self.active_validation_node_id = node.node_id
            self.active_focus_branch_id = ""
        elif node_type == "refutation":
            self.active_refutation_node_id = node.node_id
            self.active_idea_node_id = ""
            self.active_implementation_node_id = ""
            self.active_validation_node_id = ""
            self.active_focus_branch_id = ""
        return node

    def add_branch_node(
        self,
        node_type: str,
        title: str,
        data: Optional[Dict[str, Any]] = None,
        parent_id: Optional[str] = None,
        status: str = "active",
    ) -> ContextNode:
        self.ensure_root_node()
        resolved_parent = (
            parent_id
            or self.active_validation_node_id
            or self.active_implementation_node_id
            or self.active_idea_node_id
            or self.root_node_id
        )
        node = self._create_node(
            parent_id=resolved_parent,
            node_type=node_type,
            category="branch",
            title=title,
            data=data,
            status=status,
        )
        self.active_focus_branch_id = node.node_id
        return node

    def update_node_data(self, node_id: str, updates: Dict[str, Any]) -> None:
        node = self.context_nodes.get(node_id)
        if node is None:
            return
        node.data.update(updates)

    def set_node_status(self, node_id: str, status: str) -> None:
        node = self.context_nodes.get(node_id)
        if node is not None:
            node.status = status

    def count_nodes(self, node_type: str, category: Optional[str] = None) -> int:
        count = 0
        for node in self.context_nodes.values():
            if node.node_type != node_type:
                continue
            if category is not None and node.category != category:
                continue
            count += 1
        return count

    def append_idea_feedback(
        self,
        source: str,
        summary: str,
        details: Optional[Dict[str, Any]] = None,
        severity: str = "info",
    ) -> None:
        item = {
            "source": source,
            "summary": summary.strip(),
            "severity": severity,
        }
        if details:
            item["details"] = dict(details)
        self.idea_feedback_log.append(item)
        self.idea_feedback_log = self.idea_feedback_log[-12:]
        if self.active_idea_node_id:
            node = self.get_node(self.active_idea_node_id)
            if node is not None:
                feedback = list(node.data.get("feedback_log", []))
                feedback.append(item)
                node.data["feedback_log"] = feedback[-8:]
                node.data["latest_feedback"] = item

    def implementation_branch_count(self, node_types: Optional[List[str]] = None) -> int:
        return len(self.branch_snapshots(self.active_implementation_node_id, node_types=node_types, last_n=0))

    def validation_branch_count(self, node_types: Optional[List[str]] = None) -> int:
        return len(self.branch_snapshots(self.active_validation_node_id, node_types=node_types, last_n=0))

    def reset_for_new_idea(self) -> None:
        self.active_idea = ""
        self.correctness_note = ""
        self.complexity_note = ""
        self.complexity_risk = ""
        self.implementation_plan = ""
        self.risk_points = []
        self.implementation_status = "not_started"
        self.compile_result = {}
        self.sample_result = {}
        self.trace_result = {}
        self.failure_diagnosis = ""
        self.failure_classification = ""
        self.failure_evidence = []
        self.next_action_hint = ""
        self.boundary_audit_result = {}

    def get_node(self, node_id: str) -> Optional[ContextNode]:
        return self.context_nodes.get(node_id)

    def trunk_path_node_ids(self) -> List[str]:
        self.ensure_root_node()
        current_id = self.active_trunk_leaf_id or self.root_node_id
        path: List[str] = []
        while current_id:
            node = self.context_nodes.get(current_id)
            if node is None:
                break
            if node.category in {"root", "trunk"}:
                path.append(node.node_id)
            current_id = node.parent_id
        return list(reversed(path))

    def trunk_path(self) -> List[Dict[str, Any]]:
        return [self.context_nodes[node_id].snapshot() for node_id in self.trunk_path_node_ids()]

    def branch_snapshots(
        self,
        parent_id: Optional[str],
        node_types: Optional[List[str]] = None,
        last_n: int = 5,
    ) -> List[Dict[str, Any]]:
        if not parent_id or parent_id not in self.context_nodes:
            return []
        children = self.context_nodes[parent_id].children
        snapshots: List[Dict[str, Any]] = []
        for child_id in children:
            node = self.context_nodes.get(child_id)
            if node is None or node.category != "branch":
                continue
            if node_types is not None and node.node_type not in node_types:
                continue
            snapshots.append(node.snapshot())
        if last_n > 0:
            snapshots = snapshots[-last_n:]
        return snapshots

    def prompt_tree_context(self) -> Dict[str, Any]:
        return {
            "trunk_path": self.trunk_path(),
            "active_nodes": {
                "root_node_id": self.root_node_id,
                "active_trunk_leaf_id": self.active_trunk_leaf_id,
                "active_idea_node_id": self.active_idea_node_id,
                "active_implementation_node_id": self.active_implementation_node_id,
                "active_validation_node_id": self.active_validation_node_id,
                "active_refutation_node_id": self.active_refutation_node_id,
                "active_focus_branch_id": self.active_focus_branch_id,
            },
            "latest_refutation_summary": self.latest_refutation_summary,
            "latest_refutation_hint": self.latest_refutation_hint,
            "idea_feedback_log": list(self.idea_feedback_log[-6:]),
            "implementation_branches": self.branch_snapshots(self.active_implementation_node_id),
            "validation_branches": self.branch_snapshots(self.active_validation_node_id),
        }

    def context_tree_snapshot(self) -> List[Dict[str, Any]]:
        return [node.snapshot() for node in self.context_nodes.values()]

    def derive_phase(self) -> str:
        if self.final_answer is not None:
            return "done"
        if not self.problem_summary:
            return "understand"
        if not self.active_idea_node_id:
            if self.active_refutation_node_id:
                return "rethink"
            return "idea"
        if not self.complexity_note:
            return "audit"
        if not self.active_implementation_node_id:
            return "implement"
        if self.compile_result and not self.compile_result.get("success"):
            return "compile_branch"
        if not self.compile_result:
            return "compile"
        if not self.active_validation_node_id or not self.sample_result:
            return "validate"
        if not self.sample_result.get("all_passed") and not self.failure_classification:
            return "diagnose"
        if self.sample_result.get("all_passed") and not self.boundary_audit_result:
            return "boundary"
        if self.sample_result.get("all_passed"):
            return "finalize"
        return "implement"

    def snapshot(self) -> Dict[str, Any]:
        self.phase = self.derive_phase()
        trunk_titles = [f"{node['node_type']}:{node['title']}" for node in self.trunk_path()]
        return {
            "phase": self.phase,
            "step_budget": self.step_budget,
            "revision_count": self.revision_count,
            "problem_summary": self.problem_summary,
            "constraints": list(self.constraints),
            "sample_count": len(self.samples),
            "active_idea": self.active_idea,
            "correctness_note": self.correctness_note,
            "complexity_note": self.complexity_note,
            "complexity_risk": self.complexity_risk,
            "implementation_plan": self.implementation_plan,
            "risk_points": list(self.risk_points),
            "implementation_status": self.implementation_status,
            "compile_success": bool(self.compile_result.get("success")) if self.compile_result else None,
            "sample_all_passed": self.sample_result.get("all_passed") if self.sample_result else None,
            "failure_diagnosis": self.failure_diagnosis,
            "failure_classification": self.failure_classification,
            "failure_evidence": list(self.failure_evidence),
            "next_action_hint": self.next_action_hint,
            "boundary_audit_result": dict(self.boundary_audit_result),
            "idea_feedback_log": list(self.idea_feedback_log[-6:]),
            "latest_refutation_summary": self.latest_refutation_summary,
            "latest_refutation_hint": self.latest_refutation_hint,
            "active_node_ids": {
                "root_node_id": self.root_node_id,
                "active_trunk_leaf_id": self.active_trunk_leaf_id,
                "active_idea_node_id": self.active_idea_node_id,
                "active_implementation_node_id": self.active_implementation_node_id,
                "active_validation_node_id": self.active_validation_node_id,
                "active_refutation_node_id": self.active_refutation_node_id,
                "active_focus_branch_id": self.active_focus_branch_id,
            },
            "trunk_path": trunk_titles,
            "implementation_branch_count": self.implementation_branch_count(),
            "validation_branch_count": self.validation_branch_count(),
            "history_count": len(self.history),
            "final_answer": self.final_answer,
        }
