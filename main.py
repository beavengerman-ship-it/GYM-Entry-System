"""Command-line interface for the Phone-Based Gym Entry System."""

from auth_service import GymAccessService, build_pass_qr_ascii
from exceptions import GymSystemError


class GymCLI:
    """Interactive terminal interface matching the web dashboard rules."""

    def __init__(self, service: GymAccessService | None = None) -> None:
        self.service = service or GymAccessService()
        self.session: dict[str, str] | None = None

    def _status_line(self) -> str:
        gate = self.service.gate
        inside = ", ".join(gate.checked_in_members) or "None"
        if self.session:
            auth = (
                f"{self.session['user']} "
                f"({self.session['role'].upper()} - {self.session['id']})"
            )
        else:
            auth = "Guest"
        return (
            f"Gate {gate.gate_id} [{gate.gate_status}] | "
            f"Occupancy: {gate.get_occupancy_count()}/{gate.max_capacity} | "
            f"Inside: {inside} | Auth: {auth}"
        )

    def login_prompt(self) -> None:
        role = input("Role (member/admin): ").strip().lower()
        username = input("Username / Admin ID: ").strip()
        password = input("Password: ").strip()
        self.session = self.service.authenticate(role, username, password)
        print(
            f"Signed in as {self.session['user']} "
            f"({self.session['role'].upper()} - {self.session['id']})."
        )

    def logout_prompt(self) -> None:
        if self.session:
            print(f"Logged out {self.session['user']}.")
            self.session = None
        else:
            print("Already in Guest mode.")

    def register_member_prompt(self) -> None:
        mid = input("New Member ID (e.g. M004): ").strip()
        name = input("Full Name: ").strip()
        plan = input("Plan Type (Monthly/Quarterly/Annual): ").strip()
        days = int(input("Duration in days (e.g. 30): ").strip())
        login_user = input("Single Member Login Username: ").strip()
        login_pwd = input("Member Password: ").strip()
        member = self.service.register_member(
            self.session, mid, name, plan, days, login_user, login_pwd
        )
        print(
            f"Registered {member.full_name} ({member.member_id}) "
            f"with login '{login_user.lower()}'."
        )

    def issue_pass_prompt(self) -> None:
        if not self.session:
            raise GymSystemError("Sign in as Member or Admin first.")
        if self.session["role"] == "member":
            mid = self.session["id"]
            print(f"Issuing pass for your account: {mid}")
        else:
            mid = input("Member ID (e.g. M001): ").strip()
        hours = int(input("Valid duration in hours (1-24): ").strip())
        p_obj = self.service.issue_pass(self.session, mid, hours)
        payload = f"{p_obj.pass_code}|{p_obj.member_id}"
        print(
            f"Issued {p_obj.pass_code} for {p_obj.member_id} | "
            f"Expires={p_obj.expires_at.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        print("QR Matrix:")
        print(build_pass_qr_ascii(payload))

    def entry_prompt(self) -> None:
        code = input("Enter/scan phone pass code: ").strip()
        print(self.service.scan_entry(code))

    def exit_prompt(self) -> None:
        mid = input("Enter member ID for exit scan: ").strip()
        print(self.service.scan_exit(mid))

    def records_prompt(self) -> None:
        scope, passes, logs = self.service.get_scoped_records(self.session)
        print(f"\n--- {scope} ---")
        print("Passes:")
        if not passes:
            print("  None")
        for p_obj in passes:
            print(
                f"  Member={p_obj.member_id} | Code={p_obj.pass_code} | "
                f"Expires={p_obj.expires_at.strftime('%Y-%m-%d %H:%M:%S')}"
            )
        print("Access Logs:")
        if not logs:
            print("  None")
        for entry in reversed(logs[-15:]):
            print(
                f"  [{entry.get('timestamp')}] "
                f"Member={entry.get('member_id')} | "
                f"Pass={entry.get('pass_code')} | {entry.get('action')} -> "
                f"{entry.get('status')}"
            )

    def run(self) -> None:
        actions = {
            "1": self.entry_prompt,
            "2": self.exit_prompt,
            "3": self.login_prompt,
            "4": self.logout_prompt,
            "5": self.issue_pass_prompt,
            "6": self.register_member_prompt,
            "7": self.records_prompt,
        }
        while True:
            print("\n=== GYM PHONE ENTRY SYSTEM (CLI) ===")
            print(self._status_line())
            print("1. Entry Scan")
            print("2. Exit Scan")
            print("3. Login (Member / Admin)")
            print("4. Logout")
            print("5. Issue Pass (Member Own / Admin Any)")
            print("6. Register Member & Login (Admin Only)")
            print("7. View Scoped Passes & Logs")
            print("8. Exit Program")
            choice = input("Select an option (1-8): ").strip()
            if choice == "8":
                print("Exiting Gym Phone Entry System.")
                break
            handler = actions.get(choice)
            if not handler:
                print("Invalid choice. Enter 1-8.")
                continue
            try:
                handler()
            except (GymSystemError, ValueError) as exc:
                print(f"Error: {exc}")


if __name__ == "__main__":
    GymCLI().run()
