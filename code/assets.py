"""
Asset Loader - Centralized loading and caching of all game assets.
FINISHING MODE: Load actual image files from assets/ directory.
Falls back to colored surfaces if an asset file is missing.
"""

import os
import sys
import random
import pygame
from settings import TILE_SIZE, CIV_COLORS


def _base_dir():
    """Returns the project root, compatible with PyInstaller bundles."""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Base path to assets directory
ASSET_DIR = os.path.join(_base_dir(), "assets")

# Map CIV_COLORS tuples to the color name used in asset filenames
COLOR_NAME_MAP = {
    (230, 70, 70):   "red",
    (70, 130, 230):  "Blue",
    (70, 200, 70):   "Green",
    (230, 200, 50):  "Yellow",
    (200, 100, 230): "Purple",
    (230, 140, 50):  "Orange",
    (50, 210, 210):  "Cyan",
    (230, 100, 170): "Pink",
    (160, 210, 80):  "Lime",
    (180, 130, 80):  "Brown",
}

# Phase -> (subdirectory, filename prefix, frame_width, frame_height, is_spritesheet)
PHASE_ASSET_INFO = {
    "tribal":       ("Tribal_Animations", "Tribal", 90, 90, True),
    "agricultural": ("Village_Animation", "Village", 500, 500, False),
    "town":         ("Town_Animations", "Town", 90, 90, False),
    "city":         ("City animations", "City", 500, 500, False),
}

# Cache: (color_tuple, phase) -> list of pygame.Surface frames
_cache = {}


def _find_asset_file(subdir, prefix, color_name):
    """Find the asset file, handling inconsistent capitalization."""
    base = os.path.join(ASSET_DIR, "Civ_animations", subdir)
    # Try exact match first
    filename = f"{prefix}_{color_name}.png"
    path = os.path.join(base, filename)
    if os.path.exists(path):
        return path
    # Try case-insensitive search
    if os.path.isdir(base):
        lower_target = filename.lower()
        for f in os.listdir(base):
            if f.lower() == lower_target:
                return os.path.join(base, f)
    # Special case: "New Piskel.png" is the red tribal spritesheet
    if color_name.lower() == "red" and prefix == "Tribal":
        fallback = os.path.join(base, "New Piskel.png")
        if os.path.exists(fallback):
            return fallback
    return None


