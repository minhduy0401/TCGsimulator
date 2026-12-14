"""Điểm khởi chạy chính của TCG Card Shop Simulator V4.1."""
from ursina import Ursina, Vec2

from core.logger import game_logger, log_game_event

log_game_event("=== TCG CARD SHOP SIMULATOR V4.1 STARTING ===")

from settings import UserSettings

user_cfg = UserSettings.load()
win_w, win_h = user_cfg.parse_resolution()

app = Ursina(
    title="TCG Card Shop Simulator 3D - V4.1",
    borderless=False,
    fullscreen=user_cfg.fullscreen,
    size=Vec2(win_w, win_h),
)

game_logger.info(f"🖥️ Window: {win_w}x{win_h}, Fullscreen: {user_cfg.fullscreen}")

from core.game_manager import GameManager  # noqa: E402

manager = GameManager(start_in_game=False)


def update():
    manager.update()


def input(key):
    manager.input(key)


if __name__ == "__main__":
    log_game_event("Starting Ursina main loop")
    app.run()

