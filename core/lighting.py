"""Quản lý ánh sáng, bóng đổ, anti-aliasing và chất lượng đồ họa cho môi trường 3D V4.1."""
from panda3d.core import AntialiasAttrib
from ursina import AmbientLight, DirectionalLight, Entity, PointLight, Sky, Vec2, Vec3, color, render, scene
from ursina.shaders import basic_lighting_shader, lit_with_shadows_shader

from core.logger import game_logger


class LightingManager:
    """Quản lý hệ thống ánh sáng ấm, local lights, time-of-day và shader lit có/không bóng đổ."""

    def __init__(self, quality: str = "High", shadows: bool = True):
        self.quality = quality
        self.shadows_enabled = shadows
        self.sun: DirectionalLight | None = None
        self.ambient: AmbientLight | None = None
        self.sky: Sky | None = None
        self.world_entities: list[Entity] = []
        self.local_lights: list[PointLight] = []
        self.time_of_day: float = 12.0
        self._setup()
        self._apply_antialias()
        game_logger.info(f"💡 LightingManager initialized: {quality}, Shadows: {shadows}")

    def _setup(self):
        # Ánh sáng môi trường ấm áp, chuẩn phạm vi [0..1] tránh cháy sáng
        self.ambient = AmbientLight(color=color.rgba(0.62, 0.58, 0.54, 1.0))
        res_map = {"Low": 512, "Medium": 1024, "High": 2048}
        res = res_map.get(self.quality, 1024)
        self.sun = DirectionalLight(
            shadow_map_resolution=Vec2(res, res),
            shadows=self.shadows_enabled and self.quality != "Low",
            color=color.rgba(1.0, 0.95, 0.87, 1.0),
        )
        self.sun.position = Vec3(8, 12, -14)
        self.sun.look_at(Vec3(0, 0, 1))
        self.sky = Sky(color=color.rgb32(158, 198, 232))
        self._tune_shadow_shader()
    
    def add_point_light(
        self, 
        position: Vec3, 
        color_rgb: tuple = (255, 240, 200), 
        intensity: float = 1.0,
        range: float = 8.0
    ) -> PointLight | None:
        """
        V4.0: Thêm point light cục bộ (đèn trần, đèn treo).
        
        Args:
            position: Vị trí đèn
            color_rgb: Màu ánh sáng (0-255)
            intensity: Độ sáng
            range: Phạm vi chiếu sáng
        
        Returns:
            PointLight object hoặc None nếu quality = Low
        """
        # Low quality không dùng point lights
        if self.quality == "Low":
            return None
        
        try:
            light = PointLight(
                position=position,
                color=color.rgb32(*color_rgb),
            )
            # Ursina's PointLight có thể không support range/intensity trực tiếp
            # Lưu metadata để sử dụng sau
            light._intensity = intensity
            light._range = range
            self.local_lights.append(light)
            game_logger.debug(f"💡 Added point light at {position}")
            return light
        except Exception as e:
            game_logger.warning(f"⚠️ Failed to create point light: {e}")
            return None
    
    def remove_point_light(self, light: PointLight):
        """V4.0: Xóa point light."""
        if light in self.local_lights:
            self.local_lights.remove(light)
            try:
                light.disable()
            except Exception:
                pass
    
    def set_time_of_day(self, hour: float):
        """
        V4.0: Thay đổi lighting theo giờ trong ngày.
        
        Args:
            hour: 0-24, với 12 = noon
        """
        self.time_of_day = hour % 24.0
        
        # Early morning (6-9h): Soft warm light
        if 6 <= hour < 9:
            t = (hour - 6) / 3  # 0 to 1
            sun_color = color.rgba(1.0, 0.85 + t * 0.10, 0.75 + t * 0.12, 1.0)
            ambient_color = color.rgba(0.50 + t * 0.12, 0.48 + t * 0.10, 0.44 + t * 0.10, 1.0)
            sky_rgb = (158 + int(t * 20), 180 + int(t * 18), 200 + int(t * 32))
        
        # Midday (9-15h): Bright neutral
        elif 9 <= hour < 15:
            sun_color = color.rgba(1.0, 0.95, 0.87, 1.0)
            ambient_color = color.rgba(0.62, 0.58, 0.54, 1.0)
            sky_rgb = (158, 198, 232)
        
        # Afternoon (15-18h): Warm golden
        elif 15 <= hour < 18:
            t = (hour - 15) / 3
            sun_color = color.rgba(1.0, 0.92 - t * 0.12, 0.80 - t * 0.20, 1.0)
            ambient_color = color.rgba(0.68 - t * 0.14, 0.60 - t * 0.14, 0.52 - t * 0.12, 1.0)
            sky_rgb = (178 + int(t * 50), 160 - int(t * 30), 200 - int(t * 40))
        
        # Evening (18-21h): Deep orange/purple
        elif 18 <= hour < 21:
            t = (hour - 18) / 3
            sun_color = color.rgba(0.90 - t * 0.30, 0.65 - t * 0.25, 0.50 - t * 0.20, 1.0)
            ambient_color = color.rgba(0.48 - t * 0.14, 0.42 - t * 0.14, 0.38 - t * 0.10, 1.0)
            sky_rgb = (140 - int(t * 70), 100 - int(t * 50), 130 - int(t * 60))
        
        # Night (21-6h): Dark blue
        else:
            sun_color = color.rgba(0.45, 0.50, 0.65, 1.0)
            ambient_color = color.rgba(0.25, 0.28, 0.35, 1.0)
            sky_rgb = (30, 35, 60)
        
        # Apply colors
        if self.sun:
            self.sun.color = sun_color
        if self.ambient:
            self.ambient.color = ambient_color
        if self.sky:
            self.sky.color = color.rgb32(*sky_rgb)

    def _tune_shadow_shader(self):
        samples = 4 if self.quality == "High" else (2 if self.quality == "Medium" else 1)
        lit_with_shadows_shader.default_input["shadow_color"] = color.rgba(0.56, 0.52, 0.58, 0.24)
        lit_with_shadows_shader.default_input["shadow_bias"] = 0.0012
        lit_with_shadows_shader.default_input["shadow_blur"] = 0.005
        lit_with_shadows_shader.default_input["shadow_samples"] = samples

    def _apply_antialias(self):
        try:
            if self.quality == "Low":
                render.setAntialias(AntialiasAttrib.MNone)
            else:
                render.setAntialias(AntialiasAttrib.MAuto)
        except Exception:
            pass

    def register_entity(self, ent: Entity, receive_shadows: bool = True, cast_shadows: bool = True):
        """Đăng ký entity 3D để áp dụng shader/shadow động theo Settings."""
        ent._receive_shadows = receive_shadows
        ent._cast_shadows = cast_shadows
        self.world_entities.append(ent)
        self._apply_to_entity(ent)

    def _apply_to_entity(self, ent: Entity):
        if not ent or ent.is_empty():
            return
        use_shadows = bool(self.shadows_enabled and self.quality != "Low")
        if use_shadows and getattr(ent, "_receive_shadows", True):
            ent.shader = lit_with_shadows_shader
        else:
            # Giữ lit shading thay vì unlit_shader khi tắt bóng đổ
            ent.shader = basic_lighting_shader

        if use_shadows and getattr(ent, "_cast_shadows", True):
            ent.show(0b0001)
        else:
            ent.hide(0b0001)

    def apply_settings(self, quality: str, shadows: bool):
        """Apply settings đồ họa (Low/Medium/High) rõ rệt, AA và dọn entity đã destroy."""
        old_quality = self.quality
        self.quality = quality
        self.shadows_enabled = shadows
        self._tune_shadow_shader()
        self._apply_antialias()

        if self.sun is not None:
            res_map = {"Low": 512, "Medium": 1024, "High": 2048}
            res = res_map.get(quality, 1024)
            self.sun.shadow_map_resolution = Vec2(res, res)
            self.sun.shadows = bool(shadows and quality != "Low")
            self.sun.update_bounds(scene)

        # Low tắt local lights; Medium bật tối đa 2; High bật toàn bộ
        for idx, light in enumerate(self.local_lights):
            try:
                if quality == "Low" or (quality == "Medium" and idx >= 2):
                    light.disable()
                else:
                    light.enable()
            except Exception:
                pass
        if quality != old_quality:
            game_logger.info(f"💡 Local lights adjusted for {quality} quality ({len(self.local_lights)} total)")

        # Dọn các entity đã bị destroy trước khi cập nhật shader
        alive: list[Entity] = []
        for ent in self.world_entities:
            try:
                if ent and not ent.is_empty():
                    self._apply_to_entity(ent)
                    alive.append(ent)
            except Exception:
                pass
        self.world_entities = alive
        game_logger.info(f"💡 Applied lighting settings: {quality}, Shadows: {shadows}")

    def update_shadow_bounds(self):
        if self.sun is not None and self.sun.shadows:
            try:
                self.sun.update_bounds(scene)
            except Exception:
                pass
    
    def cleanup(self):
        """V4.0: Cleanup tất cả lights khi thoát game."""
        for light in self.local_lights:
            try:
                light.disable()
            except Exception:
                pass
        self.local_lights.clear()
        self.world_entities.clear()
        game_logger.info("💡 LightingManager cleaned up")

