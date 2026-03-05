# Playing God - God Cursor (Player)
# The player's presence on the map: a grid-snapped selector highlight.
# NO image loading. Surfaces and draw calls only.

import pygame
from settings import TILE_SIZE, WHITE, GAME_AREA_X

HIGHLIGHT_COLOR = (*WHITE, 120)  # semi-transparent white (RGBA)
BORDER_COLOR = (*WHITE, 220)     # brighter border
BORDER_WIDTH = 2


class GodCursor(pygame.sprite.Sprite):
    """Mouse-driven selector that snaps to the tile grid.

    The cursor is drawn as a semi-transparent highlight with a visible
    border so the player can see which tile they are hovering over.
    """

    def __init__(self):
        super().__init__()

        # --- visual surface (SRCALPHA for per-pixel alpha) ---
        self.image = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        self.image.fill(HIGHLIGHT_COLOR)
        pygame.draw.rect(
            self.image,
            BORDER_COLOR,
            self.image.get_rect(),
            BORDER_WIDTH,
        )

        # --- position ---
        self.pos = pygame.math.Vector2(0, 0)
        self.rect = self.image.get_rect(topleft=(0, 0))

        # --- selection state ---
        self.selected_civ = None

    # ------------------------------------------------------------------ update
    def update(self, dt):
        """Snap the cursor to the tile grid under the mouse pointer."""
        mouse_x, mouse_y = pygame.mouse.get_pos()

        # Snap to nearest grid cell (offset by panel)
        grid_x = mouse_x - GAME_AREA_X
        self.pos.x = GAME_AREA_X + (grid_x // TILE_SIZE) * TILE_SIZE
        self.pos.y = (mouse_y // TILE_SIZE) * TILE_SIZE

        self.rect.topleft = (int(self.pos.x), int(self.pos.y))

    # -------------------------------------------------------------- selection
    def select(self, civ):
        """Mark a civilization as selected."""
        self.selected_civ = civ

    def deselect(self):
        """Clear the current selection."""
        self.selected_civ = None

    def grid_pos(self):
        """Return the current tile coordinate as an (col, row) tuple."""
        return int((self.pos.x - GAME_AREA_X) // TILE_SIZE), int(self.pos.y // TILE_SIZE)
