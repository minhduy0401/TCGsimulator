"""
Các thực thể tương tác, vật phẩm kệ hàng, thu ngân POS và AI khách hàng V4.1.
Bảo toàn 100% hàng hóa, chống thanh toán/hoàn trả kép, tối ưu tái sử dụng Entity.
"""
from __future__ import annotations

import heapq
import math
import random
from panda3d.core import TransparencyAttrib
from ursina import Entity, Quad, Text, Vec3, color, destroy, time

from core.logger import game_logger
from entities.npc_model import NPCStatusBadge, StylizedCharacter
from settings import CHECKOUT_SECONDS, MATCH_DURATION, NPC_SPEED
from systems.game_data import Card, GameState, PACK_TIERS, RARITY_META


def dist_2d(a: Vec3, b: Vec3) -> float:
    return ((a.x - b.x) ** 2 + (a.z - b.z) ** 2) ** 0.5


def _lerp_angle(current: float, target: float, t: float) -> float:
    diff = (target - current + 180.0) % 360.0 - 180.0
    return current + diff * min(1.0, t)


def _subpart(
    parent,
    pos,
    scale,
    rgb,
    model="cube",
    tex=None,
    rot=(0, 0, 0),
    lighting=None,
    lit=True,
    cast_shadow=True,
) -> Entity:
    kwargs = dict(
        parent=parent,
        model=model,
        position=pos,
        scale=scale,
        rotation=rot,
        color=color.rgb32(*rgb),
    )
    if tex is not None:
        kwargs["texture"] = tex
    ent = Entity(**kwargs)
    if lit and lighting is not None:
        lighting.register_entity(ent, receive_shadows=True, cast_shadows=cast_shadow)
    elif not lit:
        ent.unlit = True
        if not cast_shadow:
            ent.hide(0b0001)
    return ent


# ─── Pure-Python A* grid pathfinding quanh nội thất ───────────────────────────
_GRID_STEP = 1.0
_X_MIN, _X_MAX = -6, 6
_Z_MIN, _Z_MAX = -9, 8


def compute_shop_path(
    start: Vec3,
    dest: Vec3,
    obstacles: list[tuple[float, float, float, float]] | None = None,
) -> list[Vec3]:
    """A* trên lưới 1m quanh cửa hàng để NPC tự tránh kệ, bàn, quầy mới đặt."""
    if not obstacles:
        return [Vec3(0, 0.85, max(-8.6, start.z)), Vec3(0, 0.85, dest.z), dest]

    sx = max(_X_MIN, min(_X_MAX, round(start.x)))
    sz = max(_Z_MIN, min(_Z_MAX, round(start.z)))
    gx = max(_X_MIN, min(_X_MAX, round(dest.x)))
    gz = max(_Z_MIN, min(_Z_MAX, round(dest.z)))

    def is_blocked(cx: int, cz: int) -> bool:
        if (cx, cz) in ((sx, sz), (gx, gz)):
            return False
        for ox, oz, osx, osz in obstacles:
            if abs(cx - ox) <= (osx * 0.5 + 0.25) and abs(cz - oz) <= (osz * 0.5 + 0.25):
                return True
        return False

    open_heap: list[tuple[float, int, tuple[int, int]]] = []
    heapq.heappush(open_heap, (0.0, 0, (sx, sz)))
    came_from: dict[tuple[int, int], tuple[int, int] | None] = {(sx, sz): None}
    g_score: dict[tuple[int, int], float] = {(sx, sz): 0.0}
    counter = 0

    while open_heap:
        _, _, cur = heapq.heappop(open_heap)
        if cur == (gx, gz):
            raw_pts: list[tuple[int, int]] = []
            node: tuple[int, int] | None = cur
            while node is not None:
                raw_pts.append(node)
                node = came_from[node]
            raw_pts.reverse()
            # Simplify collinear waypoints
            wps: list[Vec3] = []
            for pt in raw_pts[1:-1]:
                wps.append(Vec3(float(pt[0]), 0.85, float(pt[1])))
            wps.append(dest)
            return wps

        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = cur[0] + dx, cur[1] + dz
            if not (_X_MIN <= nx <= _X_MAX and _Z_MIN <= nz <= _Z_MAX):
                continue
            if is_blocked(nx, nz):
                continue
            tentative = g_score[cur] + 1.0
            nxt = (nx, nz)
            if tentative < g_score.get(nxt, 1e9):
                came_from[nxt] = cur
                g_score[nxt] = tentative
                h = abs(gx - nx) + abs(gz - nz)
                counter += 1
                heapq.heappush(open_heap, (tentative + h, counter, nxt))

    # Fallback đi trục giữa
    return [Vec3(0, 0.85, max(-8.6, start.z)), Vec3(0, 0.85, dest.z), dest]


