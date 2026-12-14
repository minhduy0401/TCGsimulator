"""
Economy System V4.0 - Giá thị trường động, lịch sử giá, sự kiện đặc biệt.
"""
import random
from dataclasses import dataclass, field

from core.logger import game_logger
from systems.game_data import CARD_CATALOG, ELEMENT_META, PACK_TIERS, RARITY_META


@dataclass
class PricePoint:
    """Điểm giá tại một thời điểm."""
    day: int
    price: float


@dataclass
class MarketCard:
    """Giá thị trường của một loại thẻ."""
    card_name: str
    base_price: float
    current_price: float
    history: list[PricePoint] = field(default_factory=list)

    def record(self, day: int):
        self.history.append(PricePoint(day, round(self.current_price, 2)))
        if len(self.history) > 14:
            self.history = self.history[-14:]

    @property
    def trend(self) -> str:
        if len(self.history) < 2:
            return "→"
        diff = self.history[-1].price - self.history[-2].price
        if diff > 0.5:
            return "↑"
        if diff < -0.5:
            return "↓"
        return "→"


class EconomySystem:
    """
    Hệ thống kinh tế động V4.0.
    - Giá thẻ biến động theo supply/demand
    - Hot element bonus
    - Sự kiện đặc biệt
    - Lịch sử giá
    """

    SPECIAL_EVENTS = [
        {"name": "Tournament Hype",    "element": "Rồng",     "mult": 1.6, "duration": 2},
        {"name": "New Set Release",    "element": "Ánh Sáng", "mult": 1.4, "duration": 3},
        {"name": "Winter Festival",    "element": "Nước",     "mult": 1.3, "duration": 2},
        {"name": "Fire Season",        "element": "Lửa",      "mult": 1.5, "duration": 2},
        {"name": "Nature Championship","element": "Cỏ",       "mult": 1.35,"duration": 3},
        {"name": "Dark Matter Event",  "element": "Bóng Tối", "mult": 1.45,"duration": 2},
    ]

    def __init__(self):
        self.market_prices: dict[str, MarketCard] = {}
        self.current_event: dict | None = None
        self.event_days_left: int = 0
        self._init_market()
        game_logger.info("📈 EconomySystem initialized")

    def _init_market(self):
        for card in CARD_CATALOG:
            self.market_prices[card.name] = MarketCard(
                card_name=card.name,
                base_price=card.base_price,
                current_price=card.base_price,
            )

    # ─── Cập nhật mỗi ngày ───────────────────────────────────────────────
    def daily_update(self, day: int, hot_element: str):
        """Cập nhật giá thị trường mỗi ngày."""

        # Xử lý event hiện tại
        if self.current_event and self.event_days_left > 0:
            self.event_days_left -= 1
            if self.event_days_left <= 0:
                old = self.current_event["name"]
                self.current_event = None
                game_logger.info(f"📈 Event ended: {old}")

        # Random new event (10% chance mỗi ngày)
        if not self.current_event and random.random() < 0.10:
            evt = random.choice(self.SPECIAL_EVENTS)
            self.current_event = evt
            self.event_days_left = evt["duration"]
            game_logger.info(f"📈 New event: {evt['name']} ({evt['element']} +{int((evt['mult']-1)*100)}%)")

        # Update giá từng thẻ
        for card_name, mc in self.market_prices.items():
            # Base fluctuation: ±5-15%
            fluctuation = 1.0 + random.uniform(-0.08, 0.12)

            # Hot element bonus
            card = next((c for c in CARD_CATALOG if c.name == card_name), None)
            if card and card.element == hot_element:
                fluctuation *= 1.35

            # Event bonus
            if self.current_event and card and card.element == self.current_event["element"]:
                fluctuation *= self.current_event["mult"]

            # Rarity premium
            rarity_mult = {
                "Common": 0.98, "Uncommon": 1.0,
                "Rare": 1.02, "Epic": 1.03, "Legendary": 1.05,
            }
            if card:
                fluctuation *= rarity_mult.get(card.rarity, 1.0)

            # Clamp: không rẻ hơn 40% base, không cao hơn 500% base
            new_price = mc.base_price * max(0.4, min(5.0, fluctuation))
            mc.current_price = round(new_price, 2)
            mc.record(day)

        game_logger.info(f"📈 Market updated for Day {day}")

    # ─── Query ───────────────────────────────────────────────────────────
    def get_card_price(self, card_name: str, is_foil: bool = False) -> float:
        mc = self.market_prices.get(card_name)
        base = mc.current_price if mc else 1.0
        return round(base * (3.5 if is_foil else 1.0), 2)

    def get_price_history(self, card_name: str) -> list[PricePoint]:
        mc = self.market_prices.get(card_name)
        return mc.history if mc else []

    def get_trending_cards(self, top_n: int = 5) -> list[tuple[str, float, str]]:
        """Trả về top cards đang tăng giá mạnh nhất."""
        results = []
        for name, mc in self.market_prices.items():
            if len(mc.history) >= 2:
                pct = (mc.current_price - mc.history[-2].price) / max(0.01, mc.history[-2].price)
                results.append((name, pct, mc.trend))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_n]

    def get_pack_fair_price(self, tier: str) -> float:
        """Giá gói bài hợp lý dựa trên thị trường hiện tại."""
        market = PACK_TIERS[tier]["market_price"]
        return round(market * random.uniform(0.9, 1.1), 1)

    @property
    def event_summary(self) -> str:
        if self.current_event:
            elem = self.current_event["element"]
            mult = self.current_event["mult"]
            days = self.event_days_left
            return f"🎉 {self.current_event['name']}: {elem} +{int((mult-1)*100)}% ({days} ngày)"
        return ""

    # ─── Serialize ────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return {
            "current_event": self.current_event,
            "event_days_left": self.event_days_left,
            "market_prices": {
                name: {
                    "current_price": mc.current_price,
                    "history": [{"day": p.day, "price": p.price} for p in mc.history],
                }
                for name, mc in self.market_prices.items()
            },
        }

    def from_dict(self, data: dict):
        self.current_event = data.get("current_event")
        self.event_days_left = int(data.get("event_days_left", 0))
        for name, pdata in data.get("market_prices", {}).items():
            if name in self.market_prices:
                self.market_prices[name].current_price = float(pdata.get("current_price", 1.0))
                self.market_prices[name].history = [
                    PricePoint(h["day"], h["price"])
                    for h in pdata.get("history", [])
                ]
        game_logger.info(f"📈 Economy loaded. Event: {self.current_event}")
