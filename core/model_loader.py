"""
Advanced Model Loader V4.0 - Load GLB/glTF models với animation support.
Fallback gracefully nếu model không tồn tại.
"""
import os
from pathlib import Path
from typing import Any

from ursina import Entity, Vec3, load_model

from core.asset_manager import asset_manager
from core.logger import game_logger


class ModelLoader:
    """
    Advanced loader cho 3D models với animation và material support.
    """
    
    def __init__(self):
        self.loaded_models: dict[str, Any] = {}
        self.model_cache: dict[str, Any] = {}
        game_logger.info("📦 ModelLoader initialized")
    
    def load_character_model(
        self, 
        name: str, 
        fallback: str = "procedural"
    ) -> tuple[Any, bool]:
        """
        Load character model từ assets/models/characters/.
        
        Args:
            name: Tên model (không có extension)
            fallback: "procedural" hoặc "cube"
        
        Returns:
            (model, is_custom) - is_custom = True nếu load được GLB/glTF
        """
        # Try các extensions
        extensions = [".glb", ".gltf", ".bam"]
        base_path = Path("assets/models/characters")
        
        for ext in extensions:
            model_path = base_path / f"{name}{ext}"
            if model_path.exists():
                try:
                    model = load_model(str(model_path))
                    if model:
                        self.loaded_models[name] = model
                        game_logger.info(f"✅ Loaded character model: {name}{ext}")
                        return (model, True)
                except Exception as e:
                    game_logger.warning(f"⚠️ Failed to load {model_path}: {e}")
        
        # Fallback
        game_logger.debug(f"ℹ️ No custom model for '{name}', using {fallback}")
        return (fallback, False)
    
    def load_furniture_model(
        self,
        name: str,
        fallback: str = "cube"
    ) -> tuple[Any, bool]:
        """
        Load furniture model từ assets/models/furniture/.
        
        Args:
            name: Tên model
            fallback: Fallback shape
        
        Returns:
            (model, is_custom)
        """
        extensions = [".glb", ".gltf", ".bam"]
        base_path = Path("assets/models/furniture")
        
        for ext in extensions:
            model_path = base_path / f"{name}{ext}"
            if model_path.exists():
                try:
                    model = load_model(str(model_path))
                    if model:
                        self.loaded_models[name] = model
                        game_logger.info(f"✅ Loaded furniture model: {name}{ext}")
                        return (model, True)
                except Exception as e:
                    game_logger.warning(f"⚠️ Failed to load {model_path}: {e}")
        
        game_logger.debug(f"ℹ️ No custom model for '{name}', using {fallback}")
        return (fallback, False)
    
    def get_available_character_models(self) -> list[str]:
        """
        Lấy danh sách character models có sẵn (không có extension).
        
        Returns:
            List tên models
        """
        base_path = Path("assets/models/characters")
        if not base_path.exists():
            return []
        
        models = set()
        for ext in [".glb", ".gltf", ".bam"]:
            for file in base_path.glob(f"*{ext}"):
                models.add(file.stem)
        
        return sorted(list(models))
    
    def get_available_furniture_models(self) -> list[str]:
        """Lấy danh sách furniture models có sẵn."""
        base_path = Path("assets/models/furniture")
        if not base_path.exists():
            return []
        
        models = set()
        for ext in [".glb", ".gltf", ".bam"]:
            for file in base_path.glob(f"*{ext}"):
                models.add(file.stem)
        
        return sorted(list(models))
    
    def preload_models(self, model_names: list[str], model_type: str = "character"):
        """
        Preload một batch models để tránh lag khi spawn.
        
        Args:
            model_names: List tên models
            model_type: "character" hoặc "furniture"
        """
        game_logger.info(f"📦 Preloading {len(model_names)} {model_type} models...")
        
        load_func = self.load_character_model if model_type == "character" else self.load_furniture_model
        
        success = 0
        for name in model_names:
            model, is_custom = load_func(name)
            if is_custom:
                success += 1
        
        game_logger.info(f"✅ Preloaded {success}/{len(model_names)} custom models")
    
    def cleanup(self):
        """Cleanup cache."""
        self.loaded_models.clear()
        self.model_cache.clear()
        game_logger.info("📦 ModelLoader cleaned up")


# Singleton
model_loader = ModelLoader()


# Helper functions
def load_character_model(name: str, fallback: str = "procedural") -> tuple[Any, bool]:
    """
    Quick helper để load character model.
    
    Returns:
        (model, is_custom_model)
    """
    return model_loader.load_character_model(name, fallback)


def load_furniture_model(name: str, fallback: str = "cube") -> tuple[Any, bool]:
    """Quick helper để load furniture model."""
    return model_loader.load_furniture_model(name, fallback)


# Example usage
if __name__ == "__main__":
    game_logger.info("=" * 60)
    game_logger.info("Model Loader Test")
    game_logger.info("=" * 60)
    
    # List available models
    char_models = model_loader.get_available_character_models()
    furn_models = model_loader.get_available_furniture_models()
    
    game_logger.info(f"Character models available: {len(char_models)}")
    for m in char_models:
        game_logger.info(f"  - {m}")
    
    game_logger.info(f"Furniture models available: {len(furn_models)}")
    for m in furn_models:
        game_logger.info(f"  - {m}")
    
    # Test load
    if char_models:
        model, is_custom = load_character_model(char_models[0])
        game_logger.info(f"Test load '{char_models[0]}': Custom={is_custom}")
    else:
        model, is_custom = load_character_model("test_char")
        game_logger.info(f"Test load 'test_char' (not exists): Custom={is_custom}, Fallback={model}")
