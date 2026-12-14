"""Quản lý âm thanh nhạc nền và hiệu ứng (BGM & SFX) với logging V4.0."""
import os
from ursina import Audio

from core.logger import game_logger, log_asset_error


class AudioManager:
    def __init__(self, master_volume: float = 0.7):
        self.master_volume = max(0.0, min(1.0, master_volume))
        self.bgm: Audio | None = None
        self._sounds: dict[str, Audio] = {}
        self._load_all()

    def _load_all(self):
        """Load tất cả audio files với error handling và logging."""
        bgm_path = "assets/audio/bgm_cozy_shop.wav"
        if os.path.exists(bgm_path):
            try:
                self.bgm = Audio(bgm_path, loop=True, autoplay=True, volume=0.22 * self.master_volume)
                game_logger.info(f"🎵 BGM loaded: {bgm_path}")
            except Exception as e:
                log_asset_error(bgm_path, e, "silent mode")
                self.bgm = None

        sfx_files = {
            "footstep": ("assets/audio/footstep.wav", 0.25),
            "door_bell": ("assets/audio/door_bell.wav", 0.40),
            "checkout": ("assets/audio/checkout.wav", 0.50),
            "pack_rip": ("assets/audio/pack_rip.wav", 0.60),
            "card_flip": ("assets/audio/card_flip.wav", 0.40),
            "rare_pull": ("assets/audio/rare_pull.wav", 0.58),
            "ui_click": ("assets/audio/ui_click.wav", 0.35),
        }
        
        loaded_count = 0
        for key, (path, base_vol) in sfx_files.items():
            if os.path.exists(path):
                try:
                    snd = Audio(path, loop=False, autoplay=False, volume=base_vol * self.master_volume)
                    snd._base_vol = base_vol
                    self._sounds[key] = snd
                    loaded_count += 1
                except Exception as e:
                    log_asset_error(path, e)
            else:
                game_logger.warning(f"⚠️ SFX not found: {path}")
        
        game_logger.info(f"🔊 Loaded {loaded_count}/{len(sfx_files)} sound effects")

    def set_volume(self, volume: float):
        """Thay đổi master volume và cập nhật tất cả audio."""
        self.master_volume = max(0.0, min(1.0, volume))
        if self.bgm is not None:
            try:
                self.bgm.volume = 0.22 * self.master_volume
            except Exception as e:
                game_logger.warning(f"⚠️ Failed to set BGM volume: {e}")
        
        for snd in self._sounds.values():
            try:
                snd.volume = getattr(snd, "_base_vol", 0.5) * self.master_volume
            except Exception as e:
                game_logger.warning(f"⚠️ Failed to set SFX volume: {e}")

    def play(self, name: str, pitch: float = 1.0):
        """
        Phát sound effect với pitch tùy chỉnh.
        
        Args:
            name: Tên sound effect
            pitch: Độ cao âm (1.0 = normal)
        """
        if self.master_volume <= 0.01:
            return
        
        snd = self._sounds.get(name)
        if snd is None:
            game_logger.debug(f"⚠️ Sound '{name}' not found in loaded sounds")
            return
        
        try:
            snd.pitch = pitch
            snd.play()
        except Exception as e:
            game_logger.debug(f"⚠️ Failed to play sound '{name}': {e}")

