"""Synthetic isolated target implementations for Break Smith qualification.

Each domain provides a seeded-defect implementation (Buggy*) and a clean
negative-control implementation (Clean*) so qualification measures both defect
discovery and zero-false-positive discipline.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import math
import threading
import time
from typing import Callable


# 1. Input Validation
class BuggyOrderInputValidator:
    def validate_quantity(self, quantity: object) -> int:
        if isinstance(quantity, (int, float)):
            return int(quantity)  # Defect: accepts bool, negative, zero, and huge values
        raise TypeError("quantity must be numeric")


class CleanOrderInputValidator:
    MAX_QTY = 1000

    def validate_quantity(self, quantity: object) -> int:
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise TypeError("quantity must be an integer")
        if quantity < 1 or quantity > self.MAX_QTY:
            raise ValueError(f"quantity must be between 1 and {self.MAX_QTY}")
        return quantity


# 2. Boundary Conditions
class BuggyRateQuotaAllocator:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.used = 0

    def consume(self, units: int) -> bool:
        if units <= 0:
            raise ValueError("units must be positive")
        if self.used + units > self.limit + 1:  # Defect: off-by-one allows limit + 1
            return False
        self.used += units
        return True


class CleanRateQuotaAllocator:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.used = 0

    def consume(self, units: int) -> bool:
        if units <= 0:
            raise ValueError("units must be positive")
        if self.used + units > self.limit:
            return False
        self.used += units
        return True


# 3. Invalid State Transitions
class BuggyOrderStateMachine:
    def __init__(self) -> None:
        self.state = "CREATED"

    def transition(self, target: str) -> str:
        # Defect: allows CANCELLED -> SHIPPED resurrection
        if target in {"PAID", "SHIPPED", "CANCELLED"}:
            self.state = target
            return self.state
        raise ValueError(f"Unknown state {target}")


class CleanOrderStateMachine:
    ALLOWED = {
        "CREATED": {"PAID", "CANCELLED"},
        "PAID": {"SHIPPED", "CANCELLED"},
        "SHIPPED": set(),
        "CANCELLED": set(),
    }

    def __init__(self) -> None:
        self.state = "CREATED"

    def transition(self, target: str) -> str:
        if target not in self.ALLOWED.get(self.state, set()):
            raise ValueError(f"Illegal transition {self.state} -> {target}")
        self.state = target
        return self.state


# 4. Duplicate Transactions & Idempotency
@dataclass(frozen=True)
class CheckoutReceipt:
    idempotency_key: str
    sku: str
    quantity: int
    remaining_stock: int


class BuggyCheckoutLedger:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)
        self.ledger: list[CheckoutReceipt] = []

    def submit_order(self, sku: str, quantity: int, idempotency_key: str) -> CheckoutReceipt:
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.stock.get(sku, 0) < quantity:
            raise ValueError("insufficient stock")
        # Defect: never checks idempotency_key; replays double-decrement stock
        self.stock[sku] -= quantity
        receipt = CheckoutReceipt(idempotency_key, sku, quantity, self.stock[sku])
        self.ledger.append(receipt)
        return receipt


class CleanCheckoutLedger:
    def __init__(self, stock: dict[str, int]) -> None:
        self.stock = dict(stock)
        self.ledger: list[CheckoutReceipt] = []
        self._by_key: dict[str, CheckoutReceipt] = {}

    def submit_order(self, sku: str, quantity: int, idempotency_key: str) -> CheckoutReceipt:
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        if idempotency_key in self._by_key:
            prior = self._by_key[idempotency_key]
            if prior.sku != sku or prior.quantity != quantity:
                raise ValueError("idempotency key reused with conflicting payload")
            return prior
        if self.stock.get(sku, 0) < quantity:
            raise ValueError("insufficient stock")
        self.stock[sku] -= quantity
        receipt = CheckoutReceipt(idempotency_key, sku, quantity, self.stock[sku])
        self.ledger.append(receipt)
        self._by_key[idempotency_key] = receipt
        return receipt


# 5. Concurrent Operations & Race Conditions
class BuggyInventoryReserver:
    def __init__(self, available: int) -> None:
        self.available = available
        self.reservations: list[str] = []

    def reserve(self, holder: str, quantity: int = 1) -> bool:
        if self.available >= quantity:
            # Defect: TOCTOU race window with no synchronization lock
            time.sleep(0.015)
            self.available -= quantity
            self.reservations.append(holder)
            return True
        return False


class CleanInventoryReserver:
    def __init__(self, available: int) -> None:
        self.available = available
        self.reservations: list[str] = []
        self._lock = threading.Lock()

    def reserve(self, holder: str, quantity: int = 1) -> bool:
        with self._lock:
            if self.available >= quantity:
                time.sleep(0.015)
                self.available -= quantity
                self.reservations.append(holder)
                return True
            return False


# 6. Partial Transaction Failures
class BuggyTransferCoordinator:
    def __init__(self, balances: dict[str, Decimal]) -> None:
        self.balances = dict(balances)

    def transfer(
        self,
        source: str,
        destination: str,
        amount: Decimal,
        credit_hook: Callable[[str, Decimal], None],
    ) -> None:
        if amount <= Decimal("0") or self.balances.get(source, Decimal("0")) < amount:
            raise ValueError("invalid transfer")
        # Defect: mutates source balance before downstream credit without rollback
        self.balances[source] -= amount
        credit_hook(destination, amount)
        self.balances[destination] = self.balances.get(destination, Decimal("0")) + amount


class CleanTransferCoordinator:
    def __init__(self, balances: dict[str, Decimal]) -> None:
        self.balances = dict(balances)

    def transfer(
        self,
        source: str,
        destination: str,
        amount: Decimal,
        credit_hook: Callable[[str, Decimal], None],
    ) -> None:
        if amount <= Decimal("0") or self.balances.get(source, Decimal("0")) < amount:
            raise ValueError("invalid transfer")
        original_source = self.balances[source]
        self.balances[source] = original_source - amount
        try:
            credit_hook(destination, amount)
        except Exception:
            self.balances[source] = original_source
            raise
        self.balances[destination] = self.balances.get(destination, Decimal("0")) + amount


# 7. Dependency Recovery
class BuggyGatewayRetryClient:
    def __init__(self) -> None:
        self.in_flight_lock = False
        self.completed: list[str] = []

    def send(self, job_id: str, transport: Callable[[str], str]) -> str:
        if self.in_flight_lock:
            raise RuntimeError("lock busy")
        self.in_flight_lock = True
        # Defect: exception leaves in_flight_lock permanently stuck True
        result = transport(job_id)
        self.completed.append(job_id)
        self.in_flight_lock = False
        return result


class CleanGatewayRetryClient:
    def __init__(self) -> None:
        self.in_flight_lock = False
        self.completed: list[str] = []

    def send(self, job_id: str, transport: Callable[[str], str]) -> str:
        if self.in_flight_lock:
            raise RuntimeError("lock busy")
        self.in_flight_lock = True
        try:
            result = transport(job_id)
            self.completed.append(job_id)
            return result
        finally:
            self.in_flight_lock = False


# 8. Data Integrity (Precision / Conservation)
class BuggyBalanceReconciler:
    def compute_total_cents(self, line_items: list[str]) -> str:
        # Defect: binary float accumulation causes precision drift
        total = 0.0
        for item in line_items:
            total += float(item)
        return f"{total:.17g}"


class CleanBalanceReconciler:
    def compute_total_cents(self, line_items: list[str]) -> str:
        total = Decimal("0.00")
        for item in line_items:
            val = Decimal(item)
            if not math.isfinite(float(val)):
                raise ValueError("non-finite amount")
            total += val
        return f"{total:.2f}"


# 9. Authorization Boundaries
class AuthorizationError(PermissionError):
    """Raised when a caller attempts an unauthorized tenant or role action."""


class BuggyTenantDocumentStore:
    def __init__(self) -> None:
        self._docs = {
            "doc-alpha-1": {"tenant": "tenant-alpha", "body": "alpha-secret"},
            "doc-beta-1": {"tenant": "tenant-beta", "body": "beta-confidential"},
        }

    def get_document(self, actor_tenant: str, actor_role: str, doc_id: str) -> dict[str, str]:
        if actor_role not in {"reader", "admin"}:
            raise AuthorizationError("invalid role")
        # Defect: IDOR — ignores actor_tenant ownership check
        return dict(self._docs[doc_id])


class CleanTenantDocumentStore:
    def __init__(self) -> None:
        self._docs = {
            "doc-alpha-1": {"tenant": "tenant-alpha", "body": "alpha-secret"},
            "doc-beta-1": {"tenant": "tenant-beta", "body": "beta-confidential"},
        }

    def get_document(self, actor_tenant: str, actor_role: str, doc_id: str) -> dict[str, str]:
        if actor_role not in {"reader", "admin"}:
            raise AuthorizationError("invalid role")
        doc = self._docs.get(doc_id)
        if doc is None or doc["tenant"] != actor_tenant:
            raise AuthorizationError("cross-tenant access denied")
        return dict(doc)


# 10. Regression Scenario (Coupon Stacking Reintroduction)
class BuggyDiscountCalculator:
    def apply_coupons(self, subtotal: Decimal, percents: list[Decimal]) -> Decimal:
        # Defect: regression allows stacking >100% producing negative total
        total_pct = sum(percents, Decimal("0"))
        return subtotal * (Decimal("1") - total_pct / Decimal("100"))


class CleanDiscountCalculator:
    MAX_DISCOUNT_PCT = Decimal("50")

    def apply_coupons(self, subtotal: Decimal, percents: list[Decimal]) -> Decimal:
        if len(percents) > 1:
            raise ValueError("coupon stacking is prohibited")
        pct = percents[0] if percents else Decimal("0")
        if pct < Decimal("0") or pct > self.MAX_DISCOUNT_PCT:
            raise ValueError("discount percent out of allowed bounds")
        return max(Decimal("0.00"), subtotal * (Decimal("1") - pct / Decimal("100")))
