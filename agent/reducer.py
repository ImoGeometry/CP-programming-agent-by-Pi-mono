from __future__ import annotations

from typing import Dict

from agent.actions import Action
from agent.state import ProblemState


class StateReducer:
    def apply(self, state: ProblemState, action: Action, result: Dict[str, object]) -> ProblemState:
        state.record(f"{action.type.value}: {action.reason}")

        if action.type.value == "run_samples" and not result.get("all_passed"):
            if not result.get("all_passed"):
                state.revision_count += 1

        state.step_budget -= 1
        state.phase = state.derive_phase()
        return state
