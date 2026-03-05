"""
Cloud & Rain System
Translucent clouds drift across the map. Uses the left frame of
Cloud Canopy.png (48x48) scaled up as the cloud image.
When a Rain prayer is granted a cloud flies to the civ and rains on it.
Ambient clouds also drift across for atmosphere.
"""

import os
import sys
import random
import pygame
from pygame.math import Vector2
from settings import TILE_SIZE, GAME_AREA_X, MAP_WIDTH, MAP_HEIGHT, HEIGHT


def _base_dir():
    """Returns the project root, compatible with PyInstaller bundles."""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------------
# Asset paths
# ---------------------------------------------------------------------------
_ASSET_DIR = os.path.join(_base_dir(), "assets", "effects")
_CLOUD_PATH = os.path.join(_ASSET_DIR, "Cloud Canopy.png")
_RAIN_PATH = os.path.join(_ASSET_DIR, "rain_drops-01.png")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CLOUD_SRC_SIZE = 48                   # left frame is 48x48 in the sheet
CLOUD_SCALE = TILE_SIZE * 4           # display size
CLOUD_ALPHA = 150                     # translucency
CLOUD_SPEED = 25                      # px/s ambient drift
CLOUD_RAIN_SPEED = 60                 # px/s toward rain target
CLOUD_RAIN_DURATION = 4.0
CLOUD_AMBIENT_LIFETIME = 40.0

RAIN_DROP_SIZE = 32
RAIN_DROP_SPEED = 180
RAIN_DROP_LIFETIME = 1.2
RAIN_SPAWN_RATE = 0.08

# ---------------------------------------------------------------------------
# Asset caches
# ---------------------------------------------------------------------------
_cloud_image = None
_rain_image = None


def _load_cloud_image():
    """Load the left tile of Cloud Canopy.png, scale it, and cache."""
    global _cloud_image
    if _cloud_image is not None:
        return _cloud_image

    if os.path.exists(_CLOUD_PATH):
        try:
            sheet = pygame.image.load(_CLOUD_PATH).convert_alpha()
            frame = sheet.subsurface((0, 0, CLOUD_SRC_SIZE, CLOUD_SRC_SIZE))
            _cloud_image = pygame.transform.scale(frame,
                                                  (CLOUD_SCALE, CLOUD_SCALE))
            return _cloud_image
        except pygame.error:
            pass

    # Fallback
    _cloud_image = pygame.Surface((CLOUD_SCALE, CLOUD_SCALE), pygame.SRCALPHA)
    _cloud_image.fill((220, 220, 240, CLOUD_ALPHA))
    return _cloud_image


def _load_rain_image():
    """Load and cache the rain drops texture."""
    global _rain_image
    if _rain_image is not None:
        return _rain_image

    if os.path.exists(_RAIN_PATH):
        try:
            img = pygame.image.load(_RAIN_PATH).convert_alpha()
            _rain_image = pygame.transform.scale(img,
                                                 (RAIN_DROP_SIZE, RAIN_DROP_SIZE))
            return _rain_image
        except pygame.error:
            pass

    _rain_image = pygame.Surface((RAIN_DROP_SIZE, RAIN_DROP_SIZE), pygame.SRCALPHA)
    _rain_image.fill((100, 160, 255, 180))
    return _rain_image


# ===========================================================================
# Cloud Sprite
# ===========================================================================
class Cloud(pygame.sprite.Sprite):
    """A translucent cloud that drifts across the map.

    Parameters
    ----------
    x, y : float
        Starting position.
    groups : tuple of pygame.sprite.Group
    target_civ : Civilization or None
        If set, cloud moves toward the civ and rains on it.
    rain_groups : tuple of pygame.sprite.Group or None
        Groups to add RainDrop sprites to.
    """

    def __init__(self, x, y, groups, target_civ=None, rain_groups=None):
        super().__init__(*groups)

        self.image = _load_cloud_image().copy()
        self.image.set_alpha(CLOUD_ALPHA)

        self.cloud_w = self.image.get_width()
        self.cloud_h = self.image.get_height()

        self.pos = Vector2(x, y)
        self.rect = self.image.get_rect(topleft=(int(x), int(y)))

        self.target_civ = target_civ
        self.rain_groups = rain_groups or groups
        self.raining = False
        self.rain_timer = 0.0
        self.rain_spawn_timer = 0.0

        if target_civ is not None:
            self.speed = CLOUD_RAIN_SPEED
            self.lifetime = 60.0
        else:
            self.speed = CLOUD_SPEED
            self.lifetime = CLOUD_AMBIENT_LIFETIME

        self.vel = Vector2(self.speed, 0)

    def update(self, dt):
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return

        # --- Movement ---
        if self.target_civ is not None and not self.raining:
            if self.target_civ.alive:
                target = Vector2(
                    self.target_civ.rect.centerx - self.cloud_w // 2,
                    self.target_civ.rect.top - self.cloud_h - TILE_SIZE)
                diff = target - self.pos
                dist = diff.length()
                if dist < 10:
                    self.raining = True
                    self.rain_timer = CLOUD_RAIN_DURATION
                    self.vel = Vector2(0, 0)
                else:
                    self.vel = diff.normalize() * self.speed
            else:
                self.target_civ = None
                self.vel = Vector2(CLOUD_SPEED, 0)

        self.pos += self.vel * dt
        self.rect.topleft = (int(self.pos.x), int(self.pos.y))

        # --- Raining ---
        if self.raining:
            self.rain_timer -= dt
            self.rain_spawn_timer -= dt
            if self.rain_spawn_timer <= 0:
                self.rain_spawn_timer = RAIN_SPAWN_RATE
                self._spawn_rain_drop()
            if self.rain_timer <= 0:
                self.raining = False
                self.target_civ = None
                self.vel = Vector2(CLOUD_SPEED, 0)
                self.lifetime = 8.0

        # Despawn if off-screen right
        map_right = GAME_AREA_X + MAP_WIDTH * TILE_SIZE + self.cloud_w
        if self.pos.x > map_right:
            self.kill()

    def _spawn_rain_drop(self):
        """Spawn a rain drop from a random position under the cloud."""
        rx = self.pos.x + random.uniform(0, self.cloud_w)
        ry = self.pos.y + self.cloud_h
        RainDrop(rx, ry, self.rain_groups)


# ===========================================================================
# RainDrop Sprite
# ===========================================================================
class RainDrop(pygame.sprite.Sprite):
    """A single rain drop that falls and fades out."""

    def __init__(self, x, y, groups):
        super().__init__(*groups)
        self.image = _load_rain_image().copy()
        self.pos = Vector2(x, y)
        self.rect = self.image.get_rect(center=(int(x), int(y)))
        self.lifetime = RAIN_DROP_LIFETIME
        self.max_lifetime = RAIN_DROP_LIFETIME

    def update(self, dt):
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return

        self.pos.y += RAIN_DROP_SPEED * dt
        self.rect.center = (int(self.pos.x), int(self.pos.y))

        new_alpha = max(0, int(200 * (self.lifetime / self.max_lifetime)))
        old_alpha = getattr(self, '_last_alpha', 200)
        if abs(new_alpha - old_alpha) >= 10:
            self.image = _load_rain_image().copy()
            self.image.set_alpha(new_alpha)
            self._last_alpha = new_alpha

        if self.pos.y > HEIGHT:
            self.kill()
