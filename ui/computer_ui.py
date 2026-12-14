"""
Giao diện Máy tính quản lý cửa hàng Dashboard V4.1.
Kết nối thực tế với Delivery/Inventory, Pricing, EmployeeManager, Upgrades, Economy, Quests & Stats.
"""
from __future__ import annotations

import os
from PIL import Image, ImageDraw, ImageFont
from ursina import Entity, Func, Quad, Text, camera, color, destroy, load_texture

from systems.employee_system import EmployeeRole, ROLE_BASE_SALARY, ROLE_DESCRIPTIONS, ROLE_HIRE_COST
from systems.game_data import GameState, PACK_TIERS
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
    C_GREEN_DARK,
    C_MUTED,
    C_PANEL,
    C_RED,
    C_RED_DARK,
    C_TEXT,
    make_button,
    make_panel,
)

CHART_PATH = "assets/textures/stats_chart.png"


def _render_stats_chart(state: GameState):
    """Vẽ biểu đồ doanh thu, chi phí, lợi nhuận & số khách theo ngày bằng Pillow."""
    w, h = 920, 440
    img = Image.new("RGB", (w, h), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    font_path = "assets/fonts/OpenSans-Regular.ttf"
    f_title = ImageFont.truetype(font_path, 22) if os.path.exists(font_path) else ImageFont.load_default()
    f_sm = ImageFont.truetype(font_path, 15) if os.path.exists(font_path) else ImageFont.load_default()

    rows = list(state.history[-6:])
    cur_rev = round(state.daily_pack_rev + state.daily_single_rev + state.daily_table_rev, 2)
    cur_exp = round(state.daily_expense, 2)
    if not rows or rows[-1].get("day") != state.day:
        rows.append({
            "day": state.day,
            "revenue": cur_rev,
            "expense": cur_exp,
            "profit": round(cur_rev - cur_exp, 2),
            "customers": state.daily_customers_served,
            "live": True,
        })

    draw.text((28, 22), "BIỂU ĐỒ DOANH THU - CHI PHÍ - LỢI NHUẬN & KHÁCH HÀNG", fill=(250, 204, 21), font=f_title)
    legends = [
        ("Doanh thu", (74, 222, 128), 28),
        ("Chi phí", (248, 113, 113), 165),
        ("Lợi nhuận", (56, 189, 248), 295),
        ("Khách hàng", (250, 204, 21), 445),
    ]
    for lbl, col, lx in legends:
        draw.rectangle([lx, 60, lx + 16, 76], fill=col)
        draw.text((lx + 24, 58), lbl, fill=(226, 232, 240), font=f_sm)

    x0, y0, x1, y1 = 68, 96, w - 58, h - 58
    draw.rectangle([x0, y0, x1, y1], fill=(22, 32, 54), outline=(51, 65, 85), width=2)

    max_val = max(50.0, max(max(abs(r["revenue"]), abs(r["expense"]), abs(r["profit"])) for r in rows) * 1.15)
    max_cust = max(5, max(r["customers"] for r in rows))

    for g in range(5):
        gy = int(y1 - (y1 - y0) * (g / 4))
        draw.line([(x0, gy), (x1, gy)], fill=(38, 52, 80), width=1)
        draw.text((12, gy - 9), f"${int(max_val * g / 4)}", fill=(148, 163, 184), font=f_sm)

    n = len(rows)
    slot_w = (x1 - x0) / max(1, n)
    cust_pts = []
    for i, r in enumerate(rows):
        cx = x0 + (i + 0.5) * slot_w
        bw = min(22, int(slot_w * 0.18))
        vals = [
            (max(0.0, r["revenue"]), (74, 222, 128), -bw * 1.3),
            (max(0.0, r["expense"]), (248, 113, 113), 0),
            (max(0.0, r["profit"]), (56, 189, 248), bw * 1.3),
        ]
        for v, col, dx in vals:
            bh = int((v / max_val) * (y1 - y0 - 16))
            bx = int(cx + dx - bw / 2)
            draw.rectangle([bx, y1 - bh, bx + bw, y1], fill=col)

        cy_cust = int(y1 - (r["customers"] / max_cust) * (y1 - y0 - 28) - 10)
        cust_pts.append((int(cx), cy_cust))
        day_lbl = f"N{r['day']}{'*' if r.get('live') else ''}"
        draw.text((int(cx), y1 + 16), day_lbl, fill=(241, 245, 249), font=f_sm, anchor="mm")

    if len(cust_pts) >= 2:
        draw.line(cust_pts, fill=(250, 204, 21), width=3)
    for (px, py), r in zip(cust_pts, rows):
        draw.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(250, 204, 21), outline=(15, 23, 42), width=2)
        draw.text((px, py - 15), f"{r['customers']}k", fill=(250, 204, 21), font=f_sm, anchor="mm")

    os.makedirs(os.path.dirname(CHART_PATH), exist_ok=True)
    img.save(CHART_PATH)


