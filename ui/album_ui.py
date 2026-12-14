"""
Giao diện Album Sưu Tập Thẻ Bài V4.1.
Hỗ trợ lọc hệ & độ hiếm, tìm kiếm, sắp xếp, hiện thẻ chưa sở hữu, khóa thẻ tránh bán nhầm và xác nhận khi bán thẻ hiếm.
"""
from __future__ import annotations

from ursina import Button, Entity, Func, InputField, Quad, Text, camera, color, destroy, time

from systems.game_data import CARD_CATALOG, Card, GameState, RARITY_META
from ui.confirm_dialog import show_confirm
from ui.theme import (
    C_AMBER,
    C_BG,
    C_BG_DEEP,
    C_BLUE,
    C_BORDER,
    C_CARD,
    C_CYAN,
    C_GOLD,
    C_GREEN,
    C_MUTED,
    C_PANEL,
    C_RED_DARK,
    C_TEXT,
    make_button,
    make_panel,
    make_progress_bar,
)

RARITY_ORDER = {"Common": 1, "Uncommon": 2, "Rare": 3, "Epic": 4, "Legendary": 5}


class AlbumUI(Entity):
    RARITY_FILTERS = ["Tất cả", "Common", "Uncommon", "Rare", "Epic", "Legendary"]
    ELEMENT_FILTERS = ["Tất cả", "Lửa", "Nước", "Cỏ", "Ánh Sáng", "Bóng Tối", "Rồng"]
    SORT_MODES = [
        ("price_desc", "Sắp xếp: Giá cao"),
        ("price_asc", "Sắp xếp: Giá thấp"),
        ("rarity_desc", "Sắp xếp: Độ hiếm"),
        ("name_asc", "Sắp xếp: Tên A-Z"),
    ]

    def __init__(self, state: GameState, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-5)
        self.state = state
        self.cb = callbacks
        self.page = 0
        self.per_page = 8
        self.rarity_filter = "Tất cả"
        self.element_idx = 0
        self.sort_idx = 0
        self.show_unowned = False
        self.selected_card: Card | None = None
        self.selected_is_unowned = False
        self.slot_entities: list[Entity] = []
        self.foil_overlays: list[Entity] = []
        self.filter_buttons: dict[str, Button] = {}
        self._last_search = ""

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 208), z=1, unlit=True)
        make_panel(self, size=(1.50, 0.88), pos=(0, 0), radius=0.03, bg=C_BG_DEEP, z=0)

        Text(parent=self, text="ALBUM SƯU TẬP THẺ BÀI", position=(-0.71, 0.405, -0.02), scale=1.05, color=C_GOLD)
        self.txt_summary = Text(parent=self, text="", position=(-0.22, 0.405, -0.02), scale=0.80, color=C_TEXT)
        _, self._set_col_bar = make_progress_bar(self, size=(0.28, 0.014), pos=(0.24, 0.405), fill_color=C_CYAN, z=-0.02)
        self.txt_col_pct = Text(parent=self, text="", position=(0.535, 0.405, -0.02), scale=0.72, color=C_CYAN)

        make_button(self, text="Đóng [B]", size=(0.13, 0.044), pos=(0.665, 0.405), bg=C_RED_DARK, text_scale=0.74, on_click=self.close, z=-0.03)

        self.search_field = InputField(
            parent=self,
            default_value="",
            label="",
            position=(-0.56, 0.34, -0.03),
            scale=(0.21, 0.040),
            color=C_CARD,
            text_color=C_TEXT,
            character_limit=22,
        )
        Text(parent=self, text="Tìm:", position=(-0.725, 0.34, -0.03), origin=(-0.5, 0), scale=0.72, color=C_MUTED)

        for i, rf in enumerate(self.RARITY_FILTERS):
            lbl = "All" if rf == "Tất cả" else rf[:4]
            btn = make_button(
                self,
                text=lbl,
                size=(0.070, 0.040),
                pos=(-0.385 + i * 0.076, 0.34),
                bg=C_CARD,
                text_scale=0.64,
                on_click=Func(self.set_rarity_filter, rf),
                z=-0.03,
            )
            self.filter_buttons[rf] = btn

        self.elem_btn = make_button(
            self,
            text="Hệ: Tất cả",
            size=(0.16, 0.040),
            pos=(0.13, 0.34),
            bg=C_PANEL,
            text_scale=0.64,
            on_click=self.cycle_element,
            z=-0.03,
        )
        self.sort_btn = make_button(
            self,
            text=self.SORT_MODES[0][1],
            size=(0.21, 0.040),
            pos=(0.33, 0.34),
            bg=C_PANEL,
            text_scale=0.64,
            on_click=self.cycle_sort,
            z=-0.03,
        )
        self.unowned_btn = make_button(
            self,
            text="Chưa có: Ẩn",
            size=(0.17, 0.040),
            pos=(0.54, 0.34),
            bg=C_PANEL,
            text_scale=0.64,
            on_click=self.toggle_unowned,
            z=-0.03,
        )

        make_panel(self, size=(1.02, 0.66), pos=(-0.21, -0.035), radius=0.03, bg=C_BG, shadow=False, z=-0.005)
        make_panel(self, size=(0.41, 0.66), pos=(0.525, -0.035), radius=0.03, bg=C_PANEL, shadow=False, z=-0.005)
        self._build_inspector()

        make_button(self, text="< Trang trước", size=(0.19, 0.048), pos=(-0.58, -0.40), bg=C_CARD, text_scale=0.74, on_click=self.prev_page, z=-0.03)
        self.txt_page = Text(parent=self, text="Trang 1/1", position=(-0.21, -0.40, -0.03), origin=(0, 0), scale=0.80, color=C_TEXT)
        make_button(self, text="Trang sau >", size=(0.19, 0.048), pos=(0.16, -0.40), bg=C_CARD, text_scale=0.74, on_click=self.next_page, z=-0.03)

    def _build_inspector(self):
        self.insp_title = Text(parent=self, text="CHỌN THẺ ĐỂ XEM", position=(0.525, 0.255, -0.03), origin=(0, 0), scale=0.82, color=C_GOLD)
        self.insp_border = Entity(parent=self, model=Quad(radius=0.05, aspect=0.72), position=(0.525, 0.065, -0.02), scale=(0.22, 0.305, 1), color=C_BORDER, unlit=True)
        self.insp_art = Entity(parent=self, model="quad", position=(0.525, 0.065, -0.025), scale=(0.20, 0.28, 1), texture="assets/textures/card_back.png", color=color.white, unlit=True)
        self.insp_foil = Entity(parent=self, model="quad", position=(0.525, 0.065, -0.03), scale=(0.20, 0.28, 1), texture="assets/textures/foil_sheen.png", color=color.rgba32(255, 255, 255, 130), unlit=True, enabled=False)
        self.insp_info = Text(parent=self, text="Nhấp vào một lá bài trong sổ\nđể phóng to và giao dịch.", position=(0.525, -0.145, -0.03), origin=(0, 0), scale=0.66, color=C_MUTED)

        self.btn_lock = make_button(self, text="Khóa thẻ (Bảo vệ)", size=(0.35, 0.046), pos=(0.525, -0.222), bg=C_CARD, text_scale=0.70, on_click=self._toggle_lock, z=-0.03)
        self.btn_list = make_button(self, text="Đưa lên Tủ trưng bày", size=(0.35, 0.046), pos=(0.525, -0.280), bg=C_BLUE, text_scale=0.70, on_click=self._list_selected, z=-0.03)
        self.btn_sell = make_button(self, text="Bán nhanh (80%)", size=(0.35, 0.046), pos=(0.525, -0.338), bg=C_RED_DARK, text_scale=0.70, on_click=self._sell_selected, z=-0.03)

    def is_typing(self) -> bool:
        return bool(self.enabled and getattr(self.search_field, "active", False))

    def open(self):
        self.page = 0
        self.search_field.text = ""
        self._last_search = ""
        self.cb["play_sfx"]("ui_click")
        self.refresh()
        self.enabled = True
        self.cb["set_player_active"](False)

    def close(self):
        self.search_field.active = False
        self.cb["play_sfx"]("ui_click")
        self.enabled = False
        self.cb["set_player_active"](True)

    def set_rarity_filter(self, rf: str):
        self.rarity_filter = rf
        self.page = 0
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def cycle_element(self):
        self.element_idx = (self.element_idx + 1) % len(self.ELEMENT_FILTERS)
        self.page = 0
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def cycle_sort(self):
        self.sort_idx = (self.sort_idx + 1) % len(self.SORT_MODES)
        self.page = 0
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def toggle_unowned(self):
        self.show_unowned = not self.show_unowned
        self.page = 0
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def prev_page(self):
        if self.page > 0:
            self.page -= 1
            self.cb["play_sfx"]("ui_click")
            self.refresh()

    def next_page(self):
        filtered = self._filtered_entries()
        max_page = max(0, (len(filtered) - 1) // self.per_page)
        if self.page < max_page:
            self.page += 1
            self.cb["play_sfx"]("ui_click")
            self.refresh()

    def _filtered_entries(self) -> list[tuple[Card, bool, int]]:
        """Trả về list (Card, is_unowned, duplicate_count)."""
        q = (self.search_field.text or "").strip().lower()
        el_filter = self.ELEMENT_FILTERS[self.element_idx]

        # Đếm số lượng từng (name, is_foil) trong album
        counts: dict[tuple[str, bool], int] = {}
        for c in self.state.album:
            k = (c.name, c.is_foil)
            counts[k] = counts.get(k, 0) + 1

        entries: list[tuple[Card, bool, int]] = [(c, False, counts.get((c.name, c.is_foil), 1)) for c in self.state.album]
        if self.show_unowned:
            owned_names = {c.name for c in self.state.album}
            for tpl in CARD_CATALOG:
                if tpl.name not in owned_names:
                    entries.append((tpl, True, 0))

        if self.rarity_filter != "Tất cả":
            entries = [e for e in entries if e[0].rarity == self.rarity_filter]
        if el_filter != "Tất cả":
            entries = [e for e in entries if e[0].element == el_filter]
        if q:
            entries = [
                e for e in entries
                if q in e[0].name.lower() or q in e[0].element.lower() or q in e[0].rarity.lower()
            ]

        mode = self.SORT_MODES[self.sort_idx][0]
        if mode == "price_desc":
            entries.sort(key=lambda e: (e[1], -e[0].get_market_price(self.state.hot_element)))
        elif mode == "price_asc":
            entries.sort(key=lambda e: (e[1], e[0].get_market_price(self.state.hot_element)))
        elif mode == "rarity_desc":
            entries.sort(key=lambda e: (e[1], -RARITY_ORDER.get(e[0].rarity, 0), -e[0].get_market_price(self.state.hot_element)))
        else:
            entries.sort(key=lambda e: (e[1], e[0].name))
        return entries

    def update(self):
        if not self.enabled:
            return
        cur_q = self.search_field.text or ""
        if cur_q != self._last_search:
            self._last_search = cur_q
            self.page = 0
            self.refresh()

        pulse = 0.5 + 0.5 * abs(((time.time() * 1.4) % 2.0) - 1.0)
        alpha = int(75 + pulse * 115)
        for ov in self.foil_overlays:
            if ov and not ov.is_empty():
                ov.color = color.rgba32(255, 255, 255, alpha)
        if self.insp_foil.enabled:
            self.insp_foil.color = color.rgba32(255, 255, 255, alpha)

    def refresh(self):
        for e in self.slot_entities:
            destroy(e)
        self.slot_entities.clear()
        self.foil_overlays.clear()

        for rf, btn in self.filter_buttons.items():
            btn.color = C_BLUE if rf == self.rarity_filter else C_CARD
        self.elem_btn.text = f"Hệ: {self.ELEMENT_FILTERS[self.element_idx]}"
        self.sort_btn.text = self.SORT_MODES[self.sort_idx][1]
        self.unowned_btn.text = "Chưa có: Hiện" if self.show_unowned else "Chưa có: Ẩn"
        self.unowned_btn.color = C_BLUE if self.show_unowned else C_PANEL

        unique_owned = self.state.get_unique_collected_count()
        total_catalog = len(CARD_CATALOG)
        self._set_col_bar(unique_owned / max(1, total_catalog))
        self.txt_col_pct.text = f"{unique_owned}/{total_catalog} mẫu"
        self.txt_summary.text = f"Tổng: {len(self.state.album)} lá  |  Trị giá: ${self.state.get_album_value():.2f}"

        filtered = self._filtered_entries()
        total = len(filtered)
        max_page = max(1, (total + self.per_page - 1) // self.per_page)
        self.page = min(self.page, max_page - 1)
        self.txt_page.text = f"Trang {self.page + 1}/{max_page} ({total} mục)"

        start = self.page * self.per_page
        subset = filtered[start : start + self.per_page]
        if self.selected_card is not None and not self.selected_is_unowned and self.selected_card not in self.state.album:
            self.selected_card = None

        if self.selected_card is None and subset:
            self.selected_card, self.selected_is_unowned, _ = subset[0]

        if not subset:
            lbl = Text(parent=self, text="Không tìm thấy lá bài phù hợp trong Album.", position=(-0.21, 0.0, -0.03), origin=(0, 0), scale=0.90, color=C_MUTED)
            self.slot_entities.append(lbl)

        for i, (card, is_unowned, dup_cnt) in enumerate(subset):
            col = i % 4
            row = i // 4
            cx = -0.57 + col * 0.24
            cy = 0.125 - row * 0.32
            r, g, b = RARITY_META[card.rarity]["rgb"]
            val = card.get_market_price(self.state.hot_element)
            is_sel = card is self.selected_card

            btn = Button(
                parent=self,
                model=Quad(radius=0.06, aspect=0.72),
                scale=(0.215, 0.295),
                position=(cx, cy, -0.02),
                color=C_GOLD if is_sel else (color.rgb32(55, 62, 78) if is_unowned else color.rgb32(r, g, b)),
                highlight_scale=1.03,
                on_click=Func(self.select_card, card, is_unowned),
            )
            art = Entity(
                parent=btn,
                model="quad",
                position=(0, 0.05, -0.01),
                scale=(0.88, 0.78, 1),
                texture=card.artwork_path,
                color=color.rgba32(110, 115, 130, 140) if is_unowned else color.white,
                unlit=True,
            )
            self.slot_entities.extend([btn, art])

            if is_unowned:
                ub = Entity(parent=btn, model=Quad(radius=0.2, aspect=3.0), position=(0, 0.39, -0.02), scale=(0.66, 0.12, 1), color=color.rgba32(15, 23, 42, 235), unlit=True)
                ut = Text(parent=btn, text="CHƯA CÓ", position=(0, 0.39, -0.025), origin=(0, 0), scale=3.2, color=C_MUTED)
                self.slot_entities.extend([ub, ut])
            else:
                if card.is_foil:
                    foil_ov = Entity(
                        parent=btn,
                        model="quad",
                        position=(0, 0.05, -0.015),
                        scale=(0.88, 0.78, 1),
                        texture="assets/textures/foil_sheen.png",
                        color=color.rgba32(255, 255, 255, 120),
                        unlit=True,
                    )
                    self.slot_entities.append(foil_ov)
                    self.foil_overlays.append(foil_ov)
                    badge = Entity(parent=btn, model=Quad(radius=0.25, aspect=2.0), position=(-0.25, 0.39, -0.02), scale=(0.36, 0.12, 1), color=C_AMBER, unlit=True)
                    b_txt = Text(parent=btn, text="FOIL", position=(-0.25, 0.39, -0.025), origin=(0, 0), scale=3.2, color=color.rgb32(15, 23, 42))
                    self.slot_entities.extend([badge, b_txt])

                if card.is_locked:
                    lb = Entity(parent=btn, model=Quad(radius=0.25, aspect=2.0), position=(0.0, 0.39, -0.02), scale=(0.34, 0.12, 1), color=C_BLUE, unlit=True)
                    lt = Text(parent=btn, text="LOCK", position=(0.0, 0.39, -0.025), origin=(0, 0), scale=3.0, color=color.white)
                    self.slot_entities.extend([lb, lt])

                if card.element == self.state.hot_element:
                    hb = Entity(parent=btn, model=Quad(radius=0.25, aspect=2.0), position=(0.26, 0.39, -0.02), scale=(0.34, 0.12, 1), color=C_RED_DARK, unlit=True)
                    ht = Text(parent=btn, text="HOT", position=(0.26, 0.39, -0.025), origin=(0, 0), scale=3.2, color=C_GOLD)
                    self.slot_entities.extend([hb, ht])

            qty_str = "x0" if is_unowned else f"x{dup_cnt}"
            price_bar = Entity(parent=btn, model=Quad(radius=0.15, aspect=4.0), position=(0, -0.40, -0.02), scale=(0.88, 0.14, 1), color=color.rgba32(15, 23, 42, 235), unlit=True)
            p_txt = Text(parent=btn, text=f"${val:.2f}  ({qty_str})", position=(0, -0.40, -0.025), origin=(0, 0), scale=3.3, color=C_MUTED if is_unowned else C_GREEN)
            self.slot_entities.extend([price_bar, p_txt])

        self._refresh_inspector()

    def select_card(self, card: Card, is_unowned: bool = False):
        self.selected_card = card
        self.selected_is_unowned = is_unowned
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def _refresh_inspector(self):
        c = self.selected_card
        if c is None:
            self.insp_title.text = "CHƯA CHỌN THẺ"
            self.insp_border.color = C_BORDER
            self.insp_art.texture = "assets/textures/card_back.png"
            self.insp_art.color = color.white
            self.insp_foil.enabled = False
            self.insp_info.text = "Hãy mở booster pack [F]\nhoặc chọn lá bài bên trái."
            self.btn_lock.enabled = False
            self.btn_list.enabled = False
            self.btn_sell.enabled = False
            return

        r, g, b = RARITY_META[c.rarity]["rgb"]
        val = c.get_market_price(self.state.hot_element)
        quick_val = round(val * 0.80, 2)
        hot_str = " (HOT +35%)" if c.element == self.state.hot_element else ""
        foil_str = " | FOIL x3.5" if (not self.selected_is_unowned and c.is_foil) else ""

        self.insp_title.text = c.name
        self.insp_title.color = C_MUTED if self.selected_is_unowned else color.rgb32(r, g, b)
        self.insp_border.color = C_BORDER if self.selected_is_unowned else color.rgb32(r, g, b)
        self.insp_art.texture = c.artwork_path
        self.insp_art.color = color.rgba32(120, 125, 140, 160) if self.selected_is_unowned else color.white
        self.insp_foil.enabled = (not self.selected_is_unowned and c.is_foil)

        if self.selected_is_unowned:
            self.insp_info.text = (
                f"[CHƯA SỞ HỮU]\n"
                f"Độ hiếm: {c.rarity} | Hệ: {c.element}\n"
                f"Mở từ gói: {c.pack_tier} (Giá TT: ${val:.2f})"
            )
            self.insp_info.color = C_MUTED
            self.btn_lock.enabled = False
            self.btn_list.enabled = False
            self.btn_sell.enabled = False
            return

        cnt = sum(1 for x in self.state.album if x.name == c.name and x.is_foil == c.is_foil)
        lock_state = "ĐÃ KHÓA" if c.is_locked else "Đang mở"
        self.insp_info.text = (
            f"Độ hiếm: {c.rarity} ({RARITY_META[c.rarity]['label']}){foil_str}\n"
            f"Hệ: {c.element}{hot_str}  |  Sở hữu: x{cnt}  |  {lock_state}\n"
            f"Giá thị trường: ${val:.2f}"
        )
        self.insp_info.color = C_TEXT
        self.btn_lock.enabled = True
        self.btn_lock.text = "Mở khóa thẻ" if c.is_locked else "Khóa thẻ (Tránh bán nhầm)"
        self.btn_lock.color = C_AMBER if c.is_locked else C_CARD
        self.btn_lock.text_color = color.rgb32(15, 23, 42) if c.is_locked else C_TEXT
        self.btn_list.enabled = True
        self.btn_sell.enabled = not c.is_locked
        self.btn_sell.text = "Đang khóa (Không thể bán)" if c.is_locked else f"Bán nhanh (+${quick_val:.2f})"

    def _toggle_lock(self):
        c = self.selected_card
        if c and not self.selected_is_unowned and c in self.state.album:
            c.is_locked = not c.is_locked
            self.cb["play_sfx"]("ui_click")
            self.refresh()

    def _list_selected(self):
        card = self.selected_card
        if card and not self.selected_is_unowned and card in self.state.album:
            self.state.album.remove(card)
            self.selected_card = None
            self.cb["place_card_on_display"](card)
            self.cb["play_sfx"]("ui_click")
            self.cb["update_hud"]()
            self.refresh()

    def _sell_selected(self):
        card = self.selected_card
        if not card or self.selected_is_unowned or card not in self.state.album:
            return
        if card.is_locked:
            self.cb["notify"]("Thẻ đang được khóa bảo vệ! Mở khóa trước khi bán.", kind="warn")
            return
        val = round(card.get_market_price(self.state.hot_element) * 0.80, 2)
        if card.rarity in ("Rare", "Epic", "Legendary") or card.is_foil:
            show_confirm(
                "Xác nhận bán thẻ hiếm?",
                f"Bạn muốn bán nhanh:\n{card.name} ({card.rarity}{' FOIL' if card.is_foil else ''})\nNhận +${val:.2f} (80% giá TT)?",
                on_confirm=lambda c=card: self._execute_sell(c),
            )
        else:
            self._execute_sell(card)

    def _execute_sell(self, card: Card):
        if card in self.state.album and not card.is_locked:
            val = round(card.get_market_price(self.state.hot_element) * 0.80, 2)
            self.state.album.remove(card)
            self.state.money = round(self.state.money + val, 2)
            self.state.daily_single_rev = round(self.state.daily_single_rev + val, 2)
            self.selected_card = None
            self.cb["play_sfx"]("checkout")
            self.cb["update_hud"]()
            self.cb["notify"](f"Bán nhanh {card.name} thu +${val:.2f} (80% giá TT)")
            self.refresh()
