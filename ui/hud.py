"""
HUD chính V4.1: nền xanh đen RGBA(15,23,42,230), tự thích ứng độ phân giải.
Tối ưu dirty-check chỉ cập nhật Text khi nội dung thay đổi + hiệu ứng nhận tiền/lên cấp/thẻ hiếm.
"""
from ursina import Button, Entity, Quad, Text, camera, color, destroy, time, window

from settings import MAX_CUSTOMERS
from systems.game_data import GameState
from ui.theme import (
    C_AMBER,
    C_BG,
    C_BORDER,
    C_CARD,
    C_CYAN,
    C_GOLD,
    C_GREEN,
    C_MUTED,
    C_RED,
    C_TEXT,
    make_panel,
    make_progress_bar,
)


def configure_ursina_chrome(show_fps: bool = False):
    """Ẩn các thông số debug/nút thoát mặc định của Ursina trong chế độ chơi."""
    try:
        window.exit_button.enabled = False
        window.entity_counter.enabled = False
        window.collider_counter.enabled = False
        window.cog_button.enabled = False
        window.cog_menu.enabled = False
        window.fps_counter.enabled = bool(show_fps)
    except Exception:
        pass


class GameHUD(Entity):
    def __init__(self, state: GameState, callbacks: dict):
        super().__init__(parent=camera.ui, z=-1)
        self.state = state
        self.cb = callbacks
        self._last_aspect = -1.0
        self._feed_items: list[dict] = []
        self._popups: list[dict] = []

        # Cache dirty-check để không gán lại Text.text mỗi frame
        self._cache: dict[str, object] = {}
        self._last_money = state.money
        self._last_level = state.level

        self._build_top_left()
        self._build_top_right()
        self._build_bottom_left()
        self._build_hotbar()
        self._build_center_crosshair()
        self.relayout()

    def _build_top_left(self):
        self.tl_panel = make_panel(self, size=(0.43, 0.128), origin=(-0.5, 0.5), radius=0.08)
        self.txt_day = Text(parent=self.tl_panel, text="Ngày 1", position=(0.018, -0.022, -0.02), scale=1.05, color=C_GOLD)
        self.txt_clock = Text(parent=self.tl_panel, text="08:00", position=(0.155, -0.022, -0.02), scale=1.08, color=C_TEXT)

        self.status_pill = Entity(
            parent=self.tl_panel,
            model=Quad(radius=0.35, aspect=2.6),
            position=(0.355, -0.028, -0.015),
            scale=(0.105, 0.036, 1),
            color=color.rgba32(22, 101, 52, 235),
            unlit=True,
        )
        self.txt_status = Text(
            parent=self.tl_panel,
            text="OPEN",
            position=(0.355, -0.028, -0.025),
            scale=0.76,
            origin=(0, 0),
            color=C_GREEN,
        )
        self.txt_time_sub = Text(
            parent=self.tl_panel,
            text="Giờ mở cửa: 08:00 - 21:00  |  [M] Xây dựng",
            position=(0.018, -0.064, -0.02),
            scale=0.64,
            color=C_MUTED,
        )
        _, self._set_day_bar = make_progress_bar(
            self.tl_panel,
            size=(0.39, 0.014),
            pos=(0.018, -0.102),
            fill_color=C_CYAN,
        )

    def _build_top_right(self):
        self.tr_panel = make_panel(self, size=(0.42, 0.138), origin=(0.5, 0.5), radius=0.08)
        self.txt_money = Text(
            parent=self.tr_panel,
            text="$180.00",
            position=(-0.020, -0.024, -0.02),
            origin=(0.5, 0),
            scale=1.35,
            color=C_GREEN,
        )
        self.txt_level = Text(
            parent=self.tr_panel,
            text="Cấp 1 (0/120 XP)",
            position=(-0.395, -0.068, -0.02),
            scale=0.72,
            color=C_GOLD,
        )
        self.txt_customers = Text(
            parent=self.tr_panel,
            text=f"Khách: 0/{MAX_CUSTOMERS}",
            position=(-0.020, -0.068, -0.02),
            origin=(0.5, 0),
            scale=0.72,
            color=C_CYAN,
        )
        _, self._set_xp_bar = make_progress_bar(
            self.tr_panel,
            size=(0.38, 0.014),
            pos=(-0.398, -0.108),
            fill_color=C_GOLD,
        )

    def _build_bottom_left(self):
        self.bl_holder = Entity(parent=self)
        self.market_panel = make_panel(self.bl_holder, size=(0.50, 0.056), origin=(-0.5, -0.5), radius=0.14)
        self.txt_market = Text(
            parent=self.market_panel,
            text="Xu hướng: Hệ Lửa +35%",
            position=(0.018, 0.028, -0.02),
            origin=(-0.5, 0),
            scale=0.75,
            color=C_GOLD,
        )
        self.feed_panels: list[Entity] = []
        self.feed_texts: list[Text] = []
        for i in range(3):
            p = make_panel(
                self.bl_holder,
                size=(0.50, 0.044),
                pos=(0, 0.068 + i * 0.052),
                origin=(-0.5, -0.5),
                radius=0.14,
                shadow=False,
            )
            p.enabled = False
            t = Text(parent=p, text="", position=(0.016, 0.022, -0.02), origin=(-0.5, 0), scale=0.70, color=C_TEXT)
            self.feed_panels.append(p)
            self.feed_texts.append(t)

    def _build_hotbar(self):
        slots = [
            ("Tab", "Máy tính", "assets/textures/icons/pc.png", lambda: self.cb["open_pc"]()),
            ("B", "Album", "assets/textures/icons/album.png", lambda: self.cb["open_album"]()),
            ("F", "Mở pack", "assets/textures/icons/pack.png", lambda: self.cb["quick_open_pack"]()),
            ("R", "Kho hàng", "assets/textures/icons/stock.png", lambda: self.cb["open_stock_tab"]()),
            ("F5", "Lưu", "assets/textures/icons/save.png", lambda: self.cb["save_game"]()),
            ("Esc", "Menu", "assets/textures/icons/menu.png", lambda: self.cb["toggle_pause"]()),
        ]
        slot_w = 0.095
        gap = 0.012
        total_w = len(slots) * slot_w + (len(slots) - 1) * gap + 0.036
        self.hotbar_panel = make_panel(self, size=(total_w, 0.098), origin=(0, 0), radius=0.10)
        self.pack_badge_text: Text | None = None

        start_x = -total_w / 2 + 0.018 + slot_w / 2
        for i, (key_lbl, name_lbl, icon_path, action) in enumerate(slots):
            sx = start_x + i * (slot_w + gap)
            btn = Button(
                parent=self.hotbar_panel,
                model=Quad(radius=0.14, aspect=1.15),
                scale=(slot_w, 0.078),
                position=(sx, 0.002, -0.02),
                color=C_CARD,
                highlight_color=color.rgba32(48, 68, 102, 245),
                pressed_color=color.rgba32(24, 34, 54, 245),
                on_click=action,
            )
            Entity(
                parent=btn,
                model="quad",
                position=(0, 0.14, -0.01),
                scale=(0.46, 0.56, 1),
                texture=icon_path,
                color=color.white,
                unlit=True,
            )
            Text(parent=btn, text=name_lbl, position=(0, -0.32, -0.02), origin=(0, 0), scale=6.4, color=C_TEXT)
            Entity(
                parent=btn,
                model=Quad(radius=0.2, aspect=1.6),
                position=(-0.33, 0.34, -0.015),
                scale=(0.30, 0.22, 1),
                color=color.rgba32(15, 23, 42, 240),
                unlit=True,
            )
            Text(parent=btn, text=key_lbl, position=(-0.33, 0.34, -0.025), origin=(0, 0), scale=5.2, color=C_GOLD)
            if key_lbl == "F":
                Entity(
                    parent=btn,
                    model="circle",
                    position=(0.34, 0.34, -0.015),
                    scale=(0.24, 0.28, 1),
                    color=color.rgb32(168, 85, 247),
                    unlit=True,
                )
                self.pack_badge_text = Text(parent=btn, text="0", position=(0.34, 0.34, -0.025), origin=(0, 0), scale=5.4, color=color.white)
            if key_lbl == "Tab":
                self._quest_dot = Entity(
                    parent=btn,
                    model="circle",
                    position=(0.34, 0.34, -0.015),
                    scale=(0.22, 0.26, 1),
                    color=C_GREEN,
                    unlit=True,
                    enabled=False,
                )
                Text(parent=self._quest_dot, text="!", position=(0, 0, -0.01), origin=(0, 0), scale=20.0, color=color.rgb32(15, 23, 42))

    def _build_center_crosshair(self):
        self.crosshair = Entity(parent=self, z=-0.02)
        Entity(parent=self.crosshair, model="circle", scale=0.0075, color=color.rgba32(15, 23, 42, 200), unlit=True)
        Entity(parent=self.crosshair, model="circle", scale=0.0048, position=(0, 0, -0.002), color=color.rgba32(255, 255, 255, 230), unlit=True)

        self.prompt_panel = make_panel(self, size=(0.62, 0.088), pos=(0, -0.10), origin=(0, 0), radius=0.12)
        self.prompt_text = Text(parent=self.prompt_panel, text="", position=(0, 0, -0.02), origin=(0, 0), scale=0.80, color=C_CYAN)
        self.prompt_panel.enabled = False

    def relayout(self):
        ar = window.aspect_ratio
        if abs(ar - self._last_aspect) < 0.002:
            return
        self._last_aspect = ar
        half_w = 0.5 * ar
        margin_x = 0.025
        margin_y = 0.025
        self.tl_panel.position = (-half_w + margin_x, 0.5 - margin_y, 0)
        self.tr_panel.position = (half_w - margin_x, 0.5 - margin_y, 0)
        self.bl_holder.position = (-half_w + margin_x, -0.5 + margin_y, 0)
        self.hotbar_panel.position = (0, -0.5 + 0.068, 0)

    def spawn_popup(self, text: str, col=C_GREEN, start_pos=(0.35, 0.30)):
        """Hiệu ứng chữ nổi bay lên khi nhận tiền, lên cấp hoặc mở thẻ hiếm."""
        if len(self._popups) >= 5:
            old = self._popups.pop(0)
            destroy(old["txt"])
        txt = Text(
            parent=self,
            text=text,
            position=(start_pos[0], start_pos[1], -0.06),
            origin=(0, 0),
            scale=1.05,
            color=col,
        )
        self._popups.append({"txt": txt, "ttl": 1.4, "max_ttl": 1.4})

    def push_notification(self, msg: str, kind: str = "info"):
        col = C_GREEN if kind == "success" else (C_GOLD if kind == "warn" else C_TEXT)
        self._feed_items.insert(0, {"text": msg, "color": col, "ttl": 5.5})
        self._feed_items = self._feed_items[:3]
        self._refresh_feed()

    def _refresh_feed(self):
        for i in range(3):
            if i < len(self._feed_items):
                item = self._feed_items[i]
                self.feed_panels[i].enabled = True
                if self.feed_texts[i].text != item["text"]:
                    self.feed_texts[i].text = item["text"]
                alpha = min(1.0, item["ttl"] / 1.2)
                c = item["color"]
                self.feed_texts[i].color = color.rgba(c.r, c.g, c.b, alpha)
            else:
                self.feed_panels[i].enabled = False

    def set_prompt(self, text: str):
        if text == self._cache.get("prompt"):
            return
        self._cache["prompt"] = text
        if not text:
            self.prompt_panel.enabled = False
            return
        self.prompt_panel.enabled = True
        self.prompt_text.text = text
        lines = text.count("\n") + 1
        max_len = max(len(line) for line in text.split("\n"))
        w = max(0.46, min(0.88, max_len * 0.011 + 0.08))
        h = 0.048 + lines * 0.026
        self.prompt_panel.body.scale = (w, h, 1)

    def set_gameplay_mode(self, visible: bool):
        self.enabled = visible

    def reset_tracking(self):
        self._last_money = self.state.money
        self._last_level = self.state.level
        self._cache.clear()

    def update_hud(self, shop_clock: float, day_ended: bool, customer_count: int):
        self.relayout()

        # Phát hiện thay đổi tiền / lên cấp để chạy hiệu ứng popup
        money_diff = round(self.state.money - self._last_money, 2)
        if abs(money_diff) >= 0.01:
            if money_diff > 0:
                self.spawn_popup(f"+${money_diff:.2f}", C_GREEN, (0.36, 0.31))
            self._last_money = self.state.money

        if self.state.level > self._last_level:
            self.spawn_popup(f"LÊN CẤP {self.state.level}!", C_GOLD, (0.0, 0.24))
            self._last_level = self.state.level

        h = int(shop_clock)
        m = int((shop_clock - h) * 60)
        clock_str = f"{h:02d}:{m:02d}"
        is_open = (not day_ended) and (8.0 <= shop_clock < 21.0)
        day_progress = round(max(0.0, min(1.0, (shop_clock - 8.0) / 13.0)), 3)

        if self._cache.get("day") != self.state.day:
            self._cache["day"] = self.state.day
            self.txt_day.text = f"Ngày {self.state.day}"

        if self._cache.get("clock") != clock_str:
            self._cache["clock"] = clock_str
            self.txt_clock.text = clock_str

        if self._cache.get("is_open") != is_open:
            self._cache["is_open"] = is_open
            self.txt_status.text = "OPEN" if is_open else "CLOSED"
            self.txt_status.color = C_GREEN if is_open else C_RED
            self.status_pill.color = color.rgba32(22, 101, 52, 235) if is_open else color.rgba32(127, 29, 29, 235)

        if self._cache.get("day_prog") != day_progress:
            self._cache["day_prog"] = day_progress
            self._set_day_bar(day_progress)

        money_str = f"${self.state.money:.2f}"
        if self._cache.get("money_str") != money_str:
            self._cache["money_str"] = money_str
            self.txt_money.text = money_str

        lvl_str = f"Cấp {self.state.level} ({self.state.xp}/{self.state.xp_to_next} XP)"
        if self._cache.get("lvl_str") != lvl_str:
            self._cache["lvl_str"] = lvl_str
            self.txt_level.text = lvl_str
            self._set_xp_bar(self.state.xp / max(1, self.state.xp_to_next))

        cust_str = f"Khách: {customer_count}/{MAX_CUSTOMERS}"
        if self._cache.get("cust_str") != cust_str:
            self._cache["cust_str"] = cust_str
            self.txt_customers.text = cust_str

        try:
            rep = self.state.reputation
            mkt_str = f"Danh tiếng {rep.reputation:.0f} ({rep.tier_label})  |  Hệ [{self.state.hot_element.upper()}] +35%"
        except Exception:
            mkt_str = f"Xu hướng hôm nay: Hệ [{self.state.hot_element.upper()}] +35%"
        if self._cache.get("mkt_str") != mkt_str:
            self._cache["mkt_str"] = mkt_str
            self.txt_market.text = mkt_str

        owned_cnt = str(sum(self.state.owned_packs.values()))
        if self.pack_badge_text is not None and self._cache.get("owned_cnt") != owned_cnt:
            self._cache["owned_cnt"] = owned_cnt
            self.pack_badge_text.text = owned_cnt

        try:
            has_unclaimed = self.state.quests.has_unclaimed
            if hasattr(self, "_quest_dot") and self._cache.get("quest_dot") != has_unclaimed:
                self._cache["quest_dot"] = has_unclaimed
                self._quest_dot.enabled = has_unclaimed
        except Exception:
            pass

    def tick(self, dt: float):
        if self._feed_items:
            changed = False
            for item in self._feed_items:
                item["ttl"] -= dt
                if item["ttl"] <= 1.2:
                    changed = True
            prev_len = len(self._feed_items)
            self._feed_items = [x for x in self._feed_items if x["ttl"] > 0]
            if changed or len(self._feed_items) != prev_len:
                self._refresh_feed()

        if self._popups:
            alive = []
            for p in self._popups:
                p["ttl"] -= dt
                if p["ttl"] <= 0:
                    destroy(p["txt"])
                    continue
                p["txt"].y += 0.08 * dt
                c = p["txt"].color
                p["txt"].color = color.rgba(c.r, c.g, c.b, min(1.0, p["ttl"] / 0.5))
                alive.append(p)
            self._popups = alive
