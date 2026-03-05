# tests/crash_test.py
import sys
import os
import pygame

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


def run_test():
    print("--- STARTING CRASH TEST ---")
    try:
        from settings import WIDTH, HEIGHT
        import main

        # Headless mode allows testing on servers (optional)
        # os.environ["SDL_VIDEODRIVER"] = "dummy"

        pygame.init()
        # Initialize screen just like main.py
        pygame.display.set_mode((WIDTH, HEIGHT))

        # Attempt to init Game class
        game = main.Game()

        # Run one logic update
        game.all_sprites.update(0.1)

        print("--- SUCCESS: Game booted and updated without crashing ---")
        return True

    except Exception as e:
        print(f"\n!!! CRASH DETECTED !!!\nError: {e}")
        return False
    finally:
        pygame.quit()


if __name__ == "__main__":
    if not run_test():
        sys.exit(1)