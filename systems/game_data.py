"""Dữ liệu kinh tế, bộ sưu tập thẻ bài, hệ thống gacha, quyết toán ngày và lưu/tải game an toàn."""
from __future__ import annotations

import json
import os
import random
import shutil
import tempfile
import unicodedata
from dataclasses import asdict, dataclass

SAVE_FILE = "tcg_save.json"
SAVE_VERSION = "4.1"

RARITY_META = {
    "Common": {"weight": 0.55, "rgb": (130, 142, 158), "xp": 2, "label": "Phổ thông"},
    "Uncommon": {"weight": 0.26, "rgb": (52, 182, 108), "xp": 5, "label": "Ít gặp"},
    "Rare": {"weight": 0.12, "rgb": (56, 138, 242), "xp": 12, "label": "Hiếm"},
    "Epic": {"weight": 0.05, "rgb": (168, 76, 232), "xp": 25, "label": "Sử thi"},
    "Legendary": {"weight": 0.02, "rgb": (245, 185, 36), "xp": 60, "label": "Huyền thoại"},
}

ELEMENT_META = {
    "Lửa": {"rgb": (239, 92, 54), "accent": (255, 186, 73), "code": "FIRE"},
    "Nước": {"rgb": (56, 152, 236), "accent": (125, 226, 255), "code": "WATER"},
    "Cỏ": {"rgb": (64, 178, 98), "accent": (166, 236, 114), "code": "GRASS"},
    "Ánh Sáng": {"rgb": (245, 198, 66), "accent": (255, 246, 188), "code": "LIGHT"},
    "Bóng Tối": {"rgb": (126, 74, 196), "accent": (212, 140, 255), "code": "DARK"},
    "Rồng": {"rgb": (214, 68, 86), "accent": (250, 204, 88), "code": "DRAGON"},
}

PACK_TIERS = {
    "Basic": {
        "name": "Gói Khởi Đầu (Basic)",
        "short_name": "Basic Pack",
        "box_cost": 16.0,       # Nhập 4 gói = $16 ($4/gói)
        "single_buy": 5.0,      # Giá mua lẻ tự mở
        "market_price": 7.0,    # Giá thị trường khách tham chiếu
        "unlock_level": 1,
        "foil_chance": 0.12,
        "rgb": (50, 130, 210),
        "desc": "Bộ bài khởi đầu cân bằng, phù hợp người mới chơi.",
    },
    "Elemental": {
        "name": "Gói Nguyên Tố (Elemental)",
        "short_name": "Elemental Pack",
        "box_cost": 36.0,       # Nhập 4 gói = $36 ($9/gói)
        "single_buy": 11.0,
        "market_price": 15.0,
        "unlock_level": 2,
        "foil_chance": 0.18,
        "rgb": (35, 165, 115),
        "desc": "Tinh hoa nguyên tố Lửa, Nước, Cỏ với tỷ lệ Foil cao hơn.",
    },
    "Dragon": {
        "name": "Gói Long Vương (Dragon)",
        "short_name": "Dragon Pack",
        "box_cost": 72.0,       # Nhập 4 gói = $72 ($18/gói)
        "single_buy": 22.0,
        "market_price": 30.0,
        "unlock_level": 3,
        "foil_chance": 0.25,
        "rgb": (205, 65, 55),
        "desc": "Chứa các chiến long huyền thoại giá trị sưu tầm cực cao.",
    },
}


def card_slug(name: str) -> str:
    """Chuyển tên thẻ tiếng Việt thành tên file ASCII an toàn."""
    normalized = unicodedata.normalize("NFKD", name.replace("đ", "d").replace("Đ", "D"))
    ascii_str = normalized.encode("ascii", "ignore").decode("ascii").lower()
    clean = "".join(ch if ch.isalnum() else "_" for ch in ascii_str)
    while "__" in clean:
        clean = clean.replace("__", "_")
    return clean.strip("_")


@dataclass
class Card:
    name: str
    element: str
    rarity: str
    base_price: float
    pack_tier: str
    is_foil: bool = False
    is_locked: bool = False

    def get_market_price(self, hot_element: str = "") -> float:
        mult = 3.5 if self.is_foil else 1.0
        if hot_element and self.element == hot_element:
            mult *= 1.35  # Tăng 35% nếu trúng hệ đang hot trong ngày
        return round(self.base_price * mult, 2)

    @property
    def slug(self) -> str:
        return card_slug(self.name)

    @property
    def artwork_path(self) -> str:
        return f"assets/cards/{self.slug}.png"

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Card":
        return Card(
            name=d["name"],
            element=d["element"],
            rarity=d["rarity"],
            base_price=float(d["base_price"]),
            pack_tier=d["pack_tier"],
            is_foil=bool(d.get("is_foil", False)),
            is_locked=bool(d.get("is_locked", False)),
        )


