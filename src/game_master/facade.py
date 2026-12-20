"""GameMaster façade: wires the four extracted APIs."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from generic_storyteller import (
    DirectorBrain,
    EventCatalog,
    EventContext,
    EventOutcome,
    MicroBrain,
    MicroBrainRole,
    StoryRestriction,
    StorytellerOrchestrator,
)
from user_ml import UserObserver, UserStyle
from opt_controller import OptimizationController, WorkTier
from drawer_memory import MemoryItem, MemoryStore

from .modes import Mode, catalog_for, default_micro_specs
from .result import StepResult


_ROLE_MAP = {
    "combat": MicroBrainRole.COMBAT,
    "narrative": MicroBrainRole.NARRATIVE,
    "economy": MicroBrainRole.ECONOMY,
    "social": MicroBrainRole.SOCIAL,
    "anomaly": MicroBrainRole.ANOMALY,
    "cross_mod": MicroBrainRole.CROSS_MOD,
    "generic": MicroBrainRole.GENERIC,
}

_OUTCOME_MAP = {
    "player_thrived": EventOutcome.PLAYER_THRIVED,
    "player_suffered": EventOutcome.PLAYER_SUFFERED,
    "player_ignored": EventOutcome.PLAYER_IGNORED,
    "player_exploited": EventOutcome.PLAYER_EXPLOITED,
    "neutral": EventOutcome.NEUTRAL,
    # short aliases
    "thrived": EventOutcome.PLAYER_THRIVED,
    "suffered": EventOutcome.PLAYER_SUFFERED,
    "ignored": EventOutcome.PLAYER_IGNORED,
    "exploited": EventOutcome.PLAYER_EXPLOITED,
}


class GameMaster:
    """
    Standalone session director / GM / coordinator.

    Does not render UI or bind to a game engine. Hosts call step() and
    commit_outcome(), and may feed narration_hints to an LLM or template layer.
    """

    def __init__(
        self,
        mode: Mode = Mode.DND,
        enable_optimization: bool = True,
        memory: Optional[MemoryStore] = None,
    ) -> None:
        self.mode = mode if isinstance(mode, Mode) else Mode(str(mode))
        self.memory = memory or MemoryStore()
        self.user = UserObserver(max_samples=128)
        self.opt = OptimizationController(enabled=enable_optimization)
        self._last_result: Optional[StepResult] = None
        self._instruction: str = ""

        self.catalog = EventCatalog()
        self.orch = StorytellerOrchestrator(self.catalog)
        self.orch.set_director(DirectorBrain())
        self._bootstrap_catalog_and_brains()
        self._bootstrap_opt_subsystems()

    # --- setup ---

    def _bootstrap_catalog_and_brains(self) -> None:
        for event_id, (tags, prio) in catalog_for(self.mode).items():
            self.catalog.register(event_id, tags=tags, base_priority=prio)
        for brain_id, role_name, tags, prio in default_micro_specs(self.mode):
            role = _ROLE_MAP.get(role_name, MicroBrainRole.GENERIC)
            self.orch.add_micro_brain(
                MicroBrain(brain_id, role, preferred_tags=tags, base_priority=prio)
            )

    def _bootstrap_opt_subsystems(self) -> None:
        self.opt.register_subsystem("storyteller", WorkTier.SECONDARY, check_interval=1)
        self.opt.register_subsystem("memory_recall", WorkTier.SECONDARY, check_interval=1)
        self.opt.register_subsystem("memory_consolidate", WorkTier.HIBERNATING, check_interval=50)
        self.opt.register_subsystem("user_profile", WorkTier.BACKGROUND, check_interval=10)

    def load_rules_tags(self, tags: Sequence[str]) -> None:
        """Register free-form rule tags as pinned memory in drawer rules."""
        for t in tags:
            self.memory.put(
                MemoryItem(
                    content=f"rule_tag:{t}",
                    tags=["rules", t.strip().lower()],
                    salience=0.75,
                    source="rules",
                    pinned=True,
                ),
                "rules",
            )

    def activate_restriction(self, restriction: StoryRestriction) -> None:
        self.orch.restrictions.activate(restriction)

    def set_instruction(self, text: str) -> None:
        """Coordinator mode: high-level goal/instruction."""
        self._instruction = text or ""
        if text:
            self.memory.put(
                MemoryItem(
                    content=text,
                    tags=["instruction", "goal", self.mode.value],
                    salience=0.95,
                    source="system",
                ),
                "goals",
            )

    def memory_put(
        self,
        content: str,
        tags: Optional[Sequence[str]] = None,
        drawers: Optional[Sequence[str]] = None,
        salience: float = 0.6,
        source: str = "session",
        pinned: bool = False,
    ) -> MemoryItem:
        item = MemoryItem(
            content=content,
            tags=list(tags or []),
            salience=salience,
            source=source,
            pinned=pinned,
            tick=self.memory.tick,
        )
        keys = list(drawers or ["session"])
        return self.memory.put(item, keys)

    # --- main loop ---

    def step(
        self,
        player_input: str = "",
        scene_tags: Optional[Sequence[str]] = None,
        custom: Optional[Dict[str, Any]] = None,
    ) -> StepResult:
        self.memory.advance_tick(1)
        self.user.advance_tick(1)
        tick = self.memory.tick
        self.opt.tick(tick)

        scene_tags = list(scene_tags or [])
        if player_input:
            scene_tags = list(dict.fromkeys(scene_tags + _rough_tags(player_input)))

        # Memory recall (gated)
        recalled_hits = []
        if self.opt.allow_heavy("memory_recall"):
            recalled_hits = self.memory.recall(
                tags=scene_tags + (["instruction"] if self._instruction else []),
                text=player_input or self._instruction,
                k=6,
            )
            self.opt.report_activity("memory_recall")

        recalled = [
            {
                "content": h.item.content,
                "tags": list(h.item.tags),
                "score": round(h.score, 3),
                "drawer": h.drawer_key,
            }
            for h in recalled_hits
        ]

        # Optional consolidate on long interval
        if self.opt.allow_heavy("memory_consolidate"):
            self.memory.consolidate()
            self.opt.report_activity("memory_consolidate")

        proposal = None
        allowed = self.opt.allow_heavy("storyteller")
        if allowed:
            ctx = EventContext(
                tension=self.orch.tension,
                days_passed=tick,
                user_profile=self.user.profile,
                custom={
                    **(custom or {}),
                    "player_input": player_input,
                    "scene_tags": scene_tags,
                    "instruction": self._instruction,
                    "recalled": [r["content"] for r in recalled],
                },
                tick=tick,
            )
            # Bias tension slightly if negative memories dominate
            neg = sum(1 for r in recalled if "negative" in r.get("tags", []))
            if neg >= 2:
                ctx.tension = min(1.0, ctx.tension + 0.05)
            proposal = self.orch.propose(ctx)
            self.opt.report_activity("storyteller")
            self.orch.tick(1)

        hints = self._narration_hints(proposal, recalled, player_input, scene_tags)

        result = StepResult(
            mode=self.mode.value,
            tick=tick,
            proposal=proposal,
            recalled=recalled,
            narration_hints=hints,
            tension=self.orch.tension,
            user_style=self.user.profile.style.value,
            allowed_heavy=allowed,
            meta={"scene_tags": scene_tags, "instruction": self._instruction},
        )
        self._last_result = result
        return result

    def commit_outcome(
        self,
        result: Optional[StepResult] = None,
        outcome: str = "neutral",
        reward_delta: float = 0.0,
        loss_count: int = 0,
        mood_delta: float = 0.0,
        was_story_chain: bool = False,
        was_exploited: bool = False,
    ) -> None:
        result = result or self._last_result
        if result is None or result.proposal is None:
            return

        eo = _OUTCOME_MAP.get(outcome.lower(), EventOutcome.NEUTRAL)
        self.orch.notify_outcome(result.proposal, eo)

        event_id = getattr(result.proposal, "event_id", "unknown")
        self.user.record_from_signals(
            event_id=event_id,
            reward_delta=reward_delta,
            loss_count=loss_count,
            mood_delta=mood_delta,
            was_story_chain=was_story_chain,
            was_exploited=was_exploited,
        )
        self.opt.report_activity("user_profile")

        # Episode into drawers
        tags = list(getattr(result.proposal, "tags", []) or []) + ["session", outcome.lower()]
        if loss_count > 0 or eo == EventOutcome.PLAYER_SUFFERED:
            tags.append("negative")
        if eo == EventOutcome.PLAYER_THRIVED:
            tags.append("positive")
        self.memory.put(
            MemoryItem(
                content=f"Outcome {outcome} on {event_id} (input related)",
                tags=tags,
                salience=0.55 if eo == EventOutcome.NEUTRAL else 0.7,
                source="session",
                tick=self.memory.tick,
            ),
            ["sessions", "player_style"],
        )

    def snapshot(self) -> Dict[str, Any]:
        return {
            "mode": self.mode.value,
            "tension": self.orch.tension,
            "user": self.user.summary(),
            "memory_drawers": self.memory.drawer_keys,
            "opt": self.opt.snapshot(),
            "catalog_size": len(self.catalog.all_ids),
        }

    def _narration_hints(
        self,
        proposal: Any,
        recalled: List[Dict[str, Any]],
        player_input: str,
        scene_tags: Sequence[str],
    ) -> List[str]:
        hints: List[str] = []
        if self.mode == Mode.DND:
            hints.append("Narração: descreva a cena em segunda pessoa; não invente regras mecânicas.")
        elif self.mode == Mode.SIMULATION:
            hints.append("Sim: aplique o incidente ao estado do mundo; evite arco fixo repetido.")
        else:
            hints.append("Coordenador: execute o plano escolhido respeitando políticas em memória.")

        if proposal is not None:
            hints.append(
                f"Batida escolhida: {proposal.event_id} "
                f"(prio={getattr(proposal, 'priority', 0):.2f}, "
                f"brain={getattr(proposal, 'source_brain_id', '?')})"
            )
            tags = list(getattr(proposal, "tags", []) or [])
            if tags:
                hints.append(f"Tags: {', '.join(tags)}")
        else:
            hints.append("Nenhuma proposta (storyteller em throttle ou catálogo vazio).")

        if recalled:
            hints.append("Fatos recuperados das gavetas:")
            for r in recalled[:4]:
                hints.append(f"  - ({r['score']}) {r['content'][:100]}")

        style = self.user.profile.style
        if style != UserStyle.BALANCED:
            hints.append(f"Estilo do usuário: {style.value} — ajuste tom e risco.")

        if player_input:
            hints.append(f"Input: {player_input[:160]}")
        if scene_tags:
            hints.append(f"Cena: {', '.join(scene_tags)}")
        return hints


def _rough_tags(text: str) -> List[str]:
    text_l = (text or "").lower()
    lexicon = {
        "floresta": "forest",
        "forest": "forest",
        "noite": "night",
        "night": "night",
        "combate": "combat",
        "ataque": "combat",
        "npc": "npc",
        "cidade": "city",
        "quest": "quest",
        "missão": "quest",
        "emboscada": "ambush",
        "trilha": "travel",
        "exploro": "exploration",
        "explorar": "exploration",
    }
    found = []
    for k, tag in lexicon.items():
        if k in text_l:
            found.append(tag)
    return list(dict.fromkeys(found))