class ComputerUI(Entity):
    TABS = [
        ("overview",   "Tổng quan"),
        ("restock",    "Đặt hàng"),
        ("inventory",  "Kho hàng"),
        ("pricing",    "Quản lý giá"),
        ("staff",      "Nhân viên"),
        ("upgrades",   "Nâng cấp"),
        ("economy",    "Thị trường"),
        ("quests",     "Nhiệm vụ"),
        ("stats",      "Thống kê"),
    ]

    def __init__(self, state: GameState, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-5)
        self.state = state
        self.cb = callbacks
        self.active_tab = "overview"
        self.dynamic_items: list[Entity] = []
        self.tab_buttons: dict[str, Entity] = {}
        self.order_boxes: dict[str, int] = {"Basic": 1, "Elemental": 1, "Dragon": 1}

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 205), z=1, unlit=True)
        self.window = make_panel(self, size=(1.46, 0.86), pos=(0, 0), radius=0.03, bg=C_BG_DEEP, z=0)

        Entity(parent=self, model="quad", position=(0, 0.375, -0.01), scale=(1.44, 0.002, 1), color=C_BORDER, unlit=True)
        Text(parent=self, text="HỆ THỐNG QUẢN LÝ CỬA HÀNG TCG", position=(-0.69, 0.405, -0.02), scale=1.05, color=C_GOLD)
        self.header_stats = Text(parent=self, text="", position=(0.45, 0.405, -0.02), origin=(0.5, 0), scale=0.88, color=C_GREEN)

        make_button(
            self,
            text="Đóng [Tab]",
            size=(0.15, 0.044),
            pos=(0.635, 0.402),
            bg=C_RED_DARK,
            text_color=C_TEXT,
            text_scale=0.76,
            on_click=self.close,
            z=-0.03,
        )

        make_panel(self, size=(0.27, 0.77), pos=(-0.575, -0.025), radius=0.04, bg=C_PANEL, shadow=False, z=-0.005)
        for i, (tab_id, tab_name) in enumerate(self.TABS):
            btn = make_button(
                self,
                text=tab_name,
                size=(0.24, 0.060),
                pos=(-0.575, 0.308 - i * 0.080),
                bg=C_CARD,
                text_color=C_TEXT,
                text_scale=0.76,
                radius=0.14,
                on_click=Func(self.select_tab, tab_id),
                z=-0.03,
            )
            self.tab_buttons[tab_id] = btn

        make_panel(self, size=(1.12, 0.77), pos=(0.145, -0.025), radius=0.03, bg=C_BG, shadow=False, z=-0.005)

    def open(self, tab: str = "overview"):
        self.active_tab = tab
        self.cb["play_sfx"]("ui_click")
        try:
            self.state.quests.on_pc_opened()
        except Exception:
            pass
        self.refresh()
        self.enabled = True
        self.cb["set_player_active"](False)

    def close(self):
        self.cb["play_sfx"]("ui_click")
        self.enabled = False
        self.cb["set_player_active"](True)

    def select_tab(self, tab_id: str):
        self.active_tab = tab_id
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def _clear_dynamic(self):
        for item in self.dynamic_items:
            destroy(item)
        self.dynamic_items.clear()

    def _add(self, ent: Entity):
        self.dynamic_items.append(ent)
        return ent

    def refresh(self):
        self._clear_dynamic()
        self.header_stats.text = (
            f"${self.state.money:.2f}   |   Cấp {self.state.level} "
            f"({self.state.xp}/{self.state.xp_to_next} XP)   |   Ngày {self.state.day}"
        )
        for tid, btn in self.tab_buttons.items():
            btn.color = C_BLUE if tid == self.active_tab else C_CARD

        builders = {
            "overview":  self._build_overview,
            "restock":   self._build_restock,
            "inventory": self._build_inventory,
            "pricing":   self._build_pricing,
            "staff":     self._build_staff,
            "upgrades":  self._build_upgrades,
            "economy":   self._build_economy,
            "quests":    self._build_quests,
            "stats":     self._build_stats,
        }
        builders.get(self.active_tab, self._build_overview)()

    def _build_overview(self):
        self._add(Text(parent=self, text="TỔNG QUAN HOẠT ĐỘNG HÔM NAY", position=(-0.38, 0.31, -0.03), scale=0.95, color=C_GOLD))

        total_rev = self.state.daily_pack_rev + self.state.daily_single_rev + self.state.daily_table_rev
        net = total_rev - self.state.daily_expense
        shelves = self.cb["get_shelves"]()
        total_shelf_stock = sum(s.stock for s in shelves)
        total_shelf_cap = sum(getattr(s, "capacity", 8) for s in shelves)
        wh_total = sum(self.state.inventory.warehouse_inventory.values())
        owned_packs = sum(self.state.owned_packs.values())

        kpis = [
            ("Số dư hiện tại", f"${self.state.money:.2f}", C_GREEN),
            ("Doanh thu hôm nay", f"+${total_rev:.2f}", C_CYAN),
            ("Lợi nhuận tạm tính", f"{'+' if net >= 0 else ''}${net:.2f}", C_GREEN if net >= 0 else C_RED),
            ("Khách đã phục vụ", f"{self.state.daily_customers_served} khách", C_GOLD),
            ("Kệ & Kho kinh doanh", f"Kệ {total_shelf_stock}/{total_shelf_cap} | Kho {wh_total}", C_TEXT),
            ("Túi pack cá nhân", f"{owned_packs} gói | {len(self.state.album)} thẻ", C_GOLD),
        ]
        for i, (lbl, val, col) in enumerate(kpis):
            col_i = i % 3
            row_i = i // 3
            cx = -0.21 + col_i * 0.355
            cy = 0.17 - row_i * 0.165
            card = self._add(make_panel(self, size=(0.33, 0.135), pos=(cx, cy), radius=0.08, bg=C_CARD, shadow=False, z=-0.02))
            self._add(Text(parent=card, text=lbl, position=(-0.145, 0.038, -0.02), scale=0.72, color=C_MUTED))
            self._add(Text(parent=card, text=val, position=(-0.145, -0.015, -0.02), scale=0.96, color=col))

        eco = self.state.economy
        event_text = eco.event_summary if eco.event_summary else f"Hệ [{self.state.hot_element.upper()}] tăng giá +35%!"
        rep_text = f"Danh tiếng: {self.state.reputation.tier_label} ({self.state.reputation.reputation:.0f}/100)"

        trend = self._add(make_panel(self, size=(1.04, 0.14), pos=(0.145, -0.14), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
        self._add(Text(parent=trend, text=f"THỊ TRƯỜNG: {event_text}", position=(-0.49, 0.030, -0.02), scale=0.82, color=C_GOLD))
        self._add(Text(parent=trend, text=rep_text, position=(-0.49, -0.015, -0.02), scale=0.76, color=C_CYAN))

        self._add(make_button(self, text="Đặt hàng >>",   size=(0.22, 0.056), pos=(-0.30, -0.30), bg=C_BLUE,       on_click=Func(self.select_tab, "restock"),  z=-0.03))
        self._add(make_button(self, text="Kho hàng >>",   size=(0.22, 0.056), pos=(-0.06, -0.30), bg=C_AMBER,      on_click=Func(self.select_tab, "inventory"), z=-0.03, text_color=color.rgb32(15, 23, 42)))
        self._add(make_button(self, text="Nhân viên >>",  size=(0.22, 0.056), pos=( 0.18, -0.30), bg=C_GREEN_DARK, on_click=Func(self.select_tab, "staff"),    z=-0.03))
        self._add(make_button(self, text="Thống kê >>",   size=(0.22, 0.056), pos=( 0.42, -0.30), bg=C_CARD,       on_click=Func(self.select_tab, "stats"),    z=-0.03))

    def _build_restock(self):
        self._add(Text(parent=self, text="ĐẶT HÀNG NHÀ CUNG CẤP & MUA PACK CÁ NHÂN", position=(-0.38, 0.31, -0.03), scale=0.92, color=C_GOLD))
        inv = self.state.inventory
        cur_clock = self.cb.get("get_shop_clock") and self.cb["get_shop_clock"]() or 8.0

        for i, (tier, cfg) in enumerate(PACK_TIERS.items()):
            cy = 0.175 - i * 0.165
            unlocked = self.state.level >= cfg["unlock_level"]
            boxes = self.order_boxes.get(tier, 1)
            packs = boxes * 4
            order_total = boxes * cfg["box_cost"]
            owned = self.state.owned_packs.get(tier, 0)
            wh_qty = inv.get_total_stock(tier)

            row = self._add(make_panel(self, size=(1.05, 0.145), pos=(0.145, cy), radius=0.05, bg=C_CARD, shadow=False, z=-0.02))
            self._add(Entity(
                parent=row,
                model="quad",
                position=(-0.455, 0, -0.02),
                scale=(0.082, 0.118, 1),
                texture=f"assets/textures/pack_{tier.lower()}.png",
                color=color.white if unlocked else color.dark_gray,
                unlit=True,
            ))
            self._add(Text(parent=row, text=cfg["name"], position=(-0.39, 0.042, -0.02), scale=0.80, color=C_TEXT if unlocked else C_MUTED))
            self._add(Text(
                parent=row,
                text=f"Giá thùng (4 gói): ${cfg['box_cost']:.0f}  |  Giao: ~2.0h  |  Kho: {wh_qty}  |  Túi: {owned}",
                position=(-0.39, 0.002, -0.02),
                scale=0.66,
                color=C_CYAN if unlocked else C_MUTED,
            ))
            status_str = f"Đặt {boxes} thùng ({packs} gói) — Tổng: ${order_total:.0f}" if unlocked else f"Mở khóa ở Cấp {cfg['unlock_level']}"
            self._add(Text(parent=row, text=status_str, position=(-0.39, -0.038, -0.02), scale=0.68, color=C_GREEN if unlocked else C_RED))

            self._add(make_button(self, text="-", size=(0.05, 0.044), pos=(0.22, cy + 0.032), bg=C_PANEL, text_scale=0.76, on_click=Func(self._adjust_order_boxes, tier, -1), z=-0.04))
            self._add(make_button(self, text="+", size=(0.05, 0.044), pos=(0.28, cy + 0.032), bg=C_PANEL, text_scale=0.76, on_click=Func(self._adjust_order_boxes, tier, 1), z=-0.04))
            self._add(make_button(
                self,
                text=f"Đặt giao (${order_total:.0f})",
                size=(0.20, 0.044),
                pos=(0.42, cy + 0.032),
                bg=C_GREEN_DARK if unlocked else C_PANEL,
                text_scale=0.68,
                on_click=Func(self.place_delivery_order, tier),
                z=-0.04,
            ))
            self._add(make_button(
                self,
                text=f"Mua lẻ (${cfg['single_buy']:.0f})",
                size=(0.15, 0.042),
                pos=(0.28, cy - 0.030),
                bg=C_BLUE if unlocked else C_PANEL,
                text_scale=0.66,
                on_click=Func(self.buy_personal_pack, tier),
                z=-0.04,
            ))
            self._add(make_button(
                self,
                text=f"Xé ({owned})",
                size=(0.14, 0.042),
                pos=(0.45, cy - 0.030),
                bg=C_AMBER if owned > 0 else C_PANEL,
                text_color=color.rgb32(15, 23, 42) if owned > 0 else C_MUTED,
                text_scale=0.66,
                on_click=Func(self.rip_owned_pack, tier),
                z=-0.04,
            ))

        # Thanh theo dõi tiến độ các đơn hàng đang vận chuyển
        track = self._add(make_panel(self, size=(1.05, 0.13), pos=(0.145, -0.315), radius=0.05, bg=C_PANEL, shadow=False, z=-0.02))
        if inv.active_orders:
            lines = []
            for o in inv.active_orders[:2]:
                items_txt = ", ".join(f"{t}×{q}" for t, q in o.items)
                eta = o.eta_hours(cur_clock, self.state.day)
                st_lbl = "Đã giao tại kho" if o.status == "delivered" else (f"Đang giao (~{eta:.1f}h)" if eta > 0 else "Sắp tới")
                lines.append(f"• {o.order_id} ({items_txt}) — {st_lbl}")
            txt = "ĐƠN HÀNG ĐANG THEO DÕI:\n" + "\n".join(lines)
        else:
            txt = "CHƯA CÓ ĐƠN HÀNG ĐANG GIAO\nĐặt hàng thùng lớn để nhận tại khu giao hàng góc sau cửa hàng!"
        self._add(Text(parent=track, text=txt, position=(-0.49, 0.025, -0.02), scale=0.68, color=C_GOLD if inv.active_orders else C_MUTED))

    def _build_inventory(self):
        self._add(Text(parent=self, text="KHO HÀNG KINH DOANH & KỆ TRƯNG BÀY", position=(-0.38, 0.31, -0.03), scale=0.92, color=C_GOLD))
        inv = self.state.inventory
        shelves = self.cb["get_shelves"]()
        delivery_mgr = self.cb.get("get_delivery_manager") and self.cb["get_delivery_manager"]()
        boxes = delivery_mgr.active_boxes if delivery_mgr else []

        # Tổng quan tồn kho theo 3 loại pack
        for i, (tier, cfg) in enumerate(PACK_TIERS.items()):
            wh = inv.get_total_stock(tier)
            on_shelves = sum(s.stock for s in shelves if s.tier == tier)
            in_transit = sum(q for o in inv.active_orders if not o.spawned_boxes for t, q in o.items if t == tier)
            in_boxes = sum(b.quantity for b in boxes if not b.is_empty() and not b.is_opened and b.tier == tier)
            card = self._add(make_panel(self, size=(0.33, 0.135), pos=(-0.21 + i * 0.355, 0.185), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
            self._add(Text(parent=card, text=f"{tier} Pack", position=(-0.145, 0.042, -0.02), scale=0.80, color=C_GOLD))
            self._add(Text(
                parent=card,
                text=f"Kho: {wh}  |  Kệ: {on_shelves}\nGiao: {in_transit}  |  Thùng: {in_boxes}",
                position=(-0.145, -0.015, -0.02),
                scale=0.66,
                color=C_RED if (wh + on_shelves) <= 2 else C_TEXT,
            ))

        # Danh sách kệ (tối đa 4 kệ hiển thị gọn)
        for i, shelf in enumerate(shelves[:3]):
            cy = 0.02 - i * 0.115
            cap = getattr(shelf, "capacity", 8)
            row = self._add(make_panel(self, size=(1.04, 0.10), pos=(0.145, cy), radius=0.06, bg=C_CARD, shadow=False, z=-0.02))
            cfg = PACK_TIERS[shelf.tier]
            self._add(Text(parent=row, text=f"Kệ #{i + 1}: {cfg['name']} — Tồn {shelf.stock}/{cap} (${shelf.price:.1f})", position=(-0.48, 0.008, -0.02), scale=0.74, color=C_GREEN if shelf.stock > 0 else C_RED))
            self._add(make_button(self, text="Từ kho -> Kệ", size=(0.20, 0.048), pos=(0.34, cy), bg=C_GREEN_DARK, text_scale=0.66, on_click=Func(self._transfer_wh_to_shelf, shelf), z=-0.04))
            self._add(make_button(self, text="Đổi loại", size=(0.14, 0.048), pos=(0.53, cy), bg=C_BLUE, text_scale=0.66, on_click=Func(self._shelf_cycle, shelf), z=-0.04))

        warnings = inv.get_low_stock_warnings(threshold=3)
        warn_txt = ("CẢNH BÁO TỒN KHO: " + " | ".join(warnings)) if warnings else "Tồn kho ổn định."
        w_panel = self._add(make_panel(self, size=(1.04, 0.075), pos=(0.145, -0.335), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
        self._add(Text(parent=w_panel, text=warn_txt, position=(-0.48, 0, -0.02), scale=0.68, color=C_AMBER if warnings else C_GREEN))

    def _build_pricing(self):
        self._add(Text(parent=self, text="QUẢN LÝ GIÁ BÁN SẢN PHẨM", position=(-0.38, 0.31, -0.03), scale=0.95, color=C_GOLD))
        shelves = self.cb["get_shelves"]()

        for i, shelf in enumerate(shelves[:3]):
            cy = 0.175 - i * 0.155
            mkt = PACK_TIERS[shelf.tier]["market_price"]
            ratio = shelf.price / max(0.1, mkt)
            status_txt, status_col = (
                ("Quá đắt (Khách sẽ bỏ đi!)", C_RED)
                if ratio > 1.45
                else (("Hơi cao", C_AMBER) if ratio > 1.15 else ("Hợp lý", C_GREEN))
            )
            row = self._add(make_panel(self, size=(1.04, 0.13), pos=(0.145, cy), radius=0.06, bg=C_CARD, shadow=False, z=-0.02))
            self._add(Text(parent=row, text=f"Kệ #{i + 1} ({shelf.tier} Pack) — Hiện bán: ${shelf.price:.1f}  (TT: ${mkt:.1f})", position=(-0.48, 0.026, -0.02), scale=0.80, color=C_TEXT))
            self._add(Text(parent=row, text=f"Đánh giá khách hàng: {status_txt}", position=(-0.48, -0.022, -0.02), scale=0.70, color=status_col))
            self._add(make_button(self, text="-$0.5", size=(0.10, 0.050), pos=(0.24, cy), bg=C_RED_DARK, text_scale=0.72, on_click=Func(self._change_shelf_price, shelf, -0.5), z=-0.04))
            self._add(make_button(self, text="+$0.5", size=(0.10, 0.050), pos=(0.355, cy), bg=C_GREEN_DARK, text_scale=0.72, on_click=Func(self._change_shelf_price, shelf, 0.5), z=-0.04))
            self._add(make_button(self, text="Giá TT", size=(0.12, 0.050), pos=(0.48, cy), bg=C_BLUE, text_scale=0.70, on_click=Func(self._reset_shelf_price, shelf), z=-0.04))

        disp = self.cb["get_display"]()
        d_panel = self._add(make_panel(self, size=(1.04, 0.14), pos=(0.145, -0.295), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
        if disp.listed_card:
            mkt = disp.listed_card.get_market_price(self.state.hot_element)
            self._add(Text(parent=d_panel, text=f"Tủ thẻ hiếm: {disp.listed_card.name} — Giá bán: ${disp.asking_price:.1f} (TT: ${mkt:.1f})", position=(-0.48, 0.022, -0.02), scale=0.76, color=C_GOLD))
            self._add(make_button(self, text="-$2", size=(0.09, 0.048), pos=(0.35, -0.295), bg=C_RED_DARK, text_scale=0.70, on_click=Func(self._change_disp_price, -2.0), z=-0.04))
            self._add(make_button(self, text="+$2", size=(0.09, 0.048), pos=(0.46, -0.295), bg=C_GREEN_DARK, text_scale=0.70, on_click=Func(self._change_disp_price, 2.0), z=-0.04))
        else:
            self._add(Text(parent=d_panel, text="Chưa có thẻ lẻ trên tủ trưng bày.", position=(-0.48, 0, -0.02), scale=0.76, color=C_MUTED))

    def _build_staff(self):
        mgr = self.state.employees
        self._add(Text(parent=self, text=f"QUẢN LÝ NHÂN VIÊN ({len(mgr.employees)}/{mgr.MAX_EMPLOYEES}) — Tổng lương: ${mgr.total_daily_cost:.0f}/ngày", position=(-0.38, 0.31, -0.03), scale=0.88, color=C_GOLD))

        # 3 nút tuyển dụng vai trò thật
        roles = [EmployeeRole.CASHIER, EmployeeRole.STOCKER, EmployeeRole.WAREHOUSE]
        for i, role in enumerate(roles):
            rx = -0.21 + i * 0.355
            fee = ROLE_HIRE_COST[role]
            sal = ROLE_BASE_SALARY[role]
            card = self._add(make_panel(self, size=(0.33, 0.16), pos=(rx, 0.18), radius=0.06, bg=C_CARD, shadow=False, z=-0.02))
            self._add(Text(parent=card, text=f"{role.value} (Phí ${fee:.0f})", position=(-0.145, 0.048, -0.02), scale=0.74, color=C_CYAN))
            self._add(Text(parent=card, text=f"Lương: ${sal:.0f}/ngày\n{ROLE_DESCRIPTIONS[role][:32]}", position=(-0.145, 0.004, -0.02), scale=0.58, color=C_MUTED))
            self._add(make_button(self, text=f"Tuyển {role.value}", size=(0.28, 0.044), pos=(rx, 0.125), bg=C_GREEN_DARK, text_scale=0.66, on_click=Func(self._hire_role, role), z=-0.04))

        # Danh sách nhân viên đang làm việc
        if not mgr.employees:
            empty = self._add(make_panel(self, size=(1.04, 0.22), pos=(0.145, -0.10), radius=0.05, bg=C_PANEL, shadow=False, z=-0.02))
            self._add(Text(parent=empty, text="Chưa có nhân viên nào. Tuyển Cashier để tự động thu ngân hoặc Stocker/Warehouse để phụ kho!", position=(0, 0, -0.02), origin=(0, 0), scale=0.72, color=C_MUTED))
        else:
            for i, emp in enumerate(mgr.employees[:4]):
                ey = 0.01 - i * 0.095
                row = self._add(make_panel(self, size=(1.04, 0.082), pos=(0.145, ey), radius=0.08, bg=C_PANEL, shadow=False, z=-0.02))
                self._add(Text(
                    parent=row,
                    text=f"[{emp.employee_id}] {emp.name} — {emp.role.value} (Skill {emp.skill_level}) | Lương ${emp.salary:.0f}/ngày",
                    position=(-0.49, 0.016, -0.02),
                    scale=0.68,
                    color=C_TEXT,
                ))
                self._add(Text(
                    parent=row,
                    text=f"Nhiệm vụ: {emp.current_task.name} | Tốc độ: {emp.work_speed:.2f}x | Thể lực: {emp.energy:.0f}% | Xong hôm nay: {emp.tasks_done_today}",
                    position=(-0.49, -0.018, -0.02),
                    scale=0.62,
                    color=C_CYAN,
                ))
                self._add(make_button(self, text="Sa thải", size=(0.13, 0.044), pos=(0.56, ey), bg=C_RED_DARK, text_scale=0.66, on_click=Func(self._fire_employee, emp.employee_id), z=-0.04))

    def _build_upgrades(self):
        self._add(Text(parent=self, text="NÂNG CẤP CƠ SỞ VẬT CHẤT", position=(-0.38, 0.31, -0.03), scale=0.95, color=C_GOLD))

        has_t2 = self.state.tables_unlocked >= 2
        c1 = self._add(make_panel(self, size=(1.04, 0.22), pos=(0.145, 0.14), radius=0.05, bg=C_CARD, shadow=False, z=-0.02))
        self._add(Text(parent=c1, text="Mở rộng Bàn Đấu Bài #2", position=(-0.48, 0.055, -0.02), scale=0.92, color=C_TEXT))
        self._add(Text(parent=c1, text="Tăng gấp đôi sức chứa người chơi bài TCG (+$10 mỗi trận đấu 90 giây & +15 XP).", position=(-0.48, -0.005, -0.02), scale=0.72, color=C_MUTED))
        self._add(make_button(
            self,
            text="Đã lắp đặt (2/2 Bàn)" if has_t2 else "Mua Bàn Đấu #2 ($220)",
            size=(0.30, 0.058),
            pos=(0.45, 0.14),
            bg=C_PANEL if has_t2 else C_GREEN_DARK,
            text_color=C_MUTED if has_t2 else C_TEXT,
            text_scale=0.74,
            on_click=self.buy_table_2,
            z=-0.04,
        ))

        c2 = self._add(make_panel(self, size=(1.04, 0.24), pos=(0.145, -0.14), radius=0.05, bg=C_PANEL, shadow=False, z=-0.02))
        self._add(Text(parent=c2, text="Lộ trình Mở khóa & Chế độ Xây dựng [M]", position=(-0.48, 0.072, -0.02), scale=0.88, color=C_GOLD))
        self._add(Text(
            parent=c2,
            text=(
                f"• Cấp 1: Kệ Basic Pack & Tủ Thẻ Hiếm — {'ĐÃ MỞ' if self.state.level >= 1 else 'CHƯA MỞ'}\n"
                f"• Cấp 2: Mở khóa Gói Nguyên Tố (Elemental) — {'ĐÃ MỞ' if self.state.level >= 2 else 'CHƯA MỞ'}\n"
                f"• Cấp 3: Mở khóa Gói Long Vương (Dragon) — {'ĐÃ MỞ' if self.state.level >= 3 else 'CHƯA MỞ'}\n"
                "• Nhấn [M] ngoài cửa hàng để mở Build Mode mua thêm Kệ, Bàn Đấu, Tủ Kính hoặc Quầy Thu Ngân!"
            ),
            position=(-0.48, -0.028, -0.02),
            scale=0.68,
            color=C_TEXT,
        ))

    def _build_stats(self):
        self._add(Text(parent=self, text="THỐNG KÊ DOANH THU, DANH TIẾNG & LỊCH SỬ", position=(-0.38, 0.31, -0.03), scale=0.92, color=C_GOLD))
        _render_stats_chart(self.state)
        tex = load_texture(CHART_PATH)
        if tex is not None:
            try:
                tex.reload()
            except Exception:
                pass
        self._add(Entity(parent=self, model="quad", position=(0.145, -0.005, -0.02), scale=(1.02, 0.49, 1), texture=tex or CHART_PATH, color=color.white, unlit=True))
        rep = self.state.reputation
        self._add(Text(
            parent=self,
            text=(
                f"Tổng khách: {self.state.total_customers_served}  |  "
                f"Gói đã xé: {self.state.total_packs_opened}  |  "
                f"Danh tiếng: {rep.reputation:.0f}/100 ({rep.tier_label})  |  "
                f"Album: ${self.state.get_album_value():.2f}"
            ),
            position=(0.145, -0.32, -0.03),
            origin=(0, 0),
            scale=0.72,
            color=C_CYAN,
        ))

    def _build_economy(self):
        self._add(Text(parent=self, text="THỊ TRƯỜNG & GIÁ THẺ BÀI", position=(-0.38, 0.31, -0.03), scale=0.95, color=C_GOLD))
        eco = self.state.economy

        if eco.event_summary:
            evt_panel = self._add(make_panel(self, size=(1.04, 0.075), pos=(0.145, 0.27), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
            self._add(Text(parent=evt_panel, text=eco.event_summary, position=(-0.49, 0, -0.02), scale=0.84, color=C_AMBER))
        else:
            info = self._add(make_panel(self, size=(1.04, 0.075), pos=(0.145, 0.27), radius=0.06, bg=C_PANEL, shadow=False, z=-0.02))
            self._add(Text(parent=info, text=f"Không có sự kiện đặc biệt. Hệ hot hôm nay: {self.state.hot_element}", position=(-0.49, 0, -0.02), scale=0.80, color=C_MUTED))

        self._add(Text(parent=self, text="TOP 5 THẺ ĐANG TĂNG GIÁ MẠNH NHẤT:", position=(-0.38, 0.185, -0.03), scale=0.78, color=C_CYAN))
        trending = eco.get_trending_cards(top_n=5)
        for i, (card_name, pct, trend_arrow) in enumerate(trending):
            mc = eco.market_prices.get(card_name)
            cy = 0.145 - i * 0.062
            row = self._add(make_panel(self, size=(1.04, 0.054), pos=(0.145, cy), radius=0.08, bg=C_CARD, shadow=False, z=-0.02))
            trend_col = C_GREEN if pct > 0 else (C_RED if pct < -0.01 else C_MUTED)
            pct_txt = f"{'+' if pct >= 0 else ''}{pct*100:.1f}%"
            price_txt = f"${mc.current_price:.2f}" if mc else "-"
            self._add(Text(parent=row, text=f"{trend_arrow} {card_name}", position=(-0.48, 0, -0.02), scale=0.72, color=C_TEXT))
            self._add(Text(parent=row, text=pct_txt,  position=(0.30, 0, -0.02), origin=(0.5, 0), scale=0.76, color=trend_col))
            self._add(Text(parent=row, text=price_txt, position=(0.47, 0, -0.02), origin=(0.5, 0), scale=0.76, color=C_GOLD))

        self._add(Text(parent=self, text="GIÁ THỊ TRƯỜNG GÓI BÀI THAM KHẢO:", position=(-0.38, -0.206, -0.03), scale=0.76, color=C_CYAN))
        for i, tier in enumerate(PACK_TIERS):
            fair = eco.get_pack_fair_price(tier)
            row = self._add(make_panel(self, size=(0.32, 0.055), pos=(-0.22 + i * 0.355, -0.265), radius=0.08, bg=C_PANEL, shadow=False, z=-0.02))
            self._add(Text(parent=row, text=tier, position=(0, 0.012, -0.02), origin=(0, 0), scale=0.72, color=C_TEXT))
            self._add(Text(parent=row, text=f"${fair:.1f}", position=(0, -0.016, -0.02), origin=(0, 0), scale=0.80, color=C_GREEN))

    def _build_quests(self):
        from systems.quest_system import QuestStatus
        self._add(Text(parent=self, text="NHIỆM VỤ & THÀNH TỰU", position=(-0.38, 0.31, -0.03), scale=0.95, color=C_GOLD))
        qs = self.state.quests

        tut_incomplete = [q for q in qs.tutorial_quests if q.status != QuestStatus.CLAIMED]
        if tut_incomplete:
            self._add(Text(parent=self, text="HƯỚNG DẪN:", position=(-0.38, 0.248, -0.03), scale=0.76, color=C_AMBER))
            for i, q in enumerate(tut_incomplete[:2]):
                self._quest_row(q, -0.10 + i * 0.52, 0.19, wide=False)

        self._add(Text(parent=self, text="NHIỆM VỤ NGÀY:", position=(-0.38, 0.11, -0.03), scale=0.76, color=C_CYAN))
        for i, q in enumerate(qs.daily_quests[:3]):
            self._quest_row(q, 0.145, 0.055 - i * 0.100, wide=True)

        self._add(Text(parent=self, text="THÀNH TỰU:", position=(-0.38, -0.25, -0.03), scale=0.76, color=C_GOLD))
        ach_active = [a for a in qs.achievements if a.status != QuestStatus.CLAIMED][:2]
        for i, q in enumerate(ach_active):
            self._quest_row(q, -0.10 + i * 0.52, -0.32, wide=False, compact=True)

    def _quest_row(self, quest, x: float, y: float, wide: bool = True, compact: bool = False):
        from systems.quest_system import QuestStatus
        w = 1.04 if wide else 0.50
        h = 0.085 if not compact else 0.075
        status_col = {
            QuestStatus.ACTIVE: C_TEXT,
            QuestStatus.COMPLETED: C_GREEN,
            QuestStatus.CLAIMED: C_MUTED,
        }.get(quest.status, C_TEXT)

        row = self._add(make_panel(self, size=(w, h), pos=(x, y), radius=0.08, bg=C_CARD, shadow=False, z=-0.02))
        self._add(Text(parent=row, text=quest.name, position=(-w * 0.45, 0.020, -0.02), scale=0.72, color=status_col))
        self._add(Text(
            parent=row,
            text=quest.description if not compact else f"${quest.reward_money:.0f} +{quest.reward_xp}XP",
            position=(-w * 0.45, -0.016, -0.02),
            scale=0.60,
            color=C_MUTED,
        ))
        prog_txt = f"{quest.current_value:.0f}/{quest.target_value:.0f}"
        self._add(Text(parent=row, text=prog_txt, position=(w * 0.25, 0, -0.02), origin=(0.5, 0), scale=0.68, color=C_CYAN))

        if quest.status == QuestStatus.COMPLETED:
            self._add(make_button(self, text="Nhận!", size=(0.11, 0.048), pos=(x + w / 2 - 0.070, y), bg=C_GREEN_DARK, text_scale=0.68, on_click=Func(self._claim_quest, quest.quest_id), z=-0.04))

    # ─── Actions ─────────────────────────────────────────────────────────────
    def _claim_quest(self, quest_id: str):
        ok, money, xp = self.state.quests.try_claim(quest_id)
        if ok:
            self.state.money = round(self.state.money + money, 2)
            self.state.add_xp(xp)
            self.cb["play_sfx"]("checkout")
            self.cb["update_hud"]()
            self.cb["notify"](f"Nhận thưởng nhiệm vụ: +${money:.0f} +{xp}XP", kind="success")
            self.refresh()

    def _adjust_order_boxes(self, tier: str, delta: int):
        self.order_boxes[tier] = max(1, min(6, self.order_boxes.get(tier, 1) + delta))
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def place_delivery_order(self, tier: str):
        cfg = PACK_TIERS[tier]
        if self.state.level < cfg["unlock_level"]:
            self.cb["notify"](f"Cần đạt Cấp {cfg['unlock_level']} để mở khóa!", kind="warn")
            return
        boxes = self.order_boxes.get(tier, 1)
        qty = boxes * 4
        cur_clock = self.cb.get("get_shop_clock") and self.cb["get_shop_clock"]() or 8.0
        ok, msg, order = self.state.inventory.create_order([(tier, qty)], cur_clock, self.state.day, self.state.money)
        if not ok or order is None:
            self.cb["notify"](msg, kind="warn")
            return
        self.state.money = round(self.state.money - order.total_cost, 2)
        self.state.daily_expense = round(self.state.daily_expense + order.total_cost, 2)
        try:
            self.state.quests.on_first_restock()
        except Exception:
            pass
        self.cb["play_sfx"]("checkout")
        self.cb["update_hud"]()
        self.cb["notify"](f"Đã đặt {order.order_id}: {qty} gói {tier} (-${order.total_cost:.0f}). Giao sau ~2h!", kind="success")
        self.refresh()

    def buy_personal_pack(self, tier: str):
        cfg = PACK_TIERS[tier]
        if self.state.level < cfg["unlock_level"]:
            self.cb["notify"](f"Cần đạt Cấp {cfg['unlock_level']} để mở khóa!", kind="warn")
            return
        cost = cfg["single_buy"]
        if self.state.money < cost:
            self.cb["notify"]("Không đủ tiền mặt!", kind="warn")
            return
        self.state.money = round(self.state.money - cost, 2)
        self.state.daily_expense = round(self.state.daily_expense + cost, 2)
        self.state.owned_packs[tier] = self.state.owned_packs.get(tier, 0) + 1
        self.cb["play_sfx"]("checkout")
        self.cb["update_hud"]()
        self.cb["notify"](f"Đã mua 1 {cfg['short_name']} về túi (-${cost:.0f})", kind="success")
        self.refresh()

    def rip_owned_pack(self, tier: str):
        if self.state.owned_packs.get(tier, 0) <= 0:
            self.cb["notify"]("Bạn chưa có gói này trong túi!")
            return
        self.enabled = False
        self.cb["open_pack_ui"](tier, True)

    def _transfer_wh_to_shelf(self, shelf):
        moved = self.state.inventory.transfer_warehouse_to_shelf(shelf, max_qty=4)
        if moved > 0:
            self.cb["play_sfx"]("ui_click")
            self.cb["update_hud"]()
            self.cb["notify"](f"Đã chuyển {moved} gói {shelf.tier} từ kho lên kệ", kind="success")
        else:
            self.cb["notify"](f"Kho không có {shelf.tier} hoặc kệ đã đầy!", kind="warn")
        self.refresh()

    def _shelf_cycle(self, shelf):
        shelf.cycle_tier()
        self.refresh()

    def _change_shelf_price(self, shelf, delta: float):
        shelf.change_price(delta)
        self.refresh()

    def _reset_shelf_price(self, shelf):
        shelf.price = PACK_TIERS[shelf.tier]["market_price"]
        shelf.refresh_visuals()
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def _change_disp_price(self, delta: float):
        self.cb["get_display"]().change_price(delta)
        self.refresh()

    def _hire_role(self, role: EmployeeRole):
        fee = ROLE_HIRE_COST[role]
        ok, msg, emp = self.state.employees.hire(role, money_available=self.state.money, hire_fee=fee)
        if not ok or emp is None:
            self.cb["notify"](msg, kind="warn")
            return
        self.state.money = round(self.state.money - fee, 2)
        self.state.daily_expense = round(self.state.daily_expense + fee, 2)
        self.state.has_cashier = self.state.employees.has_cashier
        if self.cb.get("sync_employee_avatars"):
            self.cb["sync_employee_avatars"]()
        self.cb["play_sfx"]("checkout")
        self.cb["update_hud"]()
        self.cb["notify"](f"{msg} (-${fee:.0f} phí tuyển dụng)", kind="success")
        self.refresh()

    def _fire_employee(self, emp_id: str):
        ok, msg = self.state.employees.fire(emp_id)
        if ok:
            self.state.has_cashier = self.state.employees.has_cashier
            if self.cb.get("sync_employee_avatars"):
                self.cb["sync_employee_avatars"]()
            self.cb["play_sfx"]("ui_click")
            self.cb["notify"](msg)
        self.refresh()

    def buy_table_2(self):
        if self.state.tables_unlocked >= 2:
            return
        if self.state.money < 220:
            self.cb["notify"]("Cần $220 để mua Bàn Đấu Bài #2!", kind="warn")
            return
        self.state.money = round(self.state.money - 220, 2)
        self.state.daily_expense = round(self.state.daily_expense + 220, 2)
        self.state.tables_unlocked = 2
        self.cb["sync_upgrades"]()
        self.cb["play_sfx"]("checkout")
        self.cb["update_hud"]()
        self.cb["notify"]("Đã lắp đặt Bàn Đấu Bài #2!", kind="success")
        self.refresh()