CARD_CATALOG: list[Card] = [
    # --- BASIC TIER ---
    Card("Slime Lửa Nhỏ", "Lửa", "Common", 1.2, "Basic"),
    Card("Rùa Suối Mát", "Nước", "Common", 1.2, "Basic"),
    Card("Sói Rừng Xanh", "Cỏ", "Common", 1.5, "Basic"),
    Card("Dơi Hang Tối", "Bóng Tối", "Uncommon", 3.5, "Basic"),
    Card("Hiệp Sĩ Khiên Bạc", "Ánh Sáng", "Uncommon", 4.0, "Basic"),
    Card("Pháp Sư Bão Tuyết", "Nước", "Rare", 11.0, "Basic"),
    Card("Kiếm Sĩ Hỏa Long", "Lửa", "Epic", 28.0, "Basic"),
    Card("Thánh Thú Kỳ Lân", "Ánh Sáng", "Legendary", 85.0, "Basic"),
    # --- ELEMENTAL TIER ---
    Card("Tinh Linh Gió", "Cỏ", "Common", 2.5, "Elemental"),
    Card("Cá Chép Vượt Vũ Môn", "Nước", "Common", 2.8, "Elemental"),
    Card("Người Đá Nham Thạch", "Lửa", "Uncommon", 6.5, "Elemental"),
    Card("Nữ Tu Rừng Sâu", "Cỏ", "Uncommon", 7.0, "Elemental"),
    Card("Thủy Quái Leviathan", "Nước", "Rare", 19.0, "Elemental"),
    Card("Phượng Hoàng Lửa", "Lửa", "Epic", 48.0, "Elemental"),
    Card("Thần Rừng Cổ Đại", "Cỏ", "Legendary", 140.0, "Elemental"),
    Card("Chúa Tể Đại Dương", "Nước", "Legendary", 155.0, "Elemental"),
    # --- DRAGON TIER ---
    Card("Rồng Con Tập Bay", "Rồng", "Common", 4.5, "Dragon"),
    Card("Thằn Lằn Lửa", "Lửa", "Common", 5.0, "Dragon"),
    Card("Hắc Long Giáp Sắt", "Bóng Tối", "Uncommon", 12.0, "Dragon"),
    Card("Bạch Long Bầu Trời", "Ánh Sáng", "Rare", 32.0, "Dragon"),
    Card("Song Long Hộ Vệ", "Rồng", "Rare", 36.0, "Dragon"),
    Card("Ma Long Hủy Diệt", "Bóng Tối", "Epic", 85.0, "Dragon"),
    Card("Hoàng Kim Thần Long", "Rồng", "Legendary", 260.0, "Dragon"),
    Card("Thái Cổ Long Vương", "Rồng", "Legendary", 320.0, "Dragon"),
]