# ==========================================
# 1. KỆ TRƯNG BÀY GÓI BÀI (PACK SHELF)
# ==========================================
class PackShelf(Entity):
    def __init__(
        self,
        position: Vec3,
        state: GameState,
        callbacks: dict,
        tier: str = "Basic",
        lighting=None,
        capacity: int = 8,
        style: str = "wood",
        rotation_y: float = 0.0,
    ):
        super().__init__(
            model="cube",
            scale=(1.1, 1.9, 2.6),
            position=position,
            rotation_y=rotation_y,
            color=color.rgba32(0, 0, 0, 0),
            collider="box",
        )
        self.setTransparency(TransparencyAttrib.M_alpha)
        self.hide(0b0001)

        self.state = state
        self.cb = callbacks
        self.lighting = lighting
        self.tier = tier
        self.capacity = max(4, int(capacity))
        self.style = style
        self.stock = min(self.capacity, 6)
        self.price = PACK_TIERS[tier]["market_price"]
        self._last_visual_key = None

        self._build_structure()
        self.sign_bg = Entity(
            parent=self,
            model=Quad(radius=0.1, aspect=3.6),
            position=(-0.54, 0.56, 0),
            rotation_y=90,
            scale=(0.96, 0.25, 1),
            color=color.rgba32(15, 23, 42, 235),
            unlit=True,
        )
        self.sign = Text(
            parent=self,
            text="",
            x=-0.56,
            y=0.56,
            rotation_y=90,
            scale=3.1,
            origin=(0, 0),
            color=color.white,
        )

        # Tái sử dụng pool Entity cho từng slot hàng trên kệ (không destroy/tạo lại mỗi lần bán/nhập)
        self.pack_slots: list[tuple[Entity, Entity]] = []
        self._init_pack_slot_pool()
        self.refresh_visuals()

    def _build_structure(self):
        wood = (156, 108, 66) if self.style == "wood" else (78, 92, 114)
        dark_wood = (98, 66, 42) if self.style == "wood" else (46, 54, 68)
        steel = (32, 38, 50)
        gold = (224, 178, 78) if self.style == "wood" else (56, 189, 248)

        _subpart(self, (0.42, 0, 0), (0.12, 1.0, 0.98), dark_wood, lighting=self.lighting)
        for z in (-0.48, 0.48):
            _subpart(self, (0, 0, z), (0.94, 1.0, 0.04), steel, lighting=self.lighting)
        _subpart(self, (0, -0.44, 0), (0.98, 0.12, 0.98), steel, lighting=self.lighting)
        for y in (-0.34, -0.02, 0.30, 0.49):
            _subpart(self, (0, y, 0), (0.96, 0.04, 0.96), wood, lighting=self.lighting)
            _subpart(self, (-0.48, y, 0), (0.03, 0.055, 0.96), gold, lighting=self.lighting, cast_shadow=False)
        _subpart(self, (-0.28, 0.46, 0), (0.08, 0.018, 0.88), (255, 240, 198), lit=False, cast_shadow=False)

    def _init_pack_slot_pool(self):
        cols = 5 if self.capacity > 8 else 4
        for i in range(self.capacity):
            col = i % cols
            row = i // cols
            y_pos = 0.14 - row * 0.32
            z_span = 0.72 if cols == 5 else 0.66
            z_pos = -z_span / 2 + col * (z_span / max(1, cols - 1))
            box = Entity(
                parent=self,
                model="cube",
                scale=(0.22, 0.21, 0.15 if cols == 5 else 0.17),
                position=(-0.28, y_pos, z_pos),
                color=color.white,
                enabled=False,
            )
            if self.lighting:
                self.lighting.register_entity(box, receive_shadows=True, cast_shadows=False)
            face = Entity(
                parent=box,
                model="quad",
                position=(-0.51, 0, 0),
                rotation_y=90,
                scale=(0.94, 0.94, 1),
                texture="assets/textures/pack_basic.png",
                color=color.white,
                unlit=True,
            )
            self.pack_slots.append((box, face))

    def refresh_visuals(self):
        self.sign.text = f"{self.tier.upper()} PACK\nTồn: {self.stock}/{self.capacity}  |  ${self.price:.1f}"
        key = (self.tier, self.stock)
        if key == self._last_visual_key:
            return
        self._last_visual_key = key

        info = PACK_TIERS[self.tier]
        tex_path = f"assets/textures/pack_{self.tier.lower()}.png"
        r, g, b = info["rgb"]
        box_col = color.rgb32(min(255, r + 35), min(255, g + 35), min(255, b + 35))

        for i, (box, face) in enumerate(self.pack_slots):
            active = i < self.stock
            box.enabled = active
            if active:
                box.color = box_col
                if face.texture != tex_path:
                    face.texture = tex_path

    def cycle_tier(self):
        tiers = [t for t, cfg in PACK_TIERS.items() if self.state.level >= cfg["unlock_level"]]
        if len(tiers) <= 1:
            self.cb["notify"]("Lên Cấp 2 để mở khóa gói Elemental!")
            return
        if self.stock > 0:
            self.cb["notify"]("Chỉ đổi loại hàng khi kệ trống (Tồn = 0)!")
            return
        idx = (tiers.index(self.tier) + 1) % len(tiers)
        self.tier = tiers[idx]
        self.price = PACK_TIERS[self.tier]["market_price"]
        self.refresh_visuals()
        self.cb["notify"](f"Đã chuyển kệ sang bán {PACK_TIERS[self.tier]['name']}")

    def restock(self) -> bool:
        """
        Nhập hàng lên kệ an toàn (không bao giờ làm mất pack khi kệ gần đầy):
        1. Nếu đang có hàng trong kho (warehouse), ưu tiên lấy miễn phí từ kho lên kệ.
        2. Nếu kho trống, mua thùng 4 gói: phần vừa kệ đặt lên kệ, phần dư chuyển vào kho.
        """
        if self.stock >= self.capacity:
            self.cb["notify"](f"Kệ đã đầy hàng ({self.capacity}/{self.capacity})!")
            return False

        inv_mgr = self.state.inventory
        # Ưu tiên lấy từ kho trước nếu kho đã có hàng cùng loại
        if inv_mgr.get_total_stock(self.tier) > 0:
            moved = inv_mgr.transfer_warehouse_to_shelf(self, max_qty=4)
            if moved > 0:
                self.cb.get("update_hud") and self.cb["update_hud"]()
                self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
                self.cb.get("notify") and self.cb["notify"](
                    f"Lấy {moved} gói {self.tier} từ kho lên kệ", kind="success"
                )
                return True

        cost = PACK_TIERS[self.tier]["box_cost"]
        if self.state.money < cost:
            self.cb["notify"](f"Không đủ tiền nhập thùng hàng (${cost:.0f})!", kind="warn")
            return False

        space = self.capacity - self.stock
        to_shelf = min(4, space)
        overflow = 4 - to_shelf

        # Xác thực có thể lưu hàng dư vào kho trước khi trừ tiền
        if overflow > 0 and inv_mgr is None:
            self.cb["notify"]("Không thể lưu hàng dư vào kho — giao dịch bị từ chối!", kind="warn")
            return False

        self.state.money = round(self.state.money - cost, 2)
        self.state.daily_expense = round(self.state.daily_expense + cost, 2)
        self.stock += to_shelf
        if overflow > 0:
            inv_mgr.add_to_warehouse(self.tier, overflow)

        self.refresh_visuals()
        self.cb.get("update_hud") and self.cb["update_hud"]()
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        try:
            self.state.quests.on_first_restock()
        except Exception:
            pass
        if overflow > 0:
            self.cb["notify"](
                f"Nhập {to_shelf} gói {self.tier} lên kệ + {overflow} gói dư vào kho (-${cost:.0f})",
                kind="success",
            )
        else:
            self.cb["notify"](f"Nhập {to_shelf} gói {self.tier} (-${cost:.0f})", kind="success")
        return True

    def change_price(self, delta: float):
        self.price = max(1.0, round(self.price + delta, 1))
        self.refresh_visuals()
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        self.cb.get("notify") and self.cb["notify"](f"Giá bán {self.tier}: ${self.price:.1f}")

    def get_prompt(self) -> str:
        mkt = PACK_TIERS[self.tier]["market_price"]
        wh = self.state.inventory.get_total_stock(self.tier)
        src = f"Từ kho ({wh})" if wh > 0 else f"-${PACK_TIERS[self.tier]['box_cost']:.0f}"
        return (
            f"Kệ {PACK_TIERS[self.tier]['name']}  (Giá TT: ${mkt:.1f})\n"
            f"[R] Nhập lên kệ ({src})  |  [E/Q] Chỉnh giá  |  [T] Đổi loại pack"
        )

    def to_dict(self) -> dict:
        return {"tier": self.tier, "stock": self.stock, "price": self.price, "capacity": self.capacity}

    def load_from_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        tier = data.get("tier", "Basic")
        if tier in PACK_TIERS:
            self.tier = tier
        self.capacity = max(4, int(data.get("capacity", self.capacity)))
        self.stock = max(0, min(self.capacity, int(data.get("stock", 6))))
        self.price = max(1.0, float(data.get("price", PACK_TIERS[self.tier]["market_price"])))
        self._last_visual_key = None
        self.refresh_visuals()


