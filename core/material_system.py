"""
Material System V4.0 - PBR materials với normal maps, roughness, metallic.
Hỗ trợ fallback cho các quality levels.
"""
from dataclasses import dataclass
from typing import Any

from ursina import Entity, color, load_texture

from core.asset_manager import asset_manager
from core.logger import game_logger


@dataclass
class MaterialConfig:
    """
    Configuration cho một material.
    
    Fields:
        name: Tên material
        base_color: Màu cơ bản (RGB 0-255)
        albedo_map: Đường dẫn texture chính
        normal_map: Đường dẫn normal map (optional)
        roughness_map: Đường dẫn roughness map (optional)
        metallic_map: Đường dẫn metallic map (optional)
        roughness_value: Giá trị roughness nếu không có map (0-1)
        metallic_value: Giá trị metallic nếu không có map (0-1)
    """
    name: str
    base_color: tuple[int, int, int] = (200, 200, 200)
    albedo_map: str | None = None
    normal_map: str | None = None
    roughness_map: str | None = None
    metallic_map: str | None = None
    roughness_value: float = 0.5
    metallic_value: float = 0.0


class MaterialLibrary:
    """
    Library chứa các materials được định nghĩa sẵn cho game.
    """
    
    # Wood materials
    WOOD_FLOOR = MaterialConfig(
        name="wood_floor",
        base_color=(148, 108, 68),
        albedo_map="assets/textures/wood_floor.png",
        roughness_value=0.6,
        metallic_value=0.0,
    )
    
    WOOD_FURNITURE = MaterialConfig(
        name="wood_furniture",
        base_color=(175, 138, 102),
        albedo_map="assets/textures/materials/wood_grain.png",
        roughness_value=0.5,
        metallic_value=0.0,
    )
    
    # Metal materials
    STEEL_DARK = MaterialConfig(
        name="steel_dark",
        base_color=(190, 200, 215),
        albedo_map="assets/textures/materials/steel_brushed.png",
        roughness_value=0.3,
        metallic_value=0.9,
    )
    
    GOLD_ACCENT = MaterialConfig(
        name="gold_accent",
        base_color=(224, 178, 78),
        albedo_map=None,
        roughness_value=0.2,
        metallic_value=0.95,
    )
    
    # Walls
    WALL_CREAM = MaterialConfig(
        name="wall_cream",
        base_color=(240, 235, 220),
        albedo_map="assets/textures/wall_cream.png",
        roughness_value=0.8,
        metallic_value=0.0,
    )
    
    WALL_NAVY = MaterialConfig(
        name="wall_navy",
        base_color=(30, 42, 62),
        albedo_map="assets/textures/wall_navy.png",
        roughness_value=0.7,
        metallic_value=0.0,
    )
    
    # Glass
    GLASS = MaterialConfig(
        name="glass",
        base_color=(190, 232, 255),
        albedo_map=None,
        roughness_value=0.05,
        metallic_value=0.1,
    )
    
    # Cardboard
    CARDBOARD = MaterialConfig(
        name="cardboard",
        base_color=(184, 156, 118),
        albedo_map="assets/textures/cardboard.png",
        roughness_value=0.9,
        metallic_value=0.0,
    )


class MaterialSystem:
    """
    V4.0: Áp dụng materials lên entities với quality-aware loading.
    """
    
    def __init__(self, quality: str = "High"):
        self.quality = quality
        self.texture_cache: dict[str, Any] = {}
        game_logger.info(f"🎨 MaterialSystem initialized: {quality}")
    
    def apply_material(
        self, 
        entity: Entity, 
        material: MaterialConfig,
        tint: tuple[int, int, int] | None = None
    ):
        """
        Áp dụng material lên entity.
        
        Args:
            entity: Entity để apply material
            material: MaterialConfig
            tint: Override base_color nếu cần
        """
        if not entity or entity.is_empty():
            return
        
        # Base color
        final_color = tint if tint else material.base_color
        entity.color = color.rgb32(*final_color)
        
        # Load albedo texture theo quality
        if material.albedo_map and self.quality != "Low":
            tex = self._load_texture_cached(material.albedo_map)
            if tex:
                entity.texture = tex
        
        # TODO: Normal maps, roughness, metallic maps
        # Ursina cơ bản không support PBR đầy đủ, cần custom shader
        # Hiện tại chỉ dùng albedo + color
        
        # Store material info cho future use
        entity._material = material
        entity._material_roughness = material.roughness_value
        entity._material_metallic = material.metallic_value
    
    def _load_texture_cached(self, path: str) -> Any:
        """Load texture với cache."""
        if path in self.texture_cache:
            return self.texture_cache[path]
        
        tex = asset_manager.load_texture_safe(path)
        if tex:
            self.texture_cache[path] = tex
        return tex
    
    def set_quality(self, quality: str):
        """Thay đổi quality level."""
        old_quality = self.quality
        self.quality = quality
        
        if quality == "Low" and old_quality != "Low":
            # Clear texture cache khi chuyển sang Low
            self.texture_cache.clear()
            game_logger.info("🎨 Cleared texture cache (Low quality)")
        
        game_logger.info(f"🎨 MaterialSystem quality: {quality}")
    
    def cleanup(self):
        """Cleanup cache."""
        self.texture_cache.clear()
        game_logger.info("🎨 MaterialSystem cleaned up")


# Singleton instance
material_system = MaterialSystem()


# Helper function
def apply_material(entity: Entity, material: MaterialConfig, tint: tuple | None = None):
    """
    Quick helper để apply material.
    
    Example:
        from core.material_system import apply_material, MaterialLibrary
        
        apply_material(floor_entity, MaterialLibrary.WOOD_FLOOR)
        apply_material(wall, MaterialLibrary.WALL_CREAM, tint=(255, 240, 230))
    """
    material_system.apply_material(entity, material, tint)


# Example usage
if __name__ == "__main__":
    game_logger.info("=" * 60)
    game_logger.info("Material System Test")
    game_logger.info("=" * 60)
    
    # List available materials
    materials = [
        MaterialLibrary.WOOD_FLOOR,
        MaterialLibrary.STEEL_DARK,
        MaterialLibrary.GLASS,
        MaterialLibrary.WALL_CREAM,
    ]
    
    for mat in materials:
        game_logger.info(f"Material: {mat.name}")
        game_logger.info(f"  Color: {mat.base_color}")
        game_logger.info(f"  Roughness: {mat.roughness_value}")
        game_logger.info(f"  Metallic: {mat.metallic_value}")
        game_logger.info(f"  Albedo: {mat.albedo_map or 'None'}")