class GameState:
    def __init__(self):
        self.money: float = 180.0
        self.day: int = 1
        self.level: int = 1
        self.xp: int = 0
        self.hot_element: str = "Lửa"

        # Kho gói bài cá nhân (để người chơi tự xé)
        self.owned_packs: dict[str, int] = {"Basic": 2, "Elemental": 0, "Dragon": 0}
        self.album: list[Card] = []

        # Nâng cấp cửa hàng
        self.display_unlocked: bool = True
        self.tables_unlocked: int = 1
        self.has_cashier: bool = False

        # Thống kê doanh thu trong ngày
        self.daily_pack_rev: float = 0.0
        self.daily_single_rev: float = 0.0
        self.daily_table_rev: float = 0.0
        self.daily_expense: float = 0.0
        self.daily_customers_served: int = 0
        self.total_customers_served: int = 0
        self.total_packs_opened: int = 0
        self.history: list[dict] = []

        # Quyết toán ngày (đảm bảo mỗi ngày chỉ quyết toán đúng 1 lần)
        self.last_settled_day: int = 0
        self.last_settlement: dict | None = None

        # Sub-systems (lazy-init để tránh circular import)
        self._inventory: object | None = None
        self._reputation: object | None = None
        self._economy: object | None = None
        self._quests: object | None = None
        self._employees: object | None = None
        self._build: object | None = None

    @property
    def inventory(self):
        if self._inventory is None:
            from systems.inventory_system import InventoryManager
            self._inventory = InventoryManager()
        return self._inventory

    @property
    def reputation(self):
        if self._reputation is None:
            from systems.reputation_system import ReputationSystem
            self._reputation = ReputationSystem()
        return self._reputation

    @property
    def economy(self):
        if self._economy is None:
            from systems.economy_system import EconomySystem
            self._economy = EconomySystem()
        return self._economy

    @property
    def quests(self):
        if self._quests is None:
            from systems.quest_system import QuestSystem
            self._quests = QuestSystem()
        return self._quests

    @property
    def employees(self):
        if self._employees is None:
            from systems.employee_system import EmployeeManager
            self._employees = EmployeeManager()
        return self._employees

    @property
    def xp_to_next(self) -> int:
        return self.level * 120

    def add_xp(self, amount: int) -> bool:
        self.xp += amount
        leveled_up = False
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            leveled_up = True
        return leveled_up

    def get_album_value(self) -> float:
        return round(sum(c.get_market_price(self.hot_element) for c in self.album), 2)

    def get_unique_collected_count(self) -> int:
        return len({c.name for c in self.album})

    def roll_hot_element(self):
        elements = ["Lửa", "Nước", "Cỏ", "Ánh Sáng", "Bóng Tối", "Rồng"]
        self.hot_element = random.choice(elements)

    def open_booster_pack(self, tier: str, count: int = 5) -> list[Card]:
        pool = [c for c in CARD_CATALOG if c.pack_tier == tier]
        rarities = list(RARITY_META.keys())
        weights = [RARITY_META[r]["weight"] for r in rarities]
        foil_chance = PACK_TIERS[tier]["foil_chance"]

        pulled: list[Card] = []
        for idx in range(count):
            # Lá cuối cùng luôn từ Uncommon trở lên
            if idx == count - 1:
                chosen_rarity = random.choices(
                    ["Uncommon", "Rare", "Epic", "Legendary"],
                    weights=[0.55, 0.28, 0.12, 0.05],
                    k=1,
                )[0]
            else:
                chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]

            candidates = [c for c in pool if c.rarity == chosen_rarity]
            if not candidates:
                candidates = pool
            tpl = random.choice(candidates)
            is_foil = random.random() < foil_chance
            card = Card(tpl.name, tpl.element, tpl.rarity, tpl.base_price, tpl.pack_tier, is_foil)
            pulled.append(card)
            self.album.append(card)
            self.add_xp(RARITY_META[card.rarity]["xp"])

        self.total_packs_opened += 1
        return pulled

    def record_day_history(self, rent: float, salary: float = 0.0):
        total_rev = round(self.daily_pack_rev + self.daily_single_rev + self.daily_table_rev, 2)
        total_exp = round(self.daily_expense + rent + salary, 2)
        net = round(total_rev - total_exp, 2)
        entry = {
            "day": self.day,
            "revenue": total_rev,
            "expense": total_exp,
            "profit": net,
            "customers": self.daily_customers_served,
        }
        # Tránh ghi trùng 2 bản ghi cho cùng một ngày
        if self.history and self.history[-1].get("day") == self.day:
            self.history[-1] = entry
        else:
            self.history.append(entry)
        if len(self.history) > 14:
            self.history = self.history[-14:]

    def settle_day(self, rent: float = 25.0) -> dict:
        """
        Quyết toán kinh doanh cuối ngày (idempotent — mỗi ngày chỉ quyết toán đúng 1 lần).
        Nếu gọi lại trong cùng ngày sẽ trả về bản kết quả đã lưu mà không trừ tiền hay ghi history nữa.
        """
        if self.last_settled_day == self.day and self.last_settlement is not None:
            return dict(self.last_settlement)

        emp_mgr = self.employees
        if emp_mgr.employees:
            emp_salary = round(emp_mgr.pay_daily_salaries(), 2)
        else:
            emp_salary = 45.0 if self.has_cashier else 0.0

        pack_rev = round(self.daily_pack_rev, 2)
        single_rev = round(self.daily_single_rev, 2)
        table_rev = round(self.daily_table_rev, 2)
        total_rev = round(pack_rev + single_rev + table_rev, 2)
        goods_expense = round(self.daily_expense, 2)
        rent = round(float(rent), 2)
        total_cost = round(goods_expense + rent + emp_salary, 2)
        net_profit = round(total_rev - total_cost, 2)

        self.money = round(self.money - (rent + emp_salary), 2)
        self.record_day_history(rent=rent, salary=emp_salary)

        rep_label = ""
        rep_score = 50.0
        try:
            self.reputation.flush_daily(self.day)
            rep_label = self.reputation.tier_label
            rep_score = round(self.reputation.reputation, 1)
        except Exception:
            pass

        try:
            self.quests.on_day_passed(self.day)
        except Exception:
            pass

        prev_profit = None
        if len(self.history) >= 2:
            prev_profit = self.history[-2].get("profit")

        settlement = {
            "day": self.day,
            "customers": self.daily_customers_served,
            "pack_rev": pack_rev,
            "single_rev": single_rev,
            "table_rev": table_rev,
            "total_rev": total_rev,
            "goods_expense": goods_expense,
            "rent": rent,
            "salary": emp_salary,
            "total_cost": total_cost,
            "net_profit": net_profit,
            "balance": round(self.money, 2),
            "prev_profit": prev_profit,
            "rep_label": rep_label,
            "rep_score": rep_score,
        }
        self.last_settled_day = self.day
        self.last_settlement = settlement
        return dict(settlement)

    def reset_daily_stats(self):
        self.daily_pack_rev = 0.0
        self.daily_single_rev = 0.0
        self.daily_table_rev = 0.0
        self.daily_expense = 0.0
        self.daily_customers_served = 0

    def reset_new_game(self):
        self.__init__()

    @staticmethod
    def _validate_json_file(path: str) -> dict | None:
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "money" in data and "day" in data:
                return data
        except Exception:
            pass
        return None

    def save_to_disk(
        self,
        shelves_data: list[dict],
        display_data: dict,
        shop_clock: float = 8.0,
        day_ended: bool = False,
        spawn_timer: float = 0.0,
        build_furniture: list[dict] | None = None,
        delivery_boxes: list[dict] | None = None,
        pending_carts: list[dict] | None = None,
    ):
        """Lưu game an toàn với temp file cùng thư mục, flush+fsync, backup hợp lệ và os.replace."""
        from core.logger import game_logger, log_save_error

        payload = {
            "version": SAVE_VERSION,
            "money": round(self.money, 2),
            "day": self.day,
            "level": self.level,
            "xp": self.xp,
            "hot_element": self.hot_element,
            "owned_packs": dict(self.owned_packs),
            "album": [c.to_dict() for c in self.album],
            "display_unlocked": self.display_unlocked,
            "tables_unlocked": self.tables_unlocked,
            "has_cashier": self.has_cashier or (self._employees is not None and self._employees.has_cashier),
            "shelves": shelves_data,
            "display": display_data,
            "daily_pack_rev": round(self.daily_pack_rev, 2),
            "daily_single_rev": round(self.daily_single_rev, 2),
            "daily_table_rev": round(self.daily_table_rev, 2),
            "daily_expense": round(self.daily_expense, 2),
            "daily_customers_served": self.daily_customers_served,
            "total_customers_served": self.total_customers_served,
            "total_packs_opened": self.total_packs_opened,
            "history": list(self.history),
            "last_settled_day": self.last_settled_day,
            "last_settlement": self.last_settlement,
            "shop_clock": round(float(shop_clock), 4),
            "day_ended": bool(day_ended),
            "spawn_timer": round(float(spawn_timer), 4),
            "build_furniture": build_furniture if build_furniture is not None else [],
            "delivery_boxes": delivery_boxes if delivery_boxes is not None else [],
            "pending_carts": pending_carts if pending_carts is not None else [],
            "inventory": self._inventory.to_dict() if self._inventory else {},
            "reputation": self._reputation.to_dict() if self._reputation else {},
            "economy": self._economy.to_dict() if self._economy else {},
            "quests": self._quests.to_dict() if self._quests else {},
            "employees": self._employees.to_dict() if self._employees else [],
        }

        save_dir = os.path.dirname(os.path.abspath(SAVE_FILE))
        os.makedirs(save_dir, exist_ok=True)
        backup_file = SAVE_FILE + ".bak"
        temp_fd, temp_path = tempfile.mkstemp(prefix=".tcg_save_", suffix=".tmp", dir=save_dir)

        try:
            with os.fdopen(temp_fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())

            # Chỉ backup nếu SAVE_FILE hiện tại hợp lệ (không bao giờ ghi đè backup tốt bằng file hỏng)
            if self._validate_json_file(SAVE_FILE) is not None:
                shutil.copy2(SAVE_FILE, backup_file)

            os.replace(temp_path, SAVE_FILE)
            game_logger.info(f"💾 Saved v{SAVE_VERSION}: Day {self.day}, ${self.money:.2f}, Clock {shop_clock:.2f}")
        except Exception as e:
            log_save_error("save_to_disk", e)
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
            raise

    def _parse_and_validate_payload(self, raw_data: dict) -> dict:
        """Parse và xác thực toàn bộ dữ liệu trước khi chạm vào GameState."""
        if not isinstance(raw_data, dict):
            raise ValueError("Invalid save format: root must be a dict")
        if "money" not in raw_data or "day" not in raw_data:
            raise ValueError("Invalid save format: missing required fields (money/day)")

        save_version = str(raw_data.get("version", "3.0"))
        data = dict(raw_data)
        if save_version != SAVE_VERSION:
            data = self._migrate_save_data(data, save_version)

        parsed: dict = {}
        parsed["money"] = float(data["money"])
        parsed["day"] = max(1, int(data["day"]))
        parsed["level"] = max(1, int(data.get("level", 1)))
        parsed["xp"] = max(0, int(data.get("xp", 0)))
        parsed["hot_element"] = str(data.get("hot_element", "Lửa"))

        raw_owned = data.get("owned_packs", {"Basic": 2, "Elemental": 0, "Dragon": 0})
        if not isinstance(raw_owned, dict):
            raise ValueError("Invalid owned_packs format")
        parsed["owned_packs"] = {
            t: max(0, int(raw_owned.get(t, 0)))
            for t in ("Basic", "Elemental", "Dragon")
        }
        for k, v in raw_owned.items():
            if k not in parsed["owned_packs"]:
                parsed["owned_packs"][str(k)] = max(0, int(v))

        album_raw = data.get("album", [])
        if not isinstance(album_raw, list):
            raise ValueError("Invalid album format")
        album: list[Card] = []
        for card_dict in album_raw:
            if not isinstance(card_dict, dict):
                raise ValueError("Invalid card entry in album")
            album.append(Card.from_dict(card_dict))
        parsed["album"] = album

        parsed["display_unlocked"] = bool(data.get("display_unlocked", True))
        parsed["tables_unlocked"] = max(1, int(data.get("tables_unlocked", 1)))
        parsed["has_cashier"] = bool(data.get("has_cashier", False))
        parsed["daily_pack_rev"] = float(data.get("daily_pack_rev", 0.0))
        parsed["daily_single_rev"] = float(data.get("daily_single_rev", 0.0))
        parsed["daily_table_rev"] = float(data.get("daily_table_rev", 0.0))
        parsed["daily_expense"] = float(data.get("daily_expense", 0.0))
        parsed["daily_customers_served"] = max(0, int(data.get("daily_customers_served", 0)))
        parsed["total_customers_served"] = max(0, int(data.get("total_customers_served", 0)))
        parsed["total_packs_opened"] = max(0, int(data.get("total_packs_opened", 0)))
        parsed["history"] = list(data.get("history", []))
        parsed["last_settled_day"] = int(data.get("last_settled_day", 0))
        parsed["last_settlement"] = data.get("last_settlement")

        # Validate sub-systems before touching self
        inv_obj = None
        if data.get("inventory"):
            from systems.inventory_system import InventoryManager
            inv_obj = InventoryManager.from_dict(data["inventory"])
        parsed["inventory_obj"] = inv_obj

        rep_obj = None
        if data.get("reputation"):
            from systems.reputation_system import ReputationSystem
            rep_obj = ReputationSystem()
            rep_obj.from_dict(data["reputation"])
        parsed["reputation_obj"] = rep_obj

        eco_obj = None
        if data.get("economy"):
            from systems.economy_system import EconomySystem
            eco_obj = EconomySystem()
            eco_obj.from_dict(data["economy"])
        parsed["economy_obj"] = eco_obj

        quest_obj = None
        if data.get("quests"):
            from systems.quest_system import QuestSystem
            quest_obj = QuestSystem()
            quest_obj.from_dict(data["quests"])
        parsed["quests_obj"] = quest_obj

        emp_obj = None
        if data.get("employees"):
            from systems.employee_system import EmployeeManager
            emp_obj = EmployeeManager()
            emp_obj.from_dict(data["employees"])
        elif parsed["has_cashier"]:
            # Đồng bộ legacy has_cashier sang EmployeeManager
            from systems.employee_system import EmployeeManager, EmployeeRole
            emp_obj = EmployeeManager()
            emp_obj.hire(EmployeeRole.CASHIER, money_available=9999.0, skill_override=2)
        parsed["employees_obj"] = emp_obj

        parsed["raw"] = data
        return parsed

    def _commit_parsed_state(self, parsed: dict):
        """Gán nguyên khối trạng thái đã kiểm tra hợp lệ vào GameState."""
        self.money = parsed["money"]
        self.day = parsed["day"]
        self.level = parsed["level"]
        self.xp = parsed["xp"]
        self.hot_element = parsed["hot_element"]
        self.owned_packs = parsed["owned_packs"]
        self.album = parsed["album"]
        self.display_unlocked = parsed["display_unlocked"]
        self.tables_unlocked = parsed["tables_unlocked"]
        self.has_cashier = parsed["has_cashier"]
        self.daily_pack_rev = parsed["daily_pack_rev"]
        self.daily_single_rev = parsed["daily_single_rev"]
        self.daily_table_rev = parsed["daily_table_rev"]
        self.daily_expense = parsed["daily_expense"]
        self.daily_customers_served = parsed["daily_customers_served"]
        self.total_customers_served = parsed["total_customers_served"]
        self.total_packs_opened = parsed["total_packs_opened"]
        self.history = parsed["history"]
        self.last_settled_day = parsed["last_settled_day"]
        self.last_settlement = parsed["last_settlement"]

        self._inventory = parsed["inventory_obj"]
        self._reputation = parsed["reputation_obj"]
        self._economy = parsed["economy_obj"]
        self._quests = parsed["quests_obj"]
        self._employees = parsed["employees_obj"]
        if self._employees is not None:
            self.has_cashier = self._employees.has_cashier

    def load_from_disk(self) -> dict | None:
        """
        Tải và xác thực toàn bộ save file trước khi cập nhật GameState.
        Tự động phục hồi từ backup nếu file chính hỏng mà không đệ quy vô hạn.
        """
        from core.logger import game_logger, log_save_error

        if not os.path.exists(SAVE_FILE):
            if os.path.exists(SAVE_FILE + ".bak"):
                return self._try_restore_from_backup()
            game_logger.info("ℹ️ No save file found, starting new game")
            return None

        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            parsed = self._parse_and_validate_payload(raw_data)
            self._commit_parsed_state(parsed)
            game_logger.info(f"✅ Loaded save v{parsed['raw'].get('version', SAVE_VERSION)}: Day {self.day}, Level {self.level}, ${self.money:.2f}")
            return parsed["raw"]
        except Exception as e:
            log_save_error("load_from_disk", e)
            return self._try_restore_from_backup()

    def _migrate_save_data(self, data: dict, old_version: str) -> dict:
        """Migrate save data từ các phiên bản cũ (3.0, 4.0) sang 4.1."""
        from core.logger import game_logger

        game_logger.info(f"🔄 Migrating save from {old_version} to {SAVE_VERSION}")
        data["version"] = SAVE_VERSION
        data.setdefault("shop_clock", 8.0)
        data.setdefault("day_ended", False)
        data.setdefault("spawn_timer", 0.0)
        data.setdefault("last_settled_day", 0)
        data.setdefault("last_settlement", None)
        data.setdefault("build_furniture", [])
        data.setdefault("delivery_boxes", [])
        data.setdefault("pending_carts", [])
        return data

    def _try_restore_from_backup(self) -> dict | None:
        """Phục hồi trực tiếp từ file backup đã kiểm tra hợp lệ (không gọi đệ quy load_from_disk)."""
        from core.logger import game_logger

        backup_file = SAVE_FILE + ".bak"
        if not os.path.exists(backup_file):
            game_logger.error("❌ No backup file available")
            return None

        try:
            game_logger.info("🔄 Attempting to restore from backup...")
            with open(backup_file, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            parsed = self._parse_and_validate_payload(raw_data)
            self._commit_parsed_state(parsed)

            # Ghi đè lại SAVE_FILE từ backup đã xác thực
            shutil.copy2(backup_file, SAVE_FILE)
            game_logger.info("✅ Successfully restored from backup!")
            return parsed["raw"]
        except Exception as e:
            game_logger.error(f"❌ Backup restore failed: {e}")
            return None
