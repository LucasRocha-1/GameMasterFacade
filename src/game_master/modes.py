"""Operating modes and catalog/restriction presets."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Tuple


class Mode(str, Enum):
    DND = "dnd"
    SIMULATION = "simulation"
    COORDINATOR = "coordinator"


# event_id -> (tags, base_priority)
CatalogPreset = Dict[str, Tuple[List[str], float]]


DND_CATALOG: CatalogPreset = {
    "ambush": (["combat", "ambush", "threat"], 0.65),
    "skill_challenge": (["exploration", "skill", "perception"], 0.55),
    "social_tension": (["social", "npc", "dialogue"], 0.5),
    "discovery_clue": (["exploration", "quest", "clue"], 0.55),
    "rest_opportunity": (["rest", "safe"], 0.35),
    "trap": (["exploration", "trap", "threat"], 0.5),
    "random_encounter": (["combat", "random"], 0.45),
    "narrative_beat": (["narrative", "story"], 0.4),
}

SIM_CATALOG: CatalogPreset = {
    "weather_shift": (["natural", "weather"], 0.45),
    "faction_pressure": (["social", "faction", "politics"], 0.55),
    "resource_shock": (["economy", "resource"], 0.5),
    "migration_wave": (["natural", "social", "migration"], 0.5),
    "raid_pressure": (["combat", "raid"], 0.6),
    "quiet_growth": (["economy", "calm"], 0.3),
    "anomaly_event": (["anomaly", "horror"], 0.4),
}

COORD_CATALOG: CatalogPreset = {
    "plan_cheap": (["plan", "cost_low", "safe"], 0.4),
    "plan_balanced": (["plan", "balanced"], 0.55),
    "plan_aggressive": (["plan", "cost_high", "fast"], 0.5),
    "plan_compliant": (["plan", "policy", "safe"], 0.6),
    "plan_explore": (["plan", "explore", "risk"], 0.45),
    "defer_work": (["plan", "defer", "background"], 0.25),
}


def catalog_for(mode: Mode) -> CatalogPreset:
    return {
        Mode.DND: DND_CATALOG,
        Mode.SIMULATION: SIM_CATALOG,
        Mode.COORDINATOR: COORD_CATALOG,
    }[mode]


def default_micro_specs(mode: Mode) -> List[Tuple[str, str, List[str], float]]:
    """id, role_name, preferred_tags, base_priority"""
    if mode == Mode.DND:
        return [
            ("combat", "combat", ["combat", "ambush", "threat"], 0.6),
            ("explore", "narrative", ["exploration", "quest", "clue"], 0.55),
            ("social", "social", ["social", "npc", "dialogue"], 0.5),
        ]
    if mode == Mode.SIMULATION:
        return [
            ("nature", "cross_mod", ["natural", "weather"], 0.5),
            ("politics", "social", ["faction", "politics", "social"], 0.55),
            ("threat", "combat", ["combat", "raid", "anomaly"], 0.6),
            ("economy", "economy", ["economy", "resource"], 0.5),
        ]
    return [
        ("cost", "economy", ["cost_low", "balanced", "defer"], 0.5),
        ("speed", "combat", ["fast", "cost_high"], 0.5),
        ("policy", "social", ["policy", "safe", "compliant"], 0.55),
        ("explore", "narrative", ["explore", "risk"], 0.45),
    ]
