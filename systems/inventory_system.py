"""
Hệ thống quản lý kho hàng thống nhất V4.1.
Quản lý hàng trong kho, trên kệ, đang giao, trong thùng carton, giỏ chưa thanh toán và pack cá nhân.
Bảo toàn tổng số lượng hàng hóa khi chuyển giữa các vị trí.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from systems.game_data import PACK_TIERS


@dataclass
class InventoryItem:
    """Item trong kho."""
    item_type: Literal["pack"]
    tier: str
    quantity: int
    location: str = "warehouse"


@dataclass
class DeliveryOrder:
    """Đơn hàng vận chuyển với vòng đời: pending -> in_transit -> delivered -> completed."""
    order_id: str
    items: list[tuple[str, int]]
    total_cost: float
    ordered_at: float
    ordered_day: int
    delivery_time: float = 2.0
    status: Literal["pending", "in_transit", "delivered", "completed", "unpacked"] = "pending"
    spawned_boxes: bool = False

    def is_ready(self, current_clock: float, current_day: int) -> bool:
        """Kiểm tra đơn hàng đã sẵn sàng giao chưa."""
        if self.status not in ("pending", "in_transit"):
            return False
        if current_day > self.ordered_day:
            return True
        return (current_clock - self.ordered_at) >= self.delivery_time

    def eta_hours(self, current_clock: float, current_day: int) -> float:
        if self.status in ("delivered", "completed", "unpacked") or current_day > self.ordered_day:
            return 0.0
        return max(0.0, round((self.ordered_at + self.delivery_time) - current_clock, 2))


class InventoryManager:
    """Quản lý thống nhất hàng hóa kinh doanh (tách biệt với owned_packs cá nhân)."""

    def __init__(self):
        self.warehouse_inventory: dict[str, int] = {
            "Basic": 0,
            "Elemental": 0,
            "Dragon": 0,
        }
        self.active_orders: list[DeliveryOrder] = []
        self.completed_orders: list[DeliveryOrder] = []
        self.held_customer_carts: dict[str, dict] = {}
        self.next_order_id = 1

    def get_total_stock(self, tier: str) -> int:
        return self.warehouse_inventory.get(tier, 0)

    def add_to_warehouse(self, tier: str, quantity: int) -> bool:
        if tier not in PACK_TIERS or quantity <= 0:
            return False
        self.warehouse_inventory[tier] = self.warehouse_inventory.get(tier, 0) + int(quantity)
        return True

    def remove_from_warehouse(self, tier: str, quantity: int) -> bool:
        if tier not in PACK_TIERS or quantity <= 0:
            return False
        current = self.warehouse_inventory.get(tier, 0)
        if current >= quantity:
            self.warehouse_inventory[tier] = current - int(quantity)
            return True
        return False

    def get_warehouse_stock(self, tier: str) -> int:
        return self.warehouse_inventory.get(tier, 0)

    def transfer_warehouse_to_shelf(self, shelf, max_qty: int = 4) -> int:
        """Chuyển hàng từ kho lên kệ (tôn trọng sức chứa kệ, không mất hàng)."""
        if shelf is None or max_qty <= 0:
            return 0
        tier = getattr(shelf, "tier", "")
        if tier not in PACK_TIERS:
            return 0
        capacity = int(getattr(shelf, "capacity", 8))
        space = max(0, capacity - int(shelf.stock))
        available = self.get_total_stock(tier)
        moved = min(int(max_qty), space, available)
        if moved <= 0:
            return 0
        if not self.remove_from_warehouse(tier, moved):
            return 0
        shelf.stock += moved
        if hasattr(shelf, "refresh_visuals"):
            shelf.refresh_visuals()
        return moved

    def transfer_shelf_to_warehouse(self, shelf, quantity: int) -> int:
        """Thu hồi hàng từ kệ về lại kho."""
        if shelf is None or quantity <= 0:
            return 0
        tier = getattr(shelf, "tier", "")
        if tier not in PACK_TIERS:
            return 0
        moved = min(int(quantity), int(shelf.stock))
        if moved <= 0:
            return 0
        shelf.stock -= moved
        self.add_to_warehouse(tier, moved)
        if hasattr(shelf, "refresh_visuals"):
            shelf.refresh_visuals()
        return moved

    def reserve_cart(self, customer_id: str, tier: str, quantity: int) -> bool:
        if not customer_id or tier not in PACK_TIERS or quantity <= 0:
            return False
        self.held_customer_carts[customer_id] = {"tier": tier, "quantity": int(quantity)}
        return True

    def release_cart(self, customer_id: str) -> dict | None:
        return self.held_customer_carts.pop(customer_id, None)

    def commit_cart(self, customer_id: str) -> dict | None:
        return self.held_customer_carts.pop(customer_id, None)

    def get_pending_cart_total(self, tier: str) -> int:
        return sum(c["quantity"] for c in self.held_customer_carts.values() if c.get("tier") == tier)

    def get_total_business_stock(self, tier: str, shelves=None, delivery_boxes=None) -> int:
        """Tổng số pack kinh doanh ở mọi nơi (kho + kệ + đang giao + trong thùng + giỏ chưa thanh toán)."""
        total = self.get_total_stock(tier)
        if shelves:
            total += sum(int(s.stock) for s in shelves if getattr(s, "tier", None) == tier)
        for o in self.active_orders:
            if o.status in ("pending", "in_transit", "delivered") and not o.spawned_boxes:
                total += sum(qty for t, qty in o.items if t == tier)
        if delivery_boxes:
            for b in delivery_boxes:
                if not getattr(b, "is_opened", True) and getattr(b, "tier", None) == tier:
                    total += int(getattr(b, "quantity", 0))
        total += self.get_pending_cart_total(tier)
        return total

    def create_order(
        self,
        items: list[tuple[str, int]],
        shop_clock: float,
        current_day: int,
        money_available: float,
    ) -> tuple[bool, str, DeliveryOrder | None]:
        if not items:
            return (False, "Đơn hàng trống", None)
        total_cost = 0.0
        normalized_items: list[tuple[str, int]] = []
        for tier, qty in items:
            if tier not in PACK_TIERS:
                return (False, f"Invalid tier: {tier}", None)
            if qty <= 0:
                return (False, "Quantity must be > 0", None)
            boxes = (qty + 3) // 4
            cost_per_box = PACK_TIERS[tier]["box_cost"]
            total_cost += boxes * cost_per_box
            normalized_items.append((tier, int(qty)))

        if total_cost > money_available:
            return (False, f"Không đủ tiền! Cần ${total_cost:.0f}", None)

        order = DeliveryOrder(
            order_id=f"ORD-{self.next_order_id:04d}",
            items=normalized_items,
            total_cost=round(total_cost, 2),
            ordered_at=float(shop_clock),
            ordered_day=int(current_day),
            status="pending",
        )
        self.next_order_id += 1
        self.active_orders.append(order)
        return (True, "Đặt hàng thành công! Giao sau ~2h", order)

    def update_orders(self, shop_clock: float, current_day: int) -> list[DeliveryOrder]:
        """Cập nhật trạng thái pending -> in_transit -> delivered. Không giao trùng lặp."""
        ready_orders = []
        for order in self.active_orders:
            if order.status == "pending" and not order.is_ready(shop_clock, current_day):
                if current_day == order.ordered_day and (shop_clock - order.ordered_at) >= 0.2:
                    order.status = "in_transit"
            if order.is_ready(shop_clock, current_day):
                order.status = "delivered"
                if not order.spawned_boxes:
                    ready_orders.append(order)
        return ready_orders

    def unpack_order(self, order: DeliveryOrder):
        """Mở đơn hàng trực tiếp vào kho (hỗ trợ cả luồng test và luồng không cần thùng 3D)."""
        if order.status != "delivered":
            return
        for tier, qty in order.items:
            self.add_to_warehouse(tier, qty)
        order.status = "completed"
        if order in self.active_orders:
            self.active_orders.remove(order)
        self.completed_orders.append(order)

    def mark_order_completed(self, order_id: str):
        for o in list(self.active_orders):
            if o.order_id == order_id:
                o.status = "completed"
                self.active_orders.remove(o)
                self.completed_orders.append(o)
                return

    def get_low_stock_warnings(self, threshold: int = 4) -> list[str]:
        warnings = []
        for tier, qty in self.warehouse_inventory.items():
            if qty <= threshold:
                warnings.append(f"{tier} Pack: Còn {qty} trong kho!")
        return warnings

    def to_dict(self) -> dict:
        return {
            "warehouse_inventory": dict(self.warehouse_inventory),
            "active_orders": [
                {
                    "order_id": o.order_id,
                    "items": [list(it) for it in o.items],
                    "total_cost": o.total_cost,
                    "ordered_at": o.ordered_at,
                    "ordered_day": o.ordered_day,
                    "delivery_time": o.delivery_time,
                    "status": o.status,
                    "spawned_boxes": o.spawned_boxes,
                }
                for o in self.active_orders
            ],
            "completed_orders": [
                {
                    "order_id": o.order_id,
                    "items": [list(it) for it in o.items],
                    "total_cost": o.total_cost,
                    "ordered_at": o.ordered_at,
                    "ordered_day": o.ordered_day,
                    "delivery_time": o.delivery_time,
                    "status": o.status,
                    "spawned_boxes": o.spawned_boxes,
                }
                for o in self.completed_orders[-20:]
            ],
            "next_order_id": self.next_order_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "InventoryManager":
        manager = cls()
        raw_inv = data.get("warehouse_inventory", {"Basic": 0, "Elemental": 0, "Dragon": 0})
        for tier in ("Basic", "Elemental", "Dragon"):
            manager.warehouse_inventory[tier] = max(0, int(raw_inv.get(tier, 0)))

        manager.active_orders = []
        for o_data in data.get("active_orders", []):
            order = DeliveryOrder(
                order_id=str(o_data["order_id"]),
                items=[(str(it[0]), int(it[1])) for it in o_data["items"]],
                total_cost=float(o_data["total_cost"]),
                ordered_at=float(o_data["ordered_at"]),
                ordered_day=int(o_data["ordered_day"]),
                delivery_time=float(o_data.get("delivery_time", 2.0)),
                status=o_data.get("status", "pending"),
                spawned_boxes=bool(o_data.get("spawned_boxes", False)),
            )
            manager.active_orders.append(order)

        manager.completed_orders = []
        for o_data in data.get("completed_orders", []):
            order = DeliveryOrder(
                order_id=str(o_data["order_id"]),
                items=[(str(it[0]), int(it[1])) for it in o_data["items"]],
                total_cost=float(o_data["total_cost"]),
                ordered_at=float(o_data["ordered_at"]),
                ordered_day=int(o_data["ordered_day"]),
                delivery_time=float(o_data.get("delivery_time", 2.0)),
                status=o_data.get("status", "completed"),
                spawned_boxes=bool(o_data.get("spawned_boxes", True)),
            )
            manager.completed_orders.append(order)

        manager.next_order_id = max(1, int(data.get("next_order_id", 1)))
        return manager
