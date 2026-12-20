"""Tests for GameMasterFacade (requires sibling packages on path)."""

import sys
from pathlib import Path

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


def test_dnd_step_and_outcome():
    gm = GameMaster(mode=Mode.DND)
    gm.memory_put("fato teste", tags=["forest"], drawers=["world_facts"])
    r = gm.step(player_input="exploro a floresta", scene_tags=["forest"])
    assert r.mode == "dnd"
    assert r.tick >= 1
    if r.proposal is not None:
        gm.commit_outcome(r, outcome="thrived", reward_delta=5)
        assert gm.user.profile.sample_count >= 1


def test_coordinator_instruction():
    gm = GameMaster(mode=Mode.COORDINATOR)
    gm.set_instruction("cumprir política e reduzir custo")
    r = gm.step(player_input="executar tarefa")
    assert r.meta.get("instruction")
    assert any("Política" in h or "plano" in h.lower() or "Batida" in h for h in r.narration_hints) or r.proposal is not None


def test_snapshot():
    gm = GameMaster(mode=Mode.SIMULATION)
    s = gm.snapshot()
    assert "tension" in s and "user" in s and "memory_drawers" in s
