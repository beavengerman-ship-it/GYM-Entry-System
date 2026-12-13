"""Entry point and interactive menu for the phone-based gym entry system."""

from datetime import date, datetime, timedelta

from exceptions import GymSystemError
from gate_controller import GateController
from member import Member
from phone_pass import PhonePass
from storage import StorageManager


class GymEntryApp:
    """Coordinates members, phone passes, gate scans, and CSV persistence."""

    def __init__(self, max_capacity: int = 50) -> None:
        """Initialize storage, gate controller, members, and active passes."""
        self.storage = StorageManager()
        self.gate = GateController(gate_id="GATE-01", max_capacity=max_capacity)
        self.members: dict[str, Member] = {}
        self.passes_by_code: dict[str, PhonePass] = {}
        self._load_initial_data()

    def _load_initial_data(self) -> None:
        """Load members from storage and issue starter passes for active members."""
        try:
            loaded_members = self.storage.load_members()
        except GymSystemError as exc:
            print(f"Warning: {exc}")
            loaded_members = []

        for idx, member in enumerate(loaded_members, start=1):
            self.members[member.member_id] = member
            if member.is_membership_valid():
                pass_obj = PhonePass(
                    pass_id=f"P{1000 + idx}",
                    member_id=member.member_id,
                    expires_at=datetime.now() + timedelta(hours=4),
                )
                self.passes_by_code[pass_obj.pass_code] = pass_obj

    def register_member(self) -> None:
        """Prompt for member details, create a Member, and save to CSV."""
        member_id = input("Enter new member ID (e.g., M004): ").strip().upper()
        if not member_id or member_id in self.members:
            print("Error: Member ID must be unique and non-empty.")
            return

        full_name = input("Enter member full name: ").strip()
        plan_type = input("Enter plan type (Monthly/Quarterly/Annual): ").strip()
        days_raw = input("Enter membership duration in days (e.g., 30): ").strip()
        days = int(days_raw)
        if days <= 0:
            raise ValueError("Duration must be greater than 0.")

        expiry = date.today() + timedelta(days=days)
        member = Member(
            member_id=member_id,
            full_name=full_name,
            plan_type=plan_type,
            expiry_date=expiry,
            is_active=True,
        )
        self.members[member.member_id] = member
        self.storage.save_members(list(self.members.values()))
        print(f"Member {member.full_name} ({member.member_id}) registered until {expiry}.")

    def issue_phone_pass(self) -> None:
        """Generate a time-bound phone pass for an existing member."""
        member_id = input("Enter member ID: ").strip().upper()
        member = self.members.get(member_id)
        if member is None:
            print(f"Error: No member found with ID '{member_id}'.")
            return

        hours_raw = input("Pass valid for how many hours? (e.g., 2): ").strip()
        hours = int(hours_raw)
        if hours <= 0:
            raise ValueError("Validity hours must be greater than 0.")

        pass_id = f"P{len(self.passes_by_code) + 1001}"
        phone_pass = PhonePass(
            pass_id=pass_id,
            member_id=member.member_id,
            expires_at=datetime.now() + timedelta(hours=hours),
        )
        self.passes_by_code[phone_pass.pass_code] = phone_pass
        print(
            f"Phone pass issued for {member.full_name}: "
            f"Code={phone_pass.pass_code} | Expires={phone_pass.expires_at.strftime('%Y-%m-%d %H:%M:%S')}"
        )

    def scan_entry(self) -> None:
        """Simulate scanning a phone pass code at the gym entry gate."""
        code = input("Scan/enter phone pass code: ").strip().upper()
        phone_pass = self.passes_by_code.get(code)
        member_id = phone_pass.member_id if phone_pass else "UNKNOWN"

        try:
            if phone_pass is None:
                from exceptions import InvalidPassError

                raise InvalidPassError(f"Pass code '{code}' not recognized.")

            member = self.members.get(phone_pass.member_id)
            if member is None:
                from exceptions import InvalidMemberError

                raise InvalidMemberError(f"Member '{phone_pass.member_id}' not found.")

            message = self.gate.process_entry(member, phone_pass, code)
            self.storage.record_access_event(
                member_id=member.member_id,
                pass_code=code,
                action="ENTRY",
                status="GRANTED",
            )
            print(message)
        except GymSystemError as exc:
            self.storage.record_access_event(
                member_id=member_id,
                pass_code=code,
                action="ENTRY",
                status="DENIED",
            )
            print(f"ENTRY DENIED: {exc}")

    def scan_exit(self) -> None:
        """Simulate a member scanning out at the exit gate."""
        member_id = input("Enter member ID for exit scan: ").strip().upper()
        try:
            message = self.gate.process_exit(member_id)
            self.storage.record_access_event(
                member_id=member_id,
                pass_code="EXIT-SCAN",
                action="EXIT",
                status="GRANTED",
            )
            print(message)
        except GymSystemError as exc:
            self.storage.record_access_event(
                member_id=member_id,
                pass_code="EXIT-SCAN",
                action="EXIT",
                status="DENIED",
            )
            print(f"EXIT DENIED: {exc}")

    def view_status_and_logs(self) -> None:
        """Display current gym occupancy, checked-in IDs, and recent access logs."""
        print(
            f"\nGate {self.gate.gate_id} | Status: {self.gate.gate_status} | "
            f"Occupancy: {self.gate.get_occupancy_count()}/{self.gate.max_capacity}"
        )
        print("Checked-in members:", self.gate.checked_in_members or "None")

        logs = self.storage.load_access_logs()
        print("\nRecent Access Logs (last 10):")
        if not logs:
            print("No log entries found.")
            return

        for entry in logs[-10:]:
            print(
                f"  [{entry.get('timestamp')}] Member={entry.get('member_id')} | "
                f"Pass={entry.get('pass_code')} | {entry.get('action')} -> {entry.get('status')}"
            )

    def run(self) -> None:
        """Run the main interactive CLI loop until the user chooses to exit."""
        while True:
            print("\n=== GYM PHONE ENTRY SYSTEM ===")
            print("1. Register Member")
            print("2. Issue Phone Pass")
            print("3. Scan Phone Pass (Entry)")
            print("4. Scan Member ID (Exit)")
            print("5. View Occupancy & Access Logs")
            print("6. Exit")

            choice = input("Select an option (1-6): ").strip()
            try:
                if choice == "1":
                    self.register_member()
                elif choice == "2":
                    self.issue_phone_pass()
                elif choice == "3":
                    self.scan_entry()
                elif choice == "4":
                    self.scan_exit()
                elif choice == "5":
                    self.view_status_and_logs()
                elif choice == "6":
                    print("Exiting Gym Phone Entry System. Goodbye!")
                    break
                else:
                    print("Invalid choice. Please enter a number between 1 and 6.")
            except ValueError as exc:
                print(f"Input error: {exc}")
            except GymSystemError as exc:
                print(f"System error: {exc}")


def main() -> None:
    """Create and run the GymEntryApp instance."""
    app = GymEntryApp(max_capacity=50)
    app.run()


if __name__ == "__main__":
    main()