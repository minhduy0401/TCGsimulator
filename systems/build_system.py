"""
Build System V4.1 - Đặt, di chuyển, xoay và bán nội thất với grid snapping.
Hỗ trợ kiểm tra va chạm độc lập (pure Python), chặn đặt xuyên tường hoặc chắn cửa ra vào.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from core.logger import game_logger


@dataclass
class FurnitureItem:
    item_id: str
    name: str
    cost: float
    sell_price: float          # 60% giá mua
    model: str
    scale: tuple[float, float, float]
    color_rgb: tuple[int, int, int]
    category: str              # "shelf" | "counter" | "table" | "decor"
    description: str = ""
    capacity: int = 8          # Dùng cho kệ hàng


FURNITURE_CATALOG: list[FurnitureItem] = [
    FurnitureItem("shelf_basic",      "Kệ Gỗ Cơ Bản",      80.0,  48.0,  "cube", (1.1, 1.9, 2.6), (156, 108, 66),  "shelf",   "Chứa tối đa 8 gói bài",  capacity=8),
    FurnitureItem("shelf_metal",      "Kệ Kim Loại",      120.0,  72.0,  "cube", (1.1, 1.9, 2.6), (60, 70, 85),    "shelf",   "Bền chắc, chứa 10 gói",   capacity=10),
    FurnitureItem("display_case",     "Tủ Kính Trưng Bày",200.0, 120.0,  "cube", (2.4, 1.15, 1.1), (58, 42, 32),   "counter", "Trưng bày thẻ hiếm"),
    FurnitureItem("play_table",       "Bàn Đấu Bài",      150.0,  90.0,  "cube", (2.2, 0.85, 1.3), (158, 110, 68), "table",   "Cho 2 người chơi ($10)"),
    FurnitureItem("chair",            "Ghế Ngồi",          30.0,  18.0,  "cube", (0.5, 0.9, 0.5),  (42, 54, 76),   "decor",   "Ghế trang trí cửa hàng"),
    FurnitureItem("checkout_counter", "Quầy Thu Ngân",    180.0, 108.0,  "cube", (2.6, 1.1, 1.0),  (146, 98, 60),  "counter", "Quầy thanh toán bổ sung"),
    FurnitureItem("decor_plant",      "Chậu Cây Cảnh",     25.0,  15.0,  "cube", (0.5, 1.2, 0.5),  (54, 132, 78),  "decor",   "Trang trí, tăng danh tiếng"),
    FurnitureItem("decor_poster",     "Khung Tranh TCG",   15.0,   9.0,  "cube", (1.0, 1.4, 0.12), (200, 200, 220),"decor",   "Trang trí nội thất"),
]

FURNITURE_BY_ID: dict[str, FurnitureItem] = {f.item_id: f for f in FURNITURE_CATALOG}


@dataclass
class PlacedFurniture:
    """Nội thất đã đặt trong cửa hàng."""
    item_id: str
    position: tuple[float, float, float]
    rotation_y: float = 0.0
    entity_ref: object = None
    furniture_uid: str = ""
    extra_data: dict | None = None


# ─── Pure-logic grid & collision helpers (không phụ thuộc Ursina) ────────────
GRID_SIZE = 0.5
SHOP_BOUNDS_X = (-6.8, 6.8)
SHOP_BOUNDS_Z = (-8.0, 8.5)
DOOR_EXCLUSION_X = (-2.0, 2.0)
DOOR_EXCLUSION_Z = (-8.6, -5.8)


def snap_to_grid(value: float, grid: float = GRID_SIZE) -> float:
    return round(value / grid) * grid


def rotated_footprint(scale: tuple[float, float, float], rotation_y: float = 0.0) -> tuple[float, float]:
    """Tính kích thước (width_x, depth_z) sau khi xoay quanh trục Y (hỗ trợ 90/180/270 độ)."""
    rad = math.radians(rotation_y % 360.0)
    c = abs(math.cos(rad))
    s = abs(math.sin(rad))
    sx = scale[0] * c + scale[2] * s
    sz = scale[0] * s + scale[2] * c
    return sx, sz


def is_in_shop_bounds_tuple(x: float, z: float, item: FurnitureItem, rotation_y: float = 0.0) -> bool:
    sx, sz = rotated_footprint(item.scale, rotation_y)
    half_x = sx / 2.0
    half_z = sz / 2.0
    return (
        SHOP_BOUNDS_X[0] + half_x <= x <= SHOP_BOUNDS_X[1] - half_x
        and SHOP_BOUNDS_Z[0] + half_z <= z <= SHOP_BOUNDS_Z[1] - half_z
    )


def is_blocking_doorway(x: float, z: float, scale: tuple[float, float, float], rotation_y: float = 0.0) -> bool:
    """Không cho đặt nội thất chặn lối cửa chính ra vào."""
    sx, sz = rotated_footprint(scale, rotation_y)
    ax0, ax1 = x - sx / 2.0, x + sx / 2.0
    az0, az1 = z - sz / 2.0, z + sz / 2.0
    return (
        ax0 < DOOR_EXCLUSION_X[1]
        and ax1 > DOOR_EXCLUSION_X[0]
        and az0 < DOOR_EXCLUSION_Z[1]
        and az1 > DOOR_EXCLUSION_Z[0]
    )


def check_overlap(
    pos_x: float,
    pos_z: float,
    scale: tuple[float, float, float],
    placed: list[PlacedFurniture],
    rotation_y: float = 0.0,
    ignore: PlacedFurniture | None = None,
    static_obstacles: list[tuple[float, float, float, float]] | None = None,
) -> bool:
    """
    Kiểm tra chồng lấn AABB 2D (độc lập với Ursina).
    Giữ tương thích ngược API `check_overlap(pos_x, pos_z, scale, placed)`.
    """
    sx, sz = rotated_footprint(scale, rotation_y)
    ax0, ax1 = pos_x - sx / 2.0, pos_x + sx / 2.0
    az0, az1 = pos_z - sz / 2.0, pos_z + sz / 2.0
    pad = 0.05

    for pf in placed:
        if pf is ignore:
            continue
        cfg = FURNITURE_BY_ID.get(pf.item_id)
        if cfg is None:
            continue
        bx, _, bz = pf.position
        bsx, bsz = rotated_footprint(cfg.scale, pf.rotation_y)
        bx0, bx1 = bx - bsx / 2.0, bx + bsx / 2.0
        bz0, bz1 = bz - bsz / 2.0, bz + bsz / 2.0
        if ax0 < bx1 + pad and ax1 > bx0 - pad and az0 < bz1 + pad and az1 > bz0 - pad:
            return True

    if static_obstacles:
        for ox, oz, osx, osz in static_obstacles:
            bx0, bx1 = ox - osx / 2.0, ox + osx / 2.0
            bz0, bz1 = oz - osz / 2.0, oz + osz / 2.0
            if ax0 < bx1 + pad and ax1 > bx0 - pad and az0 < bz1 + pad and az1 > bz0 - pad:
                return True

    return False


class BuildSystem:
    """Hệ thống Build Mode: mua, đặt, di chuyển, xoay và bán nội thất."""

    def __init__(self, callbacks: dict, lighting=None):
        self.cb = callbacks
        self.lighting = lighting
        self.active = False
        self.selected_item_id: str | None = None
        self.preview_entity = None
        self.preview_rotation_y: float = 0.0
        self.placed_furniture: list[PlacedFurniture] = []
        self._move_target: PlacedFurniture | None = None
        self._can_place = False
        self._uid_counter = 0
        game_logger.info("🏗️ BuildSystem initialized")

    def _next_uid(self) -> str:
        self._uid_counter += 1
        return f"FURN-{self._uid_counter:04d}"

    def toggle(self):
        self.active = not self.active
        if not self.active:
            self._cancel_move_if_needed()
            self._destroy_preview()
        game_logger.info(f"🏗️ Build Mode: {'ON' if self.active else 'OFF'}")
        if self.cb.get("notify"):
            self.cb["notify"](
                "🏗️ Build Mode BẬT — Chọn nội thất bên trái, [R] Xoay, Click đặt, [X] Bán, [G] Di chuyển"
                if self.active
                else "🏗️ Build Mode TẮT",
                kind="success" if self.active else "info",
            )

    def select_item(self, item_id: str):
        self._cancel_move_if_needed()
        self._destroy_preview()
        self.selected_item_id = item_id
        self.preview_rotation_y = 0.0
        cfg = FURNITURE_BY_ID.get(item_id)
        if not cfg:
            return
        try:
            from ursina import Entity, color
            self.preview_entity = Entity(
                model=cfg.model,
                scale=cfg.scale,
                color=color.rgba32(80, 220, 120, 160),
                unlit=True,
            )
        except Exception as e:
            game_logger.warning(f"⚠️ Preview entity failed: {e}")

    def start_move_furniture(self, pf: PlacedFurniture) -> bool:
        """Chuyển nội thất đã đặt sang chế độ di chuyển."""
        cfg = FURNITURE_BY_ID.get(pf.item_id)
        if not cfg:
            return False
        self._cancel_move_if_needed()
        self._destroy_preview()
        self._move_target = pf
        self.selected_item_id = pf.item_id
        self.preview_rotation_y = pf.rotation_y
        if pf.entity_ref is not None:
            try:
                pf.entity_ref.enabled = False
            except Exception:
                pass
        try:
            from ursina import Entity, color
            self.preview_entity = Entity(
                model=cfg.model,
                scale=cfg.scale,
                rotation_y=pf.rotation_y,
                color=color.rgba32(80, 220, 120, 160),
                unlit=True,
            )
        except Exception:
            pass
        return True

    def _cancel_move_if_needed(self):
        if self._move_target is not None:
            if self._move_target.entity_ref is not None:
                try:
                    self._move_target.entity_ref.enabled = True
                except Exception:
                    pass
            self._move_target = None

    def _get_static_obstacles(self) -> list[tuple[float, float, float, float]]:
        getter = self.cb.get("get_static_obstacles")
        if getter:
            try:
                return getter()
            except Exception:
                return []
        return []

    def can_place_at(self, px: float, pz: float, cfg: FurnitureItem, rot_y: float, ignore: PlacedFurniture | None = None) -> bool:
        in_bounds = is_in_shop_bounds_tuple(px, pz, cfg, rot_y)
        blocks_door = is_blocking_doorway(px, pz, cfg.scale, rot_y)
        overlap = check_overlap(
            px,
            pz,
            cfg.scale,
            self.placed_furniture,
            rotation_y=rot_y,
            ignore=ignore,
            static_obstacles=self._get_static_obstacles(),
        )
        return in_bounds and not blocks_door and not overlap

    def update_preview(self):
        if not self.active or not self.preview_entity or not self.selected_item_id:
            return
        cfg = FURNITURE_BY_ID.get(self.selected_item_id)
        if not cfg:
            return

        px, pz = 0.0, 0.0
        try:
            from ursina import Vec3, camera, color, mouse, raycast
            origin = camera.world_position
            direction = camera.forward
            if mouse.world_point is not None:
                hit = raycast(
                    origin=origin,
                    direction=direction,
                    ignore=[self.preview_entity],
                    distance=14,
                )
                if hit.hit:
                    px = snap_to_grid(hit.world_point.x)
                    pz = snap_to_grid(hit.world_point.z)
                else:
                    px = snap_to_grid(origin.x + direction.x * 3.5)
                    pz = snap_to_grid(origin.z + direction.z * 3.5)
        except Exception:
            pass

        ground_y = cfg.scale[1] / 2.0
        self.preview_entity.position = (px, ground_y, pz)
        self.preview_entity.rotation_y = self.preview_rotation_y

        self._can_place = self.can_place_at(px, pz, cfg, self.preview_rotation_y, ignore=self._move_target)
        try:
            from ursina import color
            if self._can_place:
                self.preview_entity.color = color.rgba32(80, 220, 120, 160)
            else:
                self.preview_entity.color = color.rgba32(220, 60, 60, 160)
        except Exception:
            pass

    def rotate_preview(self, degrees: float = 90.0):
        self.preview_rotation_y = (self.preview_rotation_y + degrees) % 360.0
        if self.preview_entity:
            try:
                self.preview_entity.rotation_y = self.preview_rotation_y
            except Exception:
                pass

    def _spawn_furniture_entity(self, cfg: FurnitureItem, pos: tuple[float, float, float], rot_y: float, extra_data: dict | None = None):
        spawner = self.cb.get("spawn_built_furniture")
        if spawner:
            ent = spawner(cfg, pos, rot_y, extra_data)
            if ent is not None:
                return ent
        from ursina import Entity, color
        ent = Entity(
            model=cfg.model,
            scale=cfg.scale,
            position=pos,
            rotation_y=rot_y,
            color=color.rgb32(*cfg.color_rgb),
            collider="box",
        )
        if self.lighting:
            self.lighting.register_entity(ent)
        return ent

    def place_item(self) -> bool:
        if not self.active or not self.selected_item_id or not self.preview_entity:
            return False

        cfg = FURNITURE_BY_ID.get(self.selected_item_id)
        if not cfg:
            return False

        pos_raw = self.preview_entity.position
        pos = (float(pos_raw[0]), float(pos_raw[1]), float(pos_raw[2]))
        rot_y = float(self.preview_rotation_y)

        # Kiểm tra lại điều kiện đặt ngay thời điểm đặt
        if not self.can_place_at(pos[0], pos[2], cfg, rot_y, ignore=self._move_target):
            self._can_place = False
            if self.cb.get("notify"):
                self.cb["notify"]("❌ Vị trí không hợp lệ (chạm tường, chắn cửa hoặc đè vật khác)!", kind="warn")
            return False

        # Nếu đang di chuyển vật thể cũ -> không trừ tiền
        if self._move_target is not None:
            pf = self._move_target
            pf.position = pos
            pf.rotation_y = rot_y
            if pf.entity_ref is not None:
                try:
                    pf.entity_ref.position = pos
                    pf.entity_ref.rotation_y = rot_y
                    pf.entity_ref.enabled = True
                except Exception:
                    pass
            self._move_target = None
            self._destroy_preview()
            if self.cb.get("on_furniture_changed"):
                self.cb["on_furniture_changed"]()
            if self.cb.get("notify"):
                self.cb["notify"](f"✅ Đã di chuyển {cfg.name}", kind="success")
            return True

        # Mua mới: kiểm tra tiền trước, đặt thành công mới trừ tiền
        money = self.cb.get("get_money") and self.cb["get_money"]()
        if money is not None and money < cfg.cost:
            if self.cb.get("notify"):
                self.cb["notify"](f"❌ Không đủ tiền! Cần ${cfg.cost:.0f}", kind="warn")
            return False

        try:
            ent = self._spawn_furniture_entity(cfg, pos, rot_y)
        except Exception as e:
            game_logger.warning(f"⚠️ Failed to create furniture entity: {e}")
            return False

        if self.cb.get("spend_money"):
            self.cb["spend_money"](cfg.cost, f"Mua {cfg.name}")

        pf = PlacedFurniture(
            item_id=self.selected_item_id,
            position=pos,
            rotation_y=rot_y,
            entity_ref=ent,
            furniture_uid=self._next_uid(),
        )
        if ent is not None:
            try:
                ent._placed_furniture = pf
            except Exception:
                pass
        self.placed_furniture.append(pf)

        if self.cb.get("on_furniture_changed"):
            self.cb["on_furniture_changed"]()
        if self.cb.get("notify"):
            self.cb["notify"](f"✅ Đã đặt {cfg.name} (-${cfg.cost:.0f})", kind="success")
        game_logger.info(f"🏗️ Placed {cfg.name} at {pos} rot={rot_y}")
        return True

    def can_sell_furniture(self, pf: PlacedFurniture) -> tuple[bool, str]:
        """Không cho bán nội thất đang chứa hàng hoặc đang phục vụ khách."""
        ent = pf.entity_ref
        if ent is not None:
            if getattr(ent, "stock", 0) > 0:
                return False, "Kệ vẫn còn hàng! Hãy thu hồi hoặc bán hết hàng trước."
            if getattr(ent, "listed_card", None) is not None:
                return False, "Tủ kính đang trưng bày thẻ hiếm! Hãy thu hồi thẻ [R] trước."
            if getattr(ent, "players", None):
                return False, "Bàn đấu đang có khách ngồi chơi!"
            if getattr(ent, "queue", None):
                return False, "Quầy đang có khách xếp hàng!"
        return True, ""

    def sell_furniture(self, pf: PlacedFurniture) -> float:
        cfg = FURNITURE_BY_ID.get(pf.item_id)
        if not cfg:
            return 0.0

        ok, reason = self.can_sell_furniture(pf)
        if not ok:
            if self.cb.get("notify"):
                self.cb["notify"](f"❌ {reason}", kind="warn")
            return 0.0

        refund = cfg.sell_price
        if self.cb.get("earn_money"):
            self.cb["earn_money"](refund, f"Bán {cfg.name}")
        if self.cb.get("notify"):
            self.cb["notify"](f"💰 Bán {cfg.name} +${refund:.0f}", kind="success")

        if self.cb.get("on_furniture_removed"):
            self.cb["on_furniture_removed"](pf)

        if pf.entity_ref is not None:
            try:
                from ursina import destroy
                destroy(pf.entity_ref)
            except Exception:
                pass

        if pf in self.placed_furniture:
            self.placed_furniture.remove(pf)
        if self.cb.get("on_furniture_changed"):
            self.cb["on_furniture_changed"]()
        game_logger.info(f"🏗️ Sold {cfg.name} for ${refund:.0f}")
        return refund

    def clear_all(self):
        """Dọn toàn bộ nội thất động khi reset / về Main Menu."""
        self._cancel_move_if_needed()
        self._destroy_preview()
        for pf in list(self.placed_furniture):
            if self.cb.get("on_furniture_removed"):
                self.cb["on_furniture_removed"](pf)
            if pf.entity_ref is not None:
                try:
                    from ursina import destroy
                    destroy(pf.entity_ref)
                except Exception:
                    pass
        self.placed_furniture.clear()

    def to_dict(self) -> list[dict]:
        out: list[dict] = []
        for pf in self.placed_furniture:
            extra = None
            ent = pf.entity_ref
            if ent is not None and hasattr(ent, "to_dict"):
                try:
                    extra = ent.to_dict()
                except Exception:
                    extra = pf.extra_data
            else:
                extra = pf.extra_data
            out.append({
                "item_id": pf.item_id,
                "position": [round(float(v), 3) for v in pf.position],
                "rotation_y": float(pf.rotation_y),
                "furniture_uid": pf.furniture_uid,
                "extra_data": extra,
            })
        return out

    def from_dict(self, data: list[dict]):
        self.clear_all()
        if not isinstance(data, list):
            return
        for d in data:
            if not isinstance(d, dict):
                continue
            item_id = d.get("item_id", "")
            cfg = FURNITURE_BY_ID.get(item_id)
            if not cfg:
                continue
            pos_list = d.get("position", [0, cfg.scale[1] / 2.0, 0])
            if len(pos_list) != 3:
                continue
            pos = (float(pos_list[0]), float(pos_list[1]), float(pos_list[2]))
            rot_y = float(d.get("rotation_y", 0.0))
            extra_data = d.get("extra_data")
            uid = d.get("furniture_uid") or self._next_uid()
            try:
                ent = self._spawn_furniture_entity(cfg, pos, rot_y, extra_data)
            except Exception as e:
                game_logger.warning(f"⚠️ Restore furniture {item_id} failed: {e}")
                ent = None
            pf = PlacedFurniture(
                item_id=item_id,
                position=pos,
                rotation_y=rot_y,
                entity_ref=ent,
                furniture_uid=uid,
                extra_data=extra_data,
            )
            if ent is not None:
                try:
                    ent._placed_furniture = pf
                except Exception:
                    pass
            self.placed_furniture.append(pf)

        if self.cb.get("on_furniture_changed"):
            self.cb["on_furniture_changed"]()
        game_logger.info(f"🏗️ Restored {len(self.placed_furniture)} furniture items")

    def _destroy_preview(self):
        if self.preview_entity is not None:
            try:
                from ursina import destroy
                destroy(self.preview_entity)
            except Exception:
                pass
            self.preview_entity = None
        self.selected_item_id = None
        self._can_place = False