# ==========================================
# 2. TỦ KÍNH TRƯNG BÀY THẺ LẺ (SINGLE CARD DISPLAY)
# ==========================================
class SingleCardDisplay(Entity):
    def __init__(self, position: Vec3, state: GameState, callbacks: dict, lighting=None, rotation_y: float = 0.0):
        super().__init__(
            model="cube",
            scale=(2.4, 1.15, 1.1),
            position=position,
            rotation_y=rotation_y,
            color=color.rgba32(0, 0, 0, 0),
            collider="box",
        )
        self.setTransparency(TransparencyAttrib.M_alpha)
        self.hide(0b0001)

        self.state = state
        self.cb = callbacks
        self.lighting = lighting
        self.listed_card: Card | None = None
        self.asking_price: float = 0.0

        _subpart(self, (0, -0.04, 0), (1.0, 0.92, 1.0), (58, 42, 32), lighting=lighting)
        _subpart(self, (0, 0.44, 0), (1.04, 0.06, 1.04), (26, 32, 42), lighting=lighting)
        _subpart(self, (0, 0.48, 0), (0.82, 0.03, 0.76), (22, 36, 62), lighting=lighting, cast_shadow=False)
        _subpart(self, (0, 0.56, 0.04), (0.12, 0.16, 0.06), (220, 174, 72), rot=(-18, 0, 0), lighting=lighting, cast_shadow=False)

        for sx in (-0.42, 0.42):
            for sz in (-0.39, 0.39):
                _subpart(self, (sx, 0.77, sz), (0.024, 0.60, 0.028), (24, 28, 36), lighting=lighting, cast_shadow=False)
        for sz in (-0.39, 0.39):
            _subpart(self, (0, 1.07, sz), (0.86, 0.03, 0.03), (24, 28, 36), lighting=lighting, cast_shadow=False)
        for sx in (-0.42, 0.42):
            _subpart(self, (sx, 1.07, 0), (0.03, 0.03, 0.80), (24, 28, 36), lighting=lighting, cast_shadow=False)
        _subpart(self, (0, 1.04, 0), (0.76, 0.015, 0.05), (255, 242, 200), lit=False, cast_shadow=False)

        self.glass = Entity(
            parent=self,
            model="cube",
            scale=(0.84, 0.59, 0.78),
            y=0.77,
            color=color.rgba32(190, 232, 255, 44),
            double_sided=True,
        )
        self.glass.unlit = True
        self.glass.setTransparency(TransparencyAttrib.M_alpha)
        self.glass.hide(0b0001)

        sheen = Entity(
            parent=self,
            model="quad",
            position=(-0.18, 0.78, -0.395),
            rotation_z=22,
            scale=(0.06, 0.52, 1),
            color=color.rgba32(255, 255, 255, 38),
            unlit=True,
        )
        sheen.setTransparency(TransparencyAttrib.M_alpha)
        sheen.hide(0b0001)

        self.card_pivot = Entity(parent=self, y=0.77, enabled=False)
        self.card_frame = Entity(parent=self.card_pivot, model="cube", scale=(0.24, 0.42, 0.018), color=color.gold, unlit=True)
        self.card_front = Entity(
            parent=self.card_pivot,
            model="quad",
            position=(0, 0, -0.011),
            scale=(0.22, 0.39, 1),
            color=color.white,
            unlit=True,
        )
        self.card_back = Entity(
            parent=self.card_pivot,
            model="quad",
            position=(0, 0, 0.011),
            rotation_y=180,
            scale=(0.22, 0.39, 1),
            texture="assets/textures/card_back.png",
            color=color.white,
            unlit=True,
        )

        Entity(
            parent=self,
            model=Quad(radius=0.1, aspect=3.8),
            position=(0, 0.22, -0.51),
            scale=(0.94, 0.24, 1),
            color=color.rgba32(15, 23, 42, 235),
            unlit=True,
        )
        self.sign = Text(
            parent=self,
            text="TỦ THẺ HIẾM\n(Đang trống)",
            y=0.22,
            z=-0.525,
            scale=3.0,
            origin=(0, 0),
            color=color.rgb32(250, 204, 21),
        )

    def update(self):
        if self.card_pivot.enabled:
            self.card_pivot.rotation_y += 55 * time.dt

    def set_card(self, card: Card, price: float | None = None):
        if self.listed_card is not None:
            self.state.album.append(self.listed_card)
        self.listed_card = card
        self.asking_price = price if price is not None else round(card.get_market_price(self.state.hot_element) * 1.15, 1)
        self.refresh_visuals()

    def clear_card(self) -> Card | None:
        old = self.listed_card
        self.listed_card = None
        self.asking_price = 0.0
        self.refresh_visuals()
        return old

    def change_price(self, delta: float):
        if not self.listed_card:
            return
        self.asking_price = max(1.0, round(self.asking_price + delta, 1))
        self.refresh_visuals()
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        self.cb.get("notify") and self.cb["notify"](f"Giá thẻ lẻ: ${self.asking_price:.1f}")

    def refresh_visuals(self):
        if self.listed_card is None:
            self.card_pivot.enabled = False
            self.sign.text = "TỦ THẺ HIẾM\n(Đang trống)"
            return
        r, g, b = RARITY_META[self.listed_card.rarity]["rgb"]
        self.card_pivot.enabled = True
        self.card_frame.color = color.rgb32(r, g, b)
        self.card_front.texture = self.listed_card.artwork_path
        foil = " [FOIL]" if self.listed_card.is_foil else ""
        self.sign.text = f"{self.listed_card.name}{foil}\nGiá bán: ${self.asking_price:.1f}"

    def get_prompt(self) -> str:
        if not self.listed_card:
            return "Tủ Kính Trưng Bày Thẻ Lẻ\n[B] Mở Album để chọn lá bài đặt lên tủ"
        mkt = self.listed_card.get_market_price(self.state.hot_element)
        return (
            f"Đang bán: {self.listed_card.name}  (Giá TT: ${mkt:.1f})\n"
            f"[E/Q] Chỉnh giá  |  [R] Thu hồi thẻ về Album  |  [B] Đổi thẻ khác"
        )

    def to_dict(self) -> dict:
        return {
            "card": self.listed_card.to_dict() if self.listed_card else None,
            "price": self.asking_price,
        }

    def load_from_dict(self, data: dict):
        if not isinstance(data, dict):
            return
        c_data = data.get("card")
        if c_data:
            try:
                self.set_card(Card.from_dict(c_data), float(data.get("price", 10.0)))
            except Exception:
                pass


