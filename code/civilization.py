import pygame
import random
from pygame.math import Vector2
from settings import (
    TILE_SIZE, MAP_WIDTH, MAP_HEIGHT, GREEN, BLUE, RED,
    YEAR_DURATION, FOOD_PER_CITIZEN,
    TRIBAL_GROWTH, TRIBAL_DEATH, CIVIL_GROWTH, CIVIL_DEATH,
    DEFECTION_THRESHOLD, DEFECTION_MIN_SPLIT,
    CIV_COLORS, GAME_AREA_X,
)
from code.building import Building
from code.assets import get_civ_frames

# Phase definitions: (color, size_multiplier)
# Multipliers sized to fit actual assets: tribal 90x90, village 500x500, town 90x90, city 500x500
PHASE_CONFIG = {
    "tribal":       (GREEN, 1),
    "agricultural": (BLUE,  2),
    "town":         (RED,   2),
    "city":         (RED,   3),
}

# Population thresholds to advance phase
PHASE_THRESHOLDS = {
    "tribal":       15,  # advance to agricultural at pop >= 15
    "agricultural": 25,  # advance to town at pop >= 25
    "town":         40,  # advance to city at pop >= 40
}

# Population thresholds to DEMOTE phase (lower than promotion for hysteresis)
PHASE_DEMOTION = {
    "agricultural": 4,   # demote to tribal if pop < 4
    "town":         12,  # demote to agricultural if pop < 12
    "city":         25,  # demote to town if pop < 25
}

WANDER_SPEED = 20  # pixels per second for tribal wandering
WANDER_INTERVAL = 2.0  # seconds between direction changes

# ---------------------------------------------------------------------------
# Procedural civilization name generator
# ---------------------------------------------------------------------------
_PREFIXES = [
    "Tor", "Kel", "Myr", "Val", "Ash", "Dra", "Zan", "Ith",
    "Kor", "Bel", "Sar", "Nym", "Gal", "Eld", "Thal", "Mor",
    "Fen", "Lor", "Hav", "Ryn", "Oth", "Ven", "Zul", "Ard",
    "Cyr", "Dun", "Gar", "Ira", "Jes", "Kha", "Nex", "Pyr",
]
_MIDDLES = [
    "va", "da", "ri", "lo", "na", "th", "ar", "en", "os",
    "is", "an", "el", "or", "um", "al", "as", "ir", "on",
    "", "", "", "",  # empty for shorter names
]
_SUFFIXES = [
    "nia", "ros", "dan", "heim", "gar", "oth", "ium", "ara",
    "lis", "ven", "dor", "rak", "mir", "thos", "por", "zar",
    "ka", "sha", "tai", "mund", "gard", "fell", "wyn", "dale",
]
_used_names = set()


def _generate_name():
    """Generate a unique civilization name."""
    for _ in range(100):
        name = random.choice(_PREFIXES) + random.choice(_MIDDLES) + random.choice(_SUFFIXES)
        if name not in _used_names:
            _used_names.add(name)
            return name
    # Fallback
    fallback = f"Tribe-{len(_used_names) + 1}"
    _used_names.add(fallback)
    return fallback


