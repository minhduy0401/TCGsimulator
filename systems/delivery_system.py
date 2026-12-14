"""
Hệ thống giao hàng vật lý V4.1.
Đặt hàng trên PC -> Chờ giao -> Thùng carton xuất hiện -> Nhặt/đặt/mở thùng -> Chuyển vào kho hoặc kệ.
"""
from __future__ import annotations

import random
from ursina import Entity, Quad, Text, Vec3, color, destroy

from core.logger import game_logger


class DeliveryBox(Entity):
    """
    Thùng carton vật lý đặt tại khu giao hàng.
    Người chơi có thể mở trực tiếp [E] (chuyển vào kho) hoặc nhặt lên [G] để mang ra kệ/đặt xuống.
    """

    BOX_SIZES = {
        "small":  {"scale": (0.55, 0.52, 0.55), "capacity": 4},
        "medium": {"scale": (0.72, 0.65, 0.72), "capacity": 8},
        "large":  {"scale": (0.92, 0.80, 0.92), "capacity": 16},
    }

    def __init__(
        self,
        position: Vec3,
        tier: str,
        quantity: int,
        order_id: str,
        callbacks: dict,
        lighting=None,
        box_id: str = "",
        is_opened: bool = False,
    ):
        if quantity <= 4:
            size_key = "small"
        elif quantity <= 8:
            size_key = "medium"
        else:
            size_key = "large"

        box_cfg = self.BOX_SIZES[size_key]
        super().__init__(
            model="cube",
            scale=box_cfg["scale"],
            position=position,
            color=color.rgb32(195, 164, 128),
            texture="assets/textures/cardboard.png",
            collider="box",
        )
        if lighting:
            lighting.register_entity(self)

        self.box_id = box_id or f"BOX-{order_id}-{tier}"
        self.tier = tier
        self.quantity = max(0, int(quantity))
        self.order_id = order_id
        self.cb = callbacks
        self.is_opened = is_opened
        self.is_carried = False
        self._bob_phase = random.uniform(0, 6.28)
        self._base_scale = box_cfg["scale"]

        tape = Entity(
            parent=self,
            model="cube",
            scale=(0.8, 0.07, 0.4),
            position=(0, 0.5, 0),
            color=color.rgb32(220, 200, 150),
        )
        tape.unlit = True

        self._label = Text(
            parent=self,
            text=f"{tier} ×{self.quantity}",
            position=(0, 0.72, 0),
            origin=(0, 0),
            scale=4.6,
            billboard=True,
            color=color.rgb32(250, 204, 21),
        )
        Entity(
            parent=self,
            model=Quad(radius=0.2, aspect=3.0),
            scale=(0.66, 0.20, 1),
            position=(0, 0.72, -0.01),
            color=color.rgba32(10, 15, 28, 220),
            billboard=True,
            unlit=True,
        )
        self._refresh_label()
        game_logger.info(f"📦 DeliveryBox spawned: {tier} ×{self.quantity} [{order_id}] @ {position}")

    def _refresh_label(self):
        if self.is_opened or self.quantity <= 0:
            self._label.text = "Đã mở"
            self._label.color = color.rgb32(148, 163, 184)
        else:
            self._label.text = f"{self.tier} ×{self.quantity}"
            self._label.color = color.rgb32(250, 204, 21)

    def get_prompt(self) -> str:
        if self.is_opened or self.quantity <= 0:
            return f"Thùng trống [{self.order_id}]"
        if self.is_carried:
            return (
                f"Đang bê thùng {self.tier} Pack (còn {self.quantity} gói)\n"
                f"[E] Mở & cất vào kho  |  [G] Đặt thùng xuống"
            )
        return (
            f"Thùng {self.tier} Pack (còn {self.quantity} gói)\n"
            f"[E] Mở & nhập vào kho  |  [G] Nhặt thùng lên"
        )

    def transfer_to_shelf(self, shelf) -> int:
        """Chuyển hàng từ thùng trực tiếp lên kệ (nếu còn chỗ, phần dư giữ lại trong thùng hoặc vào kho)."""
        if self.is_opened or self.quantity <= 0 or shelf is None:
            return 0
        if getattr(shelf, "tier", "") != self.tier:
            return 0
        cap = int(getattr(shelf, "capacity", 8))
        space = max(0, cap - int(shelf.stock))
        if space <= 0:
            return 0
        moved = min(space, self.quantity)
        shelf.stock += moved
        if hasattr(shelf, "refresh_visuals"):
            shelf.refresh_visuals()
        self.quantity -= moved
        self._refresh_label()
        if self.quantity <= 0:
            self._finish_box()
        return moved

    def open_box(self) -> bool:
        """Mở thùng và chuyển toàn bộ hàng còn lại vào kho an toàn."""
        if self.is_opened or self.quantity <= 0:
            return False

        inv_mgr = self.cb.get("get_inventory_manager") and self.cb["get_inventory_manager"]()
        if not inv_mgr or not inv_mgr.add_to_warehouse(self.tier, self.quantity):
            self.cb.get("notify") and self.cb["notify"](
                "❌ Không thể nhập hàng vào kho!", kind="warn"
            )
            return False

        qty_added = self.quantity
        self.quantity = 0
        self._finish_box()
        inv_mgr.mark_order_completed(self.order_id)

        self.cb.get("play_sfx") and self.cb["play_sfx"]("pack_rip")
        self.cb.get("update_hud") and self.cb["update_hud"]()
        self.cb.get("notify") and self.cb["notify"](
            f"Đã nhập {qty_added} gói {self.tier} vào kho!", kind="success"
        )
        game_logger.info(f"📦 Unpacked {qty_added}× {self.tier} into warehouse")
        return True

    def _finish_box(self):
        self.is_opened = True
        self.is_carried = False
        self.color = color.rgb32(140, 118, 90)
        self._refresh_label()
        if self.cb.get("on_box_opened"):
            self.cb["on_box_opened"](self)
        destroy(self, delay=2.5)

    def to_dict(self) -> dict:
        pos = self.world_position if self.is_carried else self.position
        return {
            "box_id": self.box_id,
            "order_id": self.order_id,
            "tier": self.tier,
            "quantity": self.quantity,
            "position": [round(float(pos.x), 3), round(float(pos.y), 3), round(float(pos.z), 3)],
            "is_opened": self.is_opened,
        }