# ==========================================
# 3. BÀN ĐẤU BÀI (TCG PLAY TABLE)
# ==========================================
class PlayTable(Entity):
    def __init__(self, position: Vec3, state: GameState, callbacks: dict, lighting=None, rotation_y: float = 0.0):
        super().__init__(
            model="cube",
            scale=(2.2, 0.85, 1.3),
            position=position,
            rotation_y=rotation_y,
            color=color.rgba32(0, 0, 0, 0),
            collider="box",
        )
        self.setTransparency(TransparencyAttrib.M_alpha)
        self.hide(0b0001)

        self.state = state
        self.cb = callbacks
        self.lighting = lighting
        self.players: list["Customer"] = []
        self.match_timer: float = 0.0
        self.match_duration: float = MATCH_DURATION
        self._last_label_text = ""

        self._build_furniture()
        _subpart(self, (0, 0.495, 0), (0.86, 0.02, 0.82), (255, 255, 255), tex="assets/textures/playmat.png", lighting=lighting, cast_shadow=False)
        _subpart(self, (-0.34, 0.55, -0.24), (0.08, 0.10, 0.11), (45, 118, 195), lighting=lighting, cast_shadow=False)
        _subpart(self, (0.34, 0.55, 0.24), (0.08, 0.10, 0.11), (195, 62, 58), lighting=lighting, cast_shadow=False)
        _subpart(self, (-0.36, 0.525, 0.0), (0.04, 0.05, 0.05), (242, 194, 62), lighting=lighting, cast_shadow=False)

        self.card_a = _subpart(self, (-0.12, 0.525, -0.10), (0.12, 0.015, 0.20), (255, 255, 255), tex="assets/textures/card_back.png", lit=False, cast_shadow=False)
        self.card_b = _subpart(self, (0.12, 0.525, 0.10), (0.12, 0.015, 0.20), (255, 255, 255), tex="assets/textures/card_back.png", lit=False, cast_shadow=False)

        self.label_bg = Entity(
            parent=self,
            model=Quad(radius=0.14, aspect=4.2),
            position=(0, 1.05, 0),
            scale=(0.98, 0.22, 1),
            color=color.rgba32(15, 23, 42, 225),
            billboard=True,
            unlit=True,
        )
        self.label = Text(parent=self, text="BÀN ĐẤU BÀI ($10)", y=1.05, z=-0.01, scale=2.9, origin=(0, 0), billboard=True, color=color.white)

    def _build_furniture(self):
        wood = (158, 110, 68)
        steel = (32, 38, 50)
        cushion = (42, 54, 76)
        _subpart(self, (0, 0.43, 0), (1.0, 0.11, 1.0), wood, lighting=self.lighting)
        _subpart(self, (0, 0.36, 0), (0.94, 0.05, 0.92), steel, lighting=self.lighting)
        for x in (-0.42, 0.42):
            for z in (-0.39, 0.39):
                _subpart(self, (x, -0.07, z), (0.055, 0.85, 0.085), steel, lighting=self.lighting)
        for side in (-1, 1):
            cz = side * 0.83
            _subpart(self, (0, 0.03, cz), (0.34, 0.11, 0.40), cushion, lighting=self.lighting)
            _subpart(self, (0, 0.42, side * 1.02), (0.34, 0.68, 0.07), steel, lighting=self.lighting)
            _subpart(self, (0, 0.44, side * 0.99), (0.28, 0.48, 0.04), cushion, lighting=self.lighting, cast_shadow=False)
            for lx in (-0.13, 0.13):
                for lz in (-0.14, 0.14):
                    _subpart(self, (lx, -0.25, cz + lz), (0.038, 0.48, 0.055), steel, lighting=self.lighting)

    @property
    def has_free_seat(self) -> bool:
        return self.enabled and len(self.players) < 2

    def get_seat_pos(self, seat_idx: int) -> Vec3:
        offset_z = -1.08 if seat_idx == 0 else 1.08
        rad = math.radians(self.rotation_y)
        wx = self.x + offset_z * math.sin(rad)
        wz = self.z + offset_z * math.cos(rad)
        return Vec3(wx, 0.85, wz)

    def get_seat_rotation(self, seat_idx: int) -> float:
        base = 180.0 if seat_idx == 0 else 0.0
        return (base + self.rotation_y) % 360.0

    def _set_label(self, txt: str, col):
        if txt != self._last_label_text:
            self._last_label_text = txt
            self.label.text = txt
            self.label.color = col

    def update(self):
        if not self.enabled or self.cb["simulation_paused"]():
            return
        # Dọn player đã bị destroy
        self.players = [p for p in self.players if p and not p.is_empty() and p.role != "LEAVING"]

        if len(self.players) == 2:
            p0_ready = dist_2d(self.players[0].position, self.get_seat_pos(0)) < 0.40
            p1_ready = dist_2d(self.players[1].position, self.get_seat_pos(1)) < 0.40
            if p0_ready and p1_ready:
                self.match_timer += time.dt
                self.card_a.y = 0.56 + math.sin(time.time() * 4.5) * 0.035
                self.card_b.y = 0.56 + math.cos(time.time() * 4.5) * 0.035
                remain = max(0, int(self.match_duration - self.match_timer))
                self._set_label(f"ĐANG ĐẤU BÀI ({remain}s)", color.rgb32(56, 189, 248))
                if self.match_timer >= self.match_duration:
                    self._finish_match()
        elif len(self.players) == 1:
            self._set_label("Chờ đối thủ (1/2)...", color.rgb32(250, 204, 21))
        else:
            self.card_a.y = 0.525
            self.card_b.y = 0.525
            self._set_label("BÀN ĐẤU BÀI ($10/trận)", color.white)

    def _finish_match(self):
        fee = 10.0
        self.state.money = round(self.state.money + fee, 2)
        self.state.daily_table_rev = round(self.state.daily_table_rev + fee, 2)
        self.state.daily_customers_served += 2
        self.state.total_customers_served += 2
        self.state.add_xp(15)
        self.cb["play_sfx"]("checkout")
        self.cb["update_hud"]()
        self.cb["notify"](f"Kết thúc trận đấu bàn bài (+${fee:.0f} phí thuê bàn)", kind="success")

        try:
            self.state.quests.on_customer_served(2)
            self.state.quests.on_revenue_earned(fee)
            self.state.quests.on_xp_earned(15)
            self.state.quests.on_money_updated(self.state.money)
            self.state.reputation.on_play_table_match(self.state.day)
        except Exception:
            pass

        for p in list(self.players):
            p.paid = True
            p.leave_shop("Trận đấu hay!")
        self.players.clear()
        self.match_timer = 0.0

    def get_prompt(self) -> str:
        return f"Bàn Đấu Bài TCG ({len(self.players)}/2 người chơi)\nKhách tự vào đấu và trả $10/trận"


