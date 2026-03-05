"""
Playing God - Main Game Module
Architect: state machine, game loop, event handling, delta time.
PROTOTYPE MODE: No assets loaded. All visuals are colored surfaces.
"""

import pygame
import sys
import os
import random


def _base_dir():
    """Returns the project root, compatible with PyInstaller bundles."""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))
from settings import (
    WIDTH, HEIGHT, FPS, YEAR_DURATION, TILE_SIZE, MAP_WIDTH, MAP_HEIGHT,
    PANEL_WIDTH, GAME_AREA_X, DEFECTION_MIN_SPLIT,
    WHITE, BLACK, GRAY, LIGHT_GREEN, PANEL_BG, PANEL_BORDER,
    MAX_YEARS, CONQUEST_VICTORY,
)
from code.level import Level
from code.player import GodCursor
from code.civilization import Civilization
from code.prayer import Prayer
from code.projectile import ArrowProjectile
from code.assets import play_sound, init_sounds, start_music, stop_music
from code.cloud import Cloud

# ---------------------------------------------------------------------------
# Notification system constants
# ---------------------------------------------------------------------------
NOTIF_LIFETIME = 5.0       # seconds a notification stays visible
NOTIF_FADE_START = 3.5     # seconds at which fading begins
NOTIF_HEIGHT = 22          # pixel height per notification line
NOTIF_MAX_VISIBLE = 8      # max notifications on screen at once
LOG_BG = (15, 15, 25, 230) # log panel background (semi-transparent)
## Developer tools removed for release


class FireEffect(pygame.sprite.Sprite):
    """Animated fire visual for war impacts and defection events."""

    _frames = None  # class-level cache

    @classmethod
    def _load_frames(cls):
        if cls._frames is not None:
            return cls._frames
        path = os.path.join(_base_dir(),
                            "assets", "effects", "Fire-removebg-preview.png")
        if os.path.exists(path):
            try:
                sheet = pygame.image.load(path).convert_alpha()
                frame_w, frame_h = 100, 100
                num = sheet.get_width() // frame_w
                size = TILE_SIZE * 2
                cls._frames = []
                for i in range(num):
                    frame = sheet.subsurface((i * frame_w, 0, frame_w, frame_h))
                    cls._frames.append(
                        pygame.transform.scale(frame, (size, size)))
                return cls._frames
            except pygame.error:
                pass
        cls._frames = []
        return cls._frames

    def __init__(self, x, y, groups):
        super().__init__(*groups)
        self.frames = self._load_frames()
        size = TILE_SIZE * 2
        self.lifetime = 1.5
        self.frame_index = 0
        self.anim_timer = 0.0
        self.anim_speed = self.lifetime / max(1, len(self.frames))

        if self.frames:
            self.image = self.frames[0].copy()
        else:
            self.image = pygame.Surface((size, size), pygame.SRCALPHA)
            self.image.fill((255, 120, 20, 200))
        self.rect = self.image.get_rect(center=(int(x), int(y)))

    def update(self, dt):
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return

        # Cycle through animation frames
        if self.frames:
            self.anim_timer += dt
            if self.anim_timer >= self.anim_speed:
                self.anim_timer -= self.anim_speed
                self.frame_index = min(self.frame_index + 1,
                                       len(self.frames) - 1)
                self.image = self.frames[self.frame_index].copy()

        # Fade out
        alpha = int(220 * (self.lifetime / 1.5))
        self.image.set_alpha(max(0, alpha))