class DeliveryManager:
    """Quản lý toàn bộ delivery boxes trong thế giới 3D."""

    DELIVERY_ZONE = Vec3(5.8, 0.35, 7.0)
    DELIVERY_ZONE_SPREAD = 1.05

    def __init__(self, callbacks: dict, lighting=None):
        self.cb = callbacks
        self.lighting = lighting
        self.active_boxes: list[DeliveryBox] = []
        self.carried_box: DeliveryBox | None = None
        game_logger.info("🚚 DeliveryManager initialized")

    def spawn_delivery(self, order_id: str, items: list[tuple[str, int]]) -> list[DeliveryBox]:
        spawned: list[DeliveryBox] = []
        base_idx = len([b for b in self.active_boxes if not b.is_empty() and not b.is_opened])
        for i, (tier, qty) in enumerate(items):
            slot = base_idx + i
            offset_x = -(slot % 3) * self.DELIVERY_ZONE_SPREAD
            offset_z = -(slot // 3) * self.DELIVERY_ZONE_SPREAD
            pos = Vec3(
                self.DELIVERY_ZONE.x + offset_x,
                self.DELIVERY_ZONE.y,
                self.DELIVERY_ZONE.z + offset_z,
            )
            box = DeliveryBox(
                position=pos,
                tier=tier,
                quantity=qty,
                order_id=order_id,
                callbacks=self.cb,
                lighting=self.lighting,
                box_id=f"BOX-{order_id}-{i}",
            )
            self.active_boxes.append(box)
            spawned.append(box)

        if self.cb.get("notify"):
            self.cb["notify"](
                f"🚚 Đơn hàng {order_id} đã đến! Vào góc kho sau cửa hàng để mở thùng.",
                kind="success",
            )
        game_logger.info(f"🚚 Spawned {len(spawned)} boxes for order {order_id}")
        return spawned

    def toggle_carry(self, box: DeliveryBox, player) -> bool:
        """Nhặt thùng lên tay người chơi hoặc đặt xuống sàn."""
        from ursina import camera, scene

        if self.carried_box is not None:
            # Đặt thùng đang cầm xuống trước mặt người chơi
            carried = self.carried_box
            self.carried_box = None
            carried.is_carried = False
            drop_pos = player.position + player.forward * 1.4
            drop_pos.y = carried._base_scale[1] / 2.0
            carried.parent = scene
            carried.position = drop_pos
            carried.scale = carried._base_scale
            carried.collider = "box"
            self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
            self.cb.get("notify") and self.cb["notify"]("Đã đặt thùng hàng xuống.")
            return True

        if box is None or box.is_opened or box.quantity <= 0:
            return False

        self.carried_box = box
        box.is_carried = True
        box.collider = None
        box.parent = camera
        box.position = Vec3(0.45, -0.35, 1.05)
        box.rotation = Vec3(0, 18, 0)
        box.scale = Vec3(0.28, 0.26, 0.28)
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        self.cb.get("notify") and self.cb["notify"](
            f"Đang bê thùng {box.tier} ×{box.quantity}. Nhìn kệ cùng loại + [R] hoặc [E] để mở!",
            kind="info",
        )
        return True

    def drop_carried_on_reset(self):
        self.carried_box = None

    def cleanup_opened_boxes(self):
        self.active_boxes = [b for b in self.active_boxes if b and not b.is_empty() and not b.is_opened]
        if self.carried_box is not None and (self.carried_box.is_empty() or self.carried_box.is_opened):
            self.carried_box = None

    def clear_all(self):
        self.carried_box = None
        for b in list(self.active_boxes):
            try:
                if b and not b.is_empty():
                    destroy(b)
            except Exception:
                pass
        self.active_boxes.clear()

    def get_active_box_count(self) -> int:
        return len([b for b in self.active_boxes if b and not b.is_empty() and not b.is_opened])

    def to_dict(self) -> list[dict]:
        self.cleanup_opened_boxes()
        return [b.to_dict() for b in self.active_boxes if not b.is_opened and b.quantity > 0]

    def from_dict(self, data: list[dict]):
        self.clear_all()
        if not isinstance(data, list):
            return
        for d in data:
            if not isinstance(d, dict) or d.get("is_opened", False):
                continue
            qty = int(d.get("quantity", 0))
            if qty <= 0:
                continue
            pos_list = d.get("position", [5.8, 0.35, 7.0])
            pos = Vec3(float(pos_list[0]), max(0.26, float(pos_list[1])), float(pos_list[2]))
            box = DeliveryBox(
                position=pos,
                tier=str(d.get("tier", "Basic")),
                quantity=qty,
                order_id=str(d.get("order_id", "ORD-0000")),
                callbacks=self.cb,
                lighting=self.lighting,
                box_id=str(d.get("box_id", "")),
            )
            self.active_boxes.append(box)
        game_logger.info(f"🚚 Restored {len(self.active_boxes)} unopened delivery boxes")
