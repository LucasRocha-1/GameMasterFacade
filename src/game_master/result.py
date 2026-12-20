"""Result of one GameMaster step."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class StepResult:
    mode: str
    tick: int
    proposal: Optional[Any] = None  # EventCandidate from storyteller
    recalled: List[Dict[str, Any]] = field(default_factory=list)
    narration_hints: List[str] = field(default_factory=list)
    tension: float = 0.0
    user_style: Optional[str] = None
    allowed_heavy: bool = True
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        prop = None
        if self.proposal is not None:
            prop = {
                "event_id": getattr(self.proposal, "event_id", None),
                "priority": getattr(self.proposal, "priority", None),
                "source_brain_id": getattr(self.proposal, "source_brain_id", None),
                "tags": list(getattr(self.proposal, "tags", []) or []),
            }
        return {
            "mode": self.mode,
            "tick": self.tick,
            "proposal": prop,
            "recalled": self.recalled,
            "narration_hints": self.narration_hints,
            "tension": self.tension,
            "user_style": self.user_style,
            "allowed_heavy": self.allowed_heavy,
            "meta": self.meta,
        }
