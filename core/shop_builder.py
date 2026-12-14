"""Xây dựng kiến trúc nội thất cửa hàng 3D phong cách Modern Cozy Trading Card Shop V4.0."""
import math
from panda3d.core import TransparencyAttrib
from ursina import Cone, Cylinder, Entity, Vec3, color, load_texture

from core.lighting import LightingManager
from core.logger import game_logger
from core.material_system import MaterialLibrary, material_system


class ShopEnvironment:
    """V4.0: Thêm local lights cho đèn trần và time-of-day lighting."""
    
    def __init__(self, lighting: LightingManager):
        self.lighting = lighting
        self.open_sign: Entity | None = None
        self.clock_hour_hand: Entity | None = None
        self.clock_min_hand: Entity | None = None
        self.extra_decor: list[Entity] = []
        self.ceiling_lights: list[Entity] = []  # V4.0: Track đèn trần
        self._tex_open = load_texture("assets/textures/sign_open.png")
        self._tex_closed = load_texture("assets/textures/sign_closed.png")
        self._build_all()
        game_logger.info("🏪 ShopEnvironment built")

    def _prop(
        self,
        parent=None,
        model="cube",
        pos=(0, 0, 0),
        scale=(1, 1, 1),
        rgb=(255, 255, 255),
        tex=None,
        tex_scale=(1, 1),
        collider=None,
        rot=(0, 0, 0),
        lit=True,
        cast_shadow=True,
        extra=False,
    ) -> Entity:
        if model == "cylinder":
            model = Cylinder(resolution=12, radius=0.5, start=-0.5, height=1)
        elif model == "cone":
            model = Cone(resolution=12, radius=0.5, height=1)
        kwargs = dict(
            model=model,
            position=pos,
            scale=scale,
            rotation=rot,
            color=color.rgb32(*rgb),
        )
        if parent is not None:
            kwargs["parent"] = parent
        if tex is not None:
            kwargs["texture"] = tex
            kwargs["texture_scale"] = tex_scale
        if collider is not None:
            kwargs["collider"] = collider
        ent = Entity(**kwargs)
        if lit:
            self.lighting.register_entity(ent, receive_shadows=True, cast_shadows=cast_shadow)
        else:
            ent.unlit = True
            if not cast_shadow:
                ent.hide(0b0001)
        if extra:
            self.extra_decor.append(ent)
        return ent

    def _glass(self, parent=None, pos=(0, 0, 0), scale=(1, 1, 1), rgba=(180, 225, 248, 52), collider=None) -> Entity:
        kwargs = dict(
            model="cube",
            position=pos,
            scale=scale,
            color=color.rgba32(*rgba),
            double_sided=True,
        )
        if parent is not None:
            kwargs["parent"] = parent
        if collider is not None:
            kwargs["collider"] = collider
        ent = Entity(**kwargs)
        ent.unlit = True
        ent.setTransparency(TransparencyAttrib.M_alpha)
        ent.hide(0b0001)
        return ent

    def _build_all(self):
        self._build_floor_and_rugs()
        self._build_walls_and_posters()
        self._build_ceiling_and_lights()
        self._build_storefront_and_exterior()
        self._build_decor_props()

    def _build_floor_and_rugs(self):
        # Sàn gỗ tự nhiên liền mạch
        self._prop(
            model="plane",
            pos=(0, 0, 0),
            scale=(15.2, 1, 18.2),
            rgb=(235, 224, 210),
            tex="assets/textures/wood_floor.png",
            tex_scale=(5, 6),
            collider="box",
            cast_shadow=False,
        )
        # Thảm chào mừng ngay cửa ra vào
        self._prop(
            model="plane",
            pos=(0, 0.012, -7.2),
            scale=(2.9, 1, 1.45),
            rgb=(255, 255, 255),
            tex="assets/textures/rug_welcome.png",
            cast_shadow=False,
        )
        # Thảm đấu bài khu vực bàn chơi (bên trái phía sau)
        self._prop(
            model="plane",
            pos=(-4.3, 0.010, 4.2),
            scale=(4.6, 1, 7.6),
            rgb=(255, 255, 255),
            tex="assets/textures/rug_arena.png",
            cast_shadow=False,
        )

    def _build_walls_and_posters(self):
        # Tường chính (hậu, trái, phải) - lớp kem phía trên
        self._prop(pos=(0, 2.2, 9.05), scale=(15.4, 4.4, 0.35), rgb=(245, 240, 232), tex="assets/textures/wall_cream.png", tex_scale=(5, 2), collider="box")
        self._prop(pos=(-7.55, 2.2, 0), scale=(0.35, 4.4, 18.2), rgb=(245, 240, 232), tex="assets/textures/wall_cream.png", tex_scale=(6, 2), collider="box")
        self._prop(pos=(7.55, 2.2, 0), scale=(0.35, 4.4, 18.2), rgb=(245, 240, 232), tex="assets/textures/wall_cream.png", tex_scale=(6, 2), collider="box")

        # Lam gỗ xanh navy nửa dưới (wainscoting) + nẹp gỗ ấm + chân tường
        self._prop(pos=(0, 0.65, 8.85), scale=(14.9, 1.3, 0.06), rgb=(255, 255, 255), tex="assets/textures/wall_navy.png", tex_scale=(6, 1), cast_shadow=False)
        self._prop(pos=(-7.35, 0.65, 0), scale=(0.06, 1.3, 17.8), rgb=(255, 255, 255), tex="assets/textures/wall_navy.png", tex_scale=(7, 1), cast_shadow=False)
        self._prop(pos=(7.35, 0.65, 0), scale=(0.06, 1.3, 17.8), rgb=(255, 255, 255), tex="assets/textures/wall_navy.png", tex_scale=(7, 1), cast_shadow=False)

        # Nẹp gỗ ngăn cách và phào trần
        for y, h, col in [(0.09, 0.18, (42, 48, 58)), (1.32, 0.08, (162, 114, 72)), (4.18, 0.14, (42, 48, 58))]:
            self._prop(pos=(0, y, 8.84), scale=(14.9, h, 0.09), rgb=col, cast_shadow=False)
            self._prop(pos=(-7.34, y, 0), scale=(0.09, h, 17.8), rgb=col, cast_shadow=False)
            self._prop(pos=(7.34, y, 0), scale=(0.09, h, 17.8), rgb=col, cast_shadow=False)

        # Cột trang trí dọc tường trái/phải và hậu
        for x in (-7.28, 7.28):
            for z in (-5.5, 0.0, 5.5):
                self._prop(pos=(x, 2.1, z), scale=(0.24, 4.2, 0.24), rgb=(138, 94, 58), extra=True)
        for x in (-5.5, -1.8, 1.8, 5.5):
            self._prop(pos=(x, 2.1, 8.78), scale=(0.24, 4.2, 0.20), rgb=(138, 94, 58), extra=True)

        # 3 Poster thẻ bài có khung gỗ & artwork thật trên tường hậu
        posters = [
            (-3.65, "assets/textures/poster_1.png"),
            (0.0, "assets/textures/poster_2.png"),
            (3.65, "assets/textures/poster_3.png"),
        ]
        for px, ptex in posters:
            # Khung ngoài
            self._prop(pos=(px, 2.55, 8.82), scale=(1.76, 2.32, 0.07), rgb=(36, 44, 58))
            self._prop(pos=(px, 2.55, 8.79), scale=(1.62, 2.18, 0.04), rgb=(218, 174, 78))
            # Mặt tranh (quad hướng -Z để tránh lật ngược)
            self._prop(model="quad", pos=(px, 2.55, 8.765), scale=(1.50, 2.04, 1), rgb=(255, 255, 255), tex=ptex, lit=False, cast_shadow=False)

    def _build_ceiling_and_lights(self):
        # Trần nhà đầy đủ
        self._prop(pos=(0, 4.35, 0), scale=(15.4, 0.28, 18.2), rgb=(242, 244, 248), tex="assets/textures/ceiling_tile.png", tex_scale=(6, 7), cast_shadow=False)

        # V4.0: Đèn LED âm trần (6 máng sáng ấm) + Point Lights
        for x in (-3.6, 3.6):
            for z in (-5.0, 0.5, 5.5):
                self._prop(pos=(x, 4.18, z), scale=(1.8, 0.07, 0.65), rgb=(40, 46, 58), cast_shadow=False)
                # Phần phát sáng
                light_entity = self._prop(pos=(x, 4.14, z), scale=(1.65, 0.03, 0.52), rgb=(255, 246, 224), lit=False, cast_shadow=False)
                self.ceiling_lights.append(light_entity)
                
                # V4.0: Thêm point light cục bộ (chỉ ở Medium/High quality)
                if self.lighting.quality != "Low":
                    point_light = self.lighting.add_point_light(
                        position=Vec3(x, 4.0, z),
                        color_rgb=(255, 246, 224),
                        intensity=0.8,
                        range=6.0
                    )

        # Đèn thả trang trí trên 2 bàn đấu bài và quầy thu ngân
        pendants = [(-4.4, 2.2), (-4.4, 6.2), (-4.4, -4.2)]
        for lx, lz in pendants:
            # Dây treo
            self._prop(model="cylinder", pos=(lx, 3.55, lz), scale=(0.03, 1.3, 0.03), rgb=(32, 36, 44), cast_shadow=False, extra=True)
            # Chụp đèn kim loại đen viền vàng
            self._prop(model="cone", pos=(lx, 2.92, lz), scale=(0.68, 0.34, 0.68), rgb=(34, 42, 56), cast_shadow=False, extra=True)
            self._prop(model="cylinder", pos=(lx, 2.75, lz), scale=(0.66, 0.04, 0.66), rgb=(218, 174, 78), cast_shadow=False, extra=True)
            # Bóng đèn ấm
            bulb = self._prop(model="sphere", pos=(lx, 2.78, lz), scale=(0.24, 0.16, 0.24), rgb=(255, 236, 186), lit=False, cast_shadow=False)
            self.ceiling_lights.append(bulb)
            
            # V4.0: Point light cho đèn thả (ấm hơn, tập trung hơn)
            if self.lighting.quality != "Low":
                point_light = self.lighting.add_point_light(
                    position=Vec3(lx, 2.7, lz),
                    color_rgb=(255, 236, 186),
                    intensity=1.2,
                    range=4.5
                )

    def _build_storefront_and_exterior(self):
        # Mặt tiền (z = -8.95): chừa lối cửa giữa x in [-1.5, 1.5]
        # Bệ tường thấp dưới cửa sổ kính hai bên
        self._prop(pos=(-4.55, 0.35, -8.95), scale=(5.8, 0.70, 0.28), rgb=(30, 42, 64), collider="box")
        self._prop(pos=(4.55, 0.35, -8.95), scale=(5.8, 0.70, 0.28), rgb=(30, 42, 64), collider="box")
        # Dầm trên mặt tiền
        self._prop(pos=(0, 3.85, -8.95), scale=(15.2, 1.0, 0.32), rgb=(28, 38, 56), collider="box")

        # Khung nhôm đen chia ô cửa kính
        for x in (-7.35, -4.55, -1.65, 1.65, 4.55, 7.35):
            self._prop(pos=(x, 2.1, -8.95), scale=(0.14, 4.2, 0.20), rgb=(28, 34, 44))
        for y in (0.72, 3.32):
            self._prop(pos=(-4.55, y, -8.95), scale=(5.8, 0.10, 0.20), rgb=(28, 34, 44))
            self._prop(pos=(4.55, y, -8.95), scale=(5.8, 0.10, 0.20), rgb=(28, 34, 44))
        self._prop(pos=(0, 3.05, -8.95), scale=(3.3, 0.12, 0.20), rgb=(28, 34, 44))

        # Cửa kính lớn trong suốt thật (2 bên trái phải + cánh kính mở hé 2 bên lối đi)
        self._glass(pos=(-4.55, 2.02, -8.95), scale=(5.65, 2.55, 0.04), rgba=(175, 222, 248, 46), collider="box")
        self._glass(pos=(4.55, 2.02, -8.95), scale=(5.65, 2.55, 0.04), rgba=(175, 222, 248, 46), collider="box")
        # Cánh cửa kính mở vào trong (không chắn lối đi)
        for side in (-1, 1):
            door_frame = Entity(position=(side * 1.55, 1.5, -8.95), rotation_y=side * 72)
            self._prop(parent=door_frame, pos=(-side * 0.45, 0, 0), scale=(0.90, 2.95, 0.04), rgb=(32, 38, 48), cast_shadow=False)
            self._glass(parent=door_frame, pos=(-side * 0.45, 0, 0), scale=(0.80, 2.78, 0.03), rgba=(180, 228, 250, 52))

        # Biển hiệu lớn TCG CARD SHOP phát sáng (nhìn từ trong lẫn ngoài)
        self._prop(pos=(0, 3.72, -8.76), scale=(5.2, 1.05, 0.12), rgb=(20, 28, 46), cast_shadow=False)
        self._prop(model="quad", pos=(0, 3.72, -8.69), scale=(5.0, 0.94, 1), rgb=(255, 255, 255), tex="assets/textures/shop_banner.png", lit=False, cast_shadow=False)
        self._prop(pos=(0, 3.75, -9.16), scale=(5.4, 1.15, 0.12), rgb=(20, 28, 46), cast_shadow=False)
        self._prop(model="quad", pos=(0, 3.75, -9.23), rot=(0, 180, 0), scale=(5.2, 1.02, 1), rgb=(255, 255, 255), tex="assets/textures/shop_banner.png", lit=False, cast_shadow=False)

        # Biển OPEN / CLOSED treo cửa kính
        self._prop(pos=(2.35, 2.15, -8.88), scale=(0.98, 0.50, 0.04), rgb=(22, 28, 42), cast_shadow=False)
        self.open_sign = self._prop(
            model="quad",
            pos=(2.35, 2.15, -8.855),
            scale=(0.92, 0.44, 1),
            rgb=(255, 255, 255),
            tex=self._tex_open,
            lit=False,
            cast_shadow=False,
        )

        # Môi trường ngoài cửa hàng: vỉa hè, lề đường, đường nhựa, cây xanh & phố
        self._prop(model="plane", pos=(0, -0.02, -12.5), scale=(28, 1, 7.0), rgb=(225, 228, 232), tex="assets/textures/sidewalk.png", tex_scale=(7, 2), collider="box", cast_shadow=False)
        self._prop(pos=(0, 0.06, -15.9), scale=(28, 0.18, 0.3), rgb=(142, 146, 154), cast_shadow=False)
        self._prop(model="plane", pos=(0, -0.06, -22.5), scale=(40, 1, 13.5), rgb=(200, 204, 212), tex="assets/textures/asphalt.png", tex_scale=(8, 3), cast_shadow=False)
        for lx in range(-12, 15, 4):
            self._prop(pos=(lx, -0.045, -22.0), scale=(1.8, 0.02, 0.22), rgb=(238, 224, 142), lit=False, cast_shadow=False)

        # Cây xanh & đèn đường ngoài vỉa hè
        for tx in (-6.2, 6.2):
            self._prop(pos=(tx, 0.30, -11.4), scale=(0.8, 0.6, 0.8), rgb=(135, 92, 62), extra=True)
            self._prop(model="cylinder", pos=(tx, 1.3, -11.4), scale=(0.24, 1.6, 0.24), rgb=(108, 72, 46), extra=True)
            self._prop(model="sphere", pos=(tx, 2.55, -11.4), scale=(1.65, 1.45, 1.65), rgb=(66, 138, 82), extra=True)
            self._prop(model="sphere", pos=(tx + 0.35, 2.85, -11.1), scale=(1.1, 1.0, 1.1), rgb=(82, 158, 96), extra=True)

        # Đèn đường
        for sx in (-8.5, 8.5):
            self._prop(model="cylinder", pos=(sx, 2.1, -15.2), scale=(0.14, 4.2, 0.14), rgb=(38, 44, 56), extra=True)
            self._prop(pos=(sx, 4.15, -14.8), scale=(0.45, 0.16, 0.8), rgb=(38, 44, 56), extra=True)
            self._prop(pos=(sx, 4.05, -14.6), scale=(0.35, 0.08, 0.35), rgb=(255, 232, 175), lit=False, cast_shadow=False)

        # Dãy nhà đối diện tạo chiều sâu khi nhìn qua cửa kính
        for bx, bh, col in [(-12, 8.5, (198, 172, 148)), (-4, 10.2, (168, 184, 202)), (4.5, 7.8, (206, 192, 168)), (12.5, 9.4, (176, 165, 186))]:
            self._prop(pos=(bx, bh / 2 - 0.1, -33.0), scale=(7.2, bh, 5.0), rgb=col, cast_shadow=False, extra=True)

    def _build_decor_props(self):
        # 1. Cây cảnh góc phòng (chậu gốm + tán lá nhiều lớp)
        for px, pz in [(-6.6, 8.0), (6.6, 8.0), (-6.6, -7.8)]:
            self._prop(model="cylinder", pos=(px, 0.30, pz), scale=(0.52, 0.60, 0.52), rgb=(218, 210, 196), extra=True)
            self._prop(model="cylinder", pos=(px, 0.60, pz), scale=(0.44, 0.05, 0.44), rgb=(68, 48, 34), extra=True)
            for i in range(6):
                ang = i * (math.pi / 3)
                lx = px + math.cos(ang) * 0.22
                lz = pz + math.sin(ang) * 0.22
                self._prop(
                    model="sphere",
                    pos=(lx, 0.92 + (i % 2) * 0.18, lz),
                    scale=(0.34, 0.56, 0.22),
                    rgb=(54, 132 + (i % 3) * 14, 78),
                    rot=(18, math.degrees(ang), 16),
                    extra=True,
                )

        # 2. Đồng hồ treo tường (tường phải phía quầy/lối đi, mặt hướng -X)
        cx, cy, cz = 7.30, 2.85, -3.5
        self._prop(model="cylinder", pos=(cx, cy, cz), scale=(0.76, 0.08, 0.76), rgb=(36, 44, 58), rot=(0, 0, 90), cast_shadow=False)
        self._prop(model="quad", pos=(cx - 0.05, cy, cz), scale=(0.68, 0.68, 1), rgb=(255, 255, 255), tex="assets/textures/clock_face.png", rot=(0, 90, 0), lit=False, cast_shadow=False)
        self.clock_hour_hand = Entity(position=(cx - 0.06, cy, cz), rotation_y=90)
        self._prop(parent=self.clock_hour_hand, pos=(0, 0.09, 0), scale=(0.028, 0.18, 0.01), rgb=(30, 38, 52), lit=False, cast_shadow=False)
        self.clock_min_hand = Entity(position=(cx - 0.065, cy, cz), rotation_y=90)
        self._prop(parent=self.clock_min_hand, pos=(0, 0.12, 0), scale=(0.018, 0.24, 0.01), rgb=(200, 58, 48), lit=False, cast_shadow=False)

        # 3. Khu vực nhận hàng & kho hàng (góc phải phía sau)
        self._prop(
            model="plane",
            pos=(5.1, 0.015, 6.7),
            scale=(3.1, 1, 2.2),
            rgb=(255, 255, 255),
            tex="assets/textures/materials/delivery_pad.png",
            cast_shadow=False,
        )
        storage_cabinet = self._prop(
            pos=(6.4, 1.0, 7.6),
            scale=(1.6, 2.0, 0.9),
            rgb=(188, 152, 118),
            tex="assets/textures/materials/wood_grain.png",
            collider="box",
            extra=True,
        )
        material_system.apply_material(storage_cabinet, MaterialLibrary.WOOD_FURNITURE, tint=(195, 160, 125))
        for bx, by, bz, bs, rot_y in [
            (4.85, 0.28, 8.0, (0.58, 0.56, 0.58), 8),
            (5.55, 0.28, 8.1, (0.54, 0.54, 0.54), -12),
            (5.18, 0.80, 8.02, (0.48, 0.48, 0.48), 18),
        ]:
            self._prop(pos=(bx, by, bz), scale=bs, rot=(0, rot_y, 0), rgb=(238, 228, 212), tex="assets/textures/cardboard.png", collider="box", extra=True)

        # 4. Máy bán nước tự động (tường trái gần cửa vào / giữa shop)
        vx, vz = -6.85, -1.2
        self._prop(pos=(vx, 1.05, vz), scale=(0.82, 2.1, 1.15), rgb=(26, 36, 56), collider="box")
        self._prop(model="quad", pos=(vx + 0.42, 1.12, vz), scale=(0.98, 1.72, 1), rgb=(255, 255, 255), tex="assets/textures/vending_front.png", rot=(0, -90, 0), lit=False, cast_shadow=False)

        # 5. Kệ phụ kiện (Deck box, sleeves, album trưng bày - bên phải gần mặt tiền)
        ax, az = 6.75, -7.2
        self._prop(pos=(ax, 0.85, az), scale=(0.72, 1.7, 1.4), rgb=(42, 52, 72), collider="box", extra=True)
        for tier_y in (0.52, 0.96, 1.38):
            self._prop(pos=(ax - 0.05, tier_y, az), scale=(0.66, 0.05, 1.32), rgb=(162, 114, 72), cast_shadow=False, extra=True)
            for idx, col in enumerate([(220, 68, 62), (56, 148, 232), (242, 186, 52), (168, 82, 224)]):
                self._prop(pos=(ax - 0.14, tier_y + 0.13, az - 0.42 + idx * 0.28), scale=(0.18, 0.22, 0.16), rgb=col, cast_shadow=False, extra=True)

        # 6. Bệ trưng bày sản phẩm nổi bật (Featured Pedestal bên phải cửa vào)
        fx, fz = 2.8, -6.4
        self._prop(model="cylinder", pos=(fx, 0.45, fz), scale=(0.75, 0.90, 0.75), rgb=(32, 44, 66), collider="box", extra=True)
        self._prop(model="cylinder", pos=(fx, 0.92, fz), scale=(0.80, 0.05, 0.80), rgb=(218, 174, 78), extra=True)
        self._prop(pos=(fx, 1.14, fz), scale=(0.34, 0.40, 0.24), rot=(0, 25, 0), rgb=(255, 255, 255), tex="assets/textures/pack_dragon.png", extra=True)

    def set_open_status(self, is_open: bool):
        if self.open_sign is not None:
            self.open_sign.texture = self._tex_open if is_open else self._tex_closed

    def update_clock_hands(self, shop_clock: float):
        if self.clock_hour_hand is not None:
            hours = shop_clock % 12.0
            mins = (shop_clock - int(shop_clock)) * 60.0
            self.clock_hour_hand.rotation_x = -(hours * 30.0)
            self.clock_min_hand.rotation_x = -(mins * 6.0)

    def set_quality(self, quality: str):
        """Ẩn/hiện extra decor và đồng bộ MaterialSystem theo quality."""
        material_system.set_quality(quality)
        show_extra = quality != "Low"
        for ent in self.extra_decor:
            try:
                if ent and not ent.is_empty():
                    ent.enabled = show_extra
            except Exception:
                pass
        
        game_logger.info(f"🏪 ShopEnvironment quality: {quality}, Extra decor: {show_extra}")
    
    def update_time_of_day_lighting(self, shop_clock: float):
        """
        V4.0: Cập nhật ánh sáng theo giờ trong ngày.
        
        Args:
            shop_clock: 8.0-21.0 (business hours)
        """
        # Map shop hours (8-21) to full day cycle (0-24)
        # 8h = early morning, 12h = noon, 18h = evening, 21h = night
        self.lighting.set_time_of_day(shop_clock)
