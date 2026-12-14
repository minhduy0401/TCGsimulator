"""Cấu hình gameplay và cài đặt người dùng cho TCG Card Shop Simulator V3.0."""
import json
import os
from dataclasses import dataclass, asdict

# Gameplay tuning (real-time seconds/minutes).
DAY_MINUTES = 20
SPAWN_INTERVAL = 20
MAX_CUSTOMERS = 10
PLAYER_SPEED = 4.5
NPC_SPEED = 1.8
MATCH_DURATION = 90
CHECKOUT_SECONDS = 3.0
INTERACT_DISTANCE = 4.5

USER_SETTINGS_FILE = "user_settings.json"

RESOLUTIONS = ["1280x720", "1600x900", "1920x1080"]
QUALITY_LEVELS = ["Low", "Medium", "High"]
FPS_OPTIONS = [30, 60, 120, 0]  # 0 = Không giới hạn
TIME_SPEEDS = [0.5, 1.0, 2.0, 4.0]


@dataclass
class UserSettings:
    resolution: str = "1280x720"
    fullscreen: bool = False
    graphics_quality: str = "High"
    shadows: bool = True
    volume: float = 0.7
    mouse_sensitivity: float = 1.0
    fps_limit: int = 60
    show_fps: bool = False
    time_speed: float = 1.0

    def parse_resolution(self) -> tuple[int, int]:
        try:
            w, h = self.resolution.lower().split("x")
            return max(800, int(w)), max(600, int(h))
        except Exception:
            return 1280, 720

    def save(self):
        try:
            with open(USER_SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def load(cls) -> "UserSettings":
        if not os.path.exists(USER_SETTINGS_FILE):
            return cls()
        try:
            with open(USER_SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            cfg = cls()
            for key, val in data.items():
                if hasattr(cfg, key):
                    setattr(cfg, key, val)
            if cfg.resolution not in RESOLUTIONS:
                cfg.resolution = "1280x720"
            if cfg.graphics_quality not in QUALITY_LEVELS:
                cfg.graphics_quality = "High"
            cfg.volume = max(0.0, min(1.0, float(cfg.volume)))
            cfg.mouse_sensitivity = max(0.3, min(2.0, float(cfg.mouse_sensitivity)))
            if cfg.fps_limit not in FPS_OPTIONS:
                cfg.fps_limit = 60
            if cfg.time_speed not in TIME_SPEEDS:
                cfg.time_speed = 1.0
            return cfg
        except Exception:
            return cls()