# ==========================================
# 4. QUẦY THU NGÂN (CHECKOUT COUNTER)
# ==========================================
class CheckoutCounter(Entity):
    def __init__(self, position: Vec3, state: GameState, callbacks: dict, lighting=None, rotation_y: float = 0.0):
        super().__init__(
            model="cube",
            scale=(2.6, 1.1, 1.0),
            position=position,
            rotation_y=rotation_y,
            color=color.rgba32(0, 0, 0, 0),
            collider="box",
        )
        self.setTransparency(TransparencyAttrib.M_alpha)
        self.hide(0b0001)

        self.state = state
        self.cb = callbacks
        self.lighting = lighting
        self.queue: list["Customer"] = []
        self.auto_timer: float = 0.0

        self._build_counter()

        self.cashier_npc = Entity(parent=self, position=(0, 0.27, 1.02), scale=(1 / 2.6, 1 / 1.1, 1), enabled=False)
        self.cashier_model = StylizedCharacter(self.cashier_npc, lighting=lighting, gender="female", preset="cashier")

        Entity(
            parent=self,
            model=Quad(radius=0.12, aspect=3.4),
            position=(0, 0.92, -0.52),
            scale=(0.82, 0.22, 1),
            color=color.rgba32(15, 23, 42, 235),
            unlit=True,
        )
        self.label = Text(
            parent=self,
            text="QUẦY THU NGÂN",
            y=0.92,
            z=-0.535,
            scale=4.2,
            origin=(0, 0),
            color=color.rgb32(250, 204, 21),
        )

    def _build_counter(self):
        wood = (146, 98, 60)
        slate = (34, 42, 56)
        gold = (224, 178, 78)

        _subpart(self, (0, -0.04, 0), (1.0, 0.92, 0.98), wood, lighting=self.lighting)
        _subpart(self, (0, 0.47, 0), (1.04, 0.09, 1.08), slate, lighting=self.lighting)
        for sx in (-0.38, -0.22, -0.06, 0.10, 0.26, 0.42):
            _subpart(self, (sx, -0.04, -0.50), (0.04, 0.84, 0.03), gold, lighting=self.lighting, cast_shadow=False)

        _subpart(self, (-0.24, 0.56, 0.04), (0.20, 0.08, 0.22), (24, 28, 36), lighting=self.lighting)
        _subpart(self, (-0.24, 0.68, 0.06), (0.22, 0.22, 0.04), (24, 28, 36), rot=(-12, 0, 0), lighting=self.lighting)
        _subpart(self, (-0.24, 0.68, 0.038), (0.19, 0.17, 0.015), (56, 189, 248), rot=(-12, 0, 0), lit=False, cast_shadow=False)

        _subpart(self, (0.04, 0.54, -0.10), (0.05, 0.05, 0.08), (28, 32, 40), lighting=self.lighting, cast_shadow=False)
        _subpart(self, (0.04, 0.62, -0.12), (0.03, 0.14, 0.04), (42, 48, 58), rot=(-25, 0, 0), lighting=self.lighting, cast_shadow=False)
        _subpart(self, (0.04, 0.66, -0.17), (0.035, 0.03, 0.03), (239, 68, 68), lit=False, cast_shadow=False)

        _subpart(self, (-0.06, 0.54, -0.32), (0.07, 0.06, 0.12), (26, 30, 38), rot=(-22, 0, 0), lighting=self.lighting, cast_shadow=False)
        _subpart(self, (-0.06, 0.57, -0.33), (0.05, 0.01, 0.06), (74, 222, 128), rot=(-22, 0, 0), lit=False, cast_shadow=False)
        _subpart(self, (0.28, 0.525, -0.12), (0.30, 0.025, 0.44), (214, 220, 232), lighting=self.lighting, cast_shadow=False)

    def get_queue_pos(self, idx: int) -> Vec3:
        return Vec3(self.x, 0.85, self.z - 1.35 - idx * 1.05)

    def _has_active_cashier(self) -> bool:
        try:
            return self.state.employees.has_cashier or self.state.has_cashier
        except Exception:
            return bool(self.state.has_cashier)

    def _get_cashier_speed_factor(self) -> float:
        try:
            cashiers = self.state.employees.get_cashiers()
            if cashiers:
                return max(0.6, cashiers[0].work_speed)
        except Exception:
            pass
        return 1.0

    def _get_checkout_system(self):
        getter = self.cb.get("get_checkout_system")
        if getter:
            return getter()
        if not hasattr(self, "_fallback_checkout_sys"):
            from systems.checkout_system import CheckoutSystem
            self._fallback_checkout_sys = CheckoutSystem(self.state, self.cb)
        return self._fallback_checkout_sys

    def update(self):
        has_cashier = self._has_active_cashier()
        self.cashier_npc.enabled = has_cashier
        if has_cashier:
            self.cashier_model.update_animation(time.dt, time.time() * 3.0, "CHECKOUT" if self.queue else "IDLE")
        if self.cb["simulation_paused"]():
            return

        # Dọn khách invalid khỏi hàng chờ
        self.queue = [c for c in self.queue if c and not c.is_empty() and c.role == "QUEUEING"]

        if has_cashier and self.queue:
            front = self.queue[0]
            if dist_2d(front.position, self.get_queue_pos(0)) < 0.48:
                self.auto_timer += time.dt * self._get_cashier_speed_factor()
                if self.auto_timer >= CHECKOUT_SECONDS:
                    self.auto_timer = 0.0
                    self.process_checkout(by_staff=True)
        else:
            self.auto_timer = 0.0

    def on_click(self):
        if self.cb["simulation_paused"]():
            return
        if self.cb["can_interact"](self):
            if not self.queue:
                self.cb["notify"]("Không có khách đứng chờ ở quầy.")
                return
            front = self.queue[0]
            if dist_2d(front.position, self.get_queue_pos(0)) > 0.65:
                self.cb["notify"]("Khách đang tiến tới quầy...")
                return
            opener = self.cb.get("open_checkout_ui")
            if opener:
                opener(self, front)
            else:
                self.process_checkout(by_staff=False)

    def complete_customer_checkout(self, customer: "Customer", method: str = "card", cash_given: float | None = None, by_staff: bool = False) -> bool:
        """Hoàn tất giao dịch thống nhất qua CheckoutSystem (không ghi nhận trùng lặp)."""
        if customer is None or customer.paid:
            return False
        checkout_sys = self._get_checkout_system()
        ok, _ = checkout_sys.complete_checkout_for_customer(
            customer,
            method=method,
            cash_given=cash_given,
            by_staff=by_staff,
        )
        if not ok:
            return False

        if customer in self.queue:
            self.queue.remove(customer)
        if by_staff:
            try:
                cashiers = self.state.employees.get_cashiers()
                if cashiers:
                    cashiers[0].tasks_done_today += 1
                    cashiers[0].total_tasks_done += 1
                    cashiers[0].drain_energy(1.5)
            except Exception:
                pass
        customer.leave_shop("Cảm ơn chủ tiệm!")
        return True

    def process_checkout(self, by_staff: bool = False) -> bool:
        if not self.queue:
            if not by_staff:
                self.cb["notify"]("Không có khách đứng chờ ở quầy.")
            return False
        front = self.queue[0]
        if dist_2d(front.position, self.get_queue_pos(0)) > 0.65:
            if not by_staff:
                self.cb["notify"]("Khách đang tiến tới quầy...")
            return False
        return self.complete_customer_checkout(front, method="card", by_staff=by_staff)

    def get_prompt(self) -> str:
        return f"Quầy Thu Ngân (Hàng chờ: {len(self.queue)} khách)\n[Click Trái] Mở máy POS quét mã & Thu tiền"


