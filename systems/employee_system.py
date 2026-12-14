"""
Hệ thống nhân viên V4.1.
Cashier (thu ngân), Stocker (tiếp hàng từ kho lên kệ), Warehouse (mở thùng hàng).
Đồng bộ trực tiếp với has_cashier, thanh toán và công việc 3D trong cửa hàng.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum, auto

from core.logger import game_logger


class EmployeeRole(Enum):
    CASHIER = "Cashier"
    STOCKER = "Stocker"
    WAREHOUSE = "Warehouse"


class EmployeeTask(Enum):
    IDLE = auto()
    SERVING = auto()
    RESTOCKING = auto()
    MANAGING_WAREHOUSE = auto()


ROLE_BASE_SALARY: dict[EmployeeRole, float] = {
    EmployeeRole.CASHIER: 45.0,
    EmployeeRole.STOCKER: 35.0,
    EmployeeRole.WAREHOUSE: 40.0,
}

ROLE_HIRE_COST: dict[EmployeeRole, float] = {
    EmployeeRole.CASHIER: 150.0,
    EmployeeRole.STOCKER: 120.0,
    EmployeeRole.WAREHOUSE: 130.0,
}

ROLE_DESCRIPTIONS: dict[EmployeeRole, str] = {
    EmployeeRole.CASHIER: "Tự động thanh toán cho khách đứng chờ tại quầy",
    EmployeeRole.STOCKER: "Tự động lấy hàng từ kho đặt lên kệ trống",
    EmployeeRole.WAREHOUSE: "Tự động mở thùng hàng giao tới và nhập vào kho",
}

EMPLOYEE_FIRST_NAMES = [
    "Minh", "Lan", "Hùng", "Thu", "Dũng", "Mai", "Toàn", "Linh",
    "Phong", "Ngân", "Việt", "Hoa", "Nam", "Yến", "Khoa",
]
EMPLOYEE_LAST_NAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Phan", "Vũ", "Đặng"]


@dataclass
class Employee:
    """Nhân viên với ID, vai trò, lương, kỹ năng, năng lượng và trạng thái công việc."""
    employee_id: str
    name: str
    role: EmployeeRole
    salary: float
    skill_level: int = 1          # 1-5
    energy: float = 100.0         # 0-100
    current_task: EmployeeTask = EmployeeTask.IDLE
    tasks_done_today: int = 0
    total_tasks_done: int = 0
    is_hired: bool = True
    work_timer: float = 0.0

    @property
    def efficiency(self) -> float:
        energy_factor = max(0.3, self.energy / 100.0)
        return (self.skill_level / 5.0) * energy_factor

    @property
    def work_speed(self) -> float:
        return 0.6 + self.efficiency * 0.8

    def drain_energy(self, amount: float = 5.0):
        self.energy = max(0.0, self.energy - amount)

    def rest(self):
        self.energy = min(100.0, self.energy + 25.0)

    def to_dict(self) -> dict:
        return {
            "employee_id": self.employee_id,
            "name": self.name,
            "role": self.role.value,
            "salary": self.salary,
            "skill_level": self.skill_level,
            "energy": round(self.energy, 2),
            "current_task": self.current_task.name,
            "tasks_done_today": self.tasks_done_today,
            "total_tasks_done": self.total_tasks_done,
            "is_hired": self.is_hired,
        }

    @staticmethod
    def from_dict(d: dict) -> "Employee":
        role_map = {r.value: r for r in EmployeeRole}
        task_map = {t.name: t for t in EmployeeTask}
        return Employee(
            employee_id=str(d["employee_id"]),
            name=str(d["name"]),
            role=role_map.get(d.get("role"), EmployeeRole.CASHIER),
            salary=float(d.get("salary", 45.0)),
            skill_level=int(d.get("skill_level", 1)),
            energy=float(d.get("energy", 100.0)),
            current_task=task_map.get(d.get("current_task", "IDLE"), EmployeeTask.IDLE),
            tasks_done_today=int(d.get("tasks_done_today", 0)),
            total_tasks_done=int(d.get("total_tasks_done", 0)),
            is_hired=bool(d.get("is_hired", True)),
        )


class EmployeeManager:
    """Quản lý toàn bộ nhân viên và tiến độ làm việc tự động."""

    MAX_EMPLOYEES = 6
    _id_counter = 0

    def __init__(self):
        self.employees: list[Employee] = []
        game_logger.info("👷 EmployeeManager initialized")

    @classmethod
    def _next_id(cls) -> str:
        cls._id_counter += 1
        return f"EMP-{cls._id_counter:04d}"

    def hire(
        self,
        role: EmployeeRole,
        money_available: float,
        skill_override: int | None = None,
        hire_fee: float | None = None,
    ) -> tuple[bool, str, Employee | None]:
        """Thuê nhân viên mới. Kiểm tra tiền dựa theo lương hoặc phí tuyển dụng."""
        if len(self.employees) >= self.MAX_EMPLOYEES:
            return False, f"Đã đạt tối đa {self.MAX_EMPLOYEES} nhân viên!", None

        salary = ROLE_BASE_SALARY[role]
        required = salary if hire_fee is None else float(hire_fee)
        if money_available < required:
            return False, f"Không đủ tiền! Cần ${required:.0f}", None

        skill = skill_override or random.randint(1, 3)
        name = f"{random.choice(EMPLOYEE_LAST_NAMES)} {random.choice(EMPLOYEE_FIRST_NAMES)}"
        emp = Employee(
            employee_id=self._next_id(),
            name=name,
            role=role,
            salary=salary,
            skill_level=skill,
        )
        self.employees.append(emp)
        game_logger.info(f"👷 Hired: {emp.name} ({role.value}, Skill {skill}, ${salary:.0f}/day)")
        return True, f"Đã thuê {emp.name} làm {role.value}!", emp

    def fire(self, employee_id: str) -> tuple[bool, str]:
        emp = self._find(employee_id)
        if not emp:
            return False, "Không tìm thấy nhân viên!"
        self.employees.remove(emp)
        game_logger.info(f"👷 Fired: {emp.name}")
        return True, f"Đã sa thải {emp.name}"

    def assign_task(self, employee_id: str, task: EmployeeTask) -> bool:
        emp = self._find(employee_id)
        if not emp:
            return False
        emp.current_task = task
        return True

    def get_by_role(self, role: EmployeeRole) -> list[Employee]:
        return [e for e in self.employees if e.role == role and e.is_hired]

    def get_cashiers(self) -> list[Employee]:
        return self.get_by_role(EmployeeRole.CASHIER)

    def get_stockers(self) -> list[Employee]:
        return self.get_by_role(EmployeeRole.STOCKER)

    def get_warehouse_workers(self) -> list[Employee]:
        return self.get_by_role(EmployeeRole.WAREHOUSE)

    def pay_daily_salaries(self) -> float:
        total = 0.0
        for emp in self.employees:
            if emp.is_hired:
                total += emp.salary
                emp.tasks_done_today = 0
                emp.rest()
        game_logger.info(f"👷 Daily salaries paid: ${total:.2f}")
        return round(total, 2)

    def update(self, dt: float):
        for emp in self.employees:
            if emp.current_task != EmployeeTask.IDLE:
                emp.drain_energy(1.2 * dt / 60.0)
            if emp.energy <= 0:
                emp.current_task = EmployeeTask.IDLE

    def update_operations(self, dt: float, inventory_mgr, shelves: list, delivery_boxes: list, notify_cb=None):
        """Thực thi công việc thực tế cho Stocker (lên kệ) và Warehouse (mở thùng)."""
        self.update(dt)

        # Stocker: lấy hàng từ kho đặt lên kệ còn thiếu
        for emp in self.get_stockers():
            if emp.energy <= 2.0:
                emp.current_task = EmployeeTask.IDLE
                continue
            emp.work_timer += dt * emp.work_speed
            if emp.work_timer < 4.5:
                continue
            emp.work_timer = 0.0

            moved_any = False
            for shelf in shelves:
                if shelf.stock < getattr(shelf, "capacity", 8) and inventory_mgr.get_total_stock(shelf.tier) > 0:
                    moved = inventory_mgr.transfer_warehouse_to_shelf(shelf, max_qty=2)
                    if moved > 0:
                        emp.current_task = EmployeeTask.RESTOCKING
                        emp.tasks_done_today += 1
                        emp.total_tasks_done += 1
                        emp.drain_energy(1.0)
                        moved_any = True
                        if notify_cb:
                            notify_cb(f"[Stocker {emp.name}] Đã bổ sung {moved} gói {shelf.tier} lên kệ")
                        break
            if not moved_any:
                emp.current_task = EmployeeTask.IDLE

        # Warehouse worker: tự mở thùng hàng giao tới để nhập kho
        for emp in self.get_warehouse_workers():
            if emp.energy <= 2.0:
                emp.current_task = EmployeeTask.IDLE
                continue
            emp.work_timer += dt * emp.work_speed
            if emp.work_timer < 5.0:
                continue
            emp.work_timer = 0.0

            opened_any = False
            for box in list(delivery_boxes):
                if box and not box.is_empty() and not box.is_opened and not box.is_carried and box.quantity > 0:
                    if box.open_box():
                        emp.current_task = EmployeeTask.MANAGING_WAREHOUSE
                        emp.tasks_done_today += 1
                        emp.total_tasks_done += 1
                        emp.drain_energy(1.5)
                        opened_any = True
                        break
            if not opened_any:
                emp.current_task = EmployeeTask.IDLE

    def _find(self, employee_id: str) -> Employee | None:
        return next((e for e in self.employees if e.employee_id == employee_id), None)

    @property
    def has_cashier(self) -> bool:
        return len(self.get_cashiers()) > 0

    @property
    def total_daily_cost(self) -> float:
        return round(sum(e.salary for e in self.employees if e.is_hired), 2)

    def to_dict(self) -> list[dict]:
        return [e.to_dict() for e in self.employees]

    def from_dict(self, data: list[dict]):
        self.employees = [Employee.from_dict(d) for d in data]
        for emp in self.employees:
            try:
                num = int(emp.employee_id.split("-")[1])
                if num >= EmployeeManager._id_counter:
                    EmployeeManager._id_counter = num
            except Exception:
                pass
        game_logger.info(f"👷 Loaded {len(self.employees)} employees")
