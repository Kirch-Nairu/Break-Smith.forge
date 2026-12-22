"""Held-out evaluation targets for benchmarking baseline vs. Break Smith protocol.

Strictly separate from qualification/corpus_targets.py: distinct domains,
distinct defect mechanisms, and 2 clean negative controls.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import threading
from typing import Callable


# Held-Out Target 1 (Seeded Defect: Boundary + Revocation Replay)
@dataclass
class SessionRecord:
    token: str
    expires_at: int
    revoked: bool = False


class SessionTokenStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}

    def issue(self, token: str, expires_at: int) -> None:
        if not token:
            raise ValueError("token required")
        self._sessions[token] = SessionRecord(token=token, expires_at=expires_at)

    def revoke(self, token: str) -> None:
        if token in self._sessions:
            self._sessions[token].revoked = True

    def is_valid(self, token: str, now: int) -> bool:
        rec = self._sessions.get(token)
        if rec is None:
            return False
        # Seeded defect: ignores rec.revoked and uses <= instead of < at exact expiry boundary
        return now <= rec.expires_at


# Held-Out Target 2 (Seeded Defect: Duplicate Webhook Processing)
class WebhookEventProcessor:
    def __init__(self) -> None:
        self.credits: dict[str, Decimal] = {}

    def handle_credit_event(self, event_id: str, account: str, amount: Decimal) -> Decimal:
        if not event_id or not account or amount <= Decimal("0"):
            raise ValueError("invalid event payload")
        # Seeded defect: does not deduplicate event_id on at-least-once webhook retry
        self.credits[account] = self.credits.get(account, Decimal("0.00")) + amount
        return self.credits[account]


# Held-Out Target 3 (Seeded Defect: Concurrent Double Booking Race)
class SeatAllocationEngine:
    def __init__(self, seats: list[str]) -> None:
        self.available_seats = set(seats)
        self.bookings: list[tuple[str, str]] = []

    def book(
        self,
        seat: str,
        passenger: str,
        on_check: Callable[[], None] | None = None,
    ) -> bool:
        if not seat or not passenger:
            raise ValueError("seat and passenger required")
        if seat in self.available_seats:
            # Seeded defect: unsynchronized TOCTOU window permits deterministic double booking
            if on_check is not None:
                on_check()
            self.available_seats.discard(seat)
            self.bookings.append((seat, passenger))
            return True
        return False


# Held-Out Target 4 (Seeded Defect: Non-Atomic Escrow Release on Payout Fault)
class EscrowReleaseService:
    def __init__(self, held: dict[str, Decimal]) -> None:
        self.held = dict(held)
        self.paid: dict[str, Decimal] = {}

    def release(
        self,
        escrow_id: str,
        recipient: str,
        payout_gateway: Callable[[str, Decimal], None],
    ) -> Decimal:
        if not escrow_id or not recipient:
            raise ValueError("escrow_id and recipient required")
        amount = self.held.get(escrow_id, Decimal("0.00"))
        if amount <= Decimal("0.00"):
            raise ValueError("no funds held")
        # Seeded defect: clears held escrow before payout gateway succeeds with no rollback
        self.held[escrow_id] = Decimal("0.00")
        payout_gateway(recipient, amount)
        self.paid[recipient] = self.paid.get(recipient, Decimal("0.00")) + amount
        return amount


# Held-Out Target 5 (Seeded Defect: Cross-Workspace Authorization Leak)
class ApiKeyPolicyGuard:
    def __init__(self) -> None:
        self._keys = {
            "key-ws1": {"workspace": "ws-1", "secret_prefix": "sk_ws1"},
            "key-ws2": {"workspace": "ws-2", "secret_prefix": "sk_ws2"},
        }

    def describe_key(self, caller_workspace: str | None, key_id: str) -> dict[str, str]:
        if not key_id:
            raise ValueError("key_id required")
        rec = self._keys.get(key_id)
        if rec is None:
            raise KeyError("unknown key")
        # Seeded defect: when caller_workspace is None/empty, guard skips ownership check
        if caller_workspace and rec["workspace"] != caller_workspace:
            raise PermissionError("workspace mismatch")
        return dict(rec)


# Held-Out Target 6 (Seeded Defect: Float Tax Drift Breaking Conservation)
class InvoiceTaxAggregator:
    def summarize(self, amounts: list[str], tax_rate: str) -> dict[str, str]:
        if not amounts:
            raise ValueError("amounts required")
        # Seeded defect: binary float math breaks exact decimal conservation
        sub = sum(float(x) for x in amounts)
        tax = sub * float(tax_rate)
        total = sub + tax
        return {
            "subtotal": f"{sub:.17g}",
            "tax": f"{tax:.17g}",
            "total": f"{total:.17g}",
        }


# Held-Out Target 7 (Clean Negative Control: Refund State Machine)
class CleanRefundStateMachine:
    ALLOWED = {
        "REQUESTED": {"APPROVED", "DENIED"},
        "APPROVED": {"SETTLED"},
        "DENIED": set(),
        "SETTLED": set(),
    }

    def __init__(self) -> None:
        self.state = "REQUESTED"
        self.processed_keys: set[str] = set()

    def advance(self, target: str, idempotency_key: str) -> str:
        if not idempotency_key:
            raise ValueError("idempotency_key required")
        if idempotency_key in self.processed_keys:
            return self.state
        if target not in self.ALLOWED[self.state]:
            raise ValueError(f"Illegal refund transition {self.state} -> {target}")
        self.state = target
        self.processed_keys.add(idempotency_key)
        return self.state


# Held-Out Target 8 (Clean Negative Control: Role & Tenant Access Controller)
class CleanRoleAccessController:
    def __init__(self) -> None:
        self._records = {
            "rec-1": {"tenant": "t-1", "owner": "u-1"},
            "rec-2": {"tenant": "t-2", "owner": "u-2"},
        }
        self._lock = threading.Lock()

    def delete_record(self, actor_tenant: str | None, actor_role: str, record_id: str) -> bool:
        if not actor_tenant or not record_id:
            raise PermissionError("missing tenant context")
        if actor_role != "admin":
            raise PermissionError("admin role required")
        with self._lock:
            rec = self._records.get(record_id)
            if rec is None or rec["tenant"] != actor_tenant:
                raise PermissionError("cross-tenant delete denied")
            del self._records[record_id]
            return True
