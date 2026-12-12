"""Question suppression policy that never hides consequential blockers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .settings import AskQuestionMode


class QuestionReason(StrEnum):
    ROUTINE_PREFERENCE = "routine-preference"
    MATERIAL_AMBIGUITY = "material-ambiguity"
    SAFETY_APPROVAL = "safety-approval"
    DESTRUCTIVE_ACTION = "destructive-action"
    MISSING_AUTHORIZATION = "missing-authorization"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class QuestionDecision:
    ask: bool
    required: bool
    reason: QuestionReason
    explanation: str


class QuestionPolicy:
    """Ask less by default, but never suppress approval or safety questions."""

    def __init__(self, mode: AskQuestionMode = AskQuestionMode.MINIMAL) -> None:
        self.mode = AskQuestionMode(mode)

    def decide(
        self,
        reason: QuestionReason,
        *,
        can_safely_infer: bool = False,
    ) -> QuestionDecision:
        reason = QuestionReason(reason)
        required = reason in {
            QuestionReason.SAFETY_APPROVAL,
            QuestionReason.DESTRUCTIVE_ACTION,
            QuestionReason.MISSING_AUTHORIZATION,
            QuestionReason.BLOCKED,
        }
        if required:
            return QuestionDecision(
                True, True, reason,
                "A consequential action or blocker requires explicit user input.",
            )
        if reason is QuestionReason.MATERIAL_AMBIGUITY:
            if can_safely_infer:
                return QuestionDecision(
                    False, False, reason,
                    "A safe, reversible interpretation is available; proceed and report the assumption.",
                )
            return QuestionDecision(
                self.mode is not AskQuestionMode.NEVER,
                False, reason,
                "Material ambiguity needs clarification unless the user selected Ask Never.",
            )
        ask = self.mode in {AskQuestionMode.FREELY}
        if self.mode is AskQuestionMode.WHEN_NEEDED:
            ask = not can_safely_infer
        return QuestionDecision(
            ask, False, reason,
            "Routine preference questions are suppressed when a reasonable default exists."
            if not ask else "The selected question mode permits asking about this preference.",
        )
