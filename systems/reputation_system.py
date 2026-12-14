"""
Hệ thống danh tiếng V4.0.
Điểm 0-100 ảnh hưởng đến số khách, budget khách và doanh thu.
"""
from dataclasses import dataclass, field
from core.logger import game_logger


@dataclass
class ReputationEvent:
    """Một sự kiện thay đổi danh tiếng."""
    description: str
    delta: float          # Thay đổi (+/-)
    day: int


class ReputationSystem:
    """
    Quản lý điểm danh tiếng cửa hàng.

    Factors ảnh hưởng:
    - Giá bán hợp lý (+)
    - Thời gian chờ ngắn (+)
    - Đa dạng sản phẩm (+)
    - Hết hàng (-)
    - Khách bỏ đi vì chờ lâu (-)
    - Bàn đấu hoạt động (+)
    - Nhân viên dọn vệ sinh (+)
    """

    MIN_REP = 0.0
    MAX_REP = 100.0
    STARTING_REP = 50.0

    def __init__(self):
        self.reputation: float = self.STARTING_REP
        self.events: list[ReputationEvent] = []
        self._pending_delta: float = 0.0   # Tích lũy trong ngày, áp dụng khi end day
        game_logger.info(f"⭐ ReputationSystem initialized: {self.reputation:.1f}")

    # ─── Thay đổi ngay lập tức ───────────────────────────────────────────
    def apply_delta(self, delta: float, description: str, day: int = 0):
        old = self.reputation
        self.reputation = max(self.MIN_REP, min(self.MAX_REP, self.reputation + delta))
        actual = self.reputation - old

        if abs(actual) > 0.01:
            self.events.append(ReputationEvent(description, actual, day))
            if len(self.events) > 50:
                self.events = self.events[-50:]
            game_logger.info(f"⭐ Reputation: {old:.1f} → {self.reputation:.1f} ({description})")

    # ─── Tích lũy trong ngày ─────────────────────────────────────────────
    def accumulate(self, delta: float):
        self._pending_delta += delta

    def flush_daily(self, day: int):
        """Áp dụng tất cả delta tích lũy trong ngày."""
        if abs(self._pending_delta) > 0.01:
            self.apply_delta(self._pending_delta, "Tổng kết ngày", day)
        self._pending_delta = 0.0

    # ─── Các sự kiện cụ thể ──────────────────────────────────────────────
    def on_customer_happy(self, day: int):
        self.accumulate(+0.3)

    def on_customer_unhappy(self, day: int):
        self.accumulate(-0.8)

    def on_customer_left_waiting(self, day: int):
        self.accumulate(-1.5)

    def on_stock_out(self, tier: str, day: int):
        self.accumulate(-1.0)
        game_logger.info(f"⭐ Stock-out penalty: {tier}")

    def on_price_too_high(self, overprice_pct: float, day: int):
        """Phạt khi giá cao hơn thị trường quá nhiều."""
        penalty = min(2.0, overprice_pct * 0.04)
        self.accumulate(-penalty)

    def on_play_table_match(self, day: int):
        self.accumulate(+0.5)

    def on_new_product_added(self, day: int):
        self.apply_delta(+1.0, "Thêm sản phẩm mới", day)

    def on_shop_cleaned(self, day: int):
        self.apply_delta(+0.5, "Cửa hàng được dọn dẹp", day)

    # ─── Multipliers ─────────────────────────────────────────────────────
    @property
    def customer_spawn_multiplier(self) -> float:
        """0.5x ở rep 0, 1.0x ở rep 50, 1.8x ở rep 100."""
        t = self.reputation / 100.0
        return 0.5 + t * 1.3

    @property
    def customer_budget_multiplier(self) -> float:
        """0.7x ở rep thấp, 1.4x ở rep cao."""
        t = self.reputation / 100.0
        return 0.7 + t * 0.7

    @property
    def tier_label(self) -> str:
        if self.reputation >= 85:
            return "🌟 Huyền Thoại"
        if self.reputation >= 70:
            return "⭐⭐⭐ Nổi Tiếng"
        if self.reputation >= 50:
            return "⭐⭐ Quen Thuộc"
        if self.reputation >= 30:
            return "⭐ Mới Mở"
        return "💔 Chưa Ai Biết"

    # ─── Serialize ───────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return {
            "reputation": round(self.reputation, 2),
            "events": [
                {"description": e.description, "delta": e.delta, "day": e.day}
                for e in self.events[-20:]
            ],
        }

    def from_dict(self, data: dict):
        self.reputation = float(data.get("reputation", self.STARTING_REP))
        self.events = [
            ReputationEvent(e["description"], e["delta"], e["day"])
            for e in data.get("events", [])
        ]
        game_logger.info(f"⭐ Loaded reputation: {self.reputation:.1f}")
