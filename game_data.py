"""Re-export dữ liệu game để giữ tương thích import cũ."""
from systems.game_data import (
    Card,
    CARD_CATALOG,
    ELEMENT_META,
    GameState,
    PACK_TIERS,
    RARITY_META,
    SAVE_FILE,
    card_slug,
)

__all__ = [
    "Card",
    "CARD_CATALOG",
    "ELEMENT_META",
    "GameState",
    "PACK_TIERS",
    "RARITY_META",
    "SAVE_FILE",
    "card_slug",
]
