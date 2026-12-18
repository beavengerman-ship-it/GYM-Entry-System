"""Controller managing gym entry, exit, capacity checks, and gate state."""

from datetime import datetime

from exceptions import (
    CapacityReachedError,
    InactiveMembershipError,
    InvalidScanStateError,
)
from member import Member
from phone_pass import PhonePass


class GateController:
    """Controls access at a gym gate using member status and phone passes."""

    def __init__(self, gate_id: str, max_capacity: int = 50) -> None:
        """Initialize the gate controller with an ID and maximum capacity."""
        if not gate_id.strip():
            raise ValueError("Gate ID cannot be empty.")
        if max_capacity <= 0:
            raise ValueError("Maximum capacity must be greater than zero.")

        self.gate_id = gate_id.strip()
        self.max_capacity = max_capacity
        self.checked_in_members: list[str] = []
        self.gate_status: str = "LOCKED"

    def has_capacity(self) -> bool:
        """Return True if the gym has room for another member."""
        return len(self.checked_in_members) < self.max_capacity

    def get_occupancy_count(self) -> int:
        """Return the number of members currently inside the gym."""
        return len(self.checked_in_members)

    def process_entry(
        self,
        member: Member,
        phone_pass: PhonePass,
        scanned_code: str,
        as_of: datetime | None = None,
    ) -> str:
        """Authorize and record a member entering via phone pass."""
        check_time = as_of or datetime.now()

        if not member.is_membership_valid():
            self.gate_status = "LOCKED"
            raise InactiveMembershipError(
                f"Membership inactive or expired for {member.member_id}."
            )

        if phone_pass.member_id != member.member_id:
            self.gate_status = "LOCKED"
            raise InvalidScanStateError(
                f"Pass {phone_pass.pass_id} does not belong to "
                f"{member.member_id}."
            )

        phone_pass.validate_pass(scanned_code, as_of=check_time)

        if member.member_id in self.checked_in_members:
            self.gate_status = "LOCKED"
            raise InvalidScanStateError(
                f"Member {member.member_id} is already checked in."
            )

        if not self.has_capacity():
            self.gate_status = "LOCKED"
            raise CapacityReachedError(
                f"Gym capacity ({self.max_capacity}) reached."
            )

        self.checked_in_members.append(member.member_id)
        self.gate_status = "UNLOCKED"
        return (
            f"ENTRY GRANTED at {self.gate_id} for {member.full_name} "
            f"({member.member_id}). Occupancy: "
            f"{self.get_occupancy_count()}/{self.max_capacity}."
        )

    def process_exit(self, member_id: str) -> str:
        """Process a member exiting the gym and update occupancy."""
        clean_id = member_id.strip()
        if clean_id not in self.checked_in_members:
            raise InvalidScanStateError(
                f"Member {clean_id} is not currently checked in."
            )

        self.checked_in_members.remove(clean_id)
        self.gate_status = "UNLOCKED"
        return (
            f"EXIT GRANTED at {self.gate_id} for member {clean_id}. "
            f"Occupancy: {self.get_occupancy_count()}/{self.max_capacity}."
        )