def get_civ_frames(color_tuple, phase, target_size):
    """
    Load and return a list of animation frames for the given civ color and phase.

    Parameters
    ----------
    color_tuple : tuple
        The RGB color tuple from CIV_COLORS.
    phase : str
        One of "tribal", "agricultural", "town", "city".
    target_size : int
        The pixel size to scale each frame to (square).

    Returns
    -------
    list of pygame.Surface
        List of frames (1 frame for static phases, multiple for tribal).
        Returns colored fallback surfaces if asset is missing.
    """
    cache_key = (color_tuple, phase, target_size)
    if cache_key in _cache:
        return _cache[cache_key]

    color_name = COLOR_NAME_MAP.get(color_tuple)
    if color_name is None:
        # Unknown color, return fallback
        frames = [_make_fallback(color_tuple, target_size)]
        _cache[cache_key] = frames
        return frames

    info = PHASE_ASSET_INFO.get(phase)
    if info is None:
        frames = [_make_fallback(color_tuple, target_size)]
        _cache[cache_key] = frames
        return frames

    subdir, prefix, frame_w, frame_h, is_spritesheet = info
    path = _find_asset_file(subdir, prefix, color_name)

    if path is None:
        frames = [_make_fallback(color_tuple, target_size)]
        _cache[cache_key] = frames
        return frames

    try:
        sheet = pygame.image.load(path).convert_alpha()
    except pygame.error:
        frames = [_make_fallback(color_tuple, target_size)]
        _cache[cache_key] = frames
        return frames

    if is_spritesheet:
        # Split spritesheet into individual frames
        sheet_w = sheet.get_width()
        num_frames = max(1, sheet_w // frame_w)
        frames = []
        for i in range(num_frames):
            frame_surf = sheet.subsurface((i * frame_w, 0, frame_w, frame_h))
            scaled = pygame.transform.scale(frame_surf, (target_size, target_size))
            frames.append(scaled)
    else:
        # Single static image
        scaled = pygame.transform.scale(sheet, (target_size, target_size))
        frames = [scaled]

    _cache[cache_key] = frames
    return frames


def _make_fallback(color, size):
    """Create a solid-color fallback surface."""
    surf = pygame.Surface((size, size))
    surf.fill(color)
    return surf


# ---------------------------------------------------------------------------
# Tileset loading
# ---------------------------------------------------------------------------
_tile_cache = {}


def _load_tileset(filename, frame_w, frame_h):
    """Load a tileset spritesheet and split into frames scaled to TILE_SIZE."""
    cache_key = filename
    if cache_key in _tile_cache:
        return _tile_cache[cache_key]

    path = os.path.join(ASSET_DIR, "Tilesets", filename)
    if not os.path.exists(path):
        _tile_cache[cache_key] = None
        return None

    try:
        sheet = pygame.image.load(path).convert_alpha()
    except pygame.error:
        _tile_cache[cache_key] = None
        return None

    sheet_w = sheet.get_width()
    num_frames = max(1, sheet_w // frame_w)
    frames = []
    for i in range(num_frames):
        frame = sheet.subsurface((i * frame_w, 0, frame_w, frame_h))
        scaled = pygame.transform.scale(frame, (TILE_SIZE // 2, TILE_SIZE // 2))
        frames.append(scaled)

    _tile_cache[cache_key] = frames
    return frames


def get_land_tile():
    """Return a random grass tile surface scaled to TILE_SIZE."""
    frames = _load_tileset("Grass.png", 16, 16)
    if frames:
        return random.choice(frames)
    return None


def get_water_tile():
    """Return a random water tile surface scaled to TILE_SIZE."""
    frames = _load_tileset("Water.png", 16, 16)
    if frames:
        return random.choice(frames)
    return None


# ---------------------------------------------------------------------------
# Resource image loading
# ---------------------------------------------------------------------------
_resource_cache = {}


def get_resource_image(resource_type, target_size):
    """
    Load and return a resource image scaled to target_size.

    Maps: "wood" and "food" -> Forest.png, "stone" -> Rocks.png.
    Returns None if asset is missing (caller should use fallback).
    """
    cache_key = (resource_type, target_size)
    if cache_key in _resource_cache:
        return _resource_cache[cache_key]

    filename_map = {
        "wood": "Forest.png",
        "food": "Forest.png",
        "stone": "Rocks.png",
    }
    filename = filename_map.get(resource_type)
    if filename is None:
        _resource_cache[cache_key] = None
        return None

    path = os.path.join(ASSET_DIR, "Tilesets", filename)
    if not os.path.exists(path):
        _resource_cache[cache_key] = None
        return None

    try:
        img = pygame.image.load(path).convert_alpha()
        scaled = pygame.transform.scale(img, (target_size, target_size))
        _resource_cache[cache_key] = scaled
        return scaled
    except pygame.error:
        _resource_cache[cache_key] = None
        return None


def clear_cache():
    """Clear all asset caches (e.g., on game restart)."""
    _cache.clear()
    _tile_cache.clear()
    _resource_cache.clear()


# ---------------------------------------------------------------------------
# Sound system
# ---------------------------------------------------------------------------
_sound_cache = {}
_sounds_initialized = False

# Map sound names to filenames in assets/sounds/
SOUND_FILES = {
    "war":          "War.wav",
    "advancement":  "civilization advancement.wav",
    "death":        "civ death.wav",
    "gameover":     "end of game.wav",
    "prayer_grant": "Prayer accepted.wav",
    "prayer_deny":  "prayer denied.wav",
}


def init_sounds():
    """Initialize the mixer and preload all sound effects."""
    global _sounds_initialized
    if _sounds_initialized:
        return
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        _sounds_initialized = True
    except pygame.error:
        _sounds_initialized = False
        return

    sounds_dir = os.path.join(ASSET_DIR, "sounds")
    for name, filename in SOUND_FILES.items():
        path = os.path.join(sounds_dir, filename)
        if os.path.exists(path):
            try:
                _sound_cache[name] = pygame.mixer.Sound(path)
                _sound_cache[name].set_volume(0.5)
            except pygame.error:
                pass


def play_sound(name):
    """Play a named sound effect. Silently does nothing if unavailable."""
    if not _sounds_initialized:
        init_sounds()
    sound = _sound_cache.get(name)
    if sound:
        sound.play()


# ---------------------------------------------------------------------------
# Background music
# ---------------------------------------------------------------------------
_music_playing = False

MUSIC_FILE = "background music.wav"
MUSIC_VOLUME = 0.3


def start_music():
    """Start looping background music. Safe to call multiple times."""
    global _music_playing
    if _music_playing:
        return
    if not _sounds_initialized:
        init_sounds()
    if not _sounds_initialized:
        return
    path = os.path.join(ASSET_DIR, "sounds", MUSIC_FILE)
    if not os.path.exists(path):
        return
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(MUSIC_VOLUME)
        pygame.mixer.music.play(-1)  # loop forever
        _music_playing = True
    except pygame.error:
        pass


def stop_music():
    """Stop background music."""
    global _music_playing
    if not _music_playing:
        return
    try:
        pygame.mixer.music.stop()
    except pygame.error:
        pass
    _music_playing = False
