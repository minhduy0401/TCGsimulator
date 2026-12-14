"""Giao diện Máy POS Thanh Toán Thu Ngân V4.1 (quét sản phẩm, tiền mặt trả tiền thừa hoặc thẻ)."""
from ursina import Entity, Func, Quad, Text, camera, color, destroy

from systems.checkout_system import CheckoutState, CheckoutSystem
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


class CheckoutUI(Entity):
    """Giao diện POS thực tế khi người chơi tương tác quầy thu ngân."""

    def __init__(self, checkout_sys: CheckoutSystem, callbacks: dict):
        super().__init__(parent=camera.ui, enabled=False, z=-6)
        self.checkout_sys = checkout_sys
        self.cb = callbacks
        self.counter = None
        self.customer = None
        self.cash_tendered = 0.0
        self._dynamic: list[Entity] = []
        self._processing_lock = False

        Entity(parent=self, model="quad", scale=(2.8, 1.6), color=color.rgba32(4, 8, 18, 205), z=1, unlit=True)
        make_panel(self, size=(0.88, 0.72), pos=(0, 0), radius=0.04, bg=C_BG_DEEP, z=0)
        Text(parent=self, text="MÁY POS THU NGÂN", position=(0, 0.305, -0.02), origin=(0, 0), scale=1.18, color=C_GOLD)
        self.tx_label = Text(parent=self, text="", position=(0, 0.255, -0.02), origin=(0, 0), scale=0.78, color=C_CYAN)

        make_panel(self, size=(0.80, 0.28), pos=(0, 0.08), radius=0.05, bg=C_PANEL, shadow=False, z=-0.01)
        self.total_label = Text(parent=self, text="Tổng tiền: $0.00", position=(-0.37, -0.10, -0.02), scale=1.08, color=C_GREEN)
        self.status_label = Text(parent=self, text="", position=(0.37, -0.10, -0.02), origin=(0.5, 0), scale=0.80, color=C_GOLD)

        self.btn_scan = make_button(self, text="Quét mã sản phẩm", size=(0.36, 0.056), pos=(-0.20, -0.18), bg=C_BLUE, text_scale=0.78, on_click=self.scan_next, z=-0.03)
        self.btn_card = make_button(self, text="Thanh toán Thẻ (POS)", size=(0.36, 0.056), pos=(0.20, -0.18), bg=C_GREEN_DARK, text_scale=0.78, on_click=self.pay_card, z=-0.03)
        self.btn_cash = make_button(self, text="Thanh toán Tiền mặt", size=(0.36, 0.056), pos=(-0.20, -0.255), bg=C_AMBER, text_color=color.rgb32(15, 23, 42), text_scale=0.78, on_click=self.choose_cash, z=-0.03)
        self.btn_cancel = make_button(self, text="Hủy & Quay lại [Esc]", size=(0.36, 0.056), pos=(0.20, -0.255), bg=C_RED_DARK, text_scale=0.78, on_click=self.cancel, z=-0.03)

    def _clear_dynamic(self):
        for e in self._dynamic:
            destroy(e)
        self._dynamic.clear()

    def open(self, counter, customer):
        if customer is None or getattr(customer, "paid", False):
            self.cb.get("notify") and self.cb["notify"]("Khách hàng này đã thanh toán hoặc rời quầy.")
            return
        self._processing_lock = False
        self.counter = counter
        self.customer = customer
        tx = self.checkout_sys.begin_transaction(customer, by_staff=False)
        if tx is None:
            return
        self.cash_tendered = round(tx.total, 2)
        self.enabled = True
        self.cb["set_player_active"](False)
        self.refresh()

    def refresh(self):
        self._clear_dynamic()
        tx = self.checkout_sys.current_transaction
        if tx is None:
            return

        self.tx_label.text = f"Mã giao dịch: {tx.transaction_id}  |  Khách: {getattr(self.customer, 'customer_id', '')}"
        self.total_label.text = f"Tổng tiền: ${tx.total:.2f}"

        for i, item in enumerate(tx.items[:4]):
            iy = 0.175 - i * 0.058
            row = make_panel(self, size=(0.74, 0.048), pos=(0, iy), radius=0.12, bg=C_CARD, shadow=False, z=-0.02)
            mark = "[ĐÃ QUÉT]" if item.scanned else "[CHỜ QUÉT]"
            col = C_GREEN if item.scanned else C_AMBER
            self._dynamic.append(row)
            self._dynamic.append(Text(parent=row, text=f"{item.name} ×{item.quantity}", position=(-0.34, 0, -0.02), origin=(-0.5, 0), scale=0.74, color=C_TEXT))
            self._dynamic.append(Text(parent=row, text=f"${item.subtotal:.2f}", position=(0.12, 0, -0.02), origin=(0.5, 0), scale=0.76, color=C_GOLD))
            self._dynamic.append(Text(parent=row, text=mark, position=(0.34, 0, -0.02), origin=(0.5, 0), scale=0.70, color=col))

        if tx.state == CheckoutState.PROCESSING_CASH:
            self.status_label.text = "Chế độ: Tiền mặt"
            self.btn_scan.enabled = False
            self.btn_card.enabled = False
            self.btn_cash.enabled = False

            # Nút chọn số tiền khách đưa & xác nhận trả tiền thừa
            presets = sorted({round(tx.total, 2), float(int(tx.total // 5 + 1) * 5), float(int(tx.total // 10 + 1) * 10), float(int(tx.total // 20 + 1) * 20)})
            for i, amt in enumerate(presets[:4]):
                b = make_button(
                    self,
                    text=f"Khách đưa ${amt:.0f}",
                    size=(0.17, 0.048),
                    pos=(-0.27 + i * 0.18, -0.18),
                    bg=C_BLUE if abs(self.cash_tendered - amt) < 0.01 else C_CARD,
                    text_scale=0.68,
                    on_click=Func(self._set_cash, amt),
                    z=-0.04,
                )
                self._dynamic.append(b)
            change = max(0.0, round(self.cash_tendered - tx.total, 2))
            self._dynamic.append(Text(parent=self, text=f"Tiền thừa trả khách: ${change:.2f}", position=(-0.37, -0.255, -0.03), scale=0.84, color=C_CYAN))
            confirm = make_button(self, text="Xác nhận Thu tiền", size=(0.24, 0.052), pos=(0.16, -0.11), bg=C_GREEN_DARK, text_scale=0.76, on_click=self.confirm_cash, z=-0.04)
            self._dynamic.append(confirm)
        else:
            all_scanned = tx.all_scanned
            self.status_label.text = "Sẵn sàng thanh toán" if all_scanned else "Hãy quét mã từng món"
            self.btn_scan.enabled = not all_scanned
            self.btn_card.enabled = all_scanned
            self.btn_cash.enabled = all_scanned

    def scan_next(self):
        if self.checkout_sys.scan_next_item():
            self.refresh()

    def choose_cash(self):
        if self.checkout_sys.request_payment("cash"):
            self.cb["play_sfx"]("ui_click")
            self.refresh()

    def _set_cash(self, amount: float):
        self.cash_tendered = amount
        self.cb["play_sfx"]("ui_click")
        self.refresh()

    def confirm_cash(self):
        if self._processing_lock:
            return
        self._processing_lock = True
        try:
            ok, _ = self.checkout_sys.process_cash_payment(self.cash_tendered)
            if ok:
                self._finish_customer()
        finally:
            self._processing_lock = False

    def pay_card(self):
        if self._processing_lock:
            return
        self._processing_lock = True
        try:
            if not self.checkout_sys.request_payment("card"):
                return
            if self.checkout_sys.process_card_payment():
                self._finish_customer()
        finally:
            self._processing_lock = False

    def _finish_customer(self):
        if self.counter and self.customer:
            if self.customer in self.counter.queue:
                self.counter.queue.remove(self.customer)
            self.customer.leave_shop("Cảm ơn chủ tiệm!")
        self._clear_dynamic()
        self.counter = None
        self.customer = None
        self.enabled = False
        self.cb["set_player_active"](True)

    def cancel(self):
        self.checkout_sys.cancel_transaction()
        self._clear_dynamic()
        self.counter = None
        self.customer = None
        self.enabled = False
        self.cb["play_sfx"]("ui_click")
        self.cb["set_player_active"](True)
