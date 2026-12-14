"""
Hệ thống thanh toán POS V4.1.
Luồng giao dịch thống nhất cho cả thu ngân thủ công (POS UI) và nhân viên tự động.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

from core.logger import game_logger, log_transaction
from systems.game_data import GameState


class CheckoutState(Enum):
    IDLE = auto()
    SCANNING = auto()
    AWAITING_PAYMENT = auto()
    PROCESSING_CASH = auto()
    PROCESSING_CARD = auto()
    COMPLETE = auto()
    CANCELLED = auto()


@dataclass
class TransactionItem:
    """Một mặt hàng trong giao dịch."""
    name: str
    price: float
    quantity: int = 1
    item_type: str = "pack"   # "pack" | "single_card"
    scanned: bool = False

    @property
    def subtotal(self) -> float:
        return round(self.price * self.quantity, 2)


@dataclass
class Transaction:
    """Giao dịch thanh toán đầy đủ."""
    transaction_id: str
    items: list[TransactionItem] = field(default_factory=list)
    state: CheckoutState = CheckoutState.IDLE
    payment_method: str = ""   # "cash" | "card"
    total: float = 0.0
    cash_given: float = 0.0
    change_due: float = 0.0
    is_recorded: bool = False
    customer_ref: object = None
    by_staff: bool = False

    def calculate_total(self) -> float:
        self.total = round(sum(it.subtotal for it in self.items), 2)
        return self.total

    def calculate_change(self, cash_given: float) -> float:
        self.cash_given = round(float(cash_given), 2)
        self.change_due = round(self.cash_given - self.total, 2)
        return self.change_due

    @property
    def all_scanned(self) -> bool:
        return all(it.scanned for it in self.items)


class CheckoutSystem:
    """
    Xử lý giao dịch thanh toán thống nhất với Transaction ID duy nhất.
    Mỗi giao dịch và mỗi khách hàng chỉ được ghi nhận thanh toán đúng 1 lần.
    """

    def __init__(self, state: GameState, callbacks: dict):
        self.game_state = state
        self.cb = callbacks
        self.current_transaction: Transaction | None = None
        self._tx_counter = 0
        self._recorded_tx_ids: set[str] = set()
        game_logger.info("💳 CheckoutSystem initialized")

    def _new_tx_id(self) -> str:
        self._tx_counter += 1
        return f"TX-{self._tx_counter:05d}"

    def begin_transaction(self, customer, by_staff: bool = False) -> Transaction | None:
        """Bắt đầu giao dịch cho một khách hàng (từ chối nếu khách đã thanh toán)."""
        if getattr(customer, "paid", False):
            game_logger.warning("⚠️ Refused checkout for already-paid customer")
            return None

        if self.current_transaction and self.current_transaction.state not in (
            CheckoutState.COMPLETE, CheckoutState.CANCELLED
        ):
            game_logger.warning("⚠️ Existing transaction cancelled before new one")
            self.cancel_transaction()

        tx = Transaction(transaction_id=self._new_tx_id(), customer_ref=customer, by_staff=by_staff)

        if hasattr(customer, "get_pending_cart"):
            cart = customer.get_pending_cart()
            if cart and cart["quantity"] > 0:
                tx.items.append(TransactionItem(
                    name=cart["item_name"],
                    price=float(cart["unit_price"]),
                    quantity=int(cart["quantity"]),
                    item_type=cart["item_type"],
                    scanned=by_staff,
                ))
        else:
            cart_value = float(getattr(customer, "cart_value", 0.0))
            bought_single = bool(getattr(customer, "bought_single", False))
            item_type = "single_card" if bought_single else "pack"
            item_name = getattr(customer, "cart_item_name", "Pack")
            if cart_value > 0:
                tx.items.append(TransactionItem(
                    name=item_name,
                    price=cart_value,
                    quantity=1,
                    item_type=item_type,
                    scanned=by_staff,
                ))

        tx.calculate_total()
        tx.state = CheckoutState.SCANNING
        self.current_transaction = tx
        game_logger.info(f"💳 Transaction {tx.transaction_id} started: ${tx.total:.2f}")
        return tx

    def scan_next_item(self) -> bool:
        """Quét sản phẩm tiếp theo trên máy POS."""
        tx = self.current_transaction
        if not tx or tx.state != CheckoutState.SCANNING:
            return False
        for it in tx.items:
            if not it.scanned:
                it.scanned = True
                self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
                return True
        return False

    def scan_item(self, name: str, price: float, item_type: str = "pack") -> bool:
        if not self.current_transaction or self.current_transaction.state != CheckoutState.SCANNING:
            return False
        self.current_transaction.items.append(
            TransactionItem(name=name, price=price, item_type=item_type, scanned=True)
        )
        self.current_transaction.calculate_total()
        self.cb.get("play_sfx") and self.cb["play_sfx"]("ui_click")
        return True

    def request_payment(self, method: str = "card") -> bool:
        if not self.current_transaction or self.current_transaction.state != CheckoutState.SCANNING:
            return False
        for it in self.current_transaction.items:
            it.scanned = True
        self.current_transaction.payment_method = method
        self.current_transaction.state = (
            CheckoutState.PROCESSING_CASH if method == "cash" else CheckoutState.PROCESSING_CARD
        )
        return True

    def process_cash_payment(self, cash_given: float) -> tuple[bool, float]:
        tx = self.current_transaction
        if not tx or tx.state != CheckoutState.PROCESSING_CASH:
            return False, 0.0
        if cash_given < tx.total:
            return False, 0.0
        change = tx.calculate_change(cash_given)
        return self._finalize(tx), change

    def process_card_payment(self) -> bool:
        tx = self.current_transaction
        if not tx or tx.state != CheckoutState.PROCESSING_CARD:
            return False
        return self._finalize(tx)

    def complete_checkout_for_customer(
        self,
        customer,
        method: str = "card",
        cash_given: float | None = None,
        by_staff: bool = False,
    ) -> tuple[bool, Transaction | None]:
        """Một luồng thanh toán hoàn chỉnh duy nhất cho khách hàng."""
        tx = self.begin_transaction(customer, by_staff=by_staff)
        if tx is None:
            return False, None
        if not self.request_payment(method):
            self.cancel_transaction()
            return False, None
        if method == "cash":
            given = tx.total if cash_given is None else float(cash_given)
            ok, _ = self.process_cash_payment(given)
            return ok, tx if ok else None
        ok = self.process_card_payment()
        return ok, tx if ok else None

    def _finalize(self, tx: Transaction) -> bool:
        """Ghi nhận doanh thu, EXP, danh tiếng và nhiệm vụ đúng 1 lần duy nhất."""
        if tx.is_recorded or tx.transaction_id in self._recorded_tx_ids:
            game_logger.warning(f"⚠️ Transaction {tx.transaction_id} already recorded!")
            return False

        cust = tx.customer_ref
        if cust is not None and getattr(cust, "paid", False):
            game_logger.warning(f"⚠️ Customer already paid before {tx.transaction_id}!")
            return False

        if cust is not None and hasattr(cust, "commit_purchase"):
            if not cust.commit_purchase(tx.transaction_id):
                return False

        tx.is_recorded = True
        tx.state = CheckoutState.COMPLETE
        self._recorded_tx_ids.add(tx.transaction_id)
        if self.current_transaction is tx:
            self.current_transaction = None

        self.game_state.money = round(self.game_state.money + tx.total, 2)
        self.game_state.daily_customers_served += 1
        self.game_state.total_customers_served += 1

        total_packs_sold = 0
        xp_gained = 0
        for item in tx.items:
            if item.item_type == "single_card":
                self.game_state.daily_single_rev = round(self.game_state.daily_single_rev + item.subtotal, 2)
                xp_gained += 25 * item.quantity
            else:
                self.game_state.daily_pack_rev = round(self.game_state.daily_pack_rev + item.subtotal, 2)
                xp_gained += 8 * item.quantity
                total_packs_sold += item.quantity

        if xp_gained > 0:
            self.game_state.add_xp(xp_gained)

        # Cập nhật inventory cart tracking, ReputationSystem và QuestSystem đúng 1 lần
        if cust is not None and hasattr(cust, "customer_id"):
            try:
                self.game_state.inventory.commit_cart(cust.customer_id)
            except Exception:
                pass
        try:
            self.game_state.reputation.on_customer_happy(self.game_state.day)
            self.game_state.quests.on_customer_served(1)
            self.game_state.quests.on_revenue_earned(tx.total)
            if total_packs_sold > 0:
                self.game_state.quests.on_pack_sold(total_packs_sold)
            if xp_gained > 0:
                self.game_state.quests.on_xp_earned(xp_gained)
            self.game_state.quests.on_first_checkout()
            self.game_state.quests.on_money_updated(self.game_state.money)
        except Exception:
            pass

        log_transaction(tx.total, f"{tx.transaction_id} via {tx.payment_method}")
        self.cb.get("play_sfx") and self.cb["play_sfx"]("checkout")
        self.cb.get("update_hud") and self.cb["update_hud"]()
        prefix = "[Thu ngân tự động]" if tx.by_staff else f"[{tx.payment_method.upper()}]"
        change_txt = f" | Tiền thừa: ${tx.change_due:.2f}" if tx.change_due > 0 else ""
        self.cb.get("notify") and self.cb["notify"](
            f"{prefix} Thu +${tx.total:.2f}{change_txt}",
            kind="success",
        )
        game_logger.info(f"✅ Transaction {tx.transaction_id} complete: ${tx.total:.2f} ({tx.payment_method})")
        return True

    def cancel_transaction(self):
        if not self.current_transaction:
            return
        if self.current_transaction.state != CheckoutState.COMPLETE:
            self.current_transaction.state = CheckoutState.CANCELLED
        game_logger.info(f"❌ Transaction {self.current_transaction.transaction_id} cancelled")
        self.current_transaction = None

    @property
    def is_busy(self) -> bool:
        return (
            self.current_transaction is not None
            and self.current_transaction.state not in (CheckoutState.COMPLETE, CheckoutState.CANCELLED)
        )
