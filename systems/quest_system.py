"""
Quest & Achievement System V4.0.
Daily quests, achievements, tutorial tracking.
"""
import random
from dataclasses import dataclass, field
from enum import Enum, auto

from core.logger import game_logger


class QuestType(Enum):
    DAILY = "daily"
    ACHIEVEMENT = "achievement"
    TUTORIAL = "tutorial"


class QuestStatus(Enum):
    LOCKED = auto()
    ACTIVE = auto()
    COMPLETED = auto()
    CLAIMED = auto()


@dataclass
class Quest:
    quest_id: str
    name: str
    description: str
    quest_type: QuestType
    target_value: float
    current_value: float = 0.0
    reward_money: float = 0.0
    reward_xp: int = 0
    status: QuestStatus = QuestStatus.ACTIVE
    day_assigned: int = 0
    unlock_level: int = 1

    @property
    def progress_pct(self) -> float:
        if self.target_value <= 0:
            return 1.0
        return min(1.0, self.current_value / self.target_value)

    @property
    def is_complete(self) -> bool:
        return self.current_value >= self.target_value

    def advance(self, amount: float = 1.0):
        if self.status == QuestStatus.ACTIVE:
            self.current_value = min(self.target_value, self.current_value + amount)

    def to_dict(self) -> dict:
        return {
            "quest_id": self.quest_id,
            "name": self.name,
            "description": self.description,
            "quest_type": self.quest_type.value,
            "target_value": self.target_value,
            "current_value": self.current_value,
            "reward_money": self.reward_money,
            "reward_xp": self.reward_xp,
            "status": self.status.name,
            "day_assigned": self.day_assigned,
            "unlock_level": self.unlock_level,
        }

    @staticmethod
    def from_dict(d: dict) -> "Quest":
        qt_map = {q.value: q for q in QuestType}
        qs_map = {q.name: q for q in QuestStatus}
        return Quest(
            quest_id=d["quest_id"],
            name=d["name"],
            description=d["description"],
            quest_type=qt_map.get(d["quest_type"], QuestType.DAILY),
            target_value=float(d["target_value"]),
            current_value=float(d.get("current_value", 0)),
            reward_money=float(d.get("reward_money", 0)),
            reward_xp=int(d.get("reward_xp", 0)),
            status=qs_map.get(d.get("status", "ACTIVE"), QuestStatus.ACTIVE),
            day_assigned=int(d.get("day_assigned", 0)),
            unlock_level=int(d.get("unlock_level", 1)),
        )


# ─── Thư viện nhiệm vụ định nghĩa sẵn ─────────────────────────────────────────
TUTORIAL_QUESTS: list[dict] = [
    {"id": "tut_01", "name": "Mở cửa hàng",        "desc": "Bắt đầu ngày kinh doanh đầu tiên",        "target": 1,  "money": 10,   "xp": 20},
    {"id": "tut_02", "name": "Nhập hàng lần đầu",  "desc": "Dùng [R] để nhập gói Basic",               "target": 1,  "money": 15,   "xp": 25},
    {"id": "tut_03", "name": "Phục vụ khách đầu",  "desc": "Thu tiền 1 khách hàng thành công",         "target": 1,  "money": 20,   "xp": 30},
    {"id": "tut_04", "name": "Xé pack đầu tiên",   "desc": "Mở một gói bài từ túi đồ [F]",             "target": 1,  "money": 25,   "xp": 40},
    {"id": "tut_05", "name": "Mở máy tính",        "desc": "Mở PC quản lý [Tab] và xem tổng quan",    "target": 1,  "money": 10,   "xp": 15},
]

DAILY_QUEST_POOL: list[dict] = [
    {"id": "day_srv",  "name": "Phục vụ khách",    "desc": "Phục vụ {target} khách hàng hôm nay",   "targets": [5,8,12],  "money": [50,80,120],  "xp": [30,50,80]},
    {"id": "day_rev",  "name": "Doanh thu mục tiêu","desc": "Đạt doanh thu ${target} hôm nay",       "targets": [100,200,350], "money": [60,100,160], "xp": [40,70,110]},
    {"id": "day_pack", "name": "Bán gói bài",       "desc": "Bán {target} gói bài trong ngày",       "targets": [4,8,12],  "money": [40,70,110],  "xp": [25,45,70]},
    {"id": "day_open", "name": "Mở pack sưu tầm",  "desc": "Tự mở {target} gói bài trong ngày",     "targets": [1,3,5],   "money": [20,40,70],   "xp": [15,30,50]},
    {"id": "day_lvl",  "name": "Kiếm EXP",          "desc": "Kiếm {target} EXP hôm nay",             "targets": [50,100,200],"money": [30,60,110], "xp": [20,40,70]},
]

