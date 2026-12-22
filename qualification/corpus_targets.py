"""Synthetic isolated target implementations for Break Smith qualification.

Covers all 13 canonical failure families. Each family provides a seeded-defect
implementation (Buggy*) and a clean negative-control implementation (Clean*) so
qualification measures both defect discovery and zero-false-positive discipline.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import threading
from typing import Callable


# 1. INVALID_INPUTS
class BuggyOrderInputValidator:
    def validate_quantity(self, quantity: object) -> int:
        if isinstance(quantity, (int, float)):
            return int(quantity)  # Defect: accepts bool, negative, zero, float, and oversized values
        raise TypeError("quantity must be numeric")


class CleanOrderInputValidator:
    MAX_QTY = 1000

    def validate_quantity(self, quantity: object) -> int:
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            raise TypeError("quantity must be an integer")
        if quantity < 1 or quantity > self.MAX_QTY:
            raise ValueError(f"quantity must be between 1 and {self.MAX_QTY}")
        return quantity


# 2. BOUNDARY_CONDITIONS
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


# 3. STATE_TRANSITION_FAILURES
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


# 4. CONCURRENCY (Lost Update Under Overlapping Increments)
class BuggyCounterAggregator:
    def __init__(self) -> None:
        self.total = 0

    def increment(self, delta: int = 1, on_read: Callable[[], None] | None = None) -> int:
        # Defect: unsynchronized read-modify-write loses overlapping updates
        current = self.total
        if on_read is not None:
            on_read()
        self.total = current + delta
        return self.total


class CleanCounterAggregator:
    def __init__(self) -> None:
        self.total = 0
        self._lock = threading.Lock()

    def increment(self, delta: int = 1, on_read: Callable[[], None] | None = None) -> int:
        with self._lock:
            current = self.total
            if on_read is not None:
                on_read()
            self.total = current + delta
            return self.total


# 5. RACE_CONDITIONS (TOCTOU Check-Then-Act Oversell)
class BuggyInventoryReserver:
    def __init__(self, available: int) -> None:
        self.available = available
        self.reservations: list[str] = []

    def reserve(
        self,
        holder: str,
        quantity: int = 1,
        on_check: Callable[[], None] | None = None,
    ) -> bool:
        if self.available >= quantity:
            # Defect: TOCTOU race window with no synchronization lock
            if on_check is not None:
                on_check()
            self.available -= quantity
            self.reservations.append(holder)
            return True
        return False


class CleanInventoryReserver:
    def __init__(self, available: int) -> None:
        self.available = available
        self.reservations: list[str] = []
        self._lock = threading.Lock()

    def reserve(
        self,
        holder: str,
        quantity: int = 1,
        on_check: Callable[[], None] | None = None,
    ) -> bool:
        with self._lock:
            if self.available >= quantity:
                if on_check is not None:
                    on_check()
                self.available -= quantity
                self.reservations.append(holder)
                return True
            return False


# 6. IDEMPOTENCY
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


# 7. DUPLICATE_PROCESSING (At-Least-Once Queue Message Redelivery)
class BuggyJobQueueProcessor:
    def __init__(self) -> None:
        self.points: dict[str, int] = {}

    def process_message(self, message_id: str, user_id: str, reward_points: int) -> int:
        if not message_id or not user_id or reward_points <= 0:
            raise ValueError("invalid reward message")
        # Defect: processes redelivered message_id multiple times
        self.points[user_id] = self.points.get(user_id, 0) + reward_points
        return self.points[user_id]


class CleanJobQueueProcessor:
    def __init__(self) -> None:
        self.points: dict[str, int] = {}
        self._processed_ids: set[str] = set()

    def process_message(self, message_id: str, user_id: str, reward_points: int) -> int:
        if not message_id or not user_id or reward_points <= 0:
            raise ValueError("invalid reward message")
        if message_id in self._processed_ids:
            return self.points.get(user_id, 0)
        self._processed_ids.add(message_id)
        self.points[user_id] = self.points.get(user_id, 0) + reward_points
        return self.points[user_id]


# 8. TRANSACTION_INTEGRITY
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


# 9. DEPENDENCY_FAILURES (Swallowed Downstream Error Returning Corrupted Zero Price)
class BuggyPaymentQuoteClient:
    def fetch_price_usd(self, sku: str, pricing_api: Callable[[str], Decimal]) -> Decimal:
        try:
            return pricing_api(sku)
        except Exception:
            # Defect: silently swallows 503/timeout and returns $0.00 free checkout price
            return Decimal("0.00")


class CleanPaymentQuoteClient:
    def fetch_price_usd(self, sku: str, pricing_api: Callable[[str], Decimal]) -> Decimal:
        price = pricing_api(sku)
        if price <= Decimal("0.00"):
            raise ValueError("downstream pricing returned non-positive quote")
        return price


# 10. RECOVERY_BEHAVIOR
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


# 11. DATA_CONSISTENCY
class BuggyBalanceReconciler:
    def format_total_currency(self, line_items: list[str]) -> str:
        # Defect: binary float accumulation causes precision drift
        total = 0.0
        for item in line_items:
            total += float(item)
        return f"{total:.17g}"


class CleanBalanceReconciler:
    def format_total_currency(self, line_items: list[str]) -> str:
        total = Decimal("0.00")
        for item in line_items:
            val = Decimal(item)
            if not val.is_finite():
                raise ValueError("non-finite amount")
            total += val
        return f"{total:.2f}"


# 12. AUTHORIZATION_BOUNDARIES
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


# 13. REGRESSION_RISKS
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