class Civilization(pygame.sprite.Sprite):
    """A civilization entity that grows through phases over time."""

    _next_color_index = 0
    _next_id = 1

    @classmethod
    def reset_counters(cls):
        cls._next_color_index = 0
        cls._next_id = 1
        _used_names.clear()

    def __init__(self, groups, x, y, population=None, level=None, color=None,
                 building_groups=None, on_notify=None):
        super().__init__(groups)

        # Notification callback: on_notify(text, color)
        self._on_notify = on_notify

        # Unique identity & color
        self.civ_id = Civilization._next_id
        Civilization._next_id += 1
        if color is not None:
            self.color = color
        else:
            self.color = CIV_COLORS[Civilization._next_color_index % len(CIV_COLORS)]
            Civilization._next_color_index += 1
        self.name = _generate_name()

        # Core attributes
        self.population = population if population is not None else random.randint(5, 10)
        self.food = self.population * 3  # start with a small food buffer
        self.wood = 0
        self.stone = 0
        self.phase = "tribal"
        self.alive = True

        # Reference to the level for bounds/land checking
        self.level = level

        # Position / velocity via Vector2
        self.pos = Vector2(x, y)
        self.vel = Vector2(0, 0)

        # Buildings
        self.buildings = []       # list of Building sprites owned
        self.has_rain = False     # set by Rain prayer, consumed by farms
        self.has_wall = False     # built automatically in city phase
        self.conquests = 0        # number of civs conquered
        self.war_bonus = 0        # accumulated from Smite prayers

        # Government (set when reaching town phase)
        self.government = None    # "dictatorship" or "democracy"
        self.leader_timer = 0     # years the current leader has served
        self.revolt_pending = False

        # Age tracking & war status
        self.birth_year = 0       # set by Game after spawning
        self.wars_fought = 0      # total wars participated in
        self.at_war = False       # currently in a war (visual flag, resets each year)

        # Sprite groups reference (needed to spawn buildings)
        self._building_groups = building_groups or groups

        # Timers
        self.wander_timer = 0.0

        # Animation state
        self.frames = []
        self.frame_index = 0
        self.anim_timer = 0.0
        self.anim_speed = 0.15  # seconds per frame
        self.facing_left = False

        # Build the initial visual and rect
        self._update_visual()
        self.rect = self.image.get_rect(topleft=(int(self.pos.x), int(self.pos.y)))

    # ------------------------------------------------------------------
    # Visual
    # ------------------------------------------------------------------
    def _update_visual(self):
        """Rebuild self.image based on current phase, using loaded assets."""
        _phase_color, multiplier = PHASE_CONFIG[self.phase]
        size = TILE_SIZE * multiplier

        # Load frames from asset loader (cached)
        self.frames = get_civ_frames(self.color, self.phase, size)
        self.frame_index = 0

        # Set current frame as image
        self.image = self.frames[0].copy()

        # Draw wall border if city has walls
        if self.has_wall:
            pygame.draw.rect(self.image, (180, 180, 180), self.image.get_rect(), 3)

        # Keep the rect anchored at the same topleft when resizing
        old_topleft = getattr(self, "rect", None)
        if old_topleft is not None:
            old_topleft = self.rect.topleft
        self.rect = self.image.get_rect()
        if old_topleft is not None:
            self.rect.topleft = old_topleft
        # Clamp position after resize (sprite may now extend off-map)
        self._clamp_to_map()
        self.rect.topleft = (int(self.pos.x), int(self.pos.y))

    def _clamp_to_map(self):
        """Clamp position so the entire sprite stays within map bounds."""
        _phase_color, multiplier = PHASE_CONFIG[self.phase]
        size = TILE_SIZE * multiplier
        min_x = GAME_AREA_X
        max_x = GAME_AREA_X + MAP_WIDTH * TILE_SIZE - size
        min_y = 0
        max_y = MAP_HEIGHT * TILE_SIZE - size
        self.pos.x = max(min_x, min(self.pos.x, max_x))
        self.pos.y = max(min_y, min(self.pos.y, max_y))

    # ------------------------------------------------------------------
    # Update loop
    # ------------------------------------------------------------------
    def update(self, dt):
        if not self.alive:
            return

        # Tribal wander movement (biased toward nearby food)
        if self.phase == "tribal":
            self.wander_timer -= dt
            if self.wander_timer <= 0:
                self.wander_timer = WANDER_INTERVAL
                food_dir = self._find_nearby_food()
                if food_dir:
                    # Bias toward food with some randomness
                    jitter = Vector2(random.uniform(-0.3, 0.3),
                                    random.uniform(-0.3, 0.3))
                    self.vel = (food_dir + jitter).normalize() * WANDER_SPEED
                else:
                    angle = random.uniform(0, 360)
                    direction = Vector2(1, 0).rotate(angle)
                    self.vel = direction * WANDER_SPEED

            self.pos += self.vel * dt

            # Clamp to map bounds (accounts for sprite size)
            self._clamp_to_map()

            # Bounce off water: if current tile is water, reverse direction
            if self.level:
                col = int((self.pos.x - GAME_AREA_X) // TILE_SIZE)
                row = int(self.pos.y // TILE_SIZE)
                if self.level.tile_at(col, row) == "water":
                    self.vel = -self.vel
                    self.pos += self.vel * dt

        # Animation cycling (tribal has multiple frames)
        if len(self.frames) > 1:
            self.anim_timer += dt
            if self.anim_timer >= self.anim_speed:
                self.anim_timer -= self.anim_speed
                self.frame_index = (self.frame_index + 1) % len(self.frames)
            # Flip horizontally when moving left
            frame = self.frames[self.frame_index]
            if self.vel.x < 0:
                self.image = pygame.transform.flip(frame, True, False)
            else:
                self.image = frame

        # Sync rect to position
        self.rect.topleft = (int(self.pos.x), int(self.pos.y))

    # ------------------------------------------------------------------
    # Year tick -- called once per in-game year
    # ------------------------------------------------------------------
    def year_tick(self):
        if not self.alive:
            return

        # --- Consumption ---
        self.food -= self.population * FOOD_PER_CITIZEN
        if self.food < 0:
            # Starvation: lose citizens proportional to deficit
            starved = min(self.population, abs(self.food))
            self.population -= max(1, int(starved))
            self.food = 0

        # --- Death check ---
        if self.population <= 0:
            self._emit(f"{self.name} has perished!", (200, 50, 50))
            self.alive = False
            self.kill()
            return

        # Pick growth/death rates based on phase
        if self.phase == "tribal":
            growth_rate = TRIBAL_GROWTH
            death_rate = TRIBAL_DEATH
        else:
            growth_rate = CIVIL_GROWTH
            death_rate = CIVIL_DEATH

        # --- Random growth ---
        if random.random() < growth_rate:
            self.population += random.randint(1, 2)

        # --- Random death ---
        if random.random() < death_rate:
            self.population -= 1
            if self.population <= 0:
                self.alive = False
                self.kill()
                return

        # --- Defection / splitting ---
        if self.population > DEFECTION_THRESHOLD and random.random() < 0.03:
            split_count = max(DEFECTION_MIN_SPLIT,
                              random.randint(DEFECTION_MIN_SPLIT, self.population // 2))
            self.population -= split_count

            if self.phase != "tribal":
                # Violent defection: random combat between parent and splitters
                parent_losses = random.randint(0, split_count // 2)
                rebel_losses = random.randint(0, split_count // 2)
                self.population -= parent_losses
                split_count -= rebel_losses

                # If >75% of rebels die, survivors merge back
                if rebel_losses > 0 and rebel_losses / (rebel_losses + split_count) > 0.75:
                    self.population += split_count
                    split_count = 0
                    # Fire visual flag
                    self._pending_fire = True

                if self.population <= 0:
                    self.alive = False
                    self.kill()
                    return

            if split_count >= DEFECTION_MIN_SPLIT:
                self._pending_split = split_count
                self._pending_split_color = self.color
                self._emit(f"Defection in {self.name}! {split_count} broke away",
                           (230, 180, 60))
                if self.phase != "tribal":
                    self._pending_fire = True

        # --- Resource harvesting from nearby tiles ---
        self._harvest_resources()

        # --- Try to build ---
        self._try_build()

        # --- Phase advancement ---
        self._check_phase()

        # --- Politics (town+) ---
        self.tick_politics()

        # --- City walls (auto-build if city phase + resources) ---
        if self.phase == "city" and not self.has_wall:
            wall_wood, wall_stone = 20, 15
            if self.wood >= wall_wood and self.stone >= wall_stone:
                self.wood -= wall_wood
                self.stone -= wall_stone
                self.has_wall = True
                self._emit(f"{self.name} constructed city walls!", (180, 180, 180))

        # --- Refresh visual in case phase changed ---
        self._update_visual()

        # --- Passive food income ---
        if self.phase == "tribal":
            # Foraging: tribal civs gather enough food to sustain themselves
            self.food += self.population
        else:
            # Base income
            base = max(1, self.population // 2)
            # Farm bonus: each farm produces food only if rain or near water
            num_farms = sum(1 for b in self.buildings if b.building_type == "farm")
            farm_near_water = self._count_farms_near_water()
            if self.has_rain:
                farm_food = num_farms * 2
            else:
                farm_food = farm_near_water * 2
            # Mine bonus: each mine adds +2 stone/year
            num_mines = sum(1 for b in self.buildings if b.building_type == "mine")
            self.stone += num_mines * 2
            self.food += base + farm_food
            # Consume rain flag (lasts one year)
            self.has_rain = False

    # ------------------------------------------------------------------
    # Resource harvesting
    # ------------------------------------------------------------------
    def _harvest_resources(self):
        """Gather resources from nearby tiles. Tribal = food only."""
        if not self.level:
            return
        col = int((self.pos.x - GAME_AREA_X) // TILE_SIZE)
        row = int(self.pos.y // TILE_SIZE)

        # Check a small radius around the civ
        harvest_amount = int(max(3, self.population // 2) * self.get_harvest_modifier())
        for dr in range(-1, 2):
            for dc in range(-1, 2):
                for res in self.level.resources_at(col + dc, row + dr):
                    if res.amount <= 0:
                        continue
                    if self.phase == "tribal" and res.resource_type != "food":
                        continue
                    taken = res.harvest(harvest_amount)
                    if res.resource_type == "food":
                        self.food += taken
                    elif res.resource_type == "wood":
                        self.wood += taken
                    elif res.resource_type == "stone":
                        self.stone += taken

    # ------------------------------------------------------------------
    # Building construction
    # ------------------------------------------------------------------
    def _try_build(self):
        """Agricultural+ civs try to construct buildings when they can afford them."""
        if self.phase == "tribal" or not self.level:
            return

        col = int((self.pos.x - GAME_AREA_X) // TILE_SIZE)
        row = int(self.pos.y // TILE_SIZE)

        # Determine what we need
        has_farm = any(b.building_type == "farm" for b in self.buildings)
        has_house = any(b.building_type == "house" for b in self.buildings)
        has_mine = any(b.building_type == "mine" for b in self.buildings)

        # Priority: farm -> house -> mine -> extra farms
        build_order = []
        if not has_farm:
            build_order.append("farm")
        if not has_house:
            build_order.append("house")
        if not has_mine:
            build_order.append("mine")
        # Always try more farms after basics
        build_order.append("farm")

        for btype in build_order:
            if Building.can_afford(self, btype):
                # Find a nearby empty land tile to place the building
                spot = self._find_build_spot(col, row)
                if spot:
                    Building.pay_cost(self, btype)
                    b = Building(spot[0], spot[1], btype, self, self._building_groups)
                    self.buildings.append(b)
                    self._emit(f"{self.name} built a {btype.capitalize()}")
                    break  # one building per year

    def _find_build_spot(self, center_col, center_row):
        """Find a nearby land tile without a building."""
        occupied = {(b.col, b.row) for b in self.buildings}
        for r in range(1, 4):
            for dr in range(-r, r + 1):
                for dc in range(-r, r + 1):
                    c, rw = center_col + dc, center_row + dr
                    if (c, rw) in occupied:
                        continue
                    if self.level.tile_at(c, rw) == "land":
                        return (c, rw)
        return None

    # ------------------------------------------------------------------
    # Phase logic
    # ------------------------------------------------------------------
    def _check_phase(self):
        """Advance or demote phase based on population thresholds."""
        old_phase = self.phase

        # --- Advancement ---
        threshold = PHASE_THRESHOLDS.get(self.phase)
        if threshold is not None and self.population >= threshold:
            phases = list(PHASE_CONFIG.keys())
            idx = phases.index(self.phase)
            if idx + 1 < len(phases):
                self.phase = phases[idx + 1]
                self._emit(f"{self.name} advanced to {self.phase.capitalize()}!")
                # Stop wandering when no longer tribal
                if self.phase != "tribal":
                    self.vel = Vector2(0, 0)
                # Flag government choice when reaching town
                if self.phase == "town" and self.government is None:
                    self._needs_government = True

        # --- Demotion ---
        demotion_threshold = PHASE_DEMOTION.get(self.phase)
        if demotion_threshold is not None and self.population < demotion_threshold:
            phases = list(PHASE_CONFIG.keys())
            idx = phases.index(self.phase)
            if idx > 0:
                old = self.phase
                self.phase = phases[idx - 1]
                self._emit(f"{self.name} declined to {self.phase.capitalize()}!", (200, 150, 50))
                # If demoted to tribal: resume wandering, lose stored food
                if self.phase == "tribal":
                    self.vel = Vector2(random.uniform(-1,1), random.uniform(-1,1)).normalize() * WANDER_SPEED if self.population > 0 else Vector2(0,0)
                    self.food = 0
                    self.government = None
                    self.leader_timer = 0
                # If demoted from town: lose government
                if old in ("town", "city") and self.phase not in ("town", "city"):
                    self.government = None
                    self.leader_timer = 0

    # ------------------------------------------------------------------
    # Government & politics
    # ------------------------------------------------------------------
    def set_government(self, gov_type):
        """Set the government type: 'dictatorship' or 'democracy'."""
        self.government = gov_type
        self.leader_timer = 0
        self._needs_government = False

    def tick_politics(self):
        """Handle government-specific yearly mechanics."""
        if self.government is None or self.phase not in ("town", "city"):
            return

        self.leader_timer += 1

        if self.government == "dictatorship":
            # Ruler dies 5%/year
            if random.random() < 0.05:
                # Heir takeover: 50% revolt chance
                self.leader_timer = 0
                if random.random() < 0.50:
                    self.revolt_pending = True
            # Moderate revolt risk: 4%/year
            if random.random() < 0.04:
                self.revolt_pending = True

        elif self.government == "democracy":
            # Ruler serves 4 years
            if self.leader_timer >= 4:
                self.leader_timer = 0
            # Low revolt risk: 1%/year
            if random.random() < 0.01:
                self.revolt_pending = True

    def should_ignore_prayer(self):
        """Democracy has 33% chance to ignore player prayers."""
        if self.government == "democracy":
            return random.random() < 0.33
        return False

    def get_harvest_modifier(self):
        """Government affects resource gathering."""
        if self.government == "dictatorship":
            return 1.5   # +50%
        elif self.government == "democracy":
            return 0.75  # -25%
        return 1.0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def get_building_counts(self):
        """Return a dict of building type -> count."""
        counts = {"farm": 0, "house": 0, "mine": 0}
        for b in self.buildings:
            if b.building_type in counts:
                counts[b.building_type] += 1
        return counts

    def _emit(self, text, color=None):
        """Send a notification if callback is set."""
        if self._on_notify:
            self._on_notify(text, color or self.color)

    def _find_nearby_food(self):
        """Look for food resources within a few tiles; return direction Vector2 or None."""
        if not self.level:
            return None
        col = int((self.pos.x - GAME_AREA_X) // TILE_SIZE)
        row = int(self.pos.y // TILE_SIZE)
        best_dist = None
        best_dir = None
        scan = 4  # tile radius to scan
        for dr in range(-scan, scan + 1):
            for dc in range(-scan, scan + 1):
                for res in self.level.resources_at(col + dc, row + dr):
                    if res.resource_type == "food" and res.amount > 10:
                        rx = GAME_AREA_X + res.col * TILE_SIZE + TILE_SIZE // 2
                        ry = res.row * TILE_SIZE + TILE_SIZE // 2
                        diff = Vector2(rx, ry) - self.pos
                        dist = diff.length()
                        if dist > TILE_SIZE and (best_dist is None or dist < best_dist):
                            best_dist = dist
                            best_dir = diff.normalize()
        return best_dir

    def _count_farms_near_water(self):
        """Count farms adjacent to a water tile."""
        if not self.level:
            return 0
        count = 0
        for b in self.buildings:
            if b.building_type != "farm":
                continue
            for dr in range(-1, 2):
                for dc in range(-1, 2):
                    if self.level.tile_at(b.col + dc, b.row + dr) == "water":
                        count += 1
                        break
                else:
                    continue
                break
        return count

    def get_display_pop(self):
        """Return a clamped display value for the tribal HUD (2-6 range)."""
        if self.phase == "tribal":
            return max(2, min(6, self.population))
        return self.population

    def consume_split(self):
        """Return and clear a pending split (population, color), or (None, None)."""
        split = getattr(self, "_pending_split", None)
        color = getattr(self, "_pending_split_color", None)
        self._pending_split = None
        self._pending_split_color = None
        return split, color
