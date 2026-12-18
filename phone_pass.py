"""Domain model representing a time-bound phone entry pass for a member."""

from datetime import datetime, timedelta
import secrets
import string

from exceptions import ExpiredPassError, InvalidPassError


class PhonePass:
    """Digital/phone pass used to authorize entry at a gym gate."""

    def __init__(
        self,
        pass_id: str,
        member_id: str,
        expires_at: datetime,
        pass_code: str = "",
        is_active: bool = True,
    ) -> None:
        """Initialize a PhonePass instance and generate a code if omitted."""
        if not pass_id.strip():
            raise ValueError("Pass ID cannot be empty.")
        if not member_id.strip():
            raise ValueError("Member ID cannot be empty.")

        self.pass_id = pass_id.strip()
        self.member_id = member_id.strip()
        self.expires_at = expires_at
        self.is_active = bool(is_active)
        self.pass_code = (
            pass_code.strip()
            if pass_code.strip()
            else self.generate_pass_code()
        )

    def generate_pass_code(self, prefix: str = "PASS", length: int = 6) -> str:
        """Generate a new pass code and activate the pass."""
        if length < 4:
            raise ValueError("Pass code length must be at least 4 characters.")
        alphabet = string.ascii_uppercase + string.digits
        token = "".join(secrets.choice(alphabet) for _ in range(length))
        self.pass_code = f"{prefix}-{token}"
        self.is_active = True
        return self.pass_code

    def is_expired(self, as_of: datetime | None = None) -> bool:
        """Return True if the pass has reached expiration."""
        current_time = as_of or datetime.now()
        return current_time >= self.expires_at

    def validate_pass(self, code: str, as_of: datetime | None = None) -> bool:
        """Validate pass code, status, and expiration."""
        if not self.is_active:
            raise InvalidPassError(
                f"Pass {self.pass_id} is inactive or revoked."
            )
        if code.strip() != self.pass_code:
            raise InvalidPassError("Scanned pass code does not match.")
        if self.is_expired(as_of=as_of):
            raise ExpiredPassError(
                f"Pass {self.pass_id} expired at {self.expires_at}."
            )
        return True

    def revoke_pass(self) -> None:
        """Revoke/deactivate the phone pass so it can no longer be used."""
        self.is_active = False