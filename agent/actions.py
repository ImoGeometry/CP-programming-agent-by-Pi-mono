from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict


class ActionType(str, Enum):
    UNDERSTAND_PROBLEM = "understand_problem"
    FORM_SINGLE_IDEA = "form_single_idea"
    REFUTE_IDEA = "refute_idea"
    CHECK_CORRECTNESS_AND_COMPLEXITY = "check_correctness_and_complexity"
    IMPLEMENT_OR_PATCH_SOLUTION = "implement_or_patch_solution"
    COMPILE_SOLUTION = "compile_solution"
    RUN_SAMPLES = "run_samples"
    DIAGNOSE_FAILURE = "diagnose_failure"
    BOUNDARY_AUDIT = "boundary_audit"
    FINALIZE_ANSWER = "finalize_answer"


@dataclass
class Action:
    type: ActionType
    reason: str
    payload: Dict[str, Any] = field(default_factory=dict)
