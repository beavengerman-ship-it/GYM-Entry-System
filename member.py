"""Domain model representing a gym member and membership status."""

from datetime import date, timedelta
from typing import Any


class Member:
    """Represents a registered gym member and their membership state."""

    def __init__(
        self,
        member_id: str,
        full_name: str,
        plan_type: str,
        expiry_date: date,
        is_active: bool = True,
    ) -> None:
        """Initialize a Member instance with validated fields."""
        if not member_id.strip():
            raise ValueError("Member ID cannot be empty.")
        if not full_name.strip():
            raise ValueError("Member full name cannot be empty.")
        if not plan_type.strip():
            raise ValueError("Membership plan type cannot be empty.")

        self.member_id = member_id.strip()
        self.full_name = full_name.strip()
        self.plan_type = plan_type.strip()
        self.expiry_date = expiry_date
        self.is_active = bool(is_active)

    def is_membership_valid(self, as_of_date: date | None = None) -> bool:
        """Return True if active and membership has not expired."""
        check_date = as_of_date or date.today()
        return self.is_active and self.expiry_date >= check_date

    def renew_membership(self, days: int) -> date:
        """Extend the membership expiry date by a positive number of days."""
        if days <= 0:
            raise ValueError(
                "Renewal duration must be greater than zero days."
            )
        base_date = max(self.expiry_date, date.today())
        self.expiry_date = base_date + timedelta(days=days)
        self.is_active = True
        return self.expiry_date

    def deactivate(self) -> None:
        """Mark the member's account as inactive."""
        self.is_active = False

    def to_dict(self) -> dict[str, str]:
        """Serialize member attributes into a dictionary for CSV storage."""
        return {
            "member_id": self.member_id,
            "full_name": self.full_name,
            "plan_type": self.plan_type,
            "expiry_date": self.expiry_date.isoformat(),
            "is_active": str(self.is_active),
        }

    @classmethod
    def from_dict(cls, row: dict[str, str]) -> "Member":
        """Create a Member instance from a CSV row dictionary."""
        raw_active = row["is_active"].strip().lower()
        is_active = raw_active in ("true", "1", "yes")
        expiry = date.fromisoformat(row["expiry_date"].strip())
        return cls(
            member_id=row["member_id"],
            full_name=row["full_name"],
            plan_type=row["plan_type"],
            expiry_date=expiry,
            is_active=is_active,
        )