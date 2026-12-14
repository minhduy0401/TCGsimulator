"""
Studio Xé Gói Thẻ Bài TCG V4.1.
Quản lý session_id và toàn bộ callback invoke(), hủy animation cũ khi đóng, chống spam Space/Skip.
"""
import math
import random
from ursina import Button, Entity, Func, Quad, Text, camera, color, curve, destroy, invoke, time

from systems.game_data import Card, GameState, PACK_TIERS, RARITY_META
from ui.theme import (
    C_AMBER,
    C_BLUE,
    C_CARD,
    C_CYAN,
    C_GOLD,
    C_GREEN,
    C_GREEN_DARK,
    C_TEXT,
    make_button,
    make_panel,
)


class PackOpeningUI(Entity):
    def __init__(self, state: GameState, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-5)
        self.state = state
        self.cb = callbacks
        self.current_tier = "Basic"
        self.stage = "IDLE"  # IDLE | READY | TEARING | REVEAL
        self.session_id = 0
        self._pending_invokes: list = []
        self._opening_lock = False
        self.pulled_cards: list[Card] = []
        self.card_slots: list[Entity] = []
        self.foil_sheens: list[Entity] = []
        self.particles: list[dict] = []
        self.pack_entity: Button | None = None
        self.flash_quad: Entity | None = None
        self.total_revealed_value = 0.0

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(6, 10, 22, 232), z=1, unlit=True)
        make_panel(self, size=(1.50, 0.88), pos=(0, 0), radius=0.03, bg=color.rgba32(12, 18, 34, 235), z=0.5)

        self.header = Text(parent=self, text="", position=(0, 0.39, -0.03), scale=1.18, origin=(0, 0), color=C_GOLD)
        self.sub_info = Text(parent=self, text="", position=(0, 0.335, -0.03), scale=0.82, origin=(0, 0), color=C_CYAN)

        self.flash_quad = Entity(parent=self, model="quad", scale=(1.5, 0.9), color=color.rgba32(255, 240, 180, 0), z=-0.01, unlit=True)

        self.btn_flip_all = make_button(self, text="Lật tất cả [Space]", size=(0.24, 0.056), pos=(-0.40, -0.37), bg=C_GREEN_DARK, text_scale=0.76, on_click=self.flip_all, z=-0.04)
        self.btn_skip = make_button(self, text="Bỏ qua hiệu ứng", size=(0.22, 0.056), pos=(-0.14, -0.37), bg=C_CARD, text_scale=0.74, on_click=self.skip_animation, z=-0.04)
        self.btn_again = make_button(self, text="Mở gói tiếp", size=(0.22, 0.056), pos=(0.12, -0.37), bg=C_AMBER, text_color=color.rgb32(15, 23, 42), text_scale=0.76, on_click=self.open_another, z=-0.04)
        self.btn_close = make_button(self, text="Quay về tiệm [F]", size=(0.24, 0.056), pos=(0.39, -0.37), bg=C_BLUE, text_scale=0.76, on_click=self.close, z=-0.04)

    def _cancel_pending_invokes(self):
        for seq in self._pending_invokes:
            try:
                if seq is not None:
                    seq.kill()
            except Exception:
                pass
        self._pending_invokes.clear()

    def _schedule(self, fn, delay: float):
        sid = self.session_id

        def _guarded():
            if sid != self.session_id or not self.enabled:
                return
            fn()

        seq = invoke(_guarded, delay=delay)
        self._pending_invokes.append(seq)
        return seq

    def _clear_stage(self):
        self._cancel_pending_invokes()
        if self.pack_entity is not None:
            try:
                destroy(self.pack_entity)
            except Exception:
                pass
            self.pack_entity = None
        for e in self.card_slots:
            try:
                destroy(e)
            except Exception:
                pass
        self.card_slots.clear()
        self.foil_sheens.clear()
        for p in self.particles:
            try:
                destroy(p["ent"])
            except Exception:
                pass
        self.particles.clear()

    def open_pack(self, tier: str = "Basic", free_from_inventory: bool = False):
        if self._opening_lock:
            return
        self._opening_lock = True
        try:
            if free_from_inventory:
                if self.state.owned_packs.get(tier, 0) <= 0:
                    self.cb["notify"](f"Bạn không có sẵn gói {tier} trong túi!")
                    return
                self.state.owned_packs[tier] -= 1
            else:
                cost = PACK_TIERS[tier]["single_buy"]
                if self.state.money < cost:
                    self.cb["notify"](f"Không đủ ${cost:.0f} để mua gói {tier}!")
                    return
                self.state.money = round(self.state.money - cost, 2)
                self.state.daily_expense = round(self.state.daily_expense + cost, 2)

            self.session_id += 1
            self.current_tier = tier
            # Mở pack 1 lần duy nhất cho phiên này (thẻ và XP đã được ghi nhận an toàn vào Album)
            self.pulled_cards = self.state.open_booster_pack(tier, count=5)
            self.total_revealed_value = 0.0
            self.cb["update_hud"]()

            try:
                self.state.quests.on_pack_opened(1)
                self.state.quests.on_xp_earned(sum(RARITY_META[c.rarity]["xp"] for c in self.pulled_cards))
                self.state.quests.on_first_pack_opened()
                if any(c.rarity == "Legendary" for c in self.pulled_cards):
                    self.state.quests.on_legendary_pulled()
                self.state.quests.on_unique_cards_updated(self.state.get_unique_collected_count())
            except Exception:
                pass

            self._clear_stage()
            self.stage = "READY"
            self.header.text = f"XÉ {PACK_TIERS[tier]['name'].upper()}"
            self.sub_info.text = "Nhấp vào gói bài hoặc nhấn [Space] để xé gói!"
            self._set_reveal_buttons(False)

            self.pack_entity = Button(
                parent=self,
                model="quad",
                scale=(0.32, 0.46),
                position=(0, 0.02, -0.03),
                texture=f"assets/textures/pack_{tier.lower()}.png",
                color=color.white,
                highlight_scale=1.06,
                on_click=self.tear_pack,
            )
            Entity(
                parent=self.pack_entity,
                model="quad",
                position=(0, 0, 0.02),
                scale=(1.08, 1.06, 1),
                color=color.rgba32(*PACK_TIERS[tier]["rgb"], 140),
                unlit=True,
            )
            self.enabled = True
            self.cb["set_player_active"](False)
        finally:
            self._opening_lock = False

    def _set_reveal_buttons(self, visible: bool):
        self.btn_flip_all.enabled = visible
        self.btn_skip.enabled = visible
        self.btn_again.enabled = visible
        self.btn_close.enabled = True

    def tear_pack(self):
        if self.stage != "READY" or self.pack_entity is None:
            return
        self.stage = "TEARING"
        self.cb["play_sfx"]("pack_rip")
        self.sub_info.text = "Đang xé niêm phong gói bài..."

        self.pack_entity.animate_rotation_z(8, duration=0.06)
        self._schedule(lambda: self.pack_entity and self.pack_entity.animate_rotation_z(-8, duration=0.06), delay=0.06)
        self._schedule(
            lambda: self.pack_entity and self.pack_entity.animate_scale((0.42, 0.56), duration=0.16, curve=curve.out_expo),
            delay=0.12,
        )
        if self.flash_quad is not None:
            self.flash_quad.color = color.rgba32(255, 244, 200, 175)
            self.flash_quad.animate_color(color.rgba32(255, 244, 200, 0), duration=0.45)
        self._schedule(self._spawn_five_cards, delay=0.30)

    def _spawn_five_cards(self):
        if self.stage == "REVEAL" or self.card_slots:
            return
        if self.pack_entity is not None:
            destroy(self.pack_entity)
            self.pack_entity = None
        self.stage = "REVEAL"
        self.sub_info.text = "Click từng lá bài để lật — hoặc nhấn [Space] để lật toàn bộ!"
        self._set_reveal_buttons(True)
        self._refresh_again_btn()

        for i, card in enumerate(self.pulled_cards):
            cx = -0.54 + i * 0.27
            cy = 0.02
            slot = Button(
                parent=self,
                model="quad",
                scale=(0.23, 0.35),
                position=(0, 0.02, -0.02),
                texture="assets/textures/card_back.png",
                color=color.white,
                highlight_scale=1.05,
            )
            slot.card_data = card
            slot.revealed = False
            slot.flipping = False
            slot.aura = Entity(
                parent=slot,
                model=Quad(radius=0.08, aspect=0.72),
                position=(0, 0, 0.015),
                scale=(1.10, 1.08, 1),
                color=color.rgba32(56, 189, 248, 0),
                unlit=True,
            )
            slot.price_pill = Entity(
                parent=slot,
                model=Quad(radius=0.2, aspect=3.4),
                position=(0, -0.60, -0.01),
                scale=(0.92, 0.16, 1),
                color=color.rgba32(15, 23, 42, 235),
                unlit=True,
                enabled=False,
            )
            slot.price_txt = Text(
                parent=slot,
                text="",
                position=(0, -0.60, -0.02),
                origin=(0, 0),
                scale=3.8,
                color=C_GREEN,
                enabled=False,
            )
            slot.on_click = Func(self.flip_card, slot)
            slot.animate_position((cx, cy, -0.02), duration=0.22 + i * 0.04, curve=curve.out_cubic)
            self.card_slots.append(slot)

    def _refresh_again_btn(self):
        owned = self.state.owned_packs.get(self.current_tier, 0)
        if owned > 0:
            self.btn_again.text = f"Mở gói trong túi ({owned})"
        else:
            cost = PACK_TIERS[self.current_tier]["single_buy"]
            self.btn_again.text = f"Mua & Mở tiếp (${cost:.0f})"

    def flip_card(self, btn: Button, instant: bool = False):
        if btn is None or btn.is_empty():
            return
        if getattr(btn, "revealed", True) or getattr(btn, "flipping", False):
            return
        btn.flipping = True
        card: Card = btn.card_data
        self.cb["play_sfx"]("card_flip")

        def reveal():
            if not btn or btn.is_empty() or btn.revealed:
                return
            btn.revealed = True
            btn.flipping = False
            r, g, b = RARITY_META[card.rarity]["rgb"]
            btn.texture = card.artwork_path
            btn.aura.color = color.rgba32(r, g, b, 215)
            val = card.get_market_price(self.state.hot_element)
            self.total_revealed_value = round(self.total_revealed_value + val, 2)

            foil_tag = " [FOIL]" if card.is_foil else ""
            btn.price_pill.enabled = True
            btn.price_txt.enabled = True
            btn.price_txt.text = f"{card.rarity}{foil_tag}  ${val:.2f}"
            btn.price_txt.color = C_GOLD if card.rarity == "Legendary" else C_GREEN

            if card.is_foil:
                sheen = Entity(
                    parent=btn,
                    model="quad",
                    position=(0, 0, -0.015),
                    scale=(1.0, 1.0, 1),
                    texture="assets/textures/foil_sheen.png",
                    color=color.rgba32(255, 255, 255, 135),
                    unlit=True,
                )
                self.foil_sheens.append(sheen)

            if card.rarity in ("Epic", "Legendary"):
                self.cb["play_sfx"]("rare_pull")
                if card.rarity == "Legendary":
                    self._spawn_legendary_particles(btn.x, btn.y)

            if not instant:
                btn.animate_scale_x(0.23, duration=0.11, curve=curve.out_cubic)
            else:
                btn.scale_x = 0.23

            self.sub_info.text = f"Tổng giá trị thẻ đã lật: ${self.total_revealed_value:.2f}"
            self.cb["update_hud"]()

        if instant:
            reveal()
        else:
            btn.animate_scale_x(0.01, duration=0.09)
            self._schedule(reveal, delay=0.09)

    def _spawn_legendary_particles(self, origin_x: float, origin_y: float):
        for _ in range(18):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(0.18, 0.55)
            ent = Entity(
                parent=self,
                model="circle",
                position=(origin_x, origin_y, -0.05),
                scale=random.uniform(0.012, 0.024),
                color=C_GOLD if random.random() < 0.7 else color.white,
                unlit=True,
            )
            self.particles.append({
                "ent": ent,
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "life": random.uniform(0.7, 1.2),
            })

    def flip_all(self):
        if self.stage == "READY":
            self.tear_pack()
            return
        if self.stage != "REVEAL":
            return
        delay_idx = 0
        for btn in self.card_slots:
            if not btn.revealed and not getattr(btn, "flipping", False):
                self._schedule(Func(self.flip_card, btn, False), delay=delay_idx * 0.07)
                delay_idx += 1

    def skip_animation(self):
        if self.stage in ("READY", "TEARING"):
            self._cancel_pending_invokes()
            self._spawn_five_cards()
        if self.stage == "REVEAL":
            self._cancel_pending_invokes()
            for btn in self.card_slots:
                btn.flipping = False
                self.flip_card(btn, instant=True)

    def open_another(self):
        if self.stage != "REVEAL" or self._opening_lock:
            return
        owned = self.state.owned_packs.get(self.current_tier, 0)
        self.open_pack(self.current_tier, free_from_inventory=(owned > 0))

    def update(self):
        if not self.enabled:
            return
        if self.stage == "READY" and self.pack_entity is not None:
            self.pack_entity.y = 0.02 + math.sin(time.time() * 3.0) * 0.012
            self.pack_entity.rotation_z = math.sin(time.time() * 1.8) * 2.2

        if self.foil_sheens:
            alpha = int(85 + 115 * abs(math.sin(time.time() * 3.2)))
            for s in self.foil_sheens:
                if s and not s.is_empty():
                    s.color = color.rgba32(255, 255, 255, alpha)

        alive_p = []
        for p in self.particles:
            p["life"] -= time.dt
            if p["life"] <= 0:
                destroy(p["ent"])
                continue
            p["ent"].x += p["vx"] * time.dt
            p["ent"].y += p["vy"] * time.dt
            p["vy"] -= 0.45 * time.dt
            p["ent"].alpha = max(0.0, min(1.0, p["life"]))
            alive_p.append(p)
        self.particles = alive_p

    def close(self):
        self.session_id += 1
        self.stage = "IDLE"
        self.cb["play_sfx"]("ui_click")
        self._clear_stage()
        self.enabled = False
        self.cb["set_player_active"](True)
