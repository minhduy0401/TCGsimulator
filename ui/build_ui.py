"""
Build Mode UI V4.1 - Panel chọn nội thất, di chuyển [G], xoay [R], bán [X] và cập nhật giá tiền thực tế.
"""
from ursina import Entity, Func, Text, camera, color

from systems.build_system import FURNITURE_CATALOG, FurnitureItem
from ui.theme import (
    C_BG_DEEP,
    C_BORDER,
    C_CARD,
    C_CYAN,
    C_GOLD,
    C_MUTED,
    C_PANEL,
    C_RED,
    C_RED_DARK,
    C_TEXT,
    make_button,
    make_panel,
)


class BuildUI(Entity):
    """Panel nổi bên trái màn hình khi Build Mode bật [M]."""

    def __init__(self, build_system, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-4)
        self.bs = build_system
        self.cb = callbacks
        self._item_buttons: list[tuple[FurnitureItem, Entity]] = []

        self.panel = make_panel(self, size=(0.43, 0.90), pos=(-0.59, 0.0), radius=0.04, bg=C_BG_DEEP, z=0)

        Text(parent=self.panel, text="BUILD MODE", position=(0, 0.405, -0.02), origin=(0, 0), scale=1.02, color=C_GOLD)
        Text(parent=self.panel, text="[Click] Chọn & Đặt  |  [R] Xoay 90°", position=(0, 0.358, -0.02), origin=(0, 0), scale=0.64, color=C_MUTED)
        Text(parent=self.panel, text="[G] Di chuyển  |  [X] Bán  |  [M] Tắt", position=(0, 0.324, -0.02), origin=(0, 0), scale=0.64, color=C_MUTED)

        Entity(parent=self.panel, model="quad", scale=(0.39, 0.002, 1), position=(0, 0.300, -0.015), color=C_BORDER, unlit=True)

        categories = [("shelf", "Kệ hàng"), ("counter", "Quầy & Tủ"), ("table", "Bàn chơi"), ("decor", "Trang trí")]
        self.cat_panels: dict[str, Entity] = {}
        for cat_id, cat_name in categories:
            items = [f for f in FURNITURE_CATALOG if f.category == cat_id]
            self.cat_panels[cat_id] = self._build_cat_section(cat_name, items)

        y = 0.285
        for cat_id, _ in categories:
            p = self.cat_panels[cat_id]
            items_count = len([f for f in FURNITURE_CATALOG if f.category == cat_id])
            h = 0.052 + items_count * 0.070
            p.position = (0, y - h / 2, 0)
            y -= h + 0.010

        make_button(
            self.panel,
            text="Đóng Build Mode [M]",
            size=(0.36, 0.050),
            pos=(0, -0.405),
            bg=C_RED_DARK,
            text_scale=0.76,
            on_click=self._close_build,
            z=-0.03,
        )

    def _build_cat_section(self, title: str, items: list[FurnitureItem]) -> Entity:
        h = 0.052 + len(items) * 0.070
        section = make_panel(self.panel, size=(0.39, h), pos=(0, 0), radius=0.06, bg=C_PANEL, shadow=False, z=-0.01)
        Text(parent=section, text=title, position=(-0.178, h / 2 - 0.028, -0.01), scale=0.74, color=C_CYAN)
        for i, item in enumerate(items):
            iy = h / 2 - 0.068 - i * 0.070
            btn = make_button(
                section,
                text=f"{item.name}  ${item.cost:.0f}",
                size=(0.35, 0.056),
                pos=(0, iy),
                bg=C_CARD,
                text_scale=0.70,
                on_click=Func(self._select_item, item.item_id),
                z=-0.02,
            )
            self._item_buttons.append((item, btn))
        return section

    def open(self):
        self.enabled = True
        self._refresh_money()

    def close(self):
        self.enabled = False

    def _close_build(self):
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        if self.bs.active:
            self.bs.toggle()
        self.close()

    def _select_item(self, item_id: str):
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        self.bs.select_item(item_id)
        self._refresh_money()
        self.cb.get("notify") and self.cb["notify"](
            "Hướng tâm vào sàn để đặt. [R] Xoay, Click đặt, [X] Bán vật đang nhìn.",
            kind="info",
        )

    def _refresh_money(self):
        money = self.cb.get("get_money") and self.cb["get_money"]()
        if money is None:
            return
        for item, btn in self._item_buttons:
            can_buy = money >= item.cost
            btn.text_color = C_TEXT if can_buy else C_RED
            btn.color = C_CARD if can_buy else color.rgba32(25, 30, 42, 220)
