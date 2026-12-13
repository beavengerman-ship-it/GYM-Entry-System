class GymSystemError(Exception):
    """Base exception for errors raised by the gym entry system."""


class InvalidMemberError(GymSystemError):
    """Raised when a member record is missing or invalid."""


class InactiveMembershipError(GymSystemError):
    """Raised when a member's account is inactive or expired."""


class InvalidPassError(GymSystemError):
    """Raised when a phone pass code or pass state is invalid."""


class ExpiredPassError(GymSystemError):
    """Raised when a phone pass is past its expiration time."""


class CapacityReachedError(GymSystemError):
    """Raised when the gym has reached maximum occupancy."""


class InvalidScanStateError(GymSystemError):
    """Raised when an entry or exit scan conflicts with current state."""
