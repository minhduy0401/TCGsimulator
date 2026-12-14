"""Main Menu, Pause Menu, Settings Menu, How to Play và Exit Prompt V4.1."""
import os
from ursina import Entity, Func, Quad, Text, application, camera, color, curve, destroy

from settings import FPS_OPTIONS, QUALITY_LEVELS, RESOLUTIONS, TIME_SPEEDS, UserSettings
from systems.game_data import SAVE_FILE
from ui.confirm_dialog import show_confirm
from ui.theme import (
    C_AMBER,
    C_BG_DEEP,
    C_BLUE,
    C_CARD,
    C_CYAN,
    C_GOLD,
    C_GREEN_DARK,
    C_MUTED,
    C_PANEL,
    C_RED_DARK,
    C_TEXT,
    make_button,
    make_panel,
)


class HowToPlayUI(Entity):
    def __init__(self, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-8)
        self.cb = callbacks
        self.on_close_target = "main"

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 215), z=1, unlit=True)
        make_panel(self, size=(1.12, 0.78), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Text(parent=self, text="HƯỚNG DẪN CHƠI TCG CARD SHOP SIMULATOR V4.1", position=(0, 0.33, -0.02), origin=(0, 0), scale=1.02, color=C_GOLD)

        guide = (
            "1. ĐIỀU KHIỂN CƠ BẢN:\n"
            "   • [WASD] Di chuyển   |   [Chuột] Xoay góc nhìn   |   [Space] Nhảy\n"
            "   • [Click Trái] Mở máy POS quầy thu ngân / Máy tính   |   [Esc] Tạm dừng\n\n"
            "2. ĐẶT HÀNG, KHO & KỆ HÀNG:\n"
            "   • Mở PC [Tab] đặt hàng thùng lớn -> Chờ giao -> Mở thùng [E] hoặc nhặt [G] ở góc kho.\n"
            "   • Nhìn vào Kệ hàng: [R] Nhập lên kệ | [E/Q] Chỉnh giá | [T] Đổi loại pack.\n"
            "   • Nhìn vào Tủ kính thẻ hiếm: [E/Q] Chỉnh giá | [R] Thu hồi về Album.\n\n"
            "3. XÂY DỰNG, XÉ PACK & ALBUM:\n"
            "   • [M] Bật/Tắt Build Mode mua, xoay [R], di chuyển [G], bán [X] nội thất.\n"
            "   • [F] Xé gói bài   |   [B] Mở Album (lọc, khóa thẻ, trưng tủ, bán nhanh).\n"
            "   • [N] Kết thúc ngày sớm   |   [F5] Lưu game (1 ngày kinh doanh = 20 phút)."
        )
        Text(parent=self, text=guide, position=(-0.50, 0.24, -0.02), origin=(-0.5, 0.5), scale=0.74, color=C_TEXT)
        make_button(self, text="Đã hiểu & Quay lại", size=(0.30, 0.060), pos=(0, -0.32), bg=C_BLUE, on_click=self.close, z=-0.03)

    def open(self, return_to: str = "main"):
        self.on_close_target = return_to
        self.cb["play_sfx"]("ui_click")
        self.enabled = True

    def close(self):
        self.cb["play_sfx"]("ui_click")
        self.enabled = False
        self.cb["on_sub_menu_closed"](self.on_close_target)


class SettingsUI(Entity):
    def __init__(self, settings: UserSettings, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-8)
        self.settings = settings
        self.cb = callbacks
        self.return_to = "main"

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 215), z=1, unlit=True)
        make_panel(self, size=(1.08, 0.84), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Text(parent=self, text="CÀI ĐẶT HỆ THỐNG", position=(0, 0.37, -0.02), origin=(0, 0), scale=1.15, color=C_GOLD)

        self.row_buttons: dict[str, Entity] = {}
        rows = [
            ("Độ phân giải", "res", self._cycle_res),
            ("Toàn màn hình (Fullscreen)", "full", self._toggle_fullscreen),
            ("Chất lượng đồ họa", "qual", self._cycle_quality),
            ("Bóng đổ (Shadows)", "shad", self._toggle_shadows),
            ("Âm lượng tổng", "vol", None),
            ("Độ nhạy chuột", "sens", None),
            ("Giới hạn FPS", "fps", self._cycle_fps),
            ("Hiện bộ đếm FPS", "showfps", self._toggle_show_fps),
            ("Tốc độ thời gian", "time", self._cycle_time),
        ]

        start_y = 0.28
        step_y = 0.066
        for i, (label, key, fn) in enumerate(rows):
            ry = start_y - i * step_y
            make_panel(self, size=(0.98, 0.056), pos=(0, ry), radius=0.14, bg=C_CARD, shadow=False, z=-0.01)
            Text(parent=self, text=label, position=(-0.45, ry, -0.02), origin=(-0.5, 0), scale=0.80, color=C_TEXT)

            if fn is not None:
                btn = make_button(self, text="", size=(0.30, 0.044), pos=(0.31, ry), bg=C_PANEL, text_scale=0.74, on_click=fn, z=-0.03)
                self.row_buttons[key] = btn
            else:
                minus_fn = self._dec_vol if key == "vol" else self._dec_sens
                plus_fn = self._inc_vol if key == "vol" else self._inc_sens
                make_button(self, text="-", size=(0.06, 0.042), pos=(0.19, ry), bg=C_PANEL, text_scale=0.85, on_click=minus_fn, z=-0.03)
                lbl = Text(parent=self, text="", position=(0.31, ry, -0.03), origin=(0, 0), scale=0.82, color=C_CYAN)
                make_button(self, text="+", size=(0.06, 0.042), pos=(0.43, ry), bg=C_PANEL, text_scale=0.85, on_click=plus_fn, z=-0.03)
                self.row_buttons[key] = lbl

        make_button(self, text="Áp dụng & Quay lại", size=(0.34, 0.060), pos=(0, -0.355), bg=C_GREEN_DARK, on_click=self.close, z=-0.03)

    def open(self, return_to: str = "main"):
        self.return_to = return_to
        self.cb["play_sfx"]("ui_click")
        self._refresh_labels()
        self.enabled = True

    def close(self):
        self.cb["play_sfx"]("ui_click")
        self.settings.save()
        self.cb["apply_settings"]()
        self.enabled = False
        self.cb["on_sub_menu_closed"](self.return_to)

    def _refresh_labels(self):
        self.row_buttons["res"].text = self.settings.resolution
        self.row_buttons["full"].text = "BẬT" if self.settings.fullscreen else "TẮT"
        self.row_buttons["qual"].text = self.settings.graphics_quality
        self.row_buttons["shad"].text = "BẬT" if self.settings.shadows else "TẮT"
        self.row_buttons["vol"].text = f"{int(round(self.settings.volume * 100))}%"
        self.row_buttons["sens"].text = f"{self.settings.mouse_sensitivity:.1f}x"
        self.row_buttons["fps"].text = "Không giới hạn" if self.settings.fps_limit == 0 else f"{self.settings.fps_limit} FPS"
        self.row_buttons["showfps"].text = "HIỆN" if self.settings.show_fps else "ẨN"
        t_lbl = "1.0x (20p/ngày)" if self.settings.time_speed == 1.0 else f"{self.settings.time_speed:.1f}x"
        self.row_buttons["time"].text = t_lbl

    def _cycle_res(self):
        idx = (RESOLUTIONS.index(self.settings.resolution) + 1) % len(RESOLUTIONS)
        self.settings.resolution = RESOLUTIONS[idx]
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _toggle_fullscreen(self):
        self.settings.fullscreen = not self.settings.fullscreen
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _cycle_quality(self):
        idx = (QUALITY_LEVELS.index(self.settings.graphics_quality) + 1) % len(QUALITY_LEVELS)
        self.settings.graphics_quality = QUALITY_LEVELS[idx]
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _toggle_shadows(self):
        self.settings.shadows = not self.settings.shadows
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _dec_vol(self):
        self.settings.volume = max(0.0, round(self.settings.volume - 0.1, 2))
        self.cb["apply_settings"]()
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _inc_vol(self):
        self.settings.volume = min(1.0, round(self.settings.volume + 0.1, 2))
        self.cb["apply_settings"]()
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _dec_sens(self):
        self.settings.mouse_sensitivity = max(0.3, round(self.settings.mouse_sensitivity - 0.1, 1))
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _inc_sens(self):
        self.settings.mouse_sensitivity = min(2.0, round(self.settings.mouse_sensitivity + 0.1, 1))
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _cycle_fps(self):
        idx = (FPS_OPTIONS.index(self.settings.fps_limit) + 1) % len(FPS_OPTIONS)
        self.settings.fps_limit = FPS_OPTIONS[idx]
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _toggle_show_fps(self):
        self.settings.show_fps = not self.settings.show_fps
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")

    def _cycle_time(self):
        idx = (TIME_SPEEDS.index(self.settings.time_speed) + 1) % len(TIME_SPEEDS)
        self.settings.time_speed = TIME_SPEEDS[idx]
        self._refresh_labels()
        self.cb["play_sfx"]("ui_click")


class ExitConfirmUI(Entity):
    """Hộp thoại 3 lựa chọn khi thoát game: Lưu & Thoát / Thoát không lưu / Hủy."""

    def __init__(self, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-10)
        self.cb = callbacks
        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 200), z=1, unlit=True)
        make_panel(self, size=(0.64, 0.36), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Text(parent=self, text="THOÁT TRÒ CHƠI", position=(0, 0.125, -0.02), origin=(0, 0), scale=1.1, color=C_GOLD)
        self.msg_txt = Text(parent=self, text="Bạn muốn lưu tiến trình trước khi thoát?", position=(0, 0.045, -0.02), origin=(0, 0), scale=0.80, color=C_TEXT)

        make_button(self, text="Lưu & Thoát", size=(0.18, 0.055), pos=(-0.20, -0.085), bg=C_GREEN_DARK, text_scale=0.72, on_click=self._save_and_quit, z=-0.03)
        make_button(self, text="Không lưu", size=(0.18, 0.055), pos=(0.0, -0.085), bg=C_RED_DARK, text_scale=0.72, on_click=application.quit, z=-0.03)
        make_button(self, text="Hủy", size=(0.18, 0.055), pos=(0.20, -0.085), bg=C_CARD, text_scale=0.72, on_click=self.close, z=-0.03)

    def open(self):
        self.msg_txt.text = "Bạn muốn lưu tiến trình trước khi thoát?"
        self.msg_txt.color = C_TEXT
        self.enabled = True

    def close(self):
        self.enabled = False

    def _save_and_quit(self):
        ok = self.cb["save_game"]()
        if ok:
            application.quit()
        else:
            self.msg_txt.text = "Lưu game thất bại! Không thể thoát tự động."
            self.msg_txt.color = C_AMBER


class MainMenuUI(Entity):
    def __init__(self, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=True, z=-7)
        self.cb = callbacks

        self.panel = make_panel(self, size=(0.54, 0.88), pos=(-0.44, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Entity(
            parent=self.panel,
            model="quad",
            position=(0, 0.30, -0.02),
            scale=(0.46, 0.115, 1),
            texture="assets/textures/shop_banner.png",
            unlit=True,
        )
        Text(
            parent=self.panel,
            text="PHIÊN BẢN V4.1 — STABILITY & INTEGRATION",
            position=(0, 0.215, -0.02),
            origin=(0, 0),
            scale=0.66,
            color=C_CYAN,
        )

        self.btn_continue = make_button(
            self.panel,
            text="Continue (Tiếp tục)",
            size=(0.42, 0.068),
            pos=(0, 0.11),
            bg=C_GREEN_DARK,
            text_scale=0.86,
            on_click=self._on_continue,
            z=-0.03,
        )
        self.save_hint = Text(parent=self.panel, text="", position=(0, 0.055, -0.03), origin=(0, 0), scale=0.66, color=C_MUTED)

        make_button(self.panel, text="New Game (Chơi mới)", size=(0.42, 0.068), pos=(0, -0.02), bg=C_BLUE, text_scale=0.86, on_click=self._on_new_game, z=-0.03)
        make_button(self.panel, text="Settings (Cài đặt)", size=(0.42, 0.068), pos=(0, -0.11), bg=C_CARD, text_scale=0.86, on_click=Func(self.cb["open_settings"], "main"), z=-0.03)
        make_button(self.panel, text="How to Play (Hướng dẫn)", size=(0.42, 0.068), pos=(0, -0.20), bg=C_CARD, text_scale=0.86, on_click=Func(self.cb["open_how_to_play"], "main"), z=-0.03)
        make_button(self.panel, text="Exit Game (Thoát)", size=(0.42, 0.068), pos=(0, -0.31), bg=C_RED_DARK, text_scale=0.86, on_click=application.quit, z=-0.03)

        self.refresh_save_status()

    def refresh_save_status(self):
        has_save = os.path.exists(SAVE_FILE) or os.path.exists(SAVE_FILE + ".bak")
        self.btn_continue.disabled = not has_save
        self.btn_continue.color = C_GREEN_DARK if has_save else C_PANEL
        self.btn_continue.text_color = C_TEXT if has_save else C_MUTED
        self.save_hint.text = "Đã tìm thấy dữ liệu lưu (tcg_save.json)" if has_save else "Chưa có file lưu game"

    def open(self):
        self.refresh_save_status()
        self.enabled = True
        self.panel.x = -0.52
        self.panel.animate_x(-0.44, duration=0.22, curve=curve.out_cubic)

    def _on_continue(self):
        if os.path.exists(SAVE_FILE) or os.path.exists(SAVE_FILE + ".bak"):
            self.cb["play_sfx"]("ui_click")
            self.cb["start_game"](load_save=True)

    def _on_new_game(self):
        self.cb["play_sfx"]("ui_click")
        if os.path.exists(SAVE_FILE) or os.path.exists(SAVE_FILE + ".bak"):
            show_confirm(
                "Chơi mới?",
                "Đã có dữ liệu lưu.\nBắt đầu game mới sẽ ghi đè khi bạn lưu lại!",
                on_confirm=lambda: self.cb["start_game"](load_save=False),
            )
        else:
            self.cb["start_game"](load_save=False)


class PauseMenuUI(Entity):
    def __init__(self, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-7)
        self.cb = callbacks
        self.exit_confirm = ExitConfirmUI(callbacks)

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 200), z=1, unlit=True)
        make_panel(self, size=(0.48, 0.68), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Text(parent=self, text="TẠM DỪNG", position=(0, 0.275, -0.02), origin=(0, 0), scale=1.25, color=C_GOLD)

        items = [
            ("Tiếp tục chơi [Esc]", C_GREEN_DARK, self.close),
            ("Lưu Game [F5]", C_BLUE, self._save_and_notify),
            ("Cài đặt", C_CARD, Func(self.cb["open_settings"], "pause")),
            ("Hướng dẫn chơi", C_CARD, Func(self.cb["open_how_to_play"], "pause")),
            ("Về Menu chính", C_AMBER, self._back_to_main),
            ("Thoát Game", C_RED_DARK, self._ask_exit),
        ]
        for i, (lbl, col, fn) in enumerate(items):
            tc = color.rgb32(15, 23, 42) if col == C_AMBER else C_TEXT
            make_button(self, text=lbl, size=(0.38, 0.062), pos=(0, 0.175 - i * 0.082), bg=col, text_color=tc, text_scale=0.82, on_click=fn, z=-0.03)

    def open(self):
        self.cb["play_sfx"]("ui_click")
        self.enabled = True
        self.cb["set_player_active"](False)

    def close(self):
        self.exit_confirm.close()
        self.cb["play_sfx"]("ui_click")
        self.enabled = False
        self.cb["set_player_active"](True)

    def _save_and_notify(self):
        self.cb["save_game"]()

    def _ask_exit(self):
        self.cb["play_sfx"]("ui_click")
        self.exit_confirm.open()

    def _back_to_main(self):
        self.cb["play_sfx"]("ui_click")
        if self.cb.get("has_unsaved_changes") and self.cb["has_unsaved_changes"]():
            show_confirm(
                "Chưa lưu game!",
                "Bạn có thay đổi chưa lưu.\nQuay về Menu sẽ mất tiến trình chưa lưu!\n\nVẫn tiếp tục?",
                on_confirm=self._do_return_to_main,
            )
        else:
            self._do_return_to_main()

    def _do_return_to_main(self):
        self.exit_confirm.close()
        self.enabled = False
        self.cb["return_to_main_menu"]()
