"""
Building System
Agricultural+ civilizations construct buildings on nearby tiles.
PROTOTYPE MODE: No assets. Colored surfaces only.
"""

import pygame
from settings import TILE_SIZE, GAME_AREA_X, BROWN, BLUE, GRAY, WHITE

# Building definitions: (color, cost_wood, cost_stone, label)
BUILDING_DEFS = {
    "farm":  ((180, 200, 80),  10, 0,  "Fm"),
    "house": ((160, 120, 80),  10, 5,  "H"),
    "mine":  ((120, 120, 140),  5, 0,  "Mi"),
}

BUILDING_SIZE = TILE_SIZE - 6  # slightly smaller than a tile


class Building(pygame.sprite.Sprite):
    """A structure built by a civilization on a map tile."""

    def __init__(self, col, row, building_type, owner_civ, groups):
        """
        Parameters
        ----------
        col, row : int
            Grid coordinates where the building is placed.
        building_type : str
            "farm", "house", or "mine".
        owner_civ : Civilization
            The civilization that owns this building.
        groups : tuple of pygame.sprite.Group
            Sprite groups to add to.
        """
        super().__init__(*groups)
        self.col = col
        self.row = row
        self.building_type = building_type
        self.owner = owner_civ

        _color, self.cost_wood, self.cost_stone, _label = BUILDING_DEFS[building_type]

        # Invisible -- buildings exist for game logic but are not drawn
        self.image = pygame.Surface((1, 1), pygame.SRCALPHA)

        # Position centered on tile
        self.rect = self.image.get_rect(
            center=(GAME_AREA_X + col * TILE_SIZE + TILE_SIZE // 2,
                    row * TILE_SIZE + TILE_SIZE // 2)
        )

    @staticmethod
    def can_afford(civ, building_type):
        """Check if a civilization can afford to build this type."""
        _color, cost_w, cost_s, _label = BUILDING_DEFS[building_type]
        return civ.wood >= cost_w and civ.stone >= cost_s

    @staticmethod
    def pay_cost(civ, building_type):
        """Deduct the resource cost from the civilization."""
        _color, cost_w, cost_s, _label = BUILDING_DEFS[building_type]
        civ.wood -= cost_w
        civ.stone -= cost_s
