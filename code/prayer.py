"""
Prayer System
Prayers appear as small colored bubbles above civilizations once per year.
The player clicks them to grant divine aid.
PROTOTYPE MODE: No assets. Colored surfaces only.
"""

import pygame
import random
from settings import TILE_SIZE, WHITE, BLACK

# Prayer type -> display color
PRAYER_COLORS = {
    "food":       (100, 220, 100),   # green
    "prosperity": (220, 200, 50),    # gold
    "rain":       (80, 160, 255),    # blue
    "smite":      (255, 80, 80),     # red
}

PRAYER_LABELS = {
    "food":       "F",
    "prosperity": "P",
    "rain":       "R",
    "smite":      "S",
}

PRAYER_SIZE = 20
PRAYER_FLOAT_OFFSET = -30  # pixels above the civ
PRAYER_LIFETIME = 15.0     # seconds before prayer expires


class Prayer(pygame.sprite.Sprite):
    """A clickable prayer bubble that floats above a civilization."""

    _font = None

    @classmethod
    def _get_font(cls):
        if cls._font is None:
            cls._font = pygame.font.Font(None, 18)
        return cls._font

    def __init__(self, civ, prayer_type, groups):
        super().__init__(*groups)
        self.civ = civ
        self.prayer_type = prayer_type
        self.lifetime = PRAYER_LIFETIME

        # Visual: small colored square with a letter
        self.image = pygame.Surface((PRAYER_SIZE, PRAYER_SIZE), pygame.SRCALPHA)
        color = PRAYER_COLORS[prayer_type]
        self.image.fill(color)

        # Draw label letter
        font = self._get_font()
        label = font.render(PRAYER_LABELS[prayer_type], True, BLACK)
        lrect = label.get_rect(center=(PRAYER_SIZE // 2, PRAYER_SIZE // 2))
        self.image.blit(label, lrect)

        # Border
        pygame.draw.rect(self.image, WHITE, self.image.get_rect(), 1)

        # Position above the civ
        self.rect = self.image.get_rect()
        self._sync_position()

    def _sync_position(self):
        """Keep the prayer floating above its civilization."""
        self.rect.centerx = self.civ.rect.centerx
        self.rect.bottom = self.civ.rect.top + PRAYER_FLOAT_OFFSET

    def update(self, dt):
        self.lifetime -= dt
        if self.lifetime <= 0 or not self.civ.alive:
            self.kill()
            return
        self._sync_position()

        # Pulse alpha for attention
        alpha = 180 + int(75 * abs(((self.lifetime * 3) % 2) - 1))
        self.image.set_alpha(min(255, alpha))

    @staticmethod
    def choose_type(civ):
        """Pick a prayer type weighted by the civ's current needs."""
        weights = []

        # Food: high weight when starving, low when well-fed
        food_per_pop = civ.food / max(1, civ.population)
        if food_per_pop < 1:
            weights.append(("food", 6))
        elif food_per_pop < 3:
            weights.append(("food", 3))
        else:
            weights.append(("food", 1))

        # Prosperity: higher when population is small for the phase
        if civ.phase == "tribal" and civ.population < 5:
            weights.append(("prosperity", 4))
        elif civ.phase == "agricultural" and civ.population < 12:
            weights.append(("prosperity", 3))
        else:
            weights.append(("prosperity", 1))

        # Rain: only for agricultural+ civs that have farms
        if civ.phase != "tribal" and not civ.has_rain:
            num_farms = sum(1 for b in civ.buildings if b.building_type == "farm")
            if num_farms > 0:
                weights.append(("rain", 3))
            else:
                weights.append(("rain", 1))

        # Smite: ONLY when actively at war
        if getattr(civ, "at_war", False):
            weights.append(("smite", 4))

        types, ws = zip(*weights)
        return random.choices(types, weights=ws, k=1)[0]

    @staticmethod
    def request_name(prayer_type):
        """Human-readable name for the prayer type."""
        return {
            "food": "Food",
            "prosperity": "Prosperity",
            "rain": "Rain",
            "smite": "Divine Smiting",
        }.get(prayer_type, prayer_type)

    @staticmethod
    def reason_text(civ, prayer_type):
        """Generate a reason string based on civ state and prayer type."""
        if prayer_type == "food":
            if civ.food <= 0:
                return f"our {civ.population} people are starving — we have no food left"
            elif civ.food < civ.population:
                return f"we have only {civ.food} food for {civ.population} mouths"
            else:
                return "we wish to stockpile food before winter comes"
        elif prayer_type == "prosperity":
            if civ.phase == "tribal" and civ.population < 5:
                return f"we are only {civ.population} souls — we need more to survive"
            elif civ.population < 12:
                return f"with only {civ.population} people, we cannot grow our {civ.phase} settlement"
            else:
                return "bless us with new life so our civilization may flourish"
        elif prayer_type == "rain":
            num_farms = sum(1 for b in civ.buildings if b.building_type == "farm")
            if num_farms > 0:
                return f"our {num_farms} farm(s) will wither without rain"
            else:
                return "the land is parched and we need water to grow crops"
        elif prayer_type == "smite":
            return "we are at war — grant us divine strength to crush our enemies"
        return "we humbly ask for your blessing"
