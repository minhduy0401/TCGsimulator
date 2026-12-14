"""Điều phối toàn bộ vòng lặp game, menu, tương tác, lưu/tải và thời gian kinh doanh V4.1."""
from __future__ import annotations

import math
from pathlib import Path
from panda3d.core import ClockObject
from ursina import Entity, Text, Vec2, Vec3, application, camera, color, destroy, held_keys, mouse, scene, time, window
from ursina.prefabs.first_person_controller import FirstPersonController

from core.asset_generator import ensure_all_assets
from core.audio_manager import AudioManager
from core.lighting import LightingManager
from core.logger import game_logger, log_game_event, log_transaction
from core.shop_builder import ShopEnvironment
from entities.shop_entities import (
    CheckoutCounter,
    Customer,
    EmployeeAvatar,
    PackShelf,
    PlayTable,
    ShopComputer,
    SingleCardDisplay,
    dist_2d,
)
from settings import DAY_MINUTES, INTERACT_DISTANCE, MAX_CUSTOMERS, PLAYER_SPEED, SPAWN_INTERVAL, UserSettings
from systems.build_system import BuildSystem, FURNITURE_BY_ID, FurnitureItem, rotated_footprint
from systems.checkout_system import CheckoutSystem
from systems.delivery_system import DeliveryBox, DeliveryManager
from systems.game_data import Card, GameState, PACK_TIERS, SAVE_FILE
from ui.album_ui import AlbumUI
from ui.build_ui import BuildUI
from ui.checkout_ui import CheckoutUI
from ui.computer_ui import ComputerUI
from ui.end_day_ui import EndDayUI
from ui.hud import GameHUD, configure_ursina_chrome
from ui.menus import HowToPlayUI, MainMenuUI, PauseMenuUI, SettingsUI
from ui.pack_ui import PackOpeningUI


