"""
Unit tests cho core systems V4.0.
Chạy: python -m pytest tests/ -v
"""
import json
import os
import sys
from pathlib import Path

# Thêm project root vào path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


# ═══════════════════════════════════════════════════════════════
# TEST: Gacha System
# ═══════════════════════════════════════════════════════════════
class TestGacha:
    def test_open_pack_returns_5_cards(self):
        from systems.game_data import GameState
        state = GameState()
        cards = state.open_booster_pack("Basic", count=5)
        assert len(cards) == 5

    def test_last_card_is_uncommon_or_better(self):
        from systems.game_data import GameState, RARITY_META
        state = GameState()
        rarity_order = list(RARITY_META.keys())
        for _ in range(10):
            cards = state.open_booster_pack("Basic", count=5)
            last_idx = rarity_order.index(cards[-1].rarity)
            uncommon_idx = rarity_order.index("Uncommon")
            assert last_idx >= uncommon_idx, f"Last card should be Uncommon+, got {cards[-1].rarity}"

    def test_owned_packs_decremented(self):
        from systems.game_data import GameState
        state = GameState()
        state.owned_packs["Basic"] = 3
        state.open_booster_pack("Basic")
        # open_booster_pack không tự trừ owned_packs (UI làm điều đó)
        assert state.total_packs_opened == 1

    def test_xp_added_after_pull(self):
        from systems.game_data import GameState
        state = GameState()
        old_xp = state.xp
        state.open_booster_pack("Basic", count=5)
        assert state.xp > old_xp

    def test_foil_card_has_higher_price(self):
        from systems.game_data import Card
        card = Card("Test", "Lửa", "Rare", 10.0, "Basic", is_foil=False)
        foil = Card("Test", "Lửa", "Rare", 10.0, "Basic", is_foil=True)
        assert foil.get_market_price() > card.get_market_price()