# ==========================================
# 5. MÁY TÍNH QUẢN LÝ CỬA HÀNG (SHOP PC)
# ==========================================
class ShopComputer(Entity):
    def __init__(self, position: Vec3, callbacks: dict, lighting=None):
        super().__init__(
            model="cube",
            scale=(1.6, 0.95, 1.0),
            position=position,
            color=color.rgba32(0, 0, 0, 0),
            collider="box",
        )
        self.setTransparency(TransparencyAttrib.M_alpha)
        self.hide(0b0001)
        self.cb = callbacks

        _subpart(self, (0, 0.44, 0), (1.02, 0.08, 0.96), (148, 102, 62), lighting=lighting)
        for sx in (-0.44, 0.44):
            for sz in (-0.40, 0.40):
                _subpart(self, (sx, -0.02, sz), (0.05, 0.88, 0.08), (30, 36, 48), lighting=lighting)
        _subpart(self, (0.34, 0.68, 0.05), (0.15, 0.42, 0.36), (22, 28, 40), lighting=lighting)
        _subpart(self, (0.34, 0.68, -0.135), (0.03, 0.34, 0.015), (56, 189, 248), lit=False, cast_shadow=False)
        _subpart(self, (-0.06, 0.56, 0.14), (0.14, 0.16, 0.05), (28, 34, 44), lighting=lighting, cast_shadow=False)
        _subpart(self, (-0.06, 0.78, 0.12), (0.50, 0.46, 0.045), (20, 26, 36), lighting=lighting)
        _subpart(self, (-0.06, 0.78, 0.095), (0.46, 0.40, 0.012), (38, 165, 232), lit=False, cast_shadow=False)
        _subpart(self, (-0.06, 0.495, -0.16), (0.30, 0.025, 0.18), (30, 36, 48), lighting=lighting, cast_shadow=False)

        Entity(
            parent=self,
            model=Quad(radius=0.14, aspect=3.4),
            position=(0, 1.18, 0),
            scale=(0.86, 0.24, 1),
            color=color.rgba32(15, 23, 42, 225),
            billboard=True,
            unlit=True,
        )
        Text(parent=self, text="PC QUẢN LÝ [Tab]", y=1.18, z=-0.01, scale=3.8, origin=(0, 0), billboard=True, color=color.rgb32(56, 189, 248))

    def on_click(self):
        if self.cb["simulation_paused"]():
            return
        if self.cb["can_interact"](self):
            self.cb["open_pc"]()

    def get_prompt(self) -> str:
        return "Máy Tính Quản Lý Cửa Hàng\n[Click Trái / Tab] Đặt hàng, Kho, Giá, Nhân viên & Thống kê"


# ==========================================
# 6. NHÂN VIÊN 3D TRONG CỬA HÀNG (STOCKER / WAREHOUSE)
# ==========================================
class EmployeeAvatar(Entity):
    """Avatar 3D cho nhân viên Stocker / Warehouse làm việc thực tế trong cửa hàng."""

    def __init__(self, employee_id: str, role: str, home_pos: Vec3, lighting=None):
        super().__init__(position=home_pos)
        preset = "stocker" if role == "Stocker" else "warehouse"
        self.employee_id = employee_id
        self.role_name = role
        self.home_pos = Vec3(home_pos)
        self.target_pos = Vec3(home_pos)
        self.character = StylizedCharacter(self, lighting=lighting, preset=preset)
        self.badge = NPCStatusBadge(self)
        self.badge.set_status(role, (56, 189, 248))
        self.phase = random.uniform(0, 6.28)

    def tick(self, dt: float, working: bool, target_pos: Vec3 | None = None):
        if target_pos is not None:
            self.target_pos = Vec3(target_pos.x, 0.85, target_pos.z)
        else:
            self.target_pos = Vec3(self.home_pos)

        diff = self.target_pos - self.position
        diff.y = 0
        if diff.length() > 0.22:
            target_ry = math.degrees(math.atan2(-diff.x, -diff.z))
            self.rotation_y = _lerp_angle(self.rotation_y, target_ry, dt * 8.0)
            self.position += diff.normalized() * min(diff.length(), 1.65 * dt)
            self.phase += dt * 7.0
            self.character.update_animation(dt, self.phase, "WALK")
        else:
            self.phase += dt * 2.5
            self.character.update_animation(dt, self.phase, "PICKUP" if working else "IDLE")


