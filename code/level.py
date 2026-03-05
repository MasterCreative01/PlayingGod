"""
Level / World Map System
Generates a procedural grid map with land, water, and resource nodes.
FINISHING MODE: Uses loaded tile and resource assets from assets/Tilesets/.
"""

import random
import pygame
from settings import (
    TILE_SIZE, MAP_WIDTH, MAP_HEIGHT, GAME_AREA_X,
    SAND, WATER_BLUE, DARK_GREEN, LIGHT_GREEN, GRAY,
)
from code.assets import get_land_tile, get_water_tile, get_resource_image

# ---------------------------------------------------------------------------
# Resource replenishment settings
# ---------------------------------------------------------------------------
WOOD_REPLENISH_RATE = 0.02   # units restored per second
FOOD_REPLENISH_RATE = 0.03   # units restored per second
STONE_REPLENISH_RATE = 0.0   # stone does NOT replenish

RESOURCE_MAX = 100  # max amount a single node can hold

# How densely resources are scattered (probability per land tile)
WOOD_DENSITY = 0.08
FOOD_DENSITY = 0.06
STONE_DENSITY = 0.04


# ===========================================================================
# Tile Sprite
# ===========================================================================
class Tile(pygame.sprite.Sprite):
    """A single map tile (land or water)."""

    def __init__(self, col, row, tile_type, groups):
        """
        Parameters
        ----------
        col, row : int
            Grid coordinates.
        tile_type : str
            "land" or "water".
        groups : tuple of pygame.sprite.Group
            Sprite groups this tile belongs to.
        """
        super().__init__(*groups)
        self.tile_type = tile_type
        self.col = col
        self.row = row

        # Visual ---------------------------------------------------------
        getter = get_land_tile if tile_type == "land" else get_water_tile
        tile_img = getter()
        if tile_img is not None:
            # Tile images are half TILE_SIZE; fill a 2x2 grid for variety
            half = TILE_SIZE // 2
            self.image = pygame.Surface((TILE_SIZE, TILE_SIZE))
            for ty in range(2):
                for tx in range(2):
                    self.image.blit(getter(), (tx * half, ty * half))
        else:
            self.image = pygame.Surface((TILE_SIZE, TILE_SIZE))
            color = SAND if tile_type == "land" else WATER_BLUE
            self.image.fill(color)

        # Position -------------------------------------------------------
        self.rect = self.image.get_rect(
            topleft=(GAME_AREA_X + col * TILE_SIZE, row * TILE_SIZE)
        )


