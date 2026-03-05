# Playing God - Global Settings
# PROTOTYPE MODE: All visuals are colored surfaces (no asset loading)

# ============================================================================
# SCREEN CONFIGURATION
# ============================================================================
import pygame as _pg
_pg.init()
_info = _pg.display.Info()
_screen_w, _screen_h = _info.current_w, _info.current_h

PANEL_WIDTH = 240          # left-side civilization info panel
GAME_AREA_X = PANEL_WIDTH  # map starts after the panel

# Fit to screen with a small margin for taskbar / title bar
WIDTH = _screen_w - 40
HEIGHT = _screen_h - 80
FPS = 60

# ============================================================================
# TILE SYSTEM
# ============================================================================
TILE_SIZE = 32
MAP_WIDTH = (WIDTH - PANEL_WIDTH) // TILE_SIZE
MAP_HEIGHT = HEIGHT // TILE_SIZE

# ============================================================================
# COLORS (RGB Tuples)
# ============================================================================
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (34, 139, 34)
BLUE = (0, 100, 200)
RED = (200, 50, 50)
BROWN = (139, 90, 43)
GRAY = (128, 128, 128)
DARK_GREEN = (0, 100, 0)
WATER_BLUE = (30, 144, 255)
SAND = (194, 178, 128)
LIGHT_GREEN = (144, 238, 144)

# Unique colors assigned to civilizations (up to 10)
CIV_COLORS = [
    (230, 70, 70),    # red
    (70, 130, 230),   # blue
    (70, 200, 70),    # green
    (230, 200, 50),   # yellow
    (200, 100, 230),  # purple
    (230, 140, 50),   # orange
    (50, 210, 210),   # cyan
    (230, 100, 170),  # pink
    (160, 210, 80),   # lime
    (180, 130, 80),   # brown
]
PANEL_BG = (20, 20, 30)       # dark panel background
PANEL_BORDER = (60, 60, 80)   # panel border color

# ============================================================================
# GAME MECHANICS - TIME
# ============================================================================
YEAR_DURATION = 5   # seconds per in-game year
MAX_YEARS = 100     # game ends after this many years
CONQUEST_VICTORY = 3  # number of conquests needed for victory
SPEED_OPTIONS = [0.5, 1.0, 2.0, 4.0]  # game speed multipliers

# ============================================================================
# GAME MECHANICS - TRIBAL CIVILIZATION
# ============================================================================
TRIBAL_GROWTH = 0.30      # Growth rate per year
TRIBAL_DEATH = 0.10       # Death rate per year

# ============================================================================
# GAME MECHANICS - CIVIL CIVILIZATION
# ============================================================================
CIVIL_GROWTH = 0.33       # Growth rate per year
CIVIL_DEATH = 0.15        # Death rate per year

# ============================================================================
# GAME MECHANICS - RESOURCES
# ============================================================================
FOOD_PER_CITIZEN = 1      # Food consumption per citizen per year

# ============================================================================
# GAME MECHANICS - DEFECTION / REBELLION
# ============================================================================
DEFECTION_THRESHOLD = 10      # Threshold for defection/rebellion events
DEFECTION_MIN_SPLIT = 5       # Minimum population split during defection
