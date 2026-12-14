"""
Hệ thống mô hình nhân vật 3D Stylized Low Poly & bộ nạp GLB/glTF/BAM V4.1.
Hỗ trợ Panda3D Actor (nếu model có rig/animation) và procedural StylizedCharacter làm fallback.
"""
from __future__ import annotations

import math
import os
import random
from ursina import Cone, Cylinder, Entity, Quad, Text, Vec3, color, lerp

from core.asset_manager import asset_manager
from core.logger import game_logger

CUSTOM_MODEL_DIR = "assets/models/characters"

SKIN_TONES = [
    (244, 206, 174),
    (228, 176, 138),
    (194, 138, 102),
    (138, 92, 66),
    (250, 222, 198),
]
SHIRT_COLORS = [
    (46, 118, 172),
    (184, 68, 76),
    (54, 142, 102),
    (216, 152, 54),
    (112, 84, 168),
    (44, 56, 78),
    (214, 108, 66),
    (68, 158, 168),
]
PANTS_COLORS = [
    (36, 44, 60),
    (58, 64, 78),
    (82, 68, 56),
    (30, 34, 42),
    (48, 76, 108),
]
HAIR_COLORS = [
    (34, 26, 22),
    (86, 54, 34),
    (168, 118, 56),
    (204, 166, 94),
    (128, 48, 42),
    (52, 58, 72),
]


def discover_custom_character_models() -> list[str]:
    """Quét các file model 3D (.glb, .gltf, .bam) có thật trong assets/models/characters."""
    return asset_manager.get_character_models()


def _part(parent, pos, scale, rgb, model="cube", rot=(0, 0, 0), lighting=None) -> Entity:
    if model == "cylinder":
        model = Cylinder(resolution=10, radius=0.5, start=-0.5, height=1)
    elif model == "cone":
        model = Cone(resolution=10, radius=0.5, height=1)
    ent = Entity(
        parent=parent,
        model=model,
        position=pos,
        scale=scale,
        rotation=rot,
        color=color.rgb32(*rgb),
    )
    if lighting is not None:
        lighting.register_entity(ent, receive_shadows=True, cast_shadows=True)
    return ent


