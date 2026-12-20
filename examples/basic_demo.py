#!/usr/bin/env python3
"""Demo dos 3 modos da fachada (standalone)."""

import sys
from pathlib import Path

# siblings on PYTHONPATH
ROOT = Path(__file__).resolve().parents[2]
for name in (
    "GenericStorytellerAPI",
    "UserMachineLearningAPI",
    "OptimizationControllerAPI",
    "DrawerMemoryAPI",
    "GameMasterFacade",
):
    src = ROOT / name / "src"
    if src.is_dir():
        sys.path.insert(0, str(src))

from game_master import GameMaster, Mode
from generic_storyteller import StoryRestriction


def run_dnd() -> None:
    print("=== MODE DND ===")
    gm = GameMaster(mode=Mode.DND)
    gm.load_rules_tags(["perception", "combat", "exploration"])
    gm.memory_put(
        "Jogador evita emboscadas noturnas em floresta",
        tags=["player", "ambush", "forest", "negative", "preference"],
        drawers=["player_style", "trauma"],
        salience=0.9,
        source="player",
    )
    gm.activate_restriction(StoryRestriction.natures_wrath())  # optional spice

    r = gm.step(
        player_input="Exploro a trilha na floresta à noite",
        scene_tags=["forest", "night", "travel"],
    )
    print(r.to_dict())
    gm.commit_outcome(r, outcome="suffered", loss_count=1, mood_delta=-12)
    print("snapshot style:", gm.snapshot()["user"]["style"])


def run_sim() -> None:
    print("\n=== MODE SIMULATION ===")
    gm = GameMaster(mode=Mode.SIMULATION)
    gm.memory_put(
        "Facção Norte hostil após última disputa de recurso",
        tags=["faction", "politics", "negative"],
        drawers=["world_facts"],
        salience=0.8,
    )
    for i in range(3):
        r = gm.step(scene_tags=["region_north", "economy"], custom={"day": i})
        prop = r.proposal.event_id if r.proposal else None
        print(f"  day {i}: {prop} tension={r.tension:.2f}")
        gm.commit_outcome(r, outcome="neutral" if i % 2 == 0 else "thrived", reward_delta=10)


def run_coord() -> None:
    print("\n=== MODE COORDINATOR ===")
    gm = GameMaster(mode=Mode.COORDINATOR)
    gm.set_instruction("Minimizar custo e respeitar política de compliance; entregar relatório em 24h")
    gm.memory_put(
        "Política: não usar dados pessoais sem consentimento",
        tags=["policy", "safe", "compliance"],
        drawers=["rules"],
        salience=1.0,
        pinned=True,
        source="rules",
    )
    r = gm.step(player_input="Preciso processar a base de clientes")
    print(r.to_dict())
    gm.commit_outcome(r, outcome="thrived", reward_delta=5)


if __name__ == "__main__":
    run_dnd()
    run_sim()
    run_coord()