class GameManager:
    def __init__(self, start_in_game: bool = False):
        log_game_event("GameManager Initializing", "V4.1")

        application.asset_folder = Path(__file__).resolve().parent.parent
        ensure_all_assets()
        Text.default_font = "assets/fonts/OpenSans-Regular.ttf"

        self.user_settings = UserSettings.load()
        self.state = GameState()
        self.shop_clock = 8.0
        self.day_ended = False
        self.spawn_timer = SPAWN_INTERVAL - 5.0
        self.in_main_menu = not start_in_game
        self._step_timer = 0.0
        self._quest_check_timer = 0.0
        self._menu_cam_angle = 0.0
        self._last_save_state_hash = 0
        self._closing_in_progress = False

        self.lighting = LightingManager(
            quality=self.user_settings.graphics_quality,
            shadows=self.user_settings.shadows,
        )
        self.shop_env = ShopEnvironment(self.lighting)
        self.audio = AudioManager(master_volume=self.user_settings.volume)

        self.callbacks = {
            "simulation_paused": self.simulation_paused,
            "set_player_active": self.set_player_active,
            "notify": self.notify,
            "update_hud": self.update_hud,
            "place_card_on_display": self.place_card_on_display,
            "sync_upgrades": self.sync_upgrades,
            "open_pc": self.open_pc,
            "open_stock_tab": lambda: self.open_pc("inventory"),
            "open_album": self.open_album,
            "quick_open_pack": self.quick_open_pack,
            "open_pack_ui": lambda tier, from_inv: self.pack_ui.open_pack(tier, from_inv),
            "open_checkout_ui": self.open_checkout_ui,
            "on_new_day_started": self.on_new_day_started,
            "save_game": self.save_game,
            "toggle_pause": self.toggle_pause,
            "play_sfx": self.audio.play,
            "can_interact": self.can_interact,
            "get_shelves": lambda: self.shelves,
            "get_display": lambda: self.display_case,
            "get_displays": lambda: self.displays,
            "get_counters": lambda: self.counters,
            "get_customers": self.get_customers,
            "start_game": self.start_game,
            "open_settings": self.open_settings,
            "open_how_to_play": self.open_how_to_play,
            "on_sub_menu_closed": self.on_sub_menu_closed,
            "apply_settings": self.apply_user_settings,
            "return_to_main_menu": self.return_to_main_menu,
            "has_unsaved_changes": self.has_unsaved_changes,
            "get_money": lambda: self.state.money,
            "spend_money": self._spend_money,
            "earn_money": self._earn_money,
            "get_inventory_manager": lambda: self.state.inventory,
            "get_checkout_system": lambda: self.checkout_sys,
            "get_delivery_manager": lambda: self.delivery_mgr,
            "get_shop_clock": lambda: self.shop_clock,
            "get_static_obstacles": self.get_static_obstacles,
            "get_npc_obstacles": self.get_npc_obstacles,
            "spawn_built_furniture": self.spawn_built_furniture,
            "on_furniture_removed": self.on_furniture_removed,
            "on_furniture_changed": self.on_furniture_changed,
            "sync_employee_avatars": self.sync_employee_avatars,
            "on_box_opened": self._on_box_opened,
        }

        # Nội thất gốc cố định của cửa hàng
        self._base_shelves = [
            PackShelf(position=Vec3(5.6, 0.95, -4.5), state=self.state, callbacks=self.callbacks, tier="Basic", lighting=self.lighting),
            PackShelf(position=Vec3(5.6, 0.95, -0.5), state=self.state, callbacks=self.callbacks, tier="Basic", lighting=self.lighting),
            PackShelf(position=Vec3(5.6, 0.95, 3.5), state=self.state, callbacks=self.callbacks, tier="Basic", lighting=self.lighting),
        ]
        self.checkout = CheckoutCounter(position=Vec3(-4.4, 0.55, -4.2), state=self.state, callbacks=self.callbacks, lighting=self.lighting)
        self.shop_pc = ShopComputer(position=Vec3(-6.0, 0.48, -7.2), callbacks=self.callbacks, lighting=self.lighting)
        self.display_case = SingleCardDisplay(position=Vec3(0.0, 0.58, 6.8), state=self.state, callbacks=self.callbacks, lighting=self.lighting)
        self._base_tables = [
            PlayTable(position=Vec3(-4.4, 0.43, 2.2), state=self.state, callbacks=self.callbacks, lighting=self.lighting),
            PlayTable(position=Vec3(-4.4, 0.43, 6.2), state=self.state, callbacks=self.callbacks, lighting=self.lighting),
        ]
        self._base_counters = [self.checkout]
        self._base_displays = [self.display_case]

        self.shelves: list[PackShelf] = list(self._base_shelves)
        self.tables: list[PlayTable] = list(self._base_tables)
        self.counters: list[CheckoutCounter] = list(self._base_counters)
        self.displays: list[SingleCardDisplay] = list(self._base_displays)
        self.employee_avatars: dict[str, EmployeeAvatar] = {}

        # Người chơi góc nhìn thứ nhất
        self.player = FirstPersonController(position=Vec3(0, 1, -2.0), speed=PLAYER_SPEED)
        self.player.cursor.visible = False
        self.player.cursor.scale = 0
        self.player.enabled = False

        # Sub-systems
        self.delivery_mgr = DeliveryManager(self.callbacks, self.lighting)
        self.checkout_sys = CheckoutSystem(self.state, self.callbacks)
        self.build_sys = BuildSystem(self.callbacks, self.lighting)

        # Giao diện
        self.hud = GameHUD(state=self.state, callbacks=self.callbacks)
        self.pack_ui = PackOpeningUI(state=self.state, callbacks=self.callbacks)
        self.album_ui = AlbumUI(state=self.state, callbacks=self.callbacks)
        self.computer_ui = ComputerUI(state=self.state, callbacks=self.callbacks)
        self.checkout_ui = CheckoutUI(self.checkout_sys, self.callbacks)
        self.end_day_ui = EndDayUI(state=self.state, callbacks=self.callbacks)
        self.build_ui = BuildUI(self.build_sys, self.callbacks)
        self.main_menu = MainMenuUI(callbacks=self.callbacks)
        self.pause_menu = PauseMenuUI(callbacks=self.callbacks)
        self.settings_ui = SettingsUI(settings=self.user_settings, callbacks=self.callbacks)
        self.how_to_play_ui = HowToPlayUI(callbacks=self.callbacks)

        self.apply_user_settings()
        self.lighting.update_shadow_bounds()

        if start_in_game:
            self.start_game(load_save=True)
        else:
            self._enter_main_menu_camera()
            self.hud.set_gameplay_mode(False)

    # ─── Obstacles & Dynamic Furniture ───────────────────────────────────────
    def get_static_obstacles(self) -> list[tuple[float, float, float, float]]:
        obs: list[tuple[float, float, float, float]] = []
        for s in self._base_shelves:
            obs.append((float(s.x), float(s.z), 1.3, 2.7))
        for c in self._base_counters:
            obs.append((float(c.x), float(c.z), 2.5, 1.3))
        obs.append((float(self.shop_pc.x), float(self.shop_pc.z), 1.8, 1.2))
        for d in self._base_displays:
            if d.enabled:
                obs.append((float(d.x), float(d.z), 1.8, 1.2))
        for t in self._base_tables:
            if t.enabled:
                obs.append((float(t.x), float(t.z), 2.8, 2.2))
        return obs

    def get_npc_obstacles(self) -> list[tuple[float, float, float, float]]:
        obs = self.get_static_obstacles()
        for pf in self.build_sys.placed_furniture:
            cfg = FURNITURE_BY_ID.get(pf.item_id)
            if not cfg:
                continue
            sx, sz = rotated_footprint(cfg.scale, pf.rotation_y)
            obs.append((float(pf.position[0]), float(pf.position[2]), sx, sz))
        return obs

    def spawn_built_furniture(self, cfg: FurnitureItem, pos: tuple[float, float, float], rot_y: float, extra_data: dict | None = None):
        px, py, pz = pos
        if cfg.category == "shelf" or cfg.item_id.startswith("shelf"):
            tier = (extra_data or {}).get("tier", "Basic")
            shelf = PackShelf(
                position=Vec3(px, 0.95, pz),
                state=self.state,
                callbacks=self.callbacks,
                tier=tier,
                lighting=self.lighting,
                capacity=max(4, cfg.capacity),
                style=cfg.variant,
                rotation_y=rot_y,
            )
            if extra_data:
                shelf.stock = int(extra_data.get("stock", 0))
                shelf.price = float(extra_data.get("price", PACK_TIERS.get(tier, PACK_TIERS["Basic"])["market_price"]))
                shelf.refresh_visuals()
            else:
                shelf.stock = 0
                shelf.refresh_visuals()
            self.shelves.append(shelf)
            return shelf

        if cfg.item_id.startswith("play_table"):
            table = PlayTable(
                position=Vec3(px, 0.43, pz),
                state=self.state,
                callbacks=self.callbacks,
                lighting=self.lighting,
                rotation_y=rot_y,
            )
            table.enabled = True
            self.tables.append(table)
            return table

        if cfg.item_id == "card_display":
            disp = SingleCardDisplay(
                position=Vec3(px, 0.58, pz),
                state=self.state,
                callbacks=self.callbacks,
                lighting=self.lighting,
                rotation_y=rot_y,
            )
            disp.enabled = True
            if extra_data and extra_data.get("card"):
                disp.set_card(Card.from_dict(extra_data["card"]), float(extra_data.get("price", 10.0)))
            self.displays.append(disp)
            return disp

        if cfg.item_id == "checkout_counter":
            counter = CheckoutCounter(
                position=Vec3(px, 0.55, pz),
                state=self.state,
                callbacks=self.callbacks,
                lighting=self.lighting,
                rotation_y=rot_y,
            )
            self.counters.append(counter)
            return counter

        # Decor hoặc tủ đồ khác
        ent = Entity(
            model=cfg.model,
            scale=cfg.scale,
            position=(px, cfg.scale[1] / 2.0, pz),
            rotation_y=rot_y,
            color=color.rgb32(*cfg.color_rgb),
            collider="box",
        )
        self.lighting.register_entity(ent)
        return ent

    def on_furniture_removed(self, pf):
        ent = pf.entity_ref
        if ent is None:
            return
        if ent in self.shelves:
            self.shelves.remove(ent)
        if ent in self.tables:
            self.tables.remove(ent)
        if ent in self.displays:
            self.displays.remove(ent)
        if ent in self.counters:
            self.counters.remove(ent)

    def on_furniture_changed(self):
        for c in self.get_customers():
            if hasattr(c, "recalculate_path"):
                c.recalculate_path()

    def _on_box_opened(self, box: DeliveryBox):
        self.delivery_mgr.cleanup_opened_boxes()

    def _clear_employee_avatars(self):
        for av in list(self.employee_avatars.values()):
            try:
                destroy(av)
            except Exception:
                pass
        self.employee_avatars.clear()

    def sync_employee_avatars(self):
        active_ids = {
            emp.employee_id
            for emp in self.state.employees.employees
            if emp.active and emp.role.value in ("Stocker", "Warehouse")
        }
        for eid in list(self.employee_avatars.keys()):
            if eid not in active_ids:
                try:
                    destroy(self.employee_avatars[eid])
                except Exception:
                    pass
                del self.employee_avatars[eid]

        offset_idx = 0
        for emp in self.state.employees.employees:
            if not emp.active or emp.role.value not in ("Stocker", "Warehouse"):
                continue
            if emp.employee_id not in self.employee_avatars:
                home = Vec3(4.2 + (offset_idx % 2) * 1.1, 0.85, 5.2 + (offset_idx // 2) * 1.1)
                self.employee_avatars[emp.employee_id] = EmployeeAvatar(
                    emp.employee_id, emp.role.value, home, lighting=self.lighting
                )
            offset_idx += 1

    # ─── Camera & Settings ───────────────────────────────────────────────────
    def _enter_main_menu_camera(self):
        self.in_main_menu = True
        self.set_player_active(False)
        camera.parent = scene
        camera.fov = 75
        self._update_menu_camera(0.0)

    def _update_menu_camera(self, dt: float):
        self._menu_cam_angle += dt * 0.22
        cx = math.sin(self._menu_cam_angle) * 2.4
        cz = -5.4 + math.cos(self._menu_cam_angle) * 1.4
        camera.position = Vec3(cx, 2.35, cz)
        camera.look_at(Vec3(0.4, 1.45, 2.8))

    def apply_user_settings(self):
        cfg = self.user_settings
        w, h = cfg.parse_resolution()
        try:
            if window.fullscreen != cfg.fullscreen:
                window.fullscreen = cfg.fullscreen
            if not cfg.fullscreen:
                window.size = Vec2(w, h)
        except Exception:
            pass

        configure_ursina_chrome(show_fps=cfg.show_fps)
        self.audio.set_volume(cfg.volume)
        sens = 40.0 * cfg.mouse_sensitivity
        self.player.mouse_sensitivity = Vec2(sens, sens)
        self.lighting.apply_settings(cfg.graphics_quality, cfg.shadows)
        self.shop_env.set_quality(cfg.graphics_quality)

        clk = ClockObject.getGlobalClock()
        if cfg.fps_limit > 0:
            clk.setMode(ClockObject.M_limited)
            clk.setFrameRate(cfg.fps_limit)
        else:
            clk.setMode(ClockObject.M_normal)

        try:
            window.update_aspect_ratio()
        except Exception:
            pass
        self.hud.relayout()

    # ─── Start / Reset / Return to Main Menu ─────────────────────────────────
    def _reset_world_collections(self):
        self.build_sys.clear_all()
        self.delivery_mgr.clear_all()
        self._clear_employee_avatars()
        self._clear_customers()
        for c in self._base_counters:
            c.queue.clear()
        for t in self._base_tables:
            t.players.clear()
            t.match_timer = 0.0
        self.shelves = list(self._base_shelves)
        self.tables = list(self._base_tables)
        self.counters = list(self._base_counters)
        self.displays = list(self._base_displays)
        self._reset_furniture_defaults()

    def _restore_pending_carts_from_snapshot(self, pending_carts: list[dict]):
        """Khi tải lại giữa ngày, trả hàng khách đang cầm dở về kệ/kho/album để không mất hàng."""
        if not isinstance(pending_carts, list):
            return
        restored_count = 0
        for item in pending_carts:
            if not isinstance(item, dict):
                continue
            itype = item.get("item_type", "")
            qty = int(item.get("quantity", 0))
            if qty <= 0:
                continue
            if itype == "pack":
                tier = item.get("tier", "Basic")
                placed = 0
                for s in self.shelves:
                    if s.tier == tier and s.stock < s.capacity:
                        take = min(qty - placed, s.capacity - s.stock)
                        if take > 0:
                            s.stock += take
                            s.refresh_visuals()
                            placed += take
                        if placed >= qty:
                            break
                if qty - placed > 0:
                    self.state.inventory.add_to_warehouse(tier, qty - placed)
                restored_count += qty
            elif itype == "single_card" and item.get("card"):
                card = Card.from_dict(item["card"])
                if self.display_case.enabled and self.display_case.listed_card is None:
                    self.display_case.set_card(card, float(item.get("unit_price", card.market_value)))
                else:
                    self.state.album.append(card)
                restored_count += 1
        if restored_count > 0:
            self.state.inventory.held_customer_carts.clear()
            game_logger.info(f"♻️ Restored {restored_count} mid-day cart items cleanly")

    def start_game(self, load_save: bool = True):
        self._closing_in_progress = False
        self._reset_world_collections()

        save_corrupt_detected = False
        if load_save:
            had_save_file = Path(SAVE_FILE).exists()
            snap = self.state.load_from_disk()
            if snap is None and had_save_file:
                save_corrupt_detected = True

            self._apply_snapshot(snap)
            if snap:
                self.shop_clock = float(snap.get("shop_clock", 8.0))
                self.day_ended = bool(snap.get("day_ended", False))
                self.spawn_timer = float(snap.get("spawn_timer", 0.0))
                self.build_sys.from_dict(snap.get("build_furniture", []))
                self.delivery_mgr.from_dict(snap.get("delivery_boxes", []))
                self._restore_pending_carts_from_snapshot(snap.get("pending_carts", []))
                log_game_event("Game Loaded", f"Day {self.state.day}, Clock {self.shop_clock:.2f}h, Ended={self.day_ended}")
            else:
                self.state.reset_new_game()
                self._reset_furniture_defaults()
                self.shop_clock = 8.0
                self.day_ended = False
                self.spawn_timer = SPAWN_INTERVAL - 5.0
                self.state.economy.daily_update(self.state.day, self.state.hot_element)
                self.state.quests.generate_daily_quests(self.state.day, self.state.level)
                self.state.quests.on_first_day_started()
                log_game_event("New Game Fallback Started")
        else:
            self.state.reset_new_game()
            self._reset_furniture_defaults()
            self.shop_clock = 8.0
            self.day_ended = False
            self.spawn_timer = SPAWN_INTERVAL - 5.0
            self.state.economy.daily_update(self.state.day, self.state.hot_element)
            self.state.quests.generate_daily_quests(self.state.day, self.state.level)
            self.state.quests.on_first_day_started()
            log_game_event("New Game Started (Fresh)")

        self.sync_upgrades()
        self.sync_employee_avatars()
        self.shop_env.set_open_status(not self.day_ended and self.shop_clock < 21.0)
        self.shop_env.update_clock_hands(self.shop_clock)
        self.shop_env.update_time_of_day_lighting(self.shop_clock)

        self.main_menu.enabled = False
        self.pause_menu.enabled = False
        self.settings_ui.enabled = False
        self.how_to_play_ui.enabled = False
        self.checkout_ui.cancel()
        self.build_ui.close()
        self.in_main_menu = False

        camera.parent = self.player.camera_pivot
        camera.position = Vec3.zero
        camera.rotation = Vec3.zero
        camera.fov = 90
        self.player.position = Vec3(0, 1, -2.0)
        self.player.rotation_y = 0
        self.player.camera_pivot.rotation_x = 0

        self.hud.reset_tracking()
        self.hud.set_gameplay_mode(True)
        self.update_hud()
        self._last_save_state_hash = self._get_state_hash()

        if self.day_ended:
            self.set_player_active(False)
            self.end_day_ui.show_summary()
            self.notify(f"Tiếp tục tổng kết cuối Ngày {self.state.day}", kind="info")
        else:
            self.set_player_active(True)
            if save_corrupt_detected:
                self.notify("⚠️ File save bị hỏng và không thể khôi phục backup. Đã mở tiệm mới an toàn!", kind="warn")
            else:
                self.notify(
                    f"Mở cửa Ngày {self.state.day}! Hệ {self.state.hot_element} đang tăng giá +35%!",
                    kind="success",
                )

    def return_to_main_menu(self):
        self._closing_in_progress = False
        self.pack_ui.close()
        self.album_ui.close()
        self.computer_ui.close()
        self.checkout_ui.cancel()
        self.end_day_ui.enabled = False
        self.pause_menu.enabled = False
        self.settings_ui.enabled = False
        self.how_to_play_ui.enabled = False
        self.build_ui.close()

        self._reset_world_collections()
        self.shop_clock = 8.0
        self.day_ended = False
        self.spawn_timer = SPAWN_INTERVAL - 5.0
        self.hud.set_gameplay_mode(False)
        self._enter_main_menu_camera()
        self.main_menu.open()

    def _reset_furniture_defaults(self):
        for s in self._base_shelves:
            s.tier = "Basic"
            s.stock = 6
            s.price = PACK_TIERS["Basic"]["market_price"]
            s.refresh_visuals()
        self.display_case.clear_card()

    def _apply_snapshot(self, snap: dict | None):
        self._reset_furniture_defaults()
        if not snap:
            return
        for idx, s_data in enumerate(snap.get("shelves", [])):
            if idx < len(self._base_shelves) and isinstance(s_data, dict):
                self._base_shelves[idx].tier = s_data.get("tier", "Basic")
                self._base_shelves[idx].stock = int(s_data.get("stock", 6))
                self._base_shelves[idx].price = float(s_data.get("price", 7.0))
                self._base_shelves[idx].refresh_visuals()
        disp_data = snap.get("display", {})
        if isinstance(disp_data, dict) and disp_data.get("card"):
            self.display_case.set_card(Card.from_dict(disp_data["card"]), float(disp_data.get("price", 10.0)))

    def _clear_customers(self):
        for c in self.get_customers():
            try:
                destroy(c)
            except Exception:
                pass

    def get_customers(self) -> list[Customer]:
        return [e for e in scene.entities if isinstance(e, Customer)]

    # ─── UI & State Checks ───────────────────────────────────────────────────
    def any_ui_open(self) -> bool:
        return (
            self.in_main_menu
            or self.pack_ui.enabled
            or self.album_ui.enabled
            or self.computer_ui.enabled
            or self.checkout_ui.enabled
            or self.end_day_ui.enabled
            or self.pause_menu.enabled
            or self.settings_ui.enabled
            or self.how_to_play_ui.enabled
        )

    def simulation_paused(self) -> bool:
        return self.any_ui_open() or self.day_ended

    def set_player_active(self, active: bool):
        self.player.enabled = active
        try:
            mouse.locked = active
        except Exception:
            pass
        self.player.cursor.visible = False

    def can_interact(self, target: Entity) -> bool:
        if target is None:
            return False
        return dist_2d(self.player.world_position, target.world_position) <= INTERACT_DISTANCE

    def notify(self, msg: str, kind: str = "info"):
        self.hud.push_notification(msg, kind=kind)

    def update_hud(self):
        self.hud.update_hud(self.shop_clock, self.day_ended, len(self.get_customers()))

    def place_card_on_display(self, card: Card):
        if not self.display_case.enabled:
            self.state.album.append(card)
            self.notify("Tủ trưng bày chưa mở khóa!", kind="warn")
            return
        target_disp = next((d for d in self.displays if d.enabled and d.listed_card is None), self.display_case)
        target_disp.set_card(card)
        self.notify(f"Đã đặt {card.name} lên tủ kính (${target_disp.asking_price:.1f})", kind="success")

    def sync_upgrades(self):
        self.display_case.enabled = self.state.display_unlocked
        self._base_tables[0].enabled = self.state.tables_unlocked >= 1
        self._base_tables[1].enabled = self.state.tables_unlocked >= 2

    # ─── Save / Load ─────────────────────────────────────────────────────────
    def _collect_pending_carts_snapshot(self) -> list[dict]:
        """Tạo snapshot các giỏ hàng khách chưa thanh toán mà không thay đổi trạng thái live."""
        carts: list[dict] = []
        for c in self.get_customers():
            pc = c.get_pending_cart()
            if pc:
                carts.append(pc)
        return carts

    def save_game(self, silent: bool = False) -> bool:
        try:
            shelves_data = [s.to_dict() for s in self._base_shelves]
            self.state.save_to_disk(
                shelves_data,
                self.display_case.to_dict(),
                shop_clock=self.shop_clock,
                day_ended=self.day_ended,
                spawn_timer=self.spawn_timer,
                build_furniture=self.build_sys.to_dict(),
                delivery_boxes=self.delivery_mgr.to_dict(),
                pending_carts=self._collect_pending_carts_snapshot(),
            )
            self._last_save_state_hash = self._get_state_hash()
            if not silent:
                self.audio.play("ui_click")
                self.notify("Đã lưu tiến trình cửa hàng vào tcg_save.json!", kind="success")
            return True
        except Exception as e:
            game_logger.error(f"❌ Save game failed: {e}")
            if not silent:
                self.notify(f"❌ Lưu game thất bại: {e}", kind="warn")
            return False

    def _get_state_hash(self) -> int:
        return hash((
            round(self.state.money, 2),
            self.state.day,
            len(self.state.album),
            len(self.build_sys.placed_furniture),
            round(self.shop_clock, 3),
            self.day_ended,
        ))

    def has_unsaved_changes(self) -> bool:
        if self.in_main_menu:
            return False
        return self._get_state_hash() != self._last_save_state_hash

    def _spend_money(self, amount: float, reason: str = ""):
        self.state.money -= amount
        self.state.daily_expense += amount
        log_transaction(-amount, reason)
        self.update_hud()

    def _earn_money(self, amount: float, reason: str = ""):
        self.state.money += amount
        log_transaction(amount, reason)
        self.update_hud()

    # ─── Unified End-of-Day Sequence ─────────────────────────────────────────
    def finish_day(self):
        """Quy trình kết thúc ngày thống nhất cho cả 21:00 và phím N (chống trừ tiền/ghi nhận trùng)."""
        if self.day_ended or self._closing_in_progress:
            return
        self._closing_in_progress = True
        self.day_ended = True
        self.shop_env.set_open_status(False)

        # Đóng các UI phụ đang mở
        if self.checkout_ui.enabled:
            self.checkout_ui.cancel()
        if self.build_sys.active:
            self.build_ui.close()

        # 1. Xử lý nhanh khách đang chờ thanh toán tại các quầy (tối đa 1 lần / khách qua CheckoutSystem)
        settled_count = 0
        for counter in self.counters:
            for customer in list(counter.queue):
                if customer and not customer.is_empty() and not customer.paid:
                    if counter.complete_customer_checkout(customer, method="card", by_staff=True):
                        settled_count += 1
            counter.queue.clear()

        if settled_count > 0:
            self.notify(f"Thu ngân nhanh {settled_count} khách đang chờ ở quầy", kind="success")

        # 2. Hoàn trả toàn bộ hàng chưa thanh toán của các khách còn lại (trên sàn / đang xem)
        for customer in self.get_customers():
            if customer and not customer.is_empty():
                customer.refund_unpaid_cart()
                if customer in self.tables:
                    pass
        for t in self.tables:
            t.players.clear()
            t.match_timer = 0.0

        # 3. Dọn toàn bộ NPC & hàng chờ
        self._clear_customers()

        # 4. Quyết toán ngày đúng 1 lần & hiển thị EndDayUI
        self.end_day_ui.show_summary()

        # 5. Lưu tiến trình an toàn
        self.save_game(silent=True)
        self.update_hud()
        self._closing_in_progress = False

    def _handle_closing_time(self):
        self.finish_day()

    # ─── UI Openers ──────────────────────────────────────────────────────────
    def open_pc(self, tab: str = "overview"):
        if not self.any_ui_open():
            self.computer_ui.open(tab)

    def open_album(self):
        if not self.any_ui_open():
            self.album_ui.open()

    def open_checkout_ui(self, counter: CheckoutCounter, customer: Customer):
        if not self.any_ui_open() and customer and not customer.paid:
            self.checkout_ui.open(counter, customer)

    def quick_open_pack(self):
        if not self.any_ui_open():
            owned_tier = next((t for t, qty in self.state.owned_packs.items() if qty > 0), None)
            if owned_tier:
                self.pack_ui.open_pack(owned_tier, free_from_inventory=True)
            else:
                self.pack_ui.open_pack("Basic", free_from_inventory=False)

    def toggle_pause(self):
        if self.in_main_menu or self.end_day_ui.enabled:
            return
        if self.settings_ui.enabled:
            self.settings_ui.close()
            return
        if self.how_to_play_ui.enabled:
            self.how_to_play_ui.close()
            return
        if self.checkout_ui.enabled:
            self.checkout_ui.cancel()
            return
        if self.pack_ui.enabled:
            self.pack_ui.close()
            return
        if self.album_ui.enabled:
            self.album_ui.close()
            return
        if self.computer_ui.enabled:
            self.computer_ui.close()
            return
        if self.build_sys.active:
            self.build_ui.close()
            return
        if self.pause_menu.enabled:
            self.pause_menu.close()
        else:
            self.pause_menu.open()

    def open_settings(self, return_to: str = "main"):
        self.main_menu.enabled = False
        self.pause_menu.enabled = False
        self.settings_ui.open(return_to=return_to)

    def open_how_to_play(self, return_to: str = "main"):
        self.main_menu.enabled = False
        self.pause_menu.enabled = False
        self.how_to_play_ui.open(return_to=return_to)

    def on_sub_menu_closed(self, target: str):
        if target == "main":
            self.main_menu.open()
        else:
            self.pause_menu.open()

    def on_new_day_started(self):
        self.shop_clock = 8.0
        self.day_ended = False
        self._closing_in_progress = False
        self._clear_customers()
        for c in self.counters:
            c.queue.clear()
        for t in self.tables:
            t.players.clear()
            t.match_timer = 0.0
        self.shop_env.set_open_status(True)
        self.shop_env.update_clock_hands(self.shop_clock)
        self.shop_env.update_time_of_day_lighting(self.shop_clock)
        self.state.economy.daily_update(self.state.day, self.state.hot_element)
        self.state.quests.generate_daily_quests(self.state.day, self.state.level)
        self.state.quests.on_first_day_started()
        self.sync_employee_avatars()
        self.save_game(silent=True)
        self.update_hud()
        self.notify(f"Chào buổi sáng Ngày {self.state.day}! Hệ {self.state.hot_element} đang sốt giá +35%!", kind="success")

    # ─── Main Simulation Tick ────────────────────────────────────────────────
    def update(self):
        self.hud.tick(time.dt)

        if self.in_main_menu:
            self._update_menu_camera(time.dt)
            return

        if self.any_ui_open():
            self.hud.set_prompt("")
            return

        # Tiếng bước chân
        moving = any(held_keys[k] for k in ("w", "a", "s", "d")) and self.player.grounded
        if moving:
            self._step_timer += time.dt
            if self._step_timer >= 0.42:
                self._step_timer = 0.0
                self.audio.play("footstep", pitch=0.95 + (time.time() % 0.12))
        else:
            self._step_timer = 0.30

        # Prompt tương tác thông minh theo ngữ cảnh
        hovered = mouse.hovered_entity
        if self.build_sys.active and hovered is not None and hasattr(hovered, "_placed_furniture"):
            pf = hovered._placed_furniture
            cfg = FURNITURE_BY_ID.get(pf.item_id)
            name = cfg.name if cfg else pf.item_id
            self.hud.set_prompt(f"{name}\n[G] Di chuyển | [X] Bán hoàn tiền | [M] Thoát chế độ xây")
        elif hasattr(hovered, "get_prompt") and self.can_interact(hovered):
            extra = ""
            if isinstance(hovered, PackShelf) and self.delivery_mgr.carried_box is not None:
                extra = "\n[R] Chuyển hàng trực tiếp từ thùng lên kệ"
            self.hud.set_prompt(hovered.get_prompt() + extra)
        else:
            self.hud.set_prompt("")

        # Thời gian kinh doanh (mặc định 20 phút cho 1 ngày 08:00 - 21:00)
        if not self.day_ended:
            self.shop_clock += time.dt * (13.0 / (DAY_MINUTES * 60.0)) * self.user_settings.time_speed
            self.shop_env.update_clock_hands(self.shop_clock)
            self.shop_env.set_open_status(self.shop_clock < 21.0)
            self.shop_env.update_time_of_day_lighting(self.shop_clock)

            self.update_hud()
            if self.shop_clock >= 21.0:
                self.finish_day()
                return

        # Sinh khách hàng tự động theo danh tiếng cửa hàng
        spawn_mult = max(0.5, self.state.reputation.customer_spawn_multiplier)
        effective_interval = SPAWN_INTERVAL / spawn_mult
        self.spawn_timer += time.dt
        active_customers = self.get_customers()
        if self.spawn_timer >= effective_interval and len(active_customers) < MAX_CUSTOMERS and self.shop_clock < 20.3 and not self.day_ended:
            self.spawn_timer = 0.0
            Customer(
                state=self.state,
                shelves=self.shelves,
                display=self.display_case,
                tables=self.tables,
                counter=self.checkout,
            )

        # Giao hàng vật lý
        ready_orders = self.state.inventory.update_orders(self.shop_clock, self.state.day)
        for order in ready_orders:
            if not getattr(order, "spawned_boxes", False):
                order.spawned_boxes = True
                self.delivery_mgr.spawn_delivery(order.order_id, order.items)
        self.delivery_mgr.cleanup_opened_boxes()

        # Nhân viên tự động (Stocker bổ sung kệ, Warehouse mở thùng)
        self.state.employees.update_operations(
            time.dt,
            self.state.inventory,
            self.shelves,
            self.delivery_mgr.active_boxes,
            notify_cb=self.notify,
        )
        self.sync_employee_avatars()
        for emp in self.state.employees.employees:
            av = self.employee_avatars.get(emp.employee_id)
            if av is None:
                continue
            target_pos = None
            if emp.role.value == "Stocker":
                need_shelf = next((s for s in self.shelves if s.enabled and s.stock < s.capacity and self.state.inventory.get_total_stock(s.tier) > 0), None)
                if need_shelf is not None:
                    target_pos = Vec3(need_shelf.x - 1.2, 0.85, need_shelf.z)
            elif emp.role.value == "Warehouse":
                unopened = next((b for b in self.delivery_mgr.active_boxes if not b.is_empty() and not b.is_opened), None)
                if unopened is not None:
                    target_pos = Vec3(unopened.x - 0.7, 0.85, unopened.z)
            av.tick(time.dt, working=(emp.current_task != "Đang nghỉ"), target_pos=target_pos)

        # Build mode preview update
        if self.build_sys.active:
            self.build_sys.update_preview()

        # Kiểm tra nhiệm vụ định kỳ (2s)
        self._quest_check_timer += time.dt
        if self._quest_check_timer >= 2.0:
            self._quest_check_timer = 0.0
            newly_done = self.state.quests.check_completions()
            for q in newly_done:
                self.notify(f"Hoàn thành nhiệm vụ: {q.name}! +${q.reward_money:.0f}", kind="success")

    # ─── Input Handling ──────────────────────────────────────────────────────
    def input(self, key: str):
        if key == "escape":
            self.toggle_pause()
            return

        if self.in_main_menu or self.pause_menu.enabled or self.settings_ui.enabled or self.how_to_play_ui.enabled:
            return

        if key == "f5":
            self.save_game()
            return

        if self.end_day_ui.enabled or self.checkout_ui.enabled:
            return

        if self.album_ui.is_typing():
            return

        if key == "b":
            if self.album_ui.enabled:
                self.album_ui.close()
            elif not self.any_ui_open():
                self.album_ui.open()
            return

        if key == "tab":
            if self.computer_ui.enabled:
                self.computer_ui.close()
            elif not self.any_ui_open():
                self.computer_ui.open()
            return

        # Build Mode toggle [M]
        if key == "m" and not self.any_ui_open():
            self.build_sys.toggle()
            if self.build_sys.active:
                self.build_ui.open()
            else:
                self.build_ui.close()
            return

        if self.build_sys.active:
            if key == "r":
                self.build_sys.rotate_preview(90)
                return
            hovered = mouse.hovered_entity
            if key == "g" and hovered is not None and hasattr(hovered, "_placed_furniture"):
                self.build_sys.start_move_furniture(hovered._placed_furniture)
                return
            if key == "x" and hovered is not None and hasattr(hovered, "_placed_furniture"):
                self.build_sys.sell_furniture(hovered._placed_furniture)
                return
            if key == "left mouse down" and self.build_sys.selected_item_id:
                self.build_sys.place_item()
                return

        if key == "f":
            if self.pack_ui.enabled:
                self.pack_ui.close()
            elif not self.any_ui_open():
                self.quick_open_pack()
            return

        if key == "space" and self.pack_ui.enabled:
            self.pack_ui.flip_all()
            return

        if self.any_ui_open():
            return

        if key == "n" and not self.day_ended:
            self.finish_day()
            return

        # Nếu đang cầm thùng hàng -> [G] để đặt xuống sàn
        if key == "g" and self.delivery_mgr.carried_box is not None:
            self.delivery_mgr.toggle_carry(self.delivery_mgr.carried_box, self.player)
            return

        hovered = mouse.hovered_entity
        if not self.can_interact(hovered):
            return

        if isinstance(hovered, DeliveryBox):
            if key == "e":
                hovered.open_box()
            elif key == "g":
                self.delivery_mgr.toggle_carry(hovered, self.player)
            return

        if isinstance(hovered, PackShelf):
            if key == "r":
                carried = self.delivery_mgr.carried_box
                if carried is not None and not carried.is_empty() and not carried.is_opened:
                    carried.transfer_to_shelf(hovered)
                else:
                    hovered.restock()
            elif key == "e":
                hovered.change_price(0.5)
            elif key == "q":
                hovered.change_price(-0.5)
            elif key == "t":
                hovered.cycle_tier()
        elif isinstance(hovered, SingleCardDisplay):
            if key == "e":
                hovered.change_price(2.0)
            elif key == "q":
                hovered.change_price(-2.0)
            elif key == "r":
                returned = hovered.clear_card()
                if returned:
                    self.state.album.append(returned)
                    self.audio.play("ui_click")
                    self.update_hud()
                    self.notify(f"Đã thu hồi {returned.name} về lại Album")