# ==========================================
# 7. AI KHÁCH HÀNG (WAYPOINT / A* + CART + PATIENCE)
# ==========================================
class Customer(Entity):
    _next_customer_num = 0

    def __init__(
        self,
        state: GameState,
        shelves: list[PackShelf],
        display: SingleCardDisplay,
        tables: list[PlayTable],
        counter: CheckoutCounter,
    ):
        super().__init__(position=Vec3(random.uniform(-0.7, 0.7), 0.85, -9.2))
        Customer._next_customer_num += 1
        self.customer_id = f"CUST-{Customer._next_customer_num:05d}"

        self.character = StylizedCharacter(self, lighting=counter.lighting)
        self.badge = NPCStatusBadge(self)
        self.phase = random.random() * 6.28

        self.state = state
        self.shelves = shelves
        self.display = display
        self.tables = tables
        self.counter = counter

        self.speed = NPC_SPEED * random.uniform(0.88, 1.14)
        self.waypoints: list[Vec3] = []
        self.role = "PACK_BUYER"
        self.target_shelf: PackShelf | None = None
        self.target_table: PlayTable | None = None
        self.seat_idx: int = 0
        self.browse_timer: float = 0.0
        self.pickup_timer: float = 0.0
        self.target_look_ry: float | None = None

        # Giỏ hàng rõ ràng & trạng thái giao dịch an toàn
        self.cart_item_type: str = ""    # "pack" | "single_card"
        self.cart_tier: str = ""
        self.cart_quantity: int = 0
        self.source_shelf: PackShelf | None = None
        self.unit_price: float = 0.0
        self.cart_value: float = 0.0
        self.bought_single: bool = False
        self.cart_card: Card | None = None
        self.cart_item_name: str = ""
        self.transaction_id: str = ""
        self.paid: bool = False
        self.refunded: bool = False

        # Thời gian kiên nhẫn chờ thanh toán & chống kẹt đường
        self.patience_timer: float = 38.0
        self._last_dest: Vec3 | None = None
        self._stuck_check_pos = Vec3(self.position)
        self._stuck_timer: float = 0.0

        self.counter.cb.get("play_sfx") and self.counter.cb["play_sfx"]("door_bell")
        self._decide_goal()

    def get_pending_cart(self) -> dict | None:
        if self.paid or self.refunded or self.cart_quantity <= 0 or self.cart_value <= 0:
            return None
        return {
            "customer_id": self.customer_id,
            "item_type": self.cart_item_type,
            "tier": self.cart_tier,
            "quantity": self.cart_quantity,
            "unit_price": self.unit_price,
            "total": self.cart_value,
            "item_name": self.cart_item_name,
            "card": self.cart_card,
        }

    def commit_purchase(self, transaction_id: str) -> bool:
        """Đánh dấu giỏ hàng đã thanh toán đúng 1 lần; chặn hoàn trả sau khi đã trả tiền."""
        if self.paid or self.refunded or self.cart_quantity <= 0:
            return False
        self.paid = True
        self.transaction_id = transaction_id
        return True

    def refund_unpaid_cart(self) -> bool:
        """Hoàn trả toàn bộ sản phẩm chưa thanh toán về kệ/kho hoặc tủ/album."""
        if self.paid or self.refunded or self.cart_quantity <= 0:
            return False

        self.refunded = True
        if self.cart_item_type == "pack" and self.cart_tier:
            qty = self.cart_quantity
            placed_back = 0
            shelf = self.source_shelf
            if shelf is not None and not shelf.is_empty() and shelf.tier == self.cart_tier:
                space = max(0, shelf.capacity - shelf.stock)
                placed_back = min(qty, space)
                if placed_back > 0:
                    shelf.stock += placed_back
                    shelf.refresh_visuals()
            overflow = qty - placed_back
            if overflow > 0:
                self.state.inventory.add_to_warehouse(self.cart_tier, overflow)
            self.state.inventory.release_cart(self.customer_id)
        elif self.cart_item_type == "single_card" and self.cart_card is not None:
            disp = self.display
            if disp is not None and not disp.is_empty() and disp.enabled and disp.listed_card is None:
                disp.set_card(self.cart_card, self.unit_price)
            else:
                self.state.album.append(self.cart_card)

        self.cart_quantity = 0
        self.cart_value = 0.0
        self.cart_card = None
        self.character.set_held_product(False)
        return True

    def _get_obstacles(self) -> list[tuple[float, float, float, float]]:
        getter = self.counter.cb.get("get_npc_obstacles")
        if getter:
            try:
                return getter()
            except Exception:
                return []
        return []

    def _decide_goal(self):
        roll = random.random()
        open_tables = [t for t in self.tables if t.enabled and t.has_free_seat]

        # 1. Khách đến chơi bài tại bàn đấu
        if roll < 0.25 and open_tables:
            self.role = "PLAYER"
            self.target_table = random.choice(open_tables)
            self.seat_idx = len(self.target_table.players)
            self.target_table.players.append(self)
            seat_pos = self.target_table.get_seat_pos(self.seat_idx)
            self._set_path_to(seat_pos)
            self.badge.set_status("Tìm bàn đấu", (56, 189, 248))
            return

        # 2. Khách sưu tầm săn thẻ lẻ trong tủ kính
        displays = [d for d in (self.counter.cb.get("get_displays") and self.counter.cb["get_displays"]() or [self.display]) if d and d.enabled and d.listed_card is not None]
        if roll < 0.45 and displays:
            self.display = random.choice(displays)
            self.role = "COLLECTOR"
            self._set_path_to(Vec3(self.display.x + random.uniform(-0.4, 0.4), 0.85, self.display.z - 1.35))
            self.badge.set_status("Xem tủ hiếm", (250, 204, 21))
            return

        # 3. Khách mua gói bài trên kệ
        self.role = "PACK_BUYER"
        all_shelves = (self.counter.cb.get("get_shelves") and self.counter.cb["get_shelves"]()) or self.shelves
        stocked = [s for s in all_shelves if s and s.enabled and s.stock > 0]
        pool = stocked if stocked else [s for s in all_shelves if s and s.enabled]
        if not pool:
            self.leave_shop("Hết kệ hàng!")
            return
        self.target_shelf = random.choice(pool)
        self._set_path_to(Vec3(self.target_shelf.x - 1.45, 0.85, self.target_shelf.z + random.uniform(-0.35, 0.35)))
        self.badge.set_status(f"Tìm {self.target_shelf.tier}", (148, 163, 184))

    def _set_path_to(self, dest: Vec3):
        self._last_dest = Vec3(dest)
        self.waypoints = compute_shop_path(self.position, dest, self._get_obstacles())

    def recalculate_path(self):
        if self._last_dest is not None and self.role not in ("SEATED", "LEAVING"):
            self._set_path_to(self._last_dest)

    def _separation_offset(self) -> Vec3:
        push = Vec3(0, 0, 0)
        for other in self.counter.cb["get_customers"]():
            if other is self or other.role == "SEATED":
                continue
            d = self.position - other.position
            d.y = 0
            dist = d.length()
            if 0.01 < dist < 0.72:
                push += d.normalized() * ((0.72 - dist) * 0.85)
        return push

    def update(self):
        if self.counter.cb["simulation_paused"]():
            return

        if self.role == "SEATED":
            if self.target_table is not None:
                self.rotation_y = _lerp_angle(self.rotation_y, self.target_table.get_seat_rotation(self.seat_idx), time.dt * 8)
            self.phase += time.dt * 2.5
            self.character.update_animation(time.dt, self.phase, "SIT")
            return

        if self.pickup_timer > 0:
            self.pickup_timer -= time.dt
            self.phase += time.dt * 4.0
            self.character.update_animation(time.dt, self.phase, "PICKUP")
            if self.pickup_timer <= 0:
                self._finish_pickup()
            return

        if self.browse_timer > 0:
            self.browse_timer -= time.dt
            if self.target_look_ry is not None:
                self.rotation_y = _lerp_angle(self.rotation_y, self.target_look_ry, time.dt * 8)
            self.phase += time.dt * 2.5
            self.character.update_animation(time.dt, self.phase, "BROWSE")
            if self.browse_timer <= 0:
                self._complete_browsing()
            return

        if self.role == "QUEUEING":
            if self not in self.counter.queue:
                self.leave_shop("Hết hàng chờ!")
                return
            # Đếm ngược độ kiên nhẫn khi chờ thanh toán
            self.patience_timer -= time.dt
            if self.patience_timer <= 0:
                try:
                    self.state.reputation.on_customer_left_waiting(self.state.day)
                except Exception:
                    pass
                self.leave_shop("Chờ lâu quá!")
                return

            idx = self.counter.queue.index(self)
            q_pos = self.counter.get_queue_pos(idx)
            arrived = self._step_towards(q_pos, allow_sep=False)
            if arrived:
                self.rotation_y = _lerp_angle(self.rotation_y, 180.0, time.dt * 8)
                self.phase += time.dt * 2.0
                self.character.update_animation(time.dt, self.phase, "CHECKOUT")
            return

        if self.waypoints:
            target = self.waypoints[0]
            if self._step_towards(target, allow_sep=(len(self.waypoints) > 1)):
                self.waypoints.pop(0)
                if not self.waypoints:
                    self._on_arrived()
                return
            # Phát hiện kẹt đường và tính lại đường đi
            self._stuck_timer += time.dt
            if self._stuck_timer >= 2.2:
                if dist_2d(self.position, self._stuck_check_pos) < 0.25 and self._last_dest is not None:
                    self._set_path_to(self._last_dest)
                self._stuck_check_pos = Vec3(self.position)
                self._stuck_timer = 0.0
        else:
            self.phase += time.dt * 2.0
            self.character.update_animation(time.dt, self.phase, "IDLE")

    def _step_towards(self, target: Vec3, allow_sep: bool = True) -> bool:
        diff = target - self.position
        diff.y = 0
        if diff.length() < 0.16:
            return True
        move_dir = diff.normalized()
        if allow_sep:
            sep = self._separation_offset()
            move_dir = (move_dir + sep).normalized()
        target_ry = math.degrees(math.atan2(-diff.x, -diff.z))
        self.rotation_y = _lerp_angle(self.rotation_y, target_ry, time.dt * 10.0)
        self.phase += time.dt * 7.5
        self.character.update_animation(time.dt, self.phase, "WALK")
        self.position += move_dir * min(diff.length(), self.speed * time.dt)
        return False

    def _on_arrived(self):
        if self.role == "LEAVING":
            destroy(self)
            return
        if self.role == "PLAYER":
            self.role = "SEATED"
            self.badge.set_status("Sẵn sàng đấu!", (56, 189, 248))
            return
        if self.role == "COLLECTOR":
            self.target_look_ry = 180.0
            self.browse_timer = 0.85
            self.badge.set_status("Đang ngắm thẻ...", (250, 204, 21))
            return
        if self.role == "PACK_BUYER" and self.target_shelf:
            self.target_look_ry = -90.0
            self.browse_timer = 0.85
            self.badge.set_status("Đang chọn pack...", (250, 204, 21))

    def _complete_browsing(self):
        if self.role == "COLLECTOR":
            card = self.display.listed_card
            if card is None:
                self.leave_shop("Đã bán mất rồi!")
                return
            fair_price = card.get_market_price(self.state.hot_element)
            if self.display.asking_price <= fair_price * 1.40:
                self.cart_item_type = "single_card"
                self.cart_tier = card.pack_tier
                self.cart_quantity = 1
                self.unit_price = self.display.asking_price
                self.cart_value = self.display.asking_price
                self.bought_single = True
                self.cart_card = self.display.clear_card()
                self.cart_item_name = card.name
                self.refunded = False
                self.character.set_held_product(True, card.artwork_path, (255, 255, 255))
                self.pickup_timer = 0.35
                self._pending_checkout_msg = f"Mua {card.name}"
            else:
                self.leave_shop(f"Giá cao (${self.display.asking_price:.0f})")
            return

        if self.role == "PACK_BUYER" and self.target_shelf:
            shelf = self.target_shelf
            fair_price = PACK_TIERS[shelf.tier]["market_price"]
            if shelf.stock <= 0:
                self.leave_shop("Hết hàng rồi!")
            elif shelf.price > fair_price * 1.45:
                self.leave_shop(f"Đắt quá (${shelf.price:.1f})")
            else:
                shelf.stock -= 1
                shelf.refresh_visuals()
                self.cart_item_type = "pack"
                self.cart_tier = shelf.tier
                self.cart_quantity = 1
                self.source_shelf = shelf
                self.unit_price = shelf.price
                self.cart_value = shelf.price
                self.bought_single = False
                self.cart_item_name = f"{shelf.tier} Pack"
                self.refunded = False
                self.state.inventory.reserve_cart(self.customer_id, shelf.tier, 1)
                tex = f"assets/textures/pack_{shelf.tier.lower()}.png"
                self.character.set_held_product(True, tex, (255, 255, 255))
                self.pickup_timer = 0.35
                self._pending_checkout_msg = f"Mua {shelf.tier} (${self.cart_value:.1f})"

    def _finish_pickup(self):
        msg = getattr(self, "_pending_checkout_msg", "Thanh toán")
        self._go_to_checkout(msg)

    def _go_to_checkout(self, msg: str):
        # Tìm quầy thu ngân còn chỗ (hỗ trợ nhiều quầy nếu người chơi xây thêm)
        counters = (self.counter.cb.get("get_counters") and self.counter.cb["get_counters"]()) or [self.counter]
        best_counter = min(counters, key=lambda c: len(c.queue))
        if len(best_counter.queue) >= 6:
            self.refund_unpaid_cart()
            self.leave_shop("Quầy đông quá!")
            return
        self.counter = best_counter
        self.counter.queue.append(self)
        self.role = "QUEUEING"
        self.patience_timer = 38.0
        self.badge.set_status(msg, (74, 222, 128))

    def leave_shop(self, msg: str):
        if self in self.counter.queue:
            self.counter.queue.remove(self)
        if self.target_table is not None and self in self.target_table.players:
            self.target_table.players.remove(self)

        # Nếu chưa thanh toán mà rời cửa hàng -> hoàn trả toàn bộ hàng chưa thanh toán
        if not self.paid and not self.refunded and self.cart_quantity > 0:
            self.refund_unpaid_cart()

        self.character.set_held_product(False)
        is_unhappy = any(kw in msg for kw in ("Đắt", "Hết", "cao", "Sorry", "Chờ lâu", "đông"))
        self.badge.set_status(msg, (248, 113, 113) if is_unhappy else (74, 222, 128))

        if is_unhappy:
            try:
                if "Hết" in msg:
                    tier = getattr(self.target_shelf, "tier", "Basic") if self.target_shelf else "Basic"
                    self.state.reputation.on_stock_out(tier, self.state.day)
                elif "Đắt" in msg or "cao" in msg:
                    self.state.reputation.on_price_too_high(0.5, self.state.day)
                else:
                    self.state.reputation.on_customer_unhappy(self.state.day)
            except Exception:
                pass

        self.role = "LEAVING"
        self.browse_timer = 0.0
        self.pickup_timer = 0.0
        self._set_path_to(Vec3(0, 0.85, -9.5))
