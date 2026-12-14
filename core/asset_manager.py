"""
Asset Manager V4.0 - Quản lý tập trung models, textures, audio với cache và fallback.
Hỗ trợ GLB, glTF, BAM formats cho Panda3D/Ursina.
"""
import os
from pathlib import Path
from typing import Any

from ursina import Audio, Entity, load_model, load_texture

from core.logger import game_logger, log_asset_error


class AssetManager:
    """
    Singleton quản lý tất cả assets: models, textures, audio.
    Cache để tránh load lại, fallback an toàn khi missing.
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.model_cache: dict[str, Any] = {}
        self.texture_cache: dict[str, Any] = {}
        self.audio_cache: dict[str, Audio | None] = {}
        
        # Đường dẫn asset directories
        self.models_dir = Path("assets/models")
        self.textures_dir = Path("assets/textures")
        self.audio_dir = Path("assets/audio")
        self.cards_dir = Path("assets/cards")
        
        game_logger.info("🎨 AssetManager initialized")
        self._scan_available_assets()
    
    def _scan_available_assets(self):
        """Scan và log các assets có sẵn."""
        try:
            # Count models
            model_count = 0
            if self.models_dir.exists():
                for ext in [".glb", ".gltf", ".bam"]:
                    model_count += len(list(self.models_dir.rglob(f"*{ext}")))
            
            # Count textures
            texture_count = 0
            if self.textures_dir.exists():
                for ext in [".png", ".jpg", ".jpeg"]:
                    texture_count += len(list(self.textures_dir.rglob(f"*{ext}")))
            
            # Count audio
            audio_count = 0
            if self.audio_dir.exists():
                for ext in [".wav", ".ogg", ".mp3"]:
                    audio_count += len(list(self.audio_dir.rglob(f"*{ext}")))
            
            game_logger.info(f"   📦 Found {model_count} models, {texture_count} textures, {audio_count} audio files")
            
        except Exception as e:
            game_logger.warning(f"⚠️ Asset scan failed: {e}")
    
    def load_model_safe(self, path: str, fallback: str = "cube") -> Any:
        """
        Load model 3D với cache và fallback.
        
        Args:
            path: Đường dẫn tới model (relative to project root)
            fallback: Fallback shape nếu load thất bại
        
        Returns:
            Model object (hoặc fallback shape)
        """
        # Check cache
        if path in self.model_cache:
            return self.model_cache[path]
        
        # Try load
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"Model not found: {path}")
            
            model = load_model(path)
            if model is None:
                raise ValueError(f"Failed to load model: {path}")
            
            self.model_cache[path] = model
            game_logger.debug(f"✅ Loaded model: {path}")
            return model
            
        except Exception as e:
            log_asset_error(path, e, fallback)
            # Return fallback
            if fallback not in self.model_cache:
                self.model_cache[fallback] = fallback
            return fallback
    
    def load_texture_safe(self, path: str, fallback_color: tuple = (255, 255, 255)) -> Any:
        """
        Load texture với cache và fallback.
        
        Args:
            path: Đường dẫn tới texture
            fallback_color: Màu fallback nếu load thất bại
        
        Returns:
            Texture object (hoặc None để dùng màu)
        """
        # Check cache
        if path in self.texture_cache:
            return self.texture_cache[path]
        
        # Try load
        try:
            if not os.path.exists(path):
                raise FileNotFoundError(f"Texture not found: {path}")
            
            tex = load_texture(path)
            if tex is None:
                raise ValueError(f"Failed to load texture: {path}")
            
            self.texture_cache[path] = tex
            game_logger.debug(f"✅ Loaded texture: {path}")
            return tex
            
        except Exception as e:
            log_asset_error(path, e, f"color {fallback_color}")
            self.texture_cache[path] = None
            return None
    
    def load_audio_safe(self, name: str) -> Audio | None:
        """
        Load audio file với cache.
        
        Args:
            name: Tên file (không có extension)
        
        Returns:
            Audio object hoặc None nếu không tìm thấy
        """
        # Check cache
        if name in self.audio_cache:
            return self.audio_cache[name]
        
        # Try load with multiple extensions
        for ext in [".wav", ".ogg", ".mp3"]:
            path = self.audio_dir / f"{name}{ext}"
            if path.exists():
                try:
                    audio = Audio(str(path), autoplay=False, loop=False)
                    self.audio_cache[name] = audio
                    game_logger.debug(f"✅ Loaded audio: {name}{ext}")
                    return audio
                except Exception as e:
                    log_asset_error(str(path), e)
        
        # Not found
        game_logger.warning(f"⚠️ Audio not found: {name}")
        self.audio_cache[name] = None
        return None
    
    def get_character_models(self) -> list[str]:
        """
        Lấy danh sách character models có sẵn.
        
        Returns:
            List các đường dẫn model GLB/glTF/BAM
        """
        char_dir = self.models_dir / "characters"
        if not char_dir.exists():
            return []
        
        models = []
        for ext in [".glb", ".gltf", ".bam"]:
            models.extend([str(p) for p in char_dir.glob(f"*{ext}")])
        
        return sorted(models)
    
    def get_furniture_models(self) -> list[str]:
        """
        Lấy danh sách furniture models có sẵn.
        
        Returns:
            List các đường dẫn model
        """
        furn_dir = self.models_dir / "furniture"
        if not furn_dir.exists():
            return []
        
        models = []
        for ext in [".glb", ".gltf", ".bam"]:
            models.extend([str(p) for p in furn_dir.glob(f"*{ext}")])
        
        return sorted(models)
    
    def clear_cache(self):
        """Xóa cache (dùng khi cần reload assets)."""
        game_logger.info("🗑️ Clearing asset cache")
        self.model_cache.clear()
        self.texture_cache.clear()
        # Audio cache giữ lại vì Audio objects cần cleanup đúng cách
    
    def get_cache_stats(self) -> dict:
        """Lấy thống kê cache."""
        return {
            "models_cached": len(self.model_cache),
            "textures_cached": len(self.texture_cache),
            "audio_cached": len(self.audio_cache),
        }


# Singleton instance
asset_manager = AssetManager()


# Helper functions để sử dụng nhanh
def load_model_safe(path: str, fallback: str = "cube") -> Any:
    """Load model an toàn với fallback."""
    return asset_manager.load_model_safe(path, fallback)


def load_texture_safe(path: str, fallback_color: tuple = (255, 255, 255)) -> Any:
    """Load texture an toàn với fallback color."""
    return asset_manager.load_texture_safe(path, fallback_color)


def load_audio_safe(name: str) -> Audio | None:
    """Load audio an toàn."""
    return asset_manager.load_audio_safe(name)


# Example usage
if __name__ == "__main__":
    from ursina import Ursina
    app = Ursina()
    
    # Test asset manager
    game_logger.info("=" * 60)
    game_logger.info("Asset Manager Test")
    game_logger.info("=" * 60)
    
    # Test load model
    model = load_model_safe("assets/models/characters/test.glb", "cube")
    game_logger.info(f"Model: {model}")
    
    # Test load texture
    tex = load_texture_safe("assets/textures/wood_floor.png")
    game_logger.info(f"Texture: {tex}")
    
    # Stats
    stats = asset_manager.get_cache_stats()
    game_logger.info(f"Cache stats: {stats}")
    
    # Character models available
    char_models = asset_manager.get_character_models()
    game_logger.info(f"Character models: {len(char_models)}")
    for m in char_models:
        game_logger.info(f"  - {m}")
    
    app.run()