ACHIEVEMENTS: list[dict] = [
    {"id": "ach_first_sale",    "name": "Giao dịch đầu tiên",   "desc": "Hoàn thành giao dịch đầu tiên",   "target": 1,   "money": 50,  "xp": 100},
    {"id": "ach_100_customers", "name": "100 Khách",             "desc": "Phục vụ 100 khách hàng",          "target": 100, "money": 200, "xp": 300},
    {"id": "ach_1000_money",    "name": "Phú thương",           "desc": "Có $1,000 trong tài khoản",       "target": 1000,"money": 100, "xp": 150},
    {"id": "ach_legendary",     "name": "Rút Huyền Thoại",     "desc": "Rút được 1 thẻ Legendary",         "target": 1,   "money": 100, "xp": 200},
    {"id": "ach_10_days",       "name": "10 Ngày Kinh Doanh",  "desc": "Vượt qua 10 ngày kinh doanh",     "target": 10,  "money": 150, "xp": 250},
    {"id": "ach_full_set",      "name": "Bộ Sưu Tập Hoàn Chỉnh","desc": "Thu thập đủ 24 loại thẻ",        "target": 24,  "money": 500, "xp": 500},
]


class QuestSystem:
    """Quản lý quests và achievements."""

    def __init__(self):
        self.daily_quests: list[Quest] = []
        self.achievements: list[Quest] = []
        self.tutorial_quests: list[Quest] = []
        self.completed_quest_ids: set[str] = set()
        self._init_tutorial()
        self._init_achievements()
        game_logger.info("🎯 QuestSystem initialized")

    def _init_tutorial(self):
        for t in TUTORIAL_QUESTS:
            q = Quest(
                quest_id=t["id"],
                name=t["name"],
                description=t["desc"],
                quest_type=QuestType.TUTORIAL,
                target_value=t["target"],
                reward_money=t["money"],
                reward_xp=t["xp"],
            )
            self.tutorial_quests.append(q)

    def _init_achievements(self):
        for a in ACHIEVEMENTS:
            q = Quest(
                quest_id=a["id"],
                name=a["name"],
                description=a["desc"],
                quest_type=QuestType.ACHIEVEMENT,
                target_value=a["target"],
                reward_money=a["money"],
                reward_xp=a["xp"],
            )
            self.achievements.append(q)

    def generate_daily_quests(self, day: int, player_level: int = 1):
        """Tạo 3 nhiệm vụ ngày mới."""
        self.daily_quests.clear()

        # Chọn ngẫu nhiên 3 loại khác nhau
        pool = random.sample(DAILY_QUEST_POOL, min(3, len(DAILY_QUEST_POOL)))

        # Độ khó dựa vào level
        diff_idx = min(2, max(0, (player_level - 1) // 2))

        for i, template in enumerate(pool):
            target = template["targets"][diff_idx]
            money  = template["money"][diff_idx]
            xp     = template["xp"][diff_idx]
            q = Quest(
                quest_id=f"{template['id']}_d{day}",
                name=template["name"],
                description=template["desc"].format(target=target),
                quest_type=QuestType.DAILY,
                target_value=target,
                reward_money=money,
                reward_xp=xp,
                day_assigned=day,
            )
            self.daily_quests.append(q)

        game_logger.info(f"🎯 Generated {len(self.daily_quests)} daily quests for Day {day}")

    # ─── Event hooks (gọi từ game logic) ─────────────────────────────────
    def on_customer_served(self, count: int = 1):
        self._advance_quests("day_srv", count)
        self._advance_achievement("ach_100_customers", count)

    def on_revenue_earned(self, amount: float):
        self._advance_quests("day_rev", amount)

    def on_pack_sold(self, count: int = 1):
        self._advance_quests("day_pack", count)

    def on_pack_opened(self, count: int = 1):
        self._advance_quests("day_open", count)

    def on_xp_earned(self, amount: int):
        self._advance_quests("day_lvl", amount)

    def on_first_day_started(self):
        self._advance_tutorial("tut_01")

    def on_first_restock(self):
        self._advance_tutorial("tut_02")

    def on_first_checkout(self):
        self._advance_tutorial("tut_03")
        self._advance_achievement("ach_first_sale")

    def on_first_pack_opened(self):
        self._advance_tutorial("tut_04")

    def on_pc_opened(self):
        self._advance_tutorial("tut_05")

    def on_legendary_pulled(self):
        self._advance_achievement("ach_legendary")

    def on_day_passed(self, day: int):
        self._advance_achievement_by_id("ach_10_days", 1)

    def on_money_updated(self, current_money: float):
        if current_money >= 1000:
            self._advance_achievement_by_id("ach_1000_money", 1)

    def on_unique_cards_updated(self, unique_count: int):
        ach = self._find_achievement("ach_full_set")
        if ach and ach.status == QuestStatus.ACTIVE:
            ach.current_value = unique_count

    # ─── Claim reward ─────────────────────────────────────────────────────
    def try_claim(self, quest_id: str) -> tuple[bool, float, int]:
        """
        Claim reward nếu hoàn thành.
        Returns (success, money_reward, xp_reward).
        """
        quest = self._find_any(quest_id)
        if not quest:
            return False, 0.0, 0
        if not quest.is_complete:
            return False, 0.0, 0
        if quest.status == QuestStatus.CLAIMED:
            return False, 0.0, 0

        quest.status = QuestStatus.CLAIMED
        self.completed_quest_ids.add(quest_id)
        game_logger.info(f"🎯 Quest claimed: {quest.name} +${quest.reward_money} +{quest.reward_xp}XP")
        return True, quest.reward_money, quest.reward_xp

    # ─── Auto-check complete ───────────────────────────────────────────────
    def check_completions(self) -> list[Quest]:
        """Trả về danh sách quests vừa hoàn thành (chưa claim)."""
        newly_done = []
        for q in self.all_active_quests:
            if q.is_complete and q.status == QuestStatus.ACTIVE:
                q.status = QuestStatus.COMPLETED
                newly_done.append(q)
                game_logger.info(f"🎯 Quest completed: {q.name}")
        return newly_done

    @property
    def all_active_quests(self) -> list[Quest]:
        return [
            *[q for q in self.tutorial_quests if q.status == QuestStatus.ACTIVE],
            *[q for q in self.daily_quests if q.status == QuestStatus.ACTIVE],
            *[q for q in self.achievements if q.status == QuestStatus.ACTIVE],
        ]

    @property
    def has_unclaimed(self) -> bool:
        return any(
            q.status == QuestStatus.COMPLETED
            for q in [*self.daily_quests, *self.achievements, *self.tutorial_quests]
        )

    # ─── Helpers ──────────────────────────────────────────────────────────
    def _advance_quests(self, template_prefix: str, amount: float):
        for q in self.daily_quests:
            if q.quest_id.startswith(template_prefix) and q.status == QuestStatus.ACTIVE:
                q.advance(amount)

    def _advance_tutorial(self, quest_id: str):
        q = next((t for t in self.tutorial_quests if t.quest_id == quest_id), None)
        if q and q.status == QuestStatus.ACTIVE:
            q.advance(1)

    def _advance_achievement(self, quest_id: str, amount: float = 1.0):
        self._advance_achievement_by_id(quest_id, amount)

    def _advance_achievement_by_id(self, quest_id: str, amount: float):
        q = self._find_achievement(quest_id)
        if q and q.status == QuestStatus.ACTIVE:
            q.advance(amount)

    def _find_achievement(self, quest_id: str) -> Quest | None:
        return next((a for a in self.achievements if a.quest_id == quest_id), None)

    def _find_any(self, quest_id: str) -> Quest | None:
        for col in [self.tutorial_quests, self.daily_quests, self.achievements]:
            q = next((x for x in col if x.quest_id == quest_id), None)
            if q:
                return q
        return None

    # ─── Serialize ────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return {
            "daily_quests": [q.to_dict() for q in self.daily_quests],
            "achievements": [q.to_dict() for q in self.achievements],
            "tutorial_quests": [q.to_dict() for q in self.tutorial_quests],
            "completed_quest_ids": list(self.completed_quest_ids),
        }

    def from_dict(self, data: dict):
        self.daily_quests = [Quest.from_dict(d) for d in data.get("daily_quests", [])]
        self.tutorial_quests = [Quest.from_dict(d) for d in data.get("tutorial_quests", [])]
        self.completed_quest_ids = set(data.get("completed_quest_ids", []))

        # Achievements: merge với default để không mất khi thêm mới
        saved_ach = {d["quest_id"]: Quest.from_dict(d) for d in data.get("achievements", [])}
        for ach in self.achievements:
            if ach.quest_id in saved_ach:
                saved_ach[ach.quest_id].name = ach.name
                self.achievements[self.achievements.index(ach)] = saved_ach[ach.quest_id]

        game_logger.info(f"🎯 Loaded quests: {len(self.daily_quests)} daily, "
                         f"{len(self.achievements)} achievements")
