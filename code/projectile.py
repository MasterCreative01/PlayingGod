"""
Projectile System - Arrow sprites that fly between warring civilizations.
On impact, spawns a FireEffect at the target location.
"""

import math
import os
import sys
import random
import pygame
from pygame.math import Vector2


def _base_dir():
    """Returns the project root, compatible with PyInstaller bundles."""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ARROW_SPEED = 300       # pixels per second
ARROW_SPREAD = 15       # max random offset from target in pixels
ARROW_SPEED_VARIANCE = 0.4  # +/- speed variation (stagger arrivals)
ARROW_COLOR = (180, 140, 60)  # brownish fallback
ARROW_WIDTH = 10
ARROW_HEIGHT = 3
ARROW_MAX_LIFETIME = 4.0  # safety timeout

# Load arrow asset once
_arrow_asset = None


def _get_arrow_asset():
    global _arrow_asset
    if _arrow_asset is not None:
        return _arrow_asset
    path = os.path.join(_base_dir(), "assets", "effects", "Arrow.png")
    if os.path.exists(path):
        try:
            _arrow_asset = pygame.image.load(path).convert_alpha()
            return _arrow_asset
        except pygame.error:
            pass
    _arrow_asset = False  # sentinel: tried and failed
    return False


class ArrowProjectile(pygame.sprite.Sprite):
    """A small arrow that flies from one position to another."""

    def __init__(self, start_pos, target_pos, groups, fire_groups=None):
        """
        Parameters
        ----------
        start_pos : tuple (x, y)
            Launch position.
        target_pos : tuple (x, y)
            Target position where fire spawns on impact.
        groups : tuple of pygame.sprite.Group
            Sprite groups to add this arrow to.
        fire_groups : tuple of pygame.sprite.Group or None
            Groups to add the FireEffect to on impact.
        """
        super().__init__(*groups)
        self.pos = Vector2(start_pos)
        # Add random spread so arrows don't all land on the same pixel
        self.target = Vector2(
            target_pos[0] + random.uniform(-ARROW_SPREAD, ARROW_SPREAD),
            target_pos[1] + random.uniform(-ARROW_SPREAD, ARROW_SPREAD),
        )
        self.fire_groups = fire_groups or groups

        # Vary speed so arrows stagger their arrivals
        self.speed = ARROW_SPEED * random.uniform(
            1.0 - ARROW_SPEED_VARIANCE, 1.0 + ARROW_SPEED_VARIANCE)

        # Direction and angle
        diff = self.target - self.pos
        dist = diff.length()
        if dist > 0:
            self.direction = diff.normalize()
        else:
            self.direction = Vector2(1, 0)

        angle = math.degrees(math.atan2(-diff.y, diff.x))

        # Build rotated arrow surface from asset or fallback
        asset = _get_arrow_asset()
        if asset:
            base = asset.copy()
        else:
            base = pygame.Surface((ARROW_WIDTH, ARROW_HEIGHT), pygame.SRCALPHA)
            base.fill(ARROW_COLOR)
            pygame.draw.polygon(base, (120, 80, 30), [
                (ARROW_WIDTH, ARROW_HEIGHT // 2),
                (ARROW_WIDTH - 3, 0),
                (ARROW_WIDTH - 3, ARROW_HEIGHT),
            ])
        self.image = pygame.transform.rotate(base, angle)
        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))

        self.lifetime = ARROW_MAX_LIFETIME
        self.arrived = False

    def update(self, dt):
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return

        # Move toward target
        self.pos += self.direction * self.speed * dt

        # Check arrival (within 5 pixels of target)
        if self.pos.distance_to(self.target) < 8:
            self._on_impact()
            return

        self.rect.center = (int(self.pos.x), int(self.pos.y))

    def _on_impact(self):
        """Spawn fire at target and remove arrow."""
        # Import here to avoid circular import (FireEffect is in main.py)
        from main import FireEffect
        FireEffect(self.target.x, self.target.y, self.fire_groups)
        self.kill()
