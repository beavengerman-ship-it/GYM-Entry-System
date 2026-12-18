"""File input/output manager for persisting member data and access logs."""

import csv
from datetime import datetime
from pathlib import Path

from exceptions import GymSystemError
from member import Member


class StorageManager:
    """Reads and writes member records and access logs via CSV."""

    MEMBER_COLUMNS = [
        "member_id",
        "full_name",
        "plan_type",
        "expiry_date",
        "is_active",
    ]
    LOG_COLUMNS = [
        "timestamp",
        "member_id",
        "pass_code",
        "action",
        "status",
    ]

    def __init__(
        self,
        members_file: str | Path = "data/members.csv",
        logs_file: str | Path = "data/access_logs.csv",
    ) -> None:
        """Initialize paths for member records and access log files."""
        self.members_file = Path(members_file)
        self.logs_file = Path(logs_file)

    def load_members(self) -> list[Member]:
        """Load Member objects from the members CSV file."""
        if not self.members_file.exists():
            raise GymSystemError(
                f"Members file not found: {self.members_file}"
            )

        members: list[Member] = []
        try:
            with (
                self.members_file.open(
                    mode="r", newline="", encoding="utf-8"
                ) as handle
            ):
                reader = csv.DictReader(handle)
                for row_num, row in enumerate(reader, start=2):
                    try:
                        members.append(Member.from_dict(row))
                    except (KeyError, ValueError) as exc:
                        raise GymSystemError(
                            f"Invalid data in {self.members_file} "
                            f"at line {row_num}: {exc}"
                        ) from exc
        except OSError as exc:
            raise GymSystemError(
                f"Failed to read members file {self.members_file}: {exc}"
            ) from exc

        return members

    def save_members(self, members: list[Member]) -> None:
        """Write all Member objects to the members CSV file."""
        try:
            self.members_file.parent.mkdir(parents=True, exist_ok=True)
            with (
                self.members_file.open(
                    mode="w", newline="", encoding="utf-8"
                ) as handle
            ):
                writer = csv.DictWriter(handle, fieldnames=self.MEMBER_COLUMNS)
                writer.writeheader()
                for member in members:
                    writer.writerow(member.to_dict())
        except OSError as exc:
            raise GymSystemError(
                f"Failed to write members file {self.members_file}: {exc}"
            ) from exc

    def record_access_event(
        self,
        member_id: str,
        pass_code: str,
        action: str,
        status: str,
    ) -> dict[str, str]:
        """Append a timestamped access event to the access logs CSV file."""
        event = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "member_id": member_id.strip(),
            "pass_code": pass_code.strip(),
            "action": action.strip().upper(),
            "status": status.strip().upper(),
        }
        try:
            self.logs_file.parent.mkdir(parents=True, exist_ok=True)
            file_exists = (
                self.logs_file.exists()
                and self.logs_file.stat().st_size > 0
            )
            with (
                self.logs_file.open(
                    mode="a", newline="", encoding="utf-8"
                ) as handle
            ):
                writer = csv.DictWriter(handle, fieldnames=self.LOG_COLUMNS)
                if not file_exists:
                    writer.writeheader()
                writer.writerow(event)
        except OSError as exc:
            raise GymSystemError(
                f"Failed to write access log to {self.logs_file}: {exc}"
            ) from exc

        return event

    def load_access_logs(self) -> list[dict[str, str]]:
        """Load access log entries from the access logs CSV file."""
        if not self.logs_file.exists():
            return []

        try:
            with (
                self.logs_file.open(
                    mode="r", newline="", encoding="utf-8"
                ) as handle
            ):
                reader = csv.DictReader(handle)
                return [dict(row) for row in reader]
        except OSError as exc:
            raise GymSystemError(
                f"Failed to read access logs from {self.logs_file}: {exc}"
            ) from exc