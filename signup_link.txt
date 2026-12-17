"""Model of the sign-up identity link used in the Make.com scenario.

The app fills in a member's ID a few seconds after the row is created, so the
automation checks, waits, checks once more, and then queues the member for
matching instead of failing. Every path sends the welcome email.

This is a plain-Python model of the scenario's logic, written so it can be read
and tested. It is not the production scenario, and it uses no real services.
"""

from dataclasses import dataclass, field
from typing import Callable, Optional

WAIT_SECONDS = 3


@dataclass
class Outcome:
    email: str
    checks: int
    result: str  # "linked" or "queued_for_matching"
    welcome_email_sent: bool


@dataclass
class FakeServices:
    """Stand-ins for the app lookup, Supabase writes and email."""

    id_ready_on_check: Optional[int]  # None means the ID never shows up
    linked: list = field(default_factory=list)
    queued: list = field(default_factory=list)
    emails: list = field(default_factory=list)
    checks_made: int = 0

    def lookup_member_id(self, email: str) -> Optional[str]:
        self.checks_made += 1
        if self.id_ready_on_check is not None and self.checks_made >= self.id_ready_on_check:
            return "member-EXAMPLE-0001"
        return None


def link_new_member(email: str, svc: FakeServices,
                    sleep: Callable[[float], None] = lambda s: None) -> Outcome:
    sleep(WAIT_SECONDS)
    member_id = svc.lookup_member_id(email)
    if member_id is None:
        sleep(WAIT_SECONDS)
        member_id = svc.lookup_member_id(email)

    if member_id is not None:
        svc.linked.append((email, member_id))
        result = "linked"
    else:
        svc.queued.append(email)
        result = "queued_for_matching"

    svc.emails.append(email)  # sent on every path
    return Outcome(email, svc.checks_made, result, welcome_email_sent=True)


def apply_reversal(ledger: list, attempt_id: str, member_ref: str, amount: int) -> bool:
    """Add one negative entry per reversed attempt. A resent reversal changes nothing."""
    if any(e["source_attempt_id"] == attempt_id for e in ledger):
        return False
    ledger.append({"member_ref": member_ref, "amount": -abs(amount),
                   "reason": "partner reversal", "source_attempt_id": attempt_id})
    return True