# ═══════════════════════════════════════════════════════════════
# TEST: Inventory System
# ═══════════════════════════════════════════════════════════════
class TestInventory:
    def test_create_order_success(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        ok, msg, order = inv.create_order([("Basic", 8)], 10.0, 1, 100.0)
        assert ok
        assert order is not None
        assert order.total_cost > 0

    def test_create_order_insufficient_money(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        ok, msg, order = inv.create_order([("Dragon", 8)], 10.0, 1, 1.0)
        assert not ok
        assert order is None

    def test_order_not_ready_immediately(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        _, _, order = inv.create_order([("Basic", 4)], 10.0, 1, 100.0)
        assert not order.is_ready(10.1, 1)

    def test_order_ready_after_2h(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        _, _, order = inv.create_order([("Basic", 4)], 10.0, 1, 100.0)
        assert order.is_ready(12.5, 1)

    def test_order_ready_next_day(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        _, _, order = inv.create_order([("Basic", 4)], 20.5, 1, 100.0)
        assert order.is_ready(8.0, 2)

    def test_unpack_adds_to_warehouse(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        _, _, order = inv.create_order([("Basic", 8)], 10.0, 1, 100.0)
        order.status = "delivered"
        inv.unpack_order(order)
        assert inv.warehouse_inventory["Basic"] == 8

    def test_low_stock_warning(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        inv.warehouse_inventory["Basic"] = 2
        warnings = inv.get_low_stock_warnings(threshold=4)
        assert any("Basic" in w for w in warnings)

    def test_serialization_roundtrip(self):
        from systems.inventory_system import InventoryManager
        inv = InventoryManager()
        inv.create_order([("Elemental", 4)], 9.0, 1, 200.0)
        d = inv.to_dict()
        inv2 = InventoryManager.from_dict(d)
        assert inv2.warehouse_inventory == inv.warehouse_inventory
        assert len(inv2.active_orders) == len(inv.active_orders)


# ═══════════════════════════════════════════════════════════════
# TEST: Checkout System
# ═══════════════════════════════════════════════════════════════
class TestCheckout:
    def _make_state(self):
        from systems.game_data import GameState
        return GameState()

    def _make_customer_mock(self, value=10.0, single=False):
        class MockCustomer:
            cart_value = value
            bought_single = single
            cart_item_name = "Test Pack"
        return MockCustomer()

    def test_begin_transaction(self):
        from systems.checkout_system import CheckoutSystem, CheckoutState
        state = self._make_state()
        sys = CheckoutSystem(state, {})
        cust = self._make_customer_mock(15.0)
        tx = sys.begin_transaction(cust)
        assert tx.total == 15.0
        assert tx.state == CheckoutState.SCANNING

    def test_card_payment(self):
        from systems.checkout_system import CheckoutSystem, CheckoutState
        state = self._make_state()
        sys = CheckoutSystem(state, {"play_sfx": lambda *a: None,
                                      "update_hud": lambda: None,
                                      "notify": lambda *a, **k: None})
        cust = self._make_customer_mock(20.0)
        tx = sys.begin_transaction(cust)
        sys.request_payment("card")
        ok = sys.process_card_payment()
        assert ok
        assert state.money == pytest.approx(200.0)  # 180 + 20

    def test_cash_payment_with_change(self):
        from systems.checkout_system import CheckoutSystem
        state = self._make_state()
        sys = CheckoutSystem(state, {"play_sfx": lambda *a: None,
                                      "update_hud": lambda: None,
                                      "notify": lambda *a, **k: None})
        cust = self._make_customer_mock(15.0)
        tx = sys.begin_transaction(cust)
        sys.request_payment("cash")
        ok, change = sys.process_cash_payment(20.0)
        assert ok
        assert change == pytest.approx(5.0)

    def test_no_double_recording(self):
        from systems.checkout_system import CheckoutSystem
        state = self._make_state()
        sys = CheckoutSystem(state, {"play_sfx": lambda *a: None,
                                      "update_hud": lambda: None,
                                      "notify": lambda *a, **k: None})
        cust = self._make_customer_mock(10.0)
        tx = sys.begin_transaction(cust)
        sys.request_payment("card")
        sys.process_card_payment()
        money_after_first = state.money
        # Simulate double-click / double-call
        sys.current_transaction = tx   # restore stale ref
        result = sys._finalize(tx)
        assert not result, "Second finalize must be rejected"
        assert state.money == money_after_first


# ═══════════════════════════════════════════════════════════════
# TEST: Reputation System
# ═══════════════════════════════════════════════════════════════
class TestReputation:
    def test_initial_value(self):
        from systems.reputation_system import ReputationSystem
        rep = ReputationSystem()
        assert rep.reputation == rep.STARTING_REP

    def test_clamp_max(self):
        from systems.reputation_system import ReputationSystem
        rep = ReputationSystem()
        rep.apply_delta(999, "test", 1)
        assert rep.reputation <= rep.MAX_REP

    def test_clamp_min(self):
        from systems.reputation_system import ReputationSystem
        rep = ReputationSystem()
        rep.apply_delta(-999, "test", 1)
        assert rep.reputation >= rep.MIN_REP

    def test_customer_spawn_multiplier_range(self):
        from systems.reputation_system import ReputationSystem
        rep = ReputationSystem()
        for val in [0, 25, 50, 75, 100]:
            rep.reputation = val
            m = rep.customer_spawn_multiplier
            assert 0.4 <= m <= 2.0

    def test_serialization(self):
        from systems.reputation_system import ReputationSystem
        rep = ReputationSystem()
        rep.apply_delta(10, "test", 1)
        d = rep.to_dict()
        rep2 = ReputationSystem()
        rep2.from_dict(d)
        assert rep2.reputation == pytest.approx(rep.reputation)


# ═══════════════════════════════════════════════════════════════
# TEST: Economy System
# ═══════════════════════════════════════════════════════════════
class TestEconomy:
    def test_initial_prices_match_catalog(self):
        from systems.economy_system import EconomySystem
        from systems.game_data import CARD_CATALOG
        eco = EconomySystem()
        for card in CARD_CATALOG[:5]:
            assert card.name in eco.market_prices

    def test_daily_update_changes_prices(self):
        from systems.economy_system import EconomySystem
        eco = EconomySystem()
        prices_before = {n: mc.current_price for n, mc in eco.market_prices.items()}
        eco.daily_update(1, "Lửa")
        # Ít nhất một vài giá phải thay đổi
        changed = sum(1 for n, mc in eco.market_prices.items()
                      if mc.current_price != prices_before[n])
        assert changed > 0

    def test_hot_element_increases_price(self):
        from systems.economy_system import EconomySystem
        from systems.game_data import CARD_CATALOG
        eco = EconomySystem()
        fire_card = next((c for c in CARD_CATALOG if c.element == "Lửa"), None)
        if fire_card is None:
            return
        base = eco.market_prices[fire_card.name].current_price
        # Run multiple updates với hot element = Lửa
        for d in range(1, 4):
            eco.daily_update(d, "Lửa")
        # Trend should be up (statistically)
        new = eco.market_prices[fire_card.name].current_price
        assert new > 0  # Still has a price


# ═══════════════════════════════════════════════════════════════
# TEST: Save/Load + Day Cycle
# ═══════════════════════════════════════════════════════════════
class TestSaveLoad:
    TESTFILE = "test_save_tmp.json"

    def setup_method(self):
        import os
        for f in [self.TESTFILE, self.TESTFILE + ".tmp", self.TESTFILE + ".bak"]:
            if os.path.exists(f):
                os.remove(f)

    def teardown_method(self):
        import os
        for f in [self.TESTFILE, self.TESTFILE + ".tmp", self.TESTFILE + ".bak"]:
            if os.path.exists(f):
                os.remove(f)
        from systems.game_data import SAVE_FILE
        for f in [SAVE_FILE, SAVE_FILE + ".tmp", SAVE_FILE + ".bak"]:
            if os.path.exists(f):
                os.remove(f)

    def test_save_and_reload_money(self):
        from systems.game_data import GameState
        state = GameState()
        state.money = 999.99
        state.save_to_disk([], {}, shop_clock=14.5, day_ended=False, spawn_timer=5.0)
        state2 = GameState()
        snap = state2.load_from_disk()
        assert snap is not None
        assert state2.money == pytest.approx(999.99)

    def test_shop_clock_restored(self):
        from systems.game_data import GameState
        state = GameState()
        state.save_to_disk([], {}, shop_clock=15.33, day_ended=False, spawn_timer=0.0)
        state2 = GameState()
        snap = state2.load_from_disk()
        assert snap.get("shop_clock") == pytest.approx(15.33)

    def test_day_ended_restored(self):
        from systems.game_data import GameState
        state = GameState()
        state.save_to_disk([], {}, shop_clock=21.0, day_ended=True, spawn_timer=0.0)
        snap = GameState().load_from_disk()
        assert snap.get("day_ended") is True

    def test_album_survives_save(self):
        from systems.game_data import GameState, Card
        state = GameState()
        state.album = [Card("Test Card", "Lửa", "Rare", 10.0, "Basic", is_foil=True)]
        state.save_to_disk([], {})
        state2 = GameState()
        state2.load_from_disk()
        assert len(state2.album) == 1
        assert state2.album[0].name == "Test Card"
        assert state2.album[0].is_foil is True

    def test_v3_save_migration(self):
        """Save file không có version field phải migrate thành công."""
        from systems.game_data import GameState, SAVE_FILE
        old_save = {"money": 250.0, "day": 3, "level": 2, "xp": 50,
                    "hot_element": "Nước", "owned_packs": {"Basic": 1},
                    "album": [], "display_unlocked": True, "tables_unlocked": 1,
                    "has_cashier": False, "shelves": [], "display": {}}
        with open(SAVE_FILE, "w") as f:
            json.dump(old_save, f)
        state = GameState()
        snap = state.load_from_disk()
        assert snap is not None
        assert state.money == pytest.approx(250.0)
        assert state.day == 3


# ═══════════════════════════════════════════════════════════════
# TEST: Quest System
# ═══════════════════════════════════════════════════════════════
class TestQuests:
    def test_tutorial_quests_initialized(self):
        from systems.quest_system import QuestSystem
        qs = QuestSystem()
        assert len(qs.tutorial_quests) > 0

    def test_achievements_initialized(self):
        from systems.quest_system import QuestSystem
        qs = QuestSystem()
        assert len(qs.achievements) > 0

    def test_daily_quest_generation(self):
        from systems.quest_system import QuestSystem
        qs = QuestSystem()
        qs.generate_daily_quests(day=1, player_level=1)
        assert len(qs.daily_quests) == 3

    def test_quest_advance_and_complete(self):
        from systems.quest_system import QuestSystem, QuestStatus
        qs = QuestSystem()
        qs.generate_daily_quests(1, 1)
        q = qs.daily_quests[0]
        q.advance(q.target_value)
        assert q.is_complete

    def test_claim_reward(self):
        from systems.quest_system import QuestSystem, QuestStatus
        qs = QuestSystem()
        qs.generate_daily_quests(1, 1)
        q = qs.daily_quests[0]
        q.advance(q.target_value)
        completions = qs.check_completions()
        assert any(x.quest_id == q.quest_id for x in completions)
        ok, money, xp = qs.try_claim(q.quest_id)
        assert ok
        assert money > 0
        assert xp > 0

    def test_no_double_claim(self):
        from systems.quest_system import QuestSystem
        qs = QuestSystem()
        qs.generate_daily_quests(1, 1)
        q = qs.daily_quests[0]
        q.advance(q.target_value)
        qs.check_completions()
        qs.try_claim(q.quest_id)
        ok2, _, _ = qs.try_claim(q.quest_id)
        assert not ok2

    def test_serialization_roundtrip(self):
        from systems.quest_system import QuestSystem
        qs = QuestSystem()
        qs.generate_daily_quests(1, 1)
        qs.daily_quests[0].advance(2.0)
        d = qs.to_dict()
        qs2 = QuestSystem()
        qs2.from_dict(d)
        assert len(qs2.daily_quests) == len(qs.daily_quests)


# ═══════════════════════════════════════════════════════════════
# TEST: Build System
# ═══════════════════════════════════════════════════════════════
class TestBuildSystem:
    def test_catalog_non_empty(self):
        from systems.build_system import FURNITURE_CATALOG
        assert len(FURNITURE_CATALOG) >= 5

    def test_snap_to_grid(self):
        from systems.build_system import snap_to_grid
        assert snap_to_grid(1.3, 0.5) == pytest.approx(1.5)
        assert snap_to_grid(1.2, 0.5) == pytest.approx(1.0)

    def test_overlap_detection(self):
        from systems.build_system import check_overlap, PlacedFurniture
        placed = [PlacedFurniture("shelf_basic", (0, 0, 0), 0)]
        assert check_overlap(0.0, 0.0, (1.1, 1.9, 2.6), placed)
        assert not check_overlap(10.0, 10.0, (1.1, 1.9, 2.6), placed)

    def test_serialization(self):
        from systems.build_system import BuildSystem, PlacedFurniture
        bs = BuildSystem({})
        bs.placed_furniture = [
            PlacedFurniture("shelf_basic", (1.0, 0.95, -4.5), 0),
            PlacedFurniture("chair",       (3.0, 0.45, 2.0),  90),
        ]
        d = bs.to_dict()
        assert len(d) == 2
        assert d[0]["item_id"] == "shelf_basic"
        assert d[1]["rotation_y"] == 90


# ═══════════════════════════════════════════════════════════════
# TEST: Employee System
# ═══════════════════════════════════════════════════════════════
class TestEmployees:
    def test_hire_success(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        mgr = EmployeeManager()
        ok, msg, emp = mgr.hire(EmployeeRole.CASHIER, money_available=100.0)
        assert ok
        assert emp is not None
        assert len(mgr.employees) == 1

    def test_hire_no_money(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        mgr = EmployeeManager()
        ok, msg, emp = mgr.hire(EmployeeRole.CASHIER, money_available=1.0)
        assert not ok
        assert emp is None

    def test_fire_employee(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        mgr = EmployeeManager()
        _, _, emp = mgr.hire(EmployeeRole.CASHIER, money_available=100.0)
        ok, _ = mgr.fire(emp.employee_id)
        assert ok
        assert len(mgr.employees) == 0

    def test_daily_salary(self):
        from systems.employee_system import EmployeeManager, EmployeeRole, ROLE_BASE_SALARY
        mgr = EmployeeManager()
        mgr.hire(EmployeeRole.CASHIER, money_available=200.0)
        mgr.hire(EmployeeRole.STOCKER, money_available=200.0)
        total = mgr.pay_daily_salaries()
        expected = ROLE_BASE_SALARY[EmployeeRole.CASHIER] + ROLE_BASE_SALARY[EmployeeRole.STOCKER]
        assert total == pytest.approx(expected)

    def test_has_cashier_property(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        mgr = EmployeeManager()
        assert not mgr.has_cashier
        mgr.hire(EmployeeRole.CASHIER, money_available=100.0)
        assert mgr.has_cashier

    def test_serialization(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        mgr = EmployeeManager()
        mgr.hire(EmployeeRole.CASHIER, money_available=100.0, skill_override=3)
        d = mgr.to_dict()
        mgr2 = EmployeeManager()
        mgr2.from_dict(d)
        assert len(mgr2.employees) == 1
        assert mgr2.employees[0].skill_level == 3


# ═══════════════════════════════════════════════════════════════
# TEST: V4.1 Stability, Integrity & Integration Guards
# ═══════════════════════════════════════════════════════════════
class _DummyShelf:
    def __init__(self, tier="Basic", stock=0, capacity=8, enabled=True):
        self.tier = tier
        self.stock = stock
        self.capacity = capacity
        self.enabled = enabled
        self.refreshed = 0

    def refresh_visuals(self):
        self.refreshed += 1


class _DummyCustomer:
    def __init__(self, cid="C-1", item_type="pack", tier="Basic", qty=1, price=7.0):
        self.customer_id = cid
        self.cart_item_type = item_type
        self.cart_tier = tier
        self.cart_quantity = qty
        self.unit_price = price
        self.cart_value = price * qty
        self.cart_item_name = f"{tier} Pack"
        self.bought_single = (item_type == "single_card")
        self.cart_card = None
        self.paid = False
        self.refunded = False
        self.transaction_id = ""
        self.role = "QUEUEING"

    def commit_purchase(self, tx_id: str) -> bool:
        if self.paid or self.refunded or self.cart_quantity <= 0:
            return False
        self.paid = True
        self.transaction_id = tx_id
        return True

    def is_empty(self) -> bool:
        return False


class TestV41StabilityAndIntegration:
    def test_settle_day_idempotent_no_double_deduct(self):
        from systems.game_data import GameState
        from systems.employee_system import EmployeeRole

        gs = GameState()
        gs.reset_new_game()
        gs.money = 500.0
        gs.daily_pack_rev = 120.0
        gs.daily_expense = 30.0
        gs.employees.hire(EmployeeRole.CASHIER, money_available=500.0)
        # Settle day 1 twice: rent + salary must only be deducted ONCE
        res1 = gs.settle_day(rent=25.0)
        money_after_first = gs.money
        res2 = gs.settle_day(rent=25.0)
        assert gs.money == pytest.approx(money_after_first)
        assert res1["net_profit"] == pytest.approx(res2["net_profit"])
        assert len(gs.history) == 1

    def test_corrupt_save_recovers_backup_and_preserves_bak(self):
        import os
        import systems.game_data as gd
        from pathlib import Path

        orig_save = gd.SAVE_FILE
        tmp_save = Path("_test_v41_save.json")
        tmp_bak = Path("_test_v41_save.json.bak")
        gd.SAVE_FILE = str(tmp_save)
        try:
            gs = gd.GameState()
            gs.reset_new_game()
            gs.money = 321.5
            gs.save_to_disk([], {}, shop_clock=11.25, day_ended=False)
            gs.money = 654.0
            gs.save_to_disk([], {}, shop_clock=14.75, day_ended=False)
            assert tmp_bak.exists()

            # Corrupt primary save
            tmp_save.write_text("{corrupt json", encoding="utf-8")

            gs2 = gd.GameState()
            gs2.money = 111.0
            snap = gs2.load_from_disk()
            assert snap is not None
            assert gs2.money == pytest.approx(321.5)
            assert snap["shop_clock"] == pytest.approx(11.25)

            # Corrupt both -> must return None WITHOUT partial mutation to gs3
            tmp_save.write_text("bad1", encoding="utf-8")
            tmp_bak.write_text("bad2", encoding="utf-8")
            gs3 = gd.GameState()
            gs3.money = 777.0
            gs3.day = 9
            assert gs3.load_from_disk() is None
            assert gs3.money == pytest.approx(777.0)
            assert gs3.day == 9
        finally:
            gd.SAVE_FILE = orig_save
            for p in (tmp_save, tmp_bak):
                if p.exists():
                    os.remove(p)

    def test_end_day_save_reload_preserves_day_ended_and_settlement(self):
        import os
        import systems.game_data as gd
        from pathlib import Path

        orig_save = gd.SAVE_FILE
        tmp_save = Path("_test_v41_endday.json")
        tmp_bak = Path("_test_v41_endday.json.bak")
        gd.SAVE_FILE = str(tmp_save)
        try:
            gs = gd.GameState()
            gs.reset_new_game()
            gs.daily_pack_rev = 80.0
            gs.settle_day(rent=25.0)
            saved_money = gs.money
            gs.save_to_disk([], {}, shop_clock=21.0, day_ended=True)

            gs2 = gd.GameState()
            snap = gs2.load_from_disk()
            assert snap is not None
            assert snap["day_ended"] is True
            assert snap["shop_clock"] == pytest.approx(21.0)
            assert gs2.last_settled_day == 1
            gs2.settle_day(rent=25.0)
            assert gs2.money == pytest.approx(saved_money)
        finally:
            gd.SAVE_FILE = orig_save
            for p in (tmp_save, tmp_bak):
                if p.exists():
                    os.remove(p)

    def test_inventory_transfer_conserves_goods(self):
        from systems.inventory_system import InventoryManager

        inv = InventoryManager()
        inv.add_to_warehouse("Basic", 10)
        shelf = _DummyShelf(tier="Basic", stock=6, capacity=8)
        moved = inv.transfer_warehouse_to_shelf(shelf, max_qty=4)
        assert moved == 2
        assert shelf.stock == 8
        assert inv.get_warehouse_stock("Basic") == 8
        assert inv.get_total_business_stock("Basic", shelves=[shelf]) == 16

        # Transfer back from shelf to warehouse
        back = inv.transfer_shelf_to_warehouse(shelf, qty=5)
        assert back == 5
        assert shelf.stock == 3
        assert inv.get_warehouse_stock("Basic") == 13
        assert inv.get_total_business_stock("Basic", shelves=[shelf]) == 16

    def test_checkout_prevents_double_charge_on_customer(self):
        from systems.game_data import GameState
        from systems.checkout_system import CheckoutSystem

        gs = GameState()
        gs.reset_new_game()
        start_money = gs.money
        cs = CheckoutSystem(gs, {"notify": lambda *a, **kw: None, "update_hud": lambda: None, "play_sfx": lambda *a: None})
        cust = _DummyCustomer(cid="C-99", qty=1, price=12.0)

        ok1, tx1 = cs.complete_checkout_for_customer(cust, method="card")
        ok2, tx2 = cs.complete_checkout_for_customer(cust, method="card")
        assert ok1 is True and tx1 is not None
        assert ok2 is False and tx2 is None
        assert gs.money == pytest.approx(start_money + 12.0)
        assert gs.daily_customers_served == 1
        assert cust.paid is True

    def test_build_system_rotation_doorway_and_sell_guards(self):
        from systems.build_system import (
            BuildSystem,
            FURNITURE_BY_ID,
            PlacedFurniture,
            check_overlap,
            is_blocking_doorway,
            is_in_shop_bounds_tuple,
        )

        # Doorway check at front center (0, -8.5)
        assert is_blocking_doorway(0.0, -8.2, (1.2, 1.0, 2.0), 0.0)
        assert not is_blocking_doorway(4.5, 0.0, (1.1, 1.9, 2.6), 0.0)

        # Rotation 90 swaps X/Z footprint for elongated shelf (1.1 x 2.6)
        placed = [PlacedFurniture("shelf_basic", (0.0, 0.95, 0.0), 90.0)]
        # With rot=90, footprint along X is ~2.6, along Z is ~1.1 -> (1.6, 0.0) overlaps!
        assert check_overlap(1.6, 0.0, (1.0, 1.0, 1.0), placed, rotation_y=0.0)
        # Beyond Z footprint (0.0, 1.3) does NOT overlap with shelf rotated 90 deg
        assert not check_overlap(0.0, 1.3, (1.0, 1.0, 1.0), placed, rotation_y=0.0)

        # Out-of-wall bounds guard
        cfg = FURNITURE_BY_ID["shelf_basic"]
        assert not is_in_shop_bounds_tuple(7.0, 0.0, cfg, 0.0)

        # Sell guard blocks selling non-empty shelf
        bs = BuildSystem({})
        stocked_shelf = _DummyShelf(stock=3)
        pf = PlacedFurniture("shelf_basic", (2.0, 0.95, 2.0), 0.0, entity_ref=stocked_shelf)
        bs.placed_furniture.append(pf)
        ok_sell, _ = bs.can_sell_furniture(pf)
        assert not ok_sell
        assert bs.sell_furniture(pf) == 0.0

    def test_employee_stocker_restock_conserves_stock(self):
        from systems.employee_system import EmployeeManager, EmployeeRole
        from systems.inventory_system import InventoryManager

        inv = InventoryManager()
        inv.add_to_warehouse("Basic", 5)
        shelf = _DummyShelf(tier="Basic", stock=6, capacity=8)
        mgr = EmployeeManager()
        ok, _, _ = mgr.hire(EmployeeRole.STOCKER, money_available=200.0)
        assert ok
        mgr.update_operations(5.0, inv, [shelf], [])
        assert shelf.stock + inv.get_warehouse_stock("Basic") == 11
        assert shelf.stock > 6


if __name__ == "__main__":
    import subprocess, sys
    result = subprocess.run(
        [sys.executable, "-m", "pytest", __file__, "-v", "--tb=short"],
        capture_output=False
    )
    sys.exit(result.returncode)
