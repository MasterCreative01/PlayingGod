# Playing God

A god-game simulation built with Pygame where you act as a deity guiding AI-driven civilizations from the Tribal Age to the City Age.

## Requirements

- Python 3.10+
- Pygame 2.x

## Setup

1. Clone or download the repository.
2. Install dependencies:
   ```
   pip install pygame
   ```
3. Run the game:
   ```
   python main.py
   ```

## How to Play

You are a god watching over competing civilizations. Each in-game year, civilizations may send you prayers — requests for food, prosperity, rain, or divine smiting. Grant or deny them to shape the world.

### Controls

| Input | Action |
|-------|--------|
| Left Click | Interact (grant/deny prayers, select civilizations, navigate menus) |
| Escape | Pause / Unpause |
| L | Toggle event log |

### Civilization Phases

Civilizations evolve through four phases as their population grows:

1. **Tribal** — Small nomadic groups that forage for food. Cannot build or store resources.
2. **Agricultural** — Settled civilizations that build farms, houses, and mines. Farms require rain or nearby water to produce food.
3. **Town** — A government is established (Dictatorship or Democracy), each with unique trade-offs.
4. **City** — Walls are constructed for defense. Conquer other civilizations to achieve victory.

### Victory Condition

Guide a civilization to conquer 3 others, or see who dominates after 100 in-game years.

## Project Structure

```
main.py          — Game loop, state machine (Menu, Game, GameOver), UI
settings.py      — Global constants (screen size, colors, balance values)
code/
  assets.py      — Asset loader with caching (sprites, tiles, sounds)
  building.py    — Farm, house, and mine logic
  civilization.py— Civilization AI, phases, growth, combat
  level.py       — Procedural map generation (land, water, resources)
  player.py      — God cursor
  prayer.py      — Prayer generation and context-aware requests
  projectile.py  — Arrow and fire visual effects for wars
assets/
  Civ_animations/— Animated sprites for each civilization color and phase
  Tilesets/       — Grass, water, forest, and rock tile images
  effects/        — Arrow and fire effect sprites
  sounds/         — Sound effects (war, advancement, death, etc.)
tests/
  crash_test.py  — Automated smoke test
```

## Running Tests

```
python tests/crash_test.py
```

This runs a headless boot-and-update check to verify the game launches without crashing.