class Game:
    """
    Core game class. The constructor sets up state only -- it does NOT
    call run().  This is required so that crash_test.py can instantiate
    Game and call all_sprites.update() without entering the loop.
    """

    def __init__(self):
        # Display & timing
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Playing God")
        self.clock = pygame.time.Clock()

        # Sprite group -- CRITICAL: crash_test.py accesses this directly
        self.all_sprites = pygame.sprite.Group()
        self.civ_sprites = pygame.sprite.Group()
        self.prayer_sprites = pygame.sprite.Group()
        self.building_sprites = pygame.sprite.Group()
        self.projectile_sprites = pygame.sprite.Group()
        self.cloud_sprites = pygame.sprite.Group()

        # Game objects (created on _start_game)
        self.level = None
        self.cursor = None

        # State machine: "menu" | "game" | "gameover"
        self.state = "menu"

        # Government popup system
        self.govt_queue = []       # list of civs needing government choice
        self.showing_govt = False  # True when govt popup is displayed

        # Notification system
        self.notifications = []   # active: [(text, color, timer), ...]
        self.message_log = []     # permanent: [(text, color, year), ...]
        self.show_log = False     # toggle the log panel

        # Civilization detail panel
        self.detail_civ = None    # civ currently shown in detail panel

        # Delta time (seconds per frame)
        self.dt = 0.0
        self.gameover_msg = ""

        # Year system -- accumulates dt, fires events at YEAR_DURATION
        self.year_timer = 0.0
        self.current_year = 0

        # Ambient cloud spawning
        self.ambient_cloud_timer = 0.0

        # Font (pygame must already be init'd)
        self.font_large = pygame.font.Font(None, 80)
        self.font_medium = pygame.font.Font(None, 48)
        self.font_small = pygame.font.Font(None, 22)
        self.font_panel = pygame.font.Font(None, 18)

        # Pause menu system
        self.paused = False
        self.game_speed = 1.0  # dt multiplier
        self.auto_answer = {"food": "off", "prosperity": "off", "rain": "off", "smite": "off"}
        self.auto_govt = "off"  # "off", "dictatorship", or "democracy"

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self):
        """Main game loop. Processes events, updates, draws each frame."""
        while True:
            self.dt = self.clock.tick(FPS) / 1000.0
            self.handle_events()
            self.update()
            self.draw()

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def handle_events(self):
        """Process pygame events (quit, mouse clicks for state transitions)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and self.state == "game":
                    if not self.showing_govt:
                        self.paused = not self.paused
                if event.key == pygame.K_l and self.state == "game" and not self.paused:
                    self.show_log = not self.show_log

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == "menu":
                    self._start_game()
                elif self.state == "game":
                    if self.paused:
                        self._handle_pause_click(event.pos)
                    elif self.showing_govt:
                        self._handle_govt_popup_click(event.pos)
                    else:
                        self._handle_game_click(event.pos)
                elif self.state == "gameover":
                    self._restart()

            # Right-click: deny prayer bubble
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                if self.state == "game" and not self.paused and not self.showing_govt:
                    mx, my = event.pos
                    for prayer in list(self.prayer_sprites):
                        if prayer.rect.collidepoint(mx, my):
                            self.notify(f"{prayer.civ.name}: Prayer denied", (160, 160, 160))
                            play_sound("prayer_deny")
                            prayer.kill()
                            break

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self):
        """Tick game logic based on current state."""
        if self.state == "game":
            # Always tick notifications (even during popups)
            self._update_notifications(self.dt)

            # Pause game logic while paused or showing govt popup
            if self.paused or self.showing_govt:
                return

            # Apply game speed to effective dt
            effective_dt = self.dt * self.game_speed

            # Advance year timer
            self.year_timer += effective_dt
            if self.year_timer >= YEAR_DURATION:
                self.year_timer -= YEAR_DURATION
                self._advance_year()

            # --- Victory / Game Over check ---
            alive_civs = [c for c in self.civ_sprites if c.alive]
            if len(alive_civs) == 0:
                self.state = "gameover"
                self.gameover_msg = "All civilizations perished..."
                stop_music()
                play_sound("gameover")
                return
            for c in alive_civs:
                if c.conquests >= CONQUEST_VICTORY:
                    self.state = "gameover"
                    self.gameover_msg = f"{c.name} conquered the world!"
                    stop_music()
                    play_sound("gameover")
                    return

            # --- Time limit check ---
            if self.current_year >= MAX_YEARS:
                alive_civs = [c for c in self.civ_sprites if c.alive]
                if alive_civs:
                    dominant = max(alive_civs, key=lambda c: c.population)
                    self.gameover_msg = f"Time's up! {dominant.name} dominates with {dominant.population} people!"
                else:
                    self.gameover_msg = "Time's up! No civilization survived..."
                self.state = "gameover"
                stop_music()
                play_sound("gameover")
                return

            # Ambient cloud spawning
            self.ambient_cloud_timer -= effective_dt
            if self.ambient_cloud_timer <= 0:
                self.ambient_cloud_timer = random.uniform(8.0, 18.0)
                cloud_y = random.uniform(20, MAP_HEIGHT * TILE_SIZE * 0.6)
                Cloud(GAME_AREA_X - 80, cloud_y,
                      (self.all_sprites, self.cloud_sprites))

            # Delegate all movement / physics to sprites
            self.all_sprites.update(effective_dt)

            # [Mechanic] Process civilization splits
            for civ in list(self.civ_sprites):
                # Check for fire visual from violent defection
                if getattr(civ, "_pending_fire", False):
                    FireEffect(civ.pos.x, civ.pos.y, (self.all_sprites,))
                    civ._pending_fire = False

                # Check for government choice needed
                if getattr(civ, "_needs_government", False):
                    civ._needs_government = False
                    self.govt_queue.append(civ)
                    self.showing_govt = True

                # Check for revolts
                if civ.revolt_pending and civ.alive:
                    civ.revolt_pending = False
                    self.notify(f"REVOLT in {civ.name}!", (255, 140, 40))
                    # Split 33-80% of population
                    split_pct = random.uniform(0.33, 0.80)
                    rebels = int(civ.population * split_pct)
                    if rebels >= 2:
                        civ.population -= rebels
                        # Combat: both sides take losses
                        civ_losses = random.randint(0, civ.population // 3)
                        rebel_losses = random.randint(0, rebels // 3)
                        civ.population -= civ_losses
                        rebels -= rebel_losses
                        FireEffect(civ.pos.x, civ.pos.y, (self.all_sprites,))
                        if civ.population <= 0:
                            civ.alive = False
                            civ.kill()
                            self.notify(f"{civ.name} destroyed by revolt", (200, 50, 50))
                        if rebels >= DEFECTION_MIN_SPLIT:
                            spot = self._find_safe_spawn(civ.pos.x, civ.pos.y)
                            if spot:
                                new_civ = Civilization(
                                    (self.all_sprites, self.civ_sprites),
                                    spot[0], spot[1], population=rebels, level=self.level,
                                    building_groups=(self.all_sprites, self.building_sprites),
                                    on_notify=self.notify
                                )
                                new_civ.birth_year = self.current_year
                            else:
                                civ.population += rebels  # no room, reabsorb

                split_pop, split_color = civ.consume_split()
                if split_pop:
                    spot = self._find_safe_spawn(civ.pos.x, civ.pos.y)
                    if spot:
                        new_civ = Civilization(
                            (self.all_sprites, self.civ_sprites),
                            spot[0], spot[1], population=split_pop, level=self.level,
                            building_groups=(self.all_sprites, self.building_sprites),
                            on_notify=self.notify
                        )
                        new_civ.birth_year = self.current_year
                    else:
                        civ.population += split_pop  # no room, reabsorb

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------
    def draw(self):
        """Render the current frame based on state."""
        self.screen.fill(BLACK)

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "game":
            self._draw_game()
        elif self.state == "gameover":
            self._draw_gameover()

        pygame.display.flip()

    # --- private draw helpers -----------------------------------------

    def _draw_menu(self):
        title_surf = self.font_large.render("Playing God", True, WHITE)
        title_rect = title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 80))
        self.screen.blit(title_surf, title_rect)

        prompt_surf = self.font_medium.render("Click to Start", True, GRAY)
        prompt_rect = prompt_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        self.screen.blit(prompt_surf, prompt_rect)

        # Instructions
        instructions = [
            "Guide civilizations as their deity",
            "Click civilizations for info  |  Grant or deny prayers each year",
            "ESC: Pause  |  L: Message Log",
            "Goal: Help a civilization conquer the world!",
        ]
        y = HEIGHT // 2 + 50
        for line in instructions:
            surf = self.font_panel.render(line, True, GRAY)
            rect = surf.get_rect(center=(WIDTH // 2, y))
            self.screen.blit(surf, rect)
            y += 22

    def _draw_game(self):
        # Draw all sprites (tiles, civilizations, etc.)
        self.all_sprites.draw(self.screen)

        # Draw selection highlight around selected civ
        if self.cursor and self.cursor.selected_civ:
            sel = self.cursor.selected_civ
            if sel.alive:
                highlight = sel.rect.inflate(6, 6)
                pygame.draw.rect(self.screen, WHITE, highlight, 2)

        # --- Side Panel ---
        self._draw_panel()

        # HUD: current year (on map area) with background for readability
        year_text = f"Year: {self.current_year}"
        if abs(self.game_speed - 1.0) > 0.01:
            year_text += f"  [{self.game_speed}x]"
        year_surf = self.font_medium.render(year_text, True, WHITE)
        year_bg = pygame.Surface((year_surf.get_width() + 12, year_surf.get_height() + 6),
                                 pygame.SRCALPHA)
        year_bg.fill((0, 0, 0, 140))
        self.screen.blit(year_bg, (GAME_AREA_X + 6, 7))
        self.screen.blit(year_surf, (GAME_AREA_X + 10, 10))

        # Floating notifications
        self._draw_notifications()

        # HUD hints
        hint = self.font_panel.render("[L] Log  [ESC] Pause", True, (120, 120, 140))
        self.screen.blit(hint, (WIDTH - 250, HEIGHT - 25))

        # Prayer bubble hover tooltip
        mouse_pos = pygame.mouse.get_pos()
        for prayer in self.prayer_sprites:
            if prayer.rect.collidepoint(mouse_pos):
                tip = f"{Prayer.request_name(prayer.prayer_type)} — Click: Grant, Right-click: Deny"
                tip_surf = self.font_panel.render(tip, True, WHITE)
                tw = tip_surf.get_width() + 10
                th = tip_surf.get_height() + 6
                tip_x = min(mouse_pos[0] + 12, WIDTH - tw - 4)
                tip_y = mouse_pos[1] - th - 4
                tip_bg = pygame.Surface((tw, th), pygame.SRCALPHA)
                tip_bg.fill((20, 20, 30, 220))
                self.screen.blit(tip_bg, (tip_x - 2, tip_y - 2))
                pygame.draw.rect(self.screen, (80, 80, 100),
                                 (tip_x - 2, tip_y - 2, tw, th), 1)
                self.screen.blit(tip_surf, (tip_x + 3, tip_y + 1))
                break

        # Message log overlay
        if self.show_log:
            self._draw_log()

        # Civilization detail panel (auto-dismiss if civ died)
        if self.detail_civ is not None and not self.detail_civ.alive:
            self.detail_civ = None
        if self.detail_civ is not None:
            self._draw_detail_panel()

        # Popup overlays (drawn on top of everything)
        if self.paused:
            self._draw_pause_menu()
        elif self.showing_govt and self.govt_queue:
            self._draw_govt_popup()

    def _draw_panel(self):
        """Draw the left-side civilization info panel."""
        # Panel background
        panel_rect = pygame.Rect(0, 0, PANEL_WIDTH, HEIGHT)
        pygame.draw.rect(self.screen, PANEL_BG, panel_rect)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (PANEL_WIDTH - 1, 0), (PANEL_WIDTH - 1, HEIGHT), 2)

        # Title
        title = self.font_small.render("Civilizations", True, WHITE)
        self.screen.blit(title, (8, 8))
        y = 32

        # Sort civs: alive first, then by id
        civs = sorted(self.civ_sprites, key=lambda c: (not c.alive, c.civ_id))

        # Track click regions for panel clicks
        self._panel_civ_regions = []

        for civ in civs:
            if y > HEIGHT - 20:
                break

            entry_top = y

            # Color swatch
            swatch = pygame.Rect(8, y, 12, 12)
            pygame.draw.rect(self.screen, civ.color, swatch)
            if not civ.alive:
                pygame.draw.line(self.screen, (180, 180, 180),
                                 (8, y), (20, y + 12), 2)

            # Name + phase + govt
            alpha = 255 if civ.alive else 120
            gov_tag = ""
            if civ.government:
                gov_tag = f" [{civ.government[:4].upper()}]"
            name_text = f"{civ.name} - {civ.phase.capitalize()}{gov_tag}"
            name_surf = self.font_small.render(name_text, True, civ.color)
            if not civ.alive:
                name_surf.set_alpha(alpha)
            self.screen.blit(name_surf, (24, y - 2))
            y += 16

            if civ.alive:
                # Stats line
                stats = f"Pop:{civ.population}  Food:{int(civ.food)}"
                stats_surf = self.font_panel.render(stats, True, (180, 180, 180))
                self.screen.blit(stats_surf, (24, y))
                y += 14

                res = f"Wood:{int(civ.wood)}  Stone:{int(civ.stone)}"
                extras = []
                if civ.has_wall:
                    extras.append("Wall")
                if civ.conquests > 0:
                    extras.append(f"Conq:{civ.conquests}")
                if extras:
                    res += "  " + " ".join(extras)
                res_surf = self.font_panel.render(res, True, (140, 140, 140))
                self.screen.blit(res_surf, (24, y))
                y += 18
            else:
                y += 6

            self._panel_civ_regions.append((entry_top, y, civ))

    def _handle_panel_click(self, my):
        """Check if a civ entry in the panel was clicked."""
        for top, bottom, civ in getattr(self, "_panel_civ_regions", []):
            if top <= my <= bottom:
                self.detail_civ = civ
                if civ.alive:
                    self.cursor.select(civ)
                return

    def notify(self, text, color=WHITE):
        """Push a notification to the active list and permanent log."""
        self.notifications.append([text, color, NOTIF_LIFETIME])
        self.message_log.append((text, color, self.current_year))
        # Cap active notifications
        if len(self.notifications) > NOTIF_MAX_VISIBLE:
            self.notifications.pop(0)
        # Trigger sounds for civ events sent via _on_notify callback
        if "advanced to" in text:
            play_sound("advancement")
        elif "has perished" in text:
            play_sound("death")

    def _update_notifications(self, dt):
        """Tick down notification lifetimes, remove expired ones."""
        for n in self.notifications:
            n[2] -= dt
        self.notifications = [n for n in self.notifications if n[2] > 0]

    def _draw_notifications(self):
        """Draw active notifications on the right side of the game area."""
        if not self.notifications:
            return

        x = WIDTH - 320
        y = 10
        panel_w = 310
        panel_h = len(self.notifications) * NOTIF_HEIGHT + 16

        # Semi-transparent background panel
        bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        bg.fill((15, 15, 25, 180))
        self.screen.blit(bg, (x - 5, y - 5))
        pygame.draw.rect(self.screen, PANEL_BORDER,
                         (x - 5, y - 5, panel_w, panel_h), 1)

        for text, color, timer in self.notifications:
            # Calculate alpha (fade after NOTIF_FADE_START)
            if timer < (NOTIF_LIFETIME - NOTIF_FADE_START):
                alpha = int(255 * timer / (NOTIF_LIFETIME - NOTIF_FADE_START))
            else:
                alpha = 255

            surf = self.font_panel.render(text, True, color)
            surf.set_alpha(max(0, alpha))
            self.screen.blit(surf, (x, y))
            y += NOTIF_HEIGHT

    def _draw_log(self):
        """Draw the persistent message log overlay."""
        # Semi-transparent panel over the game area
        log_w = 400
        log_x = WIDTH - log_w - 10
        log_y = 40
        log_h = HEIGHT - 80

        bg = pygame.Surface((log_w, log_h), pygame.SRCALPHA)
        bg.fill(LOG_BG)
        self.screen.blit(bg, (log_x, log_y))
        pygame.draw.rect(self.screen, PANEL_BORDER,
                         (log_x, log_y, log_w, log_h), 2)

        # Title
        title = self.font_small.render("Message Log  [L to close]", True, WHITE)
        self.screen.blit(title, (log_x + 10, log_y + 8))

        # Messages (most recent first, scrollable area)
        y = log_y + 32
        max_lines = (log_h - 40) // 16
        recent = self.message_log[-max_lines:] if self.message_log else []
        recent = list(reversed(recent))

        for text, color, year in recent:
            if y + 16 > log_y + log_h:
                break
            line = f"[Y{year}] {text}"
            # Truncate if too long
            while self.font_panel.size(line)[0] > log_w - 20 and len(line) > 10:
                line = line[:-4] + "..."
            line_surf = self.font_panel.render(line, True, color)
            self.screen.blit(line_surf, (log_x + 10, y))
            y += 16

    def _draw_detail_panel(self):
        """Draw a detailed info panel for the selected civilization."""
        civ = self.detail_civ
        if civ is None:
            return

        # Panel dimensions
        box_w, box_h = 360, 400
        box_x = (WIDTH - box_w) // 2
        box_y = (HEIGHT - box_h) // 2

        # Store rect for click detection
        self._detail_box_rect = pygame.Rect(box_x, box_y, box_w, box_h)

        # Semi-transparent overlay
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        self.screen.blit(overlay, (0, 0))

        # Box background
        pygame.draw.rect(self.screen, (25, 25, 40), self._detail_box_rect,
                         border_radius=8)
        pygame.draw.rect(self.screen, civ.color, self._detail_box_rect, 3,
                         border_radius=8)

        x = box_x + 16
        y = box_y + 16

        # --- Header: color swatch + name ---
        swatch = pygame.Rect(x, y, 18, 18)
        pygame.draw.rect(self.screen, civ.color, swatch)
        header = self.font_medium.render(civ.name, True, civ.color)
        self.screen.blit(header, (x + 26, y - 4))
        y += 36

        # --- Close button (top-right corner) ---
        close_size = 28
        self._detail_close_btn = pygame.Rect(
            box_x + box_w - close_size - 8, box_y + 8, close_size, close_size
        )
        pygame.draw.rect(self.screen, (120, 40, 40), self._detail_close_btn,
                         border_radius=4)
        close_x_surf = self.font_small.render("X", True, WHITE)
        self.screen.blit(close_x_surf, close_x_surf.get_rect(
            center=self._detail_close_btn.center))

        # --- Status ---
        if not civ.alive:
            status_surf = self.font_small.render("PERISHED", True, (200, 50, 50))
            self.screen.blit(status_surf, (x, y))
            y += 24

        # --- Phase / Age ---
        phase_label = civ.phase.capitalize()
        age = max(0, self.current_year - civ.birth_year)
        line = f"Phase: {phase_label}    Age: {age} year{'s' if age != 1 else ''}"
        self.screen.blit(self.font_small.render(line, True, WHITE), (x, y))
        y += 22

        # --- Government ---
        if civ.government:
            gov_name = civ.government.capitalize()
            gov_color = (255, 100, 100) if civ.government == "dictatorship" else (100, 180, 255)
            gov_line = f"Government: {gov_name}  (Leader: {civ.leader_timer} yr)"
            self.screen.blit(self.font_small.render(gov_line, True, gov_color), (x, y))
        else:
            self.screen.blit(self.font_small.render("Government: None", True, GRAY), (x, y))
        y += 28

        # --- Divider ---
        pygame.draw.line(self.screen, (60, 60, 80), (x, y), (box_x + box_w - 16, y))
        y += 10

        # --- Population & Resources ---
        lbl_color = (180, 180, 180)
        val_color = WHITE

        def draw_stat(label, value, color=val_color):
            nonlocal y
            self.screen.blit(self.font_small.render(f"{label}:", True, lbl_color), (x, y))
            self.screen.blit(self.font_small.render(str(value), True, color), (x + 140, y))
            y += 20

        draw_stat("Population", civ.population)
        draw_stat("Food", int(civ.food))
        draw_stat("Wood", int(civ.wood))
        draw_stat("Stone", int(civ.stone))
        y += 6

        # --- Divider ---
        pygame.draw.line(self.screen, (60, 60, 80), (x, y), (box_x + box_w - 16, y))
        y += 10

        # --- Buildings ---
        bcounts = civ.get_building_counts()
        total_buildings = sum(bcounts.values())
        bld_text = f"Buildings: {total_buildings} total"
        self.screen.blit(self.font_small.render(bld_text, True, WHITE), (x, y))
        y += 20

        bld_detail = f"  Farms: {bcounts['farm']}   Houses: {bcounts['house']}   Mines: {bcounts['mine']}"
        self.screen.blit(self.font_small.render(bld_detail, True, lbl_color), (x, y))
        y += 26

        # --- Divider ---
        pygame.draw.line(self.screen, (60, 60, 80), (x, y), (box_x + box_w - 16, y))
        y += 10

        # --- War Status ---
        if civ.at_war:
            war_text = "AT WAR"
            war_color = (255, 80, 80)
        else:
            war_text = "At Peace"
            war_color = (100, 200, 100)
        self.screen.blit(self.font_small.render(f"Status: {war_text}", True, war_color), (x, y))
        y += 20

        draw_stat("Wars Fought", civ.wars_fought)
        draw_stat("Conquests", civ.conquests)
        draw_stat("War Bonus", civ.war_bonus)
        y += 6

        # --- Defenses ---
        wall_text = "Yes" if civ.has_wall else "No"
        wall_color = (100, 200, 100) if civ.has_wall else (200, 100, 100)
        self.screen.blit(self.font_small.render("City Walls:", True, lbl_color), (x, y))
        self.screen.blit(self.font_small.render(wall_text, True, wall_color), (x + 140, y))

    def _draw_govt_popup(self):
        """Draw a centered popup for government choice."""
        civ = self.govt_queue[0]

        # Semi-transparent dark overlay
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))

        # Popup box
        box_w, box_h = 540, 320
        box_x = (WIDTH - box_w) // 2
        box_y = (HEIGHT - box_h) // 2

        popup_rect = pygame.Rect(box_x, box_y, box_w, box_h)
        pygame.draw.rect(self.screen, (30, 30, 45), popup_rect, border_radius=8)
        pygame.draw.rect(self.screen, civ.color, popup_rect, 3, border_radius=8)

        # Header
        swatch = pygame.Rect(box_x + 20, box_y + 20, 16, 16)
        pygame.draw.rect(self.screen, civ.color, swatch)
        header = self.font_medium.render(civ.name, True, civ.color)
        self.screen.blit(header, (box_x + 44, box_y + 14))

        # Announcement
        ann = self.font_small.render("has grown into a Town!", True, (200, 200, 160))
        self.screen.blit(ann, (box_x + 44, box_y + 52))

        choose = self.font_medium.render("Choose a Government:", True, WHITE)
        self.screen.blit(choose, (box_x + 20, box_y + 85))

        # --- Dictatorship button ---
        btn_w, btn_h = 220, 90
        btn_y = box_y + 140

        self._dict_btn = pygame.Rect(box_x + 20, btn_y, btn_w, btn_h)
        pygame.draw.rect(self.screen, (120, 30, 30), self._dict_btn, border_radius=5)
        pygame.draw.rect(self.screen, (200, 50, 50), self._dict_btn, 2, border_radius=5)

        dict_title = self.font_small.render("Dictatorship", True, (255, 100, 100))
        self.screen.blit(dict_title, (self._dict_btn.x + 10, self._dict_btn.y + 8))

        dict_pros = self.font_panel.render("+50% resources", True, (150, 220, 150))
        self.screen.blit(dict_pros, (self._dict_btn.x + 10, self._dict_btn.y + 30))
        dict_mid = self.font_panel.render("Ruler until death", True, (180, 180, 180))
        self.screen.blit(dict_mid, (self._dict_btn.x + 10, self._dict_btn.y + 48))
        dict_cons = self.font_panel.render("High revolt risk", True, (220, 150, 150))
        self.screen.blit(dict_cons, (self._dict_btn.x + 10, self._dict_btn.y + 66))

        # --- Democracy button ---
        self._demo_btn = pygame.Rect(box_x + box_w - btn_w - 20, btn_y, btn_w, btn_h)
        pygame.draw.rect(self.screen, (20, 50, 120), self._demo_btn, border_radius=5)
        pygame.draw.rect(self.screen, (50, 130, 200), self._demo_btn, 2, border_radius=5)

        demo_title = self.font_small.render("Democracy", True, (100, 180, 255))
        self.screen.blit(demo_title, (self._demo_btn.x + 10, self._demo_btn.y + 8))

        demo_pros = self.font_panel.render("Low revolt risk", True, (150, 220, 150))
        self.screen.blit(demo_pros, (self._demo_btn.x + 10, self._demo_btn.y + 30))
        demo_mid = self.font_panel.render("4-year terms", True, (180, 180, 180))
        self.screen.blit(demo_mid, (self._demo_btn.x + 10, self._demo_btn.y + 48))
        demo_cons = self.font_panel.render("-25% resources, may ignore prayers", True, (220, 150, 150))
        self.screen.blit(demo_cons, (self._demo_btn.x + 10, self._demo_btn.y + 66))

        # Pop info
        pop_text = f"Population: {civ.population}  |  Phase: {civ.phase.capitalize()}"
        pop_surf = self.font_panel.render(pop_text, True, GRAY)
        self.screen.blit(pop_surf, (box_x + 20, box_y + box_h - 30))

    def _handle_govt_popup_click(self, pos):
        """Handle a click on the government choice popup."""
        if not self.govt_queue:
            self.showing_govt = False
            return

        dict_btn = getattr(self, "_dict_btn", None)
        demo_btn = getattr(self, "_demo_btn", None)

        chosen = None
        if dict_btn and dict_btn.collidepoint(pos):
            chosen = "dictatorship"
        elif demo_btn and demo_btn.collidepoint(pos):
            chosen = "democracy"
        else:
            return  # clicked outside buttons

        civ = self.govt_queue.pop(0)
        if civ.alive:
            civ.set_government(chosen)
            self.notify(f"{civ.name} established a {chosen.capitalize()}", civ.color)

        if not self.govt_queue:
            self.showing_govt = False

    def _draw_gameover(self):
        go_surf = self.font_large.render("Game Over", True, WHITE)
        go_rect = go_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 100))
        self.screen.blit(go_surf, go_rect)

        if self.gameover_msg:
            msg_surf = self.font_medium.render(self.gameover_msg, True, LIGHT_GREEN)
            msg_rect = msg_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 50))
            self.screen.blit(msg_surf, msg_rect)

        # Stats recap
        alive = [c for c in self.civ_sprites if c.alive]
        total_wars = sum(c.wars_fought for c in self.civ_sprites) // 2
        stats = [
            f"Years elapsed: {self.current_year}",
            f"Civilizations survived: {len(alive)} / {len(self.civ_sprites)}",
            f"Total wars fought: {total_wars}",
        ]
        if alive:
            best = max(alive, key=lambda c: c.population)
            stats.append(f"Largest civilization: {best.name} ({best.population} people)")
        y = HEIGHT // 2
        for line in stats:
            surf = self.font_panel.render(line, True, GRAY)
            rect = surf.get_rect(center=(WIDTH // 2, y))
            self.screen.blit(surf, rect)
            y += 22

        prompt_surf = self.font_medium.render("Click to Restart", True, GRAY)
        prompt_rect = prompt_surf.get_rect(center=(WIDTH // 2, y + 20))
        self.screen.blit(prompt_surf, prompt_rect)

    # ------------------------------------------------------------------
    # Game click handling
    # ------------------------------------------------------------------
    def _handle_game_click(self, pos):
        """Handle a left-click during game state."""
        mx, my = pos

        # Check prayer bubbles first (left-click = grant)
        for prayer in list(self.prayer_sprites):
            if prayer.rect.collidepoint(mx, my):
                self._apply_prayer_effect(prayer.civ, prayer.prayer_type)
                prayer.kill()
                return

        # If detail panel is open, check for close button first
        if self.detail_civ is not None:
            close_btn = getattr(self, "_detail_close_btn", None)
            if close_btn and close_btn.collidepoint(mx, my):
                self.detail_civ = None
                return
            # Click outside the detail box dismisses it
            detail_box = getattr(self, "_detail_box_rect", None)
            if detail_box and not detail_box.collidepoint(mx, my):
                self.detail_civ = None
                return
            # Click inside detail box but not close button -- ignore
            return

        # Check if click is on the panel - check for civ name clicks
        if mx < PANEL_WIDTH:
            self._handle_panel_click(my)
            return

        # Check if click is on a civilization
        for civ in self.civ_sprites:
            if civ.alive and civ.rect.collidepoint(mx, my):
                self.cursor.select(civ)
                self.detail_civ = civ
                return

        # Clicked empty space -- deselect
        self.cursor.deselect()
        self.detail_civ = None

    def _draw_pause_menu(self):
        """Draw the pause menu overlay with speed, auto-prayer, and quit controls."""
        from settings import SPEED_OPTIONS

        # Semi-transparent overlay
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        # Box dimensions
        box_w, box_h = 420, 440
        box_x = (WIDTH - box_w) // 2
        box_y = (HEIGHT - box_h) // 2

        # Background
        box_rect = pygame.Rect(box_x, box_y, box_w, box_h)
        pygame.draw.rect(self.screen, (25, 25, 40), box_rect, border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, box_rect, 3, border_radius=8)

        self._pause_btns = {}
        y = box_y + 16

        # Title
        title = self.font_large.render("PAUSED", True, WHITE)
        self.screen.blit(title, title.get_rect(centerx=box_x + box_w // 2, top=y))
        y += 68

        # --- Game Speed ---
        speed_label = self.font_small.render("Game Speed:", True, WHITE)
        self.screen.blit(speed_label, (box_x + 20, y + 6))
        btn_x = box_x + 150
        for spd in SPEED_OPTIONS:
            label = f"{spd}x"
            btn = pygame.Rect(btn_x, y, 50, 28)
            active = abs(self.game_speed - spd) < 0.01
            bg_color = (80, 140, 80) if active else (50, 50, 70)
            pygame.draw.rect(self.screen, bg_color, btn, border_radius=4)
            pygame.draw.rect(self.screen, WHITE if active else GRAY, btn, 1, border_radius=4)
            txt = self.font_panel.render(label, True, WHITE)
            self.screen.blit(txt, txt.get_rect(center=btn.center))
            self._pause_btns[f"speed_{spd}"] = btn
            btn_x += 58
        y += 42

        # --- Divider ---
        pygame.draw.line(self.screen, (60, 60, 80),
                         (box_x + 16, y), (box_x + box_w - 16, y))
        y += 12

        # --- Auto-Prayer Settings ---
        auto_label = self.font_small.render("Auto-Answer Prayers:", True, WHITE)
        self.screen.blit(auto_label, (box_x + 20, y))
        y += 26

        prayer_types = ["food", "prosperity", "rain", "smite"]
        options = ["off", "grant", "deny"]
        option_colors = {
            "off": (80, 80, 100),
            "grant": (50, 130, 50),
            "deny": (130, 50, 50),
        }

        for ptype in prayer_types:
            plabel = self.font_panel.render(f"{ptype.capitalize()}:", True, (180, 180, 180))
            self.screen.blit(plabel, (box_x + 30, y + 4))
            btn_x = box_x + 150
            for opt in options:
                btn = pygame.Rect(btn_x, y, 70, 24)
                active = self.auto_answer[ptype] == opt
                bg = option_colors[opt] if active else (40, 40, 55)
                pygame.draw.rect(self.screen, bg, btn, border_radius=3)
                border = WHITE if active else (80, 80, 100)
                pygame.draw.rect(self.screen, border, btn, 1, border_radius=3)
                txt = self.font_panel.render(opt.capitalize(), True, WHITE)
                self.screen.blit(txt, txt.get_rect(center=btn.center))
                self._pause_btns[f"prayer_{ptype}_{opt}"] = btn
                btn_x += 78
            y += 30

        y += 6

        # --- Auto-Government ---
        pygame.draw.line(self.screen, (60, 60, 80),
                         (box_x + 16, y), (box_x + box_w - 16, y))
        y += 12
        gov_label = self.font_small.render("Auto-Government:", True, WHITE)
        self.screen.blit(gov_label, (box_x + 20, y + 4))
        gov_options = ["off", "dictatorship", "democracy"]
        gov_labels = ["Off", "Dict.", "Demo."]
        gov_colors = {
            "off": (80, 80, 100),
            "dictatorship": (120, 50, 50),
            "democracy": (50, 80, 140),
        }
        btn_x = box_x + 180
        for opt, lbl in zip(gov_options, gov_labels):
            btn = pygame.Rect(btn_x, y, 70, 24)
            active = self.auto_govt == opt
            bg = gov_colors[opt] if active else (40, 40, 55)
            pygame.draw.rect(self.screen, bg, btn, border_radius=3)
            border = WHITE if active else (80, 80, 100)
            pygame.draw.rect(self.screen, border, btn, 1, border_radius=3)
            txt = self.font_panel.render(lbl, True, WHITE)
            self.screen.blit(txt, txt.get_rect(center=btn.center))
            self._pause_btns[f"govt_{opt}"] = btn
            btn_x += 78
        y += 42

        # --- Divider ---
        pygame.draw.line(self.screen, (60, 60, 80),
                         (box_x + 16, y), (box_x + box_w - 16, y))
        y += 16

        # --- Resume & Quit Buttons ---
        btn_w, btn_h = 140, 38

        self._resume_btn = pygame.Rect(
            box_x + box_w // 2 - btn_w - 16, y, btn_w, btn_h
        )
        pygame.draw.rect(self.screen, (50, 140, 50), self._resume_btn, border_radius=5)
        pygame.draw.rect(self.screen, WHITE, self._resume_btn, 2, border_radius=5)
        resume_txt = self.font_small.render("Resume", True, WHITE)
        self.screen.blit(resume_txt, resume_txt.get_rect(center=self._resume_btn.center))

        self._quit_btn = pygame.Rect(
            box_x + box_w // 2 + 16, y, btn_w, btn_h
        )
        pygame.draw.rect(self.screen, (140, 50, 50), self._quit_btn, border_radius=5)
        pygame.draw.rect(self.screen, WHITE, self._quit_btn, 2, border_radius=5)
        quit_txt = self.font_small.render("Quit to Menu", True, WHITE)
        self.screen.blit(quit_txt, quit_txt.get_rect(center=self._quit_btn.center))

    def _handle_pause_click(self, pos):
        """Handle clicks on the pause menu buttons."""
        from settings import SPEED_OPTIONS

        # Resume
        resume_btn = getattr(self, "_resume_btn", None)
        if resume_btn and resume_btn.collidepoint(pos):
            self.paused = False
            return

        # Quit to menu
        quit_btn = getattr(self, "_quit_btn", None)
        if quit_btn and quit_btn.collidepoint(pos):
            self._restart()
            return

        # Check all dynamic buttons
        btns = getattr(self, "_pause_btns", {})
        for key, btn in btns.items():
            if not btn.collidepoint(pos):
                continue

            if key.startswith("speed_"):
                spd = float(key.split("_")[1])
                self.game_speed = spd
                return

            if key.startswith("prayer_"):
                parts = key.split("_")
                ptype = parts[1]
                opt = parts[2]
                self.auto_answer[ptype] = opt
                return

            if key.startswith("govt_"):
                opt = key.split("_", 1)[1]
                self.auto_govt = opt
                return

    def _advance_year(self):
        """Process a single year tick: wars, year_tick, then prayers."""
        self.current_year += 1
        # Reset war flags for new year
        for civ in self.civ_sprites:
            civ.at_war = False

        # [Mechanic] Check for wars FIRST so at_war is set before prayers
        self._check_wars()

        # Force all civs to run their year_tick so prayer data is current
        for civ in self.civ_sprites:
            if civ.alive:
                civ.year_tick()

        # [Mechanic] Spawn prayer bubbles AFTER wars and year_tick
        for civ in self.civ_sprites:
            if civ.alive:
                ptype = Prayer.choose_type(civ)
                action = self.auto_answer.get(ptype, "off")
                if action == "grant":
                    self._apply_prayer_effect(civ, ptype)
                elif action == "deny":
                    self.notify(f"{civ.name}: Prayer auto-denied", (160, 160, 160))
                else:
                    # Spawn a clickable bubble above the civ
                    Prayer(civ, ptype, (self.all_sprites, self.prayer_sprites))

        # Auto-handle government choices
        if self.auto_govt != "off":
            for civ in list(self.govt_queue):
                if civ.alive:
                    civ.set_government(self.auto_govt)
                    self.notify(f"{civ.name} auto-established a {self.auto_govt.capitalize()}", civ.color)
            self.govt_queue.clear()
            self.showing_govt = False

    def _spawn_rain_cloud(self, civ):
        """Spawn a cloud that drifts to a civ and rains on it."""
        # Start from the left edge at the civ's vertical position
        start_x = GAME_AREA_X - 40
        start_y = civ.rect.top - TILE_SIZE * 2
        Cloud(start_x, start_y,
              (self.all_sprites, self.cloud_sprites),
              target_civ=civ,
              rain_groups=(self.all_sprites, self.cloud_sprites))

    def _find_safe_spawn(self, origin_x, origin_y):
        """Find a valid spawn position near origin: on land, in bounds, no overlap."""
        # Try increasingly large offsets in a spiral
        offsets = []
        for r in range(2, 8):
            for sign_x in (-1, 1):
                for sign_y in (-1, 1):
                    offsets.append((sign_x * r * TILE_SIZE, sign_y * r * TILE_SIZE))
                    offsets.append((sign_x * r * TILE_SIZE, 0))
                    offsets.append((0, sign_y * r * TILE_SIZE))
        random.shuffle(offsets)

        for ox, oy in offsets:
            nx = origin_x + ox
            ny = origin_y + oy

            # Clamp to map bounds (tribal-sized sprite = 1 tile)
            nx = max(GAME_AREA_X, min(nx, GAME_AREA_X + (MAP_WIDTH - 1) * TILE_SIZE))
            ny = max(0, min(ny, (MAP_HEIGHT - 1) * TILE_SIZE))

            # Check tile is land
            col = int((nx - GAME_AREA_X) // TILE_SIZE)
            row = int(ny // TILE_SIZE)
            if self.level and self.level.tile_at(col, row) != "land":
                continue

            # Check no overlap with existing alive civs
            test_rect = pygame.Rect(int(nx), int(ny), TILE_SIZE, TILE_SIZE)
            overlap = False
            for other in self.civ_sprites:
                if other.alive and test_rect.colliderect(other.rect):
                    overlap = True
                    break
            if not overlap:
                return (nx, ny)

        return None

    def _check_wars(self):
        """Check for war between overlapping or proximate civs."""
        alive_civs = [c for c in self.civ_sprites if c.alive and c.phase != "tribal"]
        for i, a in enumerate(alive_civs):
            for b in alive_civs[i + 1:]:
                # Territory overlap = automatic war (no random check)
                if a.rect.colliderect(b.rect):
                    self._resolve_war(a, b)
                    continue

                # Proximity-based war triggers
                dist = a.pos.distance_to(b.pos)
                if dist > TILE_SIZE * 6:
                    continue
                opposing = (a.government and b.government
                            and a.government != b.government)
                if opposing and random.random() < 0.20:
                    self._resolve_war(a, b)
                elif dist < TILE_SIZE * 3 and random.random() < 0.05:
                    self._resolve_war(a, b)

    def _resolve_war(self, attacker, defender):
        """Resolve combat between two civilizations."""
        # Effective strength: population + war_bonus - wall reduction
        a_str = attacker.population + attacker.war_bonus
        d_str = defender.population + defender.war_bonus
        if defender.has_wall:
            a_str = int(a_str * 0.7)  # walls reduce attacker effectiveness
        if attacker.has_wall:
            d_str = int(d_str * 0.7)

        total = a_str + d_str
        if total == 0:
            return

        # Losses proportional to enemy strength (minimum 1, higher scaling)
        a_max = max(1, d_str * attacker.population // total)
        d_max = max(1, a_str * defender.population // total)
        a_losses = random.randint(max(1, a_max // 3), a_max)
        d_losses = random.randint(max(1, d_max // 3), d_max)

        attacker.population -= a_losses
        defender.population -= d_losses
        attacker.war_bonus = max(0, attacker.war_bonus - 1)
        defender.war_bonus = max(0, defender.war_bonus - 1)

        # Arrow volleys: each side shoots arrows at the other
        fire_groups = (self.all_sprites,)
        a_center = (attacker.rect.centerx, attacker.rect.centery)
        d_center = (defender.rect.centerx, defender.rect.centery)
        # ~3 arrows per death on each side
        a_arrows = max(1, d_losses * 3)
        d_arrows = max(1, a_losses * 3)
        for _ in range(a_arrows):
            ArrowProjectile(a_center, d_center,
                            (self.all_sprites, self.projectile_sprites),
                            fire_groups=fire_groups)
        for _ in range(d_arrows):
            ArrowProjectile(d_center, a_center,
                            (self.all_sprites, self.projectile_sprites),
                            fire_groups=fire_groups)

        attacker.wars_fought += 1
        defender.wars_fought += 1
        attacker.at_war = True
        defender.at_war = True
        self.notify(f"WAR: {attacker.name} vs {defender.name}!", (255, 80, 80))
        play_sound("war")

        # Check for defeat
        if attacker.population <= 0:
            attacker.alive = False
            attacker.kill()
            defender.conquests += 1
            self.notify(f"{attacker.name} was conquered by {defender.name}", (200, 50, 50))
            play_sound("death")
        if defender.population <= 0:
            defender.alive = False
            defender.kill()
            attacker.conquests += 1
            self.notify(f"{defender.name} was conquered by {attacker.name}", (200, 50, 50))
            play_sound("death")

    def _apply_prayer_effect(self, civ, ptype):
        """Apply the effect of a granted prayer."""
        if not civ.alive:
            return

        # Democracy may ignore player prayers (33% chance)
        if civ.should_ignore_prayer():
            self.notify(f"{civ.name}: Democracy ignored your prayer!", (180, 180, 80))
            play_sound("prayer_deny")
            return

        if ptype == "food":
            civ.food += civ.population
        elif ptype == "prosperity":
            bonus = max(1, int(civ.population * 0.33))
            civ.population += bonus
        elif ptype == "rain":
            civ.has_rain = True
            self._spawn_rain_cloud(civ)
        elif ptype == "smite":
            civ.war_bonus = getattr(civ, "war_bonus", 0) + 1

        pname = Prayer.request_name(ptype)
        self.notify(f"{civ.name}: {pname} prayer granted", civ.color)
        play_sound("prayer_grant")

    # ------------------------------------------------------------------
    # State transitions
    # ------------------------------------------------------------------
    def _start_game(self):
        """Transition from menu to game state."""
        init_sounds()
        start_music()
        self.state = "game"
        self.year_timer = 0.0
        self.current_year = 0
        self.all_sprites.empty()
        self.civ_sprites.empty()
        self.prayer_sprites.empty()
        self.building_sprites.empty()
        self.projectile_sprites.empty()
        self.cloud_sprites.empty()
        self.govt_queue.clear()
        self.showing_govt = False
        self.notifications.clear()
        self.message_log.clear()
        self.show_log = False
        self.detail_civ = None
        self.paused = False
        self.ambient_cloud_timer = random.uniform(3.0, 8.0)

        # [Architect] Generate the world map
        self.level = Level(self.all_sprites)

        # [Mechanic] Spawn 2-6 starting civilizations on spaced-out land tiles
        Civilization.reset_counters()
        land_tiles = [
            (col, row)
            for row in range(MAP_HEIGHT)
            for col in range(MAP_WIDTH)
            if self.level.grid[row][col] == "land"
        ]
        num_civs = random.randint(2, 6)
        min_dist = max(5, min(MAP_WIDTH, MAP_HEIGHT) // 4)  # minimum tile distance
        spawn_tiles = []
        random.shuffle(land_tiles)
        for col, row in land_tiles:
            if len(spawn_tiles) >= num_civs:
                break
            too_close = False
            for sc, sr in spawn_tiles:
                if abs(col - sc) + abs(row - sr) < min_dist:
                    too_close = True
                    break
            if not too_close:
                spawn_tiles.append((col, row))
        for col, row in spawn_tiles:
            px = GAME_AREA_X + col * TILE_SIZE
            py = row * TILE_SIZE
            c = Civilization((self.all_sprites, self.civ_sprites), px, py,
                             level=self.level,
                             building_groups=(self.all_sprites, self.building_sprites),
                             on_notify=self.notify)
            c.birth_year = 0

        # [Architect] Add the god cursor last so it draws on top
        self.cursor = GodCursor()
        self.all_sprites.add(self.cursor)

    def _restart(self):
        """Transition from gameover back to menu."""
        stop_music()
        self.state = "menu"
        self.year_timer = 0.0
        self.current_year = 0
        self.all_sprites.empty()
        self.civ_sprites.empty()
        self.prayer_sprites.empty()
        self.building_sprites.empty()
        self.projectile_sprites.empty()
        self.cloud_sprites.empty()
        self.govt_queue.clear()
        self.showing_govt = False
        self.notifications.clear()
        self.message_log.clear()
        self.show_log = False
        self.detail_civ = None
        self.game_speed = 1.0
        self.auto_answer = {"food": "off", "prosperity": "off", "rain": "off", "smite": "off"}
        self.auto_govt = "off"
        self.paused = False
        self.ambient_cloud_timer = 0.0
        self.level = None
        self.cursor = None


# ======================================================================
# Entry point
# ======================================================================
if __name__ == "__main__":
    pygame.init()
    game = Game()
    game.run()