# ===========================================================================
# Resource Sprite
# ===========================================================================
class Resource(pygame.sprite.Sprite):
    """A harvestable resource node placed on a land tile."""

    def __init__(self, col, row, resource_type, groups):
        """
        Parameters
        ----------
        col, row : int
            Grid coordinates (same as the parent land tile).
        resource_type : str
            "wood", "food", or "stone".
        groups : tuple of pygame.sprite.Group
            Sprite groups this resource belongs to.
        """
        super().__init__(*groups)
        self.resource_type = resource_type
        self.col = col
        self.row = row
        self.amount = RESOURCE_MAX

        # Color lookup
        _colors = {
            "wood": DARK_GREEN,
            "food": LIGHT_GREEN,
            "stone": GRAY,
        }
        self.color = _colors[resource_type]

        # Replenish rate
        _rates = {
            "wood": WOOD_REPLENISH_RATE,
            "food": FOOD_REPLENISH_RATE,
            "stone": STONE_REPLENISH_RATE,
        }
        self.replenish_rate = _rates[resource_type]

        # Visual -- smaller surface so the underlying tile shows around it
        size = TILE_SIZE - 4
        res_img = get_resource_image(resource_type, size)
        if res_img is not None:
            self.image = res_img.copy()
        else:
            self.image = pygame.Surface((size, size))
            self.image.fill(self.color)

        # Position (centered on the tile, offset by panel)
        self.rect = self.image.get_rect(
            center=(GAME_AREA_X + col * TILE_SIZE + TILE_SIZE // 2,
                    row * TILE_SIZE + TILE_SIZE // 2)
        )

    # ------------------------------------------------------------------
    def harvest(self, amount):
        """Remove up to *amount* from this node. Returns actual harvested."""
        taken = min(amount, self.amount)
        self.amount -= taken
        if self.amount <= 0:
            self.amount = 0
            # Make the sprite translucent but keep it for replenishment
            self.image.set_alpha(60)
        return taken

    # ------------------------------------------------------------------
    def update(self, dt):
        """Slowly replenish the resource (except stone)."""
        if self.replenish_rate > 0 and self.amount < RESOURCE_MAX:
            self.amount += self.replenish_rate * dt
            if self.amount > RESOURCE_MAX:
                self.amount = RESOURCE_MAX
            # Restore visibility once some amount has returned
            if self.amount > 10:
                self.image.set_alpha(255)


# ===========================================================================
# Level (World Map)
# ===========================================================================
class Level:
    """Procedurally generated grid map with tiles and resources."""

    def __init__(self, all_sprites):
        """
        Parameters
        ----------
        all_sprites : pygame.sprite.Group
            The main drawing group; tiles and resources are added to it.
        """
        self.all_sprites = all_sprites

        # Separate groups for easy querying
        self.tile_sprites = pygame.sprite.Group()
        self.resource_sprites = pygame.sprite.Group()

        # 2-D grid storing tile type strings ("land" / "water")
        self.grid = []

        # Spatial index: (col, row) -> list of Resource sprites
        self._resource_map = {}

        # Build the world
        self.generate()

    # ------------------------------------------------------------------
    # Map generation
    # ------------------------------------------------------------------
    def generate(self):
        """Create the grid, tile sprites, and resource sprites."""
        # Step 1 -- start with all land
        self.grid = [
            ["land" for _ in range(MAP_WIDTH)]
            for _ in range(MAP_HEIGHT)
        ]

        # Step 2 -- carve 2-3 water bodies (random blobs)
        num_bodies = random.randint(2, 3)
        for _ in range(num_bodies):
            self._carve_water_body()

        # Step 3 -- instantiate Tile sprites
        for row in range(MAP_HEIGHT):
            for col in range(MAP_WIDTH):
                tile_type = self.grid[row][col]
                Tile(col, row, tile_type,
                     (self.all_sprites, self.tile_sprites))

        # Step 4 -- scatter resource nodes on land tiles
        self._resource_map = {}
        for row in range(MAP_HEIGHT):
            for col in range(MAP_WIDTH):
                if self.grid[row][col] != "land":
                    continue
                roll = random.random()
                res = None
                if roll < WOOD_DENSITY:
                    res = Resource(col, row, "wood",
                                   (self.all_sprites, self.resource_sprites))
                elif roll < WOOD_DENSITY + FOOD_DENSITY:
                    res = Resource(col, row, "food",
                                   (self.all_sprites, self.resource_sprites))
                elif roll < WOOD_DENSITY + FOOD_DENSITY + STONE_DENSITY:
                    res = Resource(col, row, "stone",
                                   (self.all_sprites, self.resource_sprites))
                if res is not None:
                    self._resource_map.setdefault((col, row), []).append(res)

    # ------------------------------------------------------------------
    def _count_land(self):
        """Return the number of land tiles in the grid."""
        return sum(1 for row in self.grid for t in row if t == "land")

    def _carve_water_body(self):
        """Carve a roughly rectangular water body with fuzzy edges.
        Skips carving if it would leave less than 60% of the map as land."""
        total_tiles = MAP_WIDTH * MAP_HEIGHT
        min_land = int(total_tiles * 0.60)

        w = random.randint(MAP_WIDTH // 8, MAP_WIDTH // 4)
        h = random.randint(MAP_HEIGHT // 6, MAP_HEIGHT // 3)
        x0 = random.randint(0, MAP_WIDTH - w)
        y0 = random.randint(0, MAP_HEIGHT - h)

        # Count how many NEW water tiles this would create
        new_water = 0
        for row in range(y0, y0 + h):
            for col in range(x0, x0 + w):
                if self.grid[row][col] == "land":
                    new_water += 1

        if self._count_land() - new_water < min_land:
            return  # skip to preserve land

        for row in range(y0, y0 + h):
            for col in range(x0, x0 + w):
                # Fuzzy edges: 30 % chance to skip tiles on the perimeter
                on_edge = (row == y0 or row == y0 + h - 1
                           or col == x0 or col == x0 + w - 1)
                if on_edge and random.random() < 0.30:
                    continue
                self.grid[row][col] = "water"

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def tile_at(self, col, row):
        """Return the tile type string at grid position (col, row)."""
        if 0 <= row < MAP_HEIGHT and 0 <= col < MAP_WIDTH:
            return self.grid[row][col]
        return None

    def resources_at(self, col, row):
        """Return a list of Resource sprites sitting on (col, row)."""
        return self._resource_map.get((col, row), [])