class StylizedCharacter:
    """
    Nhân vật Stylized Low-Poly có khớp vai, khuỷu tay, hông, gối, cổ, khuôn mặt, tóc & phụ kiện.
    Hỗ trợ các trạng thái animation: IDLE, WALK, BROWSE (SHOPPING), PICKUP, CHECKOUT, SIT.
    """

    def __init__(self, parent: Entity, lighting=None, gender: str | None = None, preset: str | None = None):
        self.root = Entity(parent=parent)
        self.lighting = lighting
        self.gender = gender or random.choice(["male", "female"])
        self.state = "IDLE"
        self._actor = None
        self._actor_anims: list[str] = []
        self.external_model: Entity | None = None

        # Thử tải model rigged từ assets/models/characters/ nếu có
        custom_models = discover_custom_character_models()
        if custom_models and preset is None:
            chosen = random.choice(custom_models)
            self._try_attach_external_model(chosen)

        if preset == "cashier":
            skin = (242, 204, 172)
            shirt = (26, 46, 82)
            accent = (232, 182, 68)
            pants = (32, 38, 52)
            hair = (42, 32, 28)
            hair_style = "short"
            has_cap = True
            has_glasses = False
            has_bag = False
        elif preset == "stocker":
            skin = (232, 182, 146)
            shirt = (42, 118, 86)
            accent = (245, 198, 66)
            pants = (36, 42, 54)
            hair = (52, 42, 36)
            hair_style = "spiky"
            has_cap = True
            has_glasses = False
            has_bag = True
        elif preset == "warehouse":
            skin = (218, 164, 126)
            shirt = (182, 98, 42)
            accent = (235, 205, 92)
            pants = (38, 44, 58)
            hair = (34, 26, 22)
            hair_style = "short"
            has_cap = False
            has_glasses = True
            has_bag = False
        else:
            skin = random.choice(SKIN_TONES)
            shirt = random.choice(SHIRT_COLORS)
            accent = (min(255, shirt[0] + 40), min(255, shirt[1] + 40), min(255, shirt[2] + 40))
            pants = random.choice(PANTS_COLORS)
            hair = random.choice(HAIR_COLORS)
            hair_style = random.choice(
                ["short", "spiky", "curly"] if self.gender == "male" else ["bob", "ponytail", "curly"]
            )
            has_cap = random.random() < 0.22
            has_glasses = random.random() < 0.26
            has_bag = random.random() < 0.30

        self.held_pack: Entity | None = None
        self.held_cards: Entity | None = None
        self._build_procedural(skin, shirt, accent, pants, hair, hair_style, has_cap, has_glasses, has_bag)

        # Trạng thái góc khớp hiện tại để blend mượt (không giật frame)
        self._cur_arm_l_x = 0.0
        self._cur_arm_r_x = 0.0
        self._cur_fore_l_x = 0.0
        self._cur_fore_r_x = 0.0
        self._cur_hip_l_x = 0.0
        self._cur_hip_r_x = 0.0
        self._cur_knee_l_x = 0.0
        self._cur_knee_r_x = 0.0
        self._cur_torso_x = 0.0
        self._cur_torso_y = 0.0
        self._cur_head_y = 0.0
        self._cur_root_y = 0.0

    def _try_attach_external_model(self, model_path: str):
        """Thử nạp model rigged bằng Panda3D Actor hoặc AssetManager static model."""
        try:
            from direct.actor.Actor import Actor
            actor = Actor(model_path)
            anims = list(actor.getAnimNames())
            if anims:
                actor.reparentTo(self.root)
                actor.setPos(0, -0.85, 0)
                self._actor = actor
                self._actor_anims = anims
                self.external_model = Entity(parent=self.root, enabled=False)
                game_logger.info(f"✅ Loaded rigged Actor: {model_path} anims={anims}")
                return
            actor.cleanup()
        except Exception:
            pass

        loaded = asset_manager.load_model_safe(model_path, fallback="procedural")
        if loaded != "procedural" and loaded is not None:
            try:
                self.external_model = Entity(parent=self.root, model=loaded, position=(0, -0.85, 0))
                if self.lighting is not None:
                    self.lighting.register_entity(self.external_model, receive_shadows=True, cast_shadows=True)
                game_logger.info(f"✅ Loaded custom character mesh: {model_path}")
            except Exception:
                self.external_model = None

    def _build_procedural(self, skin, shirt, accent, pants, hair, hair_style, has_cap, has_glasses, has_bag):
        if self.external_model is not None:
            self.torso = Entity(parent=self.root)
            self.head = Entity(parent=self.root, position=(0, 0.55, 0))
            self.arm_l = Entity(parent=self.root)
            self.fore_l = Entity(parent=self.arm_l)
            self.arm_r = Entity(parent=self.root)
            self.fore_r = Entity(parent=self.arm_r)
            self.hip_l = Entity(parent=self.root)
            self.hip_r = Entity(parent=self.root)
            self.knee_l = Entity(parent=self.hip_l)
            self.knee_r = Entity(parent=self.hip_r)
            self.held_pack = _part(self.root, (0.25, 0.12, -0.25), (0.14, 0.18, 0.06), (50, 130, 210), lighting=self.lighting)
            self.held_pack.enabled = False
            return

        shoulder_w = 0.42 if self.gender == "male" else 0.36
        waist_w = 0.34 if self.gender == "male" else 0.29

        # Thân trên (Torso)
        self.torso = Entity(parent=self.root, position=(0, 0.10, 0))
        _part(self.torso, (0, 0.16, 0), (shoulder_w, 0.32, 0.24), shirt, "cube", lighting=self.lighting)
        _part(self.torso, (0, -0.04, 0), (waist_w, 0.22, 0.21), shirt, "cube", lighting=self.lighting)
        _part(self.torso, (0, 0.30, -0.02), (0.20, 0.06, 0.18), accent, "cube", lighting=self.lighting)
        _part(self.torso, (0, 0.12, -0.122), (0.04, 0.26, 0.015), accent, "cube", lighting=self.lighting)
        _part(self.torso, (0, -0.17, 0), (waist_w + 0.02, 0.14, 0.21), pants, "cube", lighting=self.lighting)

        if has_bag:
            _part(self.torso, (0, 0.12, 0.16), (0.26, 0.32, 0.12), (48, 60, 82), "cube", lighting=self.lighting)
            _part(self.torso, (0, 0.05, 0.22), (0.20, 0.14, 0.04), accent, "cube", lighting=self.lighting)

        # Cổ & Đầu
        _part(self.torso, (0, 0.37, 0), (0.11, 0.12, 0.11), skin, "cylinder", lighting=self.lighting)
        self.head = Entity(parent=self.torso, position=(0, 0.56, 0))
        _part(self.head, (0, 0, 0), (0.28, 0.31, 0.27), skin, "sphere", lighting=self.lighting)
        for sx in (-1, 1):
            _part(self.head, (sx * 0.14, -0.01, 0.01), (0.04, 0.07, 0.04), skin, "sphere", lighting=self.lighting)
        _part(self.head, (0, -0.02, -0.138), (0.035, 0.04, 0.035), (skin[0] - 18, skin[1] - 20, skin[2] - 18), "sphere", lighting=self.lighting)

        for sx in (-1, 1):
            _part(self.head, (sx * 0.058, 0.025, -0.126), (0.038, 0.044, 0.02), (248, 248, 248), "sphere")
            _part(self.head, (sx * 0.058, 0.025, -0.134), (0.022, 0.026, 0.016), (34, 28, 26), "sphere")
            _part(self.head, (sx * 0.058, 0.062, -0.128), (0.046, 0.014, 0.015), hair, "cube")
        _part(self.head, (0, -0.072, -0.130), (0.065, 0.014, 0.015), (176, 86, 82), "cube")

        if has_glasses:
            for sx in (-1, 1):
                _part(self.head, (sx * 0.058, 0.025, -0.144), (0.064, 0.046, 0.012), (26, 30, 38), "cube")
            _part(self.head, (0, 0.032, -0.144), (0.04, 0.010, 0.012), (26, 30, 38), "cube")

        _part(self.head, (0, 0.09, 0.025), (0.30, 0.19, 0.29), hair, "sphere", lighting=self.lighting)
        if hair_style == "spiky":
            for ix, rot_z in [(-0.07, 22), (0.0, 0), (0.07, -22)]:
                _part(self.head, (ix, 0.17, -0.03), (0.07, 0.11, 0.09), hair, "cone", rot=(15, 0, rot_z), lighting=self.lighting)
        elif hair_style == "bob":
            for sx in (-1, 1):
                _part(self.head, (sx * 0.135, -0.02, 0.03), (0.07, 0.22, 0.16), hair, "sphere", lighting=self.lighting)
            _part(self.head, (0, -0.02, 0.11), (0.27, 0.22, 0.10), hair, "sphere", lighting=self.lighting)
        elif hair_style == "ponytail":
            _part(self.head, (0, 0.04, 0.15), (0.11, 0.14, 0.11), hair, "sphere", lighting=self.lighting)
            _part(self.head, (0, -0.08, 0.18), (0.08, 0.20, 0.08), hair, "cone", rot=(165, 0, 0), lighting=self.lighting)
        elif hair_style == "curly":
            for ox, oz in [(-0.09, 0.06), (0.09, 0.06), (0, 0.11), (-0.08, -0.04), (0.08, -0.04)]:
                _part(self.head, (ox, 0.14, oz), (0.13, 0.11, 0.13), hair, "sphere", lighting=self.lighting)

        if has_cap:
            _part(self.head, (0, 0.13, 0.0), (0.31, 0.14, 0.30), accent, "sphere", lighting=self.lighting)
            _part(self.head, (0, 0.09, -0.17), (0.24, 0.028, 0.14), accent, "cube", rot=(10, 0, 0), lighting=self.lighting)

        # Hai tay có khớp vai + khuỷu tay
        arm_offset = shoulder_w * 0.5 + 0.065
        self.arm_l = Entity(parent=self.torso, position=(-arm_offset, 0.27, 0))
        _part(self.arm_l, (0, -0.11, 0), (0.11, 0.24, 0.11), shirt, "cylinder", lighting=self.lighting)
        self.fore_l = Entity(parent=self.arm_l, position=(0, -0.22, 0))
        _part(self.fore_l, (0, -0.09, 0), (0.095, 0.20, 0.095), skin, "cylinder", lighting=self.lighting)
        _part(self.fore_l, (0, -0.20, 0), (0.09, 0.09, 0.09), skin, "sphere", lighting=self.lighting)

        self.arm_r = Entity(parent=self.torso, position=(arm_offset, 0.27, 0))
        _part(self.arm_r, (0, -0.11, 0), (0.11, 0.24, 0.11), shirt, "cylinder", lighting=self.lighting)
        self.fore_r = Entity(parent=self.arm_r, position=(0, -0.22, 0))
        _part(self.fore_r, (0, -0.09, 0), (0.095, 0.20, 0.095), skin, "cylinder", lighting=self.lighting)
        _part(self.fore_r, (0, -0.20, 0), (0.09, 0.09, 0.09), skin, "sphere", lighting=self.lighting)

        self.held_pack = _part(
            self.fore_r,
            (-0.04, -0.21, -0.09),
            (0.16, 0.20, 0.07),
            (50, 130, 210),
            "cube",
            rot=(15, 20, 0),
            lighting=self.lighting,
        )
        self.held_pack.texture = "assets/textures/pack_basic.png"
        self.held_pack.enabled = False

        self.held_cards = _part(
            self.fore_r,
            (-0.06, -0.20, -0.08),
            (0.13, 0.17, 0.02),
            (255, 255, 255),
            "cube",
            rot=(35, 10, 15),
        )
        self.held_cards.texture = "assets/textures/card_back.png"
        self.held_cards.enabled = False

        # Hai chân (bàn chân chạm sàn ở y=-0.85 khi đứng thẳng)
        hip_x = 0.095
        self.hip_l = Entity(parent=self.root, position=(-hip_x, -0.12, 0))
        _part(self.hip_l, (0, -0.17, 0), (0.145, 0.34, 0.155), pants, "cylinder", lighting=self.lighting)
        self.knee_l = Entity(parent=self.hip_l, position=(0, -0.34, 0))
        _part(self.knee_l, (0, -0.16, 0), (0.13, 0.32, 0.14), pants, "cylinder", lighting=self.lighting)
        _part(self.knee_l, (0, -0.35, -0.035), (0.145, 0.11, 0.24), (236, 238, 242), "cube", lighting=self.lighting)
        _part(self.knee_l, (0, -0.39, -0.035), (0.15, 0.03, 0.245), accent, "cube", lighting=self.lighting)

        self.hip_r = Entity(parent=self.root, position=(hip_x, -0.12, 0))
        _part(self.hip_r, (0, -0.17, 0), (0.145, 0.34, 0.155), pants, "cylinder", lighting=self.lighting)
        self.knee_r = Entity(parent=self.hip_r, position=(0, -0.34, 0))
        _part(self.knee_r, (0, -0.16, 0), (0.13, 0.32, 0.14), pants, "cylinder", lighting=self.lighting)
        _part(self.knee_r, (0, -0.35, -0.035), (0.145, 0.11, 0.24), (236, 238, 242), "cube", lighting=self.lighting)
        _part(self.knee_r, (0, -0.39, -0.035), (0.15, 0.03, 0.245), accent, "cube", lighting=self.lighting)

    def set_held_product(self, visible: bool, texture_path: str | None = None, tint=(255, 255, 255)):
        if self.held_pack is None:
            return
        self.held_pack.enabled = visible
        if visible:
            if texture_path:
                self.held_pack.texture = texture_path
            self.held_pack.color = color.rgb32(*tint)

    def _switch_actor_clip_if_needed(self, new_state: str):
        """Chỉ đổi animation khi trạng thái thực sự thay đổi (không restart mỗi frame)."""
        if self._actor is None or new_state == self.state:
            return
        aliases = {
            "IDLE": ("idle", "stand"),
            "WALK": ("walk", "run"),
            "SIT": ("sit",),
            "BROWSE": ("browse", "idle"),
            "SHOPPING": ("browse", "idle"),
            "PICKUP": ("pickup", "grab"),
            "CHECKOUT": ("checkout", "idle"),
        }
        for key in aliases.get(new_state, ("idle",)):
            match = next((a for a in self._actor_anims if key in a.lower()), None)
            if match:
                self._actor.loop(match)
                return

    def update_animation(self, dt: float, phase: float, state: str):
        self._switch_actor_clip_if_needed(state)
        self.state = state

        if self.held_cards is not None:
            self.held_cards.enabled = (state == "SIT")

        if self.external_model is not None or self._actor is not None:
            self.root.y = -0.32 if state == "SIT" else 0.0
            return

        holding = bool(self.held_pack and self.held_pack.enabled)

        if state == "WALK":
            stride = math.sin(phase)
            t_arm_l = -stride * 28.0
            t_arm_r = -28.0 if holding else stride * 28.0
            t_fore_l = -14.0 - max(0.0, -stride) * 18.0
            t_fore_r = -46.0 if holding else (-14.0 - max(0.0, stride) * 18.0)
            t_hip_l = stride * 32.0
            t_hip_r = -stride * 32.0
            # Đầu gối gập khi chân đưa lên trước/sau
            t_knee_l = max(0.0, -stride * 42.0) + max(0.0, math.cos(phase) * 14.0)
            t_knee_r = max(0.0, stride * 42.0) + max(0.0, -math.cos(phase) * 14.0)
            t_torso_x = 4.0
            t_torso_y = stride * 5.0
            t_head_y = 0.0
            t_root_y = 0.015 * abs(math.sin(phase))
        elif state == "SIT":
            t_arm_l = -32.0
            t_arm_r = -42.0 + math.sin(phase * 0.4) * 5.0
            t_fore_l = -26.0
            t_fore_r = -35.0
            t_hip_l = -84.0
            t_hip_r = -84.0
            t_knee_l = 82.0
            t_knee_r = 82.0
            t_torso_x = 4.0
            t_torso_y = 0.0
            t_head_y = math.sin(phase * 0.3) * 4.0
            t_root_y = -0.33
        elif state in ("BROWSE", "SHOPPING"):
            t_arm_l = -8.0
            t_arm_r = -38.0 + math.sin(phase * 0.6) * 6.0
            t_fore_l = -10.0
            t_fore_r = -32.0
            t_hip_l = 0.0
            t_hip_r = 0.0
            t_knee_l = 0.0
            t_knee_r = 0.0
            t_torso_x = 3.0
            t_torso_y = math.sin(phase * 0.4) * 4.0
            t_head_y = math.sin(phase * 0.5) * 12.0
            t_root_y = 0.0
        elif state == "PICKUP":
            t_arm_l = -12.0
            t_arm_r = -62.0
            t_fore_l = -10.0
            t_fore_r = -25.0
            t_hip_l = 0.0
            t_hip_r = 0.0
            t_knee_l = 0.0
            t_knee_r = 0.0
            t_torso_x = 12.0
            t_torso_y = -6.0
            t_head_y = 0.0
            t_root_y = -0.04
        elif state == "CHECKOUT":
            t_arm_l = -6.0
            t_arm_r = -36.0
            t_fore_l = -8.0
            t_fore_r = -54.0
            t_hip_l = 0.0
            t_hip_r = 0.0
            t_knee_l = 0.0
            t_knee_r = 0.0
            t_torso_x = 0.0
            t_torso_y = 0.0
            t_head_y = math.sin(phase * 0.4) * 5.0
            t_root_y = 0.0
        else:  # IDLE
            breath = math.sin(phase * 0.35) * 2.5
            t_arm_l = breath
            t_arm_r = -breath
            t_fore_l = -6.0
            t_fore_r = -6.0
            t_hip_l = 0.0
            t_hip_r = 0.0
            t_knee_l = 0.0
            t_knee_r = 0.0
            t_torso_x = 0.0
            t_torso_y = 0.0
            t_head_y = math.sin(phase * 0.25) * 6.0
            t_root_y = 0.0

        blend = min(1.0, dt * 10.0)
        self._cur_arm_l_x = lerp(self._cur_arm_l_x, t_arm_l, blend)
        self._cur_arm_r_x = lerp(self._cur_arm_r_x, t_arm_r, blend)
        self._cur_fore_l_x = lerp(self._cur_fore_l_x, t_fore_l, blend)
        self._cur_fore_r_x = lerp(self._cur_fore_r_x, t_fore_r, blend)
        self._cur_hip_l_x = lerp(self._cur_hip_l_x, t_hip_l, blend)
        self._cur_hip_r_x = lerp(self._cur_hip_r_x, t_hip_r, blend)
        self._cur_knee_l_x = lerp(self._cur_knee_l_x, t_knee_l, blend)
        self._cur_knee_r_x = lerp(self._cur_knee_r_x, t_knee_r, blend)
        self._cur_torso_x = lerp(self._cur_torso_x, t_torso_x, blend)
        self._cur_torso_y = lerp(self._cur_torso_y, t_torso_y, blend)
        self._cur_head_y = lerp(self._cur_head_y, t_head_y, blend)
        self._cur_root_y = lerp(self._cur_root_y, t_root_y, blend)

        self.arm_l.rotation_x = self._cur_arm_l_x
        self.arm_r.rotation_x = self._cur_arm_r_x
        self.fore_l.rotation_x = self._cur_fore_l_x
        self.fore_r.rotation_x = self._cur_fore_r_x
        self.hip_l.rotation_x = self._cur_hip_l_x
        self.hip_r.rotation_x = self._cur_hip_r_x
        self.knee_l.rotation_x = self._cur_knee_l_x
        self.knee_r.rotation_x = self._cur_knee_r_x
        self.torso.rotation_x = self._cur_torso_x
        self.torso.rotation_y = self._cur_torso_y
        self.head.rotation_y = self._cur_head_y
        self.root.y = self._cur_root_y


class NPCStatusBadge(Entity):
    """Nhãn trạng thái nhỏ gọn trên đầu NPC."""

    def __init__(self, parent: Entity):
        super().__init__(parent=parent, position=(0, 1.12, 0), billboard=True)
        self.bg = Entity(
            parent=self,
            model=Quad(radius=0.18, aspect=3.4),
            scale=(0.68, 0.20, 1),
            color=color.rgba32(15, 23, 42, 215),
            unlit=True,
        )
        self.dot = Entity(
            parent=self,
            model="circle",
            position=(-0.24, 0, -0.01),
            scale=(0.075, 0.075, 1),
            color=color.rgb32(96, 165, 250),
            unlit=True,
        )
        self.label = Text(
            parent=self,
            text="Mua bài",
            position=(0.04, 0, -0.015),
            scale=3.0,
            origin=(0, 0),
            color=color.white,
        )

    def set_status(self, text: str, rgb: tuple[int, int, int] = (96, 165, 250)):
        if self.label.text != text:
            self.label.text = text
        self.dot.color = color.rgb32(*rgb)
