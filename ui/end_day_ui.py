"""Báo cáo tổng kết cuối ngày kinh doanh V4.1 (chỉ hiển thị; quyết toán qua GameState.settle_day)."""
from ursina import Entity, Text, camera, color

from systems.game_data import GameState
from ui.theme import (
    C_BG_DEEP,
    C_BORDER,
    C_CYAN,
    C_GOLD,
    C_GREEN,
    C_GREEN_DARK,
    C_MUTED,
    C_RED,
    C_TEXT,
    make_button,
    make_panel,
)


class EndDayUI(Entity):
    def __init__(self, state: GameState, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-6)
        self.state = state
        self.cb = callbacks
        self._advancing_day = False

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 210), z=1, unlit=True)
        make_panel(self, size=(0.96, 0.76), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Entity(parent=self, model="quad", position=(0, 0.275, -0.01), scale=(0.86, 0.002, 1), color=C_BORDER, unlit=True)

        self.title = Text(parent=self, text="", position=(0, 0.315, -0.02), scale=1.22, origin=(0, 0), color=C_GOLD)
        self.body = Text(parent=self, text="", position=(0, 0.055, -0.02), scale=0.92, origin=(0, 0), color=C_TEXT)
        self.compare_label = Text(parent=self, text="", position=(0, -0.145, -0.02), scale=0.82, origin=(0, 0), color=C_CYAN)
        self.net_label = Text(parent=self, text="", position=(0, -0.195, -0.02), scale=1.15, origin=(0, 0), color=C_GREEN)

        self.btn_next_day = make_button(
            self,
            text="Lưu Game & Sang Ngày Mới >>",
            size=(0.46, 0.068),
            pos=(0, -0.295),
            bg=C_GREEN_DARK,
            text_color=C_TEXT,
            text_scale=0.86,
            on_click=self.start_next_day,
            z=-0.03,
        )

    def show_summary(self):
        """Hiển thị kết quả quyết toán ngày (gọi GameState.settle_day() idempotent)."""
        self._advancing_day = False
        settlement = self.state.settle_day(rent=25.0)

        self.title.text = f"TỔNG KẾT KINH DOANH NGÀY {settlement['day']}"
        body = (
            f"Khách hàng đã phục vụ:        {settlement['customers']} khách\n"
            f"Doanh thu bán gói bài:        +${settlement['pack_rev']:.2f}\n"
            f"Doanh thu bán thẻ hiếm:       +${settlement['single_rev']:.2f}\n"
            f"Phí thuê bàn đấu bài:         +${settlement['table_rev']:.2f}\n"
            f"--------------------------------------------------\n"
            f"Chi phí nhập hàng / nâng cấp: -${settlement['goods_expense']:.2f}\n"
            f"Tiền thuê mặt bằng:           -${settlement['rent']:.2f}\n"
            f"Lương nhân viên:              -${settlement['salary']:.2f}\n"
        )
        if settlement.get("rep_label"):
            body += f"Danh tiếng:                   {settlement['rep_label']} ({settlement['rep_score']:.0f}/100)\n"
        body += f"Số dư hiện tại:               ${settlement['balance']:.2f}"
        self.body.text = body

        prev_profit = settlement.get("prev_profit")
        net = float(settlement["net_profit"])
        if prev_profit is not None:
            diff = round(net - float(prev_profit), 2)
            sign = "+" if diff >= 0 else ""
            self.compare_label.text = f"So với ngày trước (${prev_profit:.2f}): {sign}${diff:.2f}"
            self.compare_label.color = C_GREEN if diff >= 0 else C_RED
        else:
            self.compare_label.text = "Ngày kinh doanh đầu tiên được ghi nhận"
            self.compare_label.color = C_MUTED

        self.net_label.text = f"LỢI NHUẬN RÒNG: {'+' if net >= 0 else ''}${net:.2f}"
        self.net_label.color = C_GREEN if net >= 0 else C_RED
        self.enabled = True
        self.cb["set_player_active"](False)

    def start_next_day(self):
        if self._advancing_day or not self.enabled:
            return
        self._advancing_day = True
        self.cb["play_sfx"]("ui_click")
        self.state.day += 1
        self.state.reset_daily_stats()
        self.state.roll_hot_element()
        self.enabled = False
        self.cb["on_new_day_started"]()
        self.cb["set_player_active"](True)
