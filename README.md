# GameMasterFacade

Fachada que compõe:

| Pacote | Papel |
|--------|--------|
| `GenericStorytellerAPI` | O *quê* acontece (Director + micro-cérebros + restrições) |
| `UserMachineLearningAPI` | *Para quem* (perfil e estilo do jogador) |
| `OptimizationControllerAPI` | *Quando* rodar lógica cara |
| `DrawerMemoryAPI` | *O que lembrar* (gavetas associativas) |

Serve para três modos iniciais:

1. **dnd** — Game Master textual orientado a batidas narrativas (regras como tags/restrições; narração fica a cargo do host/LLM)
2. **simulation** — injeção de incidentes adaptativos sem arco viciado
3. **coordinator** — dados + instrução → plano priorizado

Nenhuma dependência de Unity/Godot/Unreal. Um engine pode ser host depois e só consumir esta fachada.

## Layout esperado dos siblings

```
artifacts/
  GenericStorytellerAPI/src
  UserMachineLearningAPI/src
  OptimizationControllerAPI/src
  DrawerMemoryAPI/src
  GameMasterFacade/src   ← este projeto
```

Os exemplos adicionam esses `src` ao `PYTHONPATH` automaticamente.

## Uso mínimo

```python
from game_master import GameMaster, Mode

gm = GameMaster(mode=Mode.DND)
gm.load_rules_tags(["combat", "exploration", "social", "perception"])
gm.memory_put("Jogador evita emboscadas noturnas", tags=["player", "ambush", "negative"], drawers=["player_style"])

result = gm.step(
    player_input="Exploro a trilha na floresta à noite",
    scene_tags=["forest", "night", "travel"],
)
print(result.proposal)   # EventCandidate ou None
print(result.recalled)   # fatos das gavetas
print(result.narration_hints)
gm.commit_outcome(result, outcome="player_suffered", loss_count=1)
```

## Instalação

```bash
# deps locais via path (sem publicar pacotes)
cd GameMasterFacade
PYTHONPATH=src:../GenericStorytellerAPI/src:../UserMachineLearningAPI/src:../OptimizationControllerAPI/src:../DrawerMemoryAPI/src \
  python examples/basic_demo.py
```

## Estrutura

```
src/game_master/
  __init__.py
  facade.py      # GameMaster
  modes.py       # Mode, presets de catálogo/restrições
  result.py      # StepResult
examples/basic_demo.py
tests/test_facade.py
```
