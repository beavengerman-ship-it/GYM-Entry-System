"""Shared state, authentication, pass QR rendering, and access rules."""

from datetime import date, datetime, timedelta
import hashlib

from exceptions import GymSystemError, InvalidMemberError, InvalidPassError
from gate_controller import GateController
from member import Member
from phone_pass import PhonePass
from storage import StorageManager


def build_pass_qr_matrix(payload: str, grid_n: int = 21) -> list[list[bool]]:
    """Build a deterministic 21x21 QR-like boolean module matrix."""
    digest = hashlib.sha256(payload.encode("utf-8")).digest()
    bits: list[int] = []
    for byte in digest * 2:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)

    def is_finder(row: int, col: int) -> bool:
        corners = ((0, 0), (0, grid_n - 7), (grid_n - 7, 0))
        for r0, c0 in corners:
            if r0 <= row < r0 + 7 and c0 <= col < c0 + 7:
                dr, dc = row - r0, col - c0
                border = dr in (0, 6) or dc in (0, 6)
                center = 2 <= dr <= 4 and 2 <= dc <= 4
                return border or center
        return False

    matrix: list[list[bool]] = []
    bit_idx = 0
    for r in range(grid_n):
        row_cells: list[bool] = []
        for c in range(grid_n):
            if is_finder(r, c):
                dark = True
            elif r == 6 or c == 6:
                dark = (r + c) % 2 == 0
            else:
                dark = bool(bits[bit_idx % len(bits)])
                bit_idx += 1
            row_cells.append(dark)
        matrix.append(row_cells)
    return matrix


def build_pass_qr_svg(payload: str, size: int = 126) -> str:
    """Render a deterministic QR-style module matrix as inline SVG."""
    matrix = build_pass_qr_matrix(payload)
    grid_n = len(matrix)
    cell = size / grid_n
    rects: list[str] = [
        f'<rect width="{size}" height="{size}" fill="#ffffff"/>'
    ]
    for r, row_cells in enumerate(matrix):
        for c, dark in enumerate(row_cells):
            if dark:
                x = c * cell
                y = r * cell
                rects.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" '
                    f'width="{cell:.1f}" height="{cell:.1f}" fill="#111827"/>'
                )
    inner = "".join(rects)
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'style="border:1px solid #d1d5db;border-radius:8px;padding:4px;'
        f'background:#fff;">{inner}</svg>'
    )


def build_pass_qr_ascii(payload: str) -> str:
    """Render a compact terminal QR-style block preview."""
    matrix = build_pass_qr_matrix(payload)
    lines: list[str] = []
    for r in range(0, len(matrix), 2):
        row_a = matrix[r]
        row_b = matrix[r + 1] if r + 1 < len(matrix) else [False] * len(row_a)
        chars: list[str] = []
        for top, bot in zip(row_a, row_b):
            if top and bot:
                chars.append("#")
            elif top:
                chars.append("^")
            elif bot:
                chars.append(".")
            else:
                chars.append(" ")
        lines.append("".join(chars))
    return "\n".join(lines)


class GymAccessService:
    """Shared operations for authentication, registration, passes, and gate."""

    def __init__(self, max_capacity: int = 50) -> None:
        self.storage = StorageManager()
        self.gate = GateController(
            gate_id="GATE-01", max_capacity=max_capacity
        )
        self.members: dict[str, Member] = {}
        self.passes_by_code: dict[str, PhonePass] = {}
        self.admin_accounts: dict[str, str] = {"ADMIN01": "admin123"}
        self.member_credentials: dict[str, dict[str, str]] = {}
        self.last_issued_code: str = ""
        self.last_issued_qr: str = ""
        self.banner: str = "Ready. Sign in or select a gate action."
        self.banner_ok: bool = True
        self._load()

    def _load(self) -> None:
        for idx, member in enumerate(self.storage.load_members(), start=1):
            self.members[member.member_id] = member
            default_user = f"{member.member_id.lower()}_user"
            self.member_credentials[default_user] = {
                "password": f"pass{100 + idx}",
                "member_id": member.member_id,
            }
            if member.is_membership_valid():
                p_obj = PhonePass(
                    pass_id=f"P{1000 + idx}",
                    member_id=member.member_id,
                    expires_at=datetime.now() + timedelta(hours=4),
                )
                self.passes_by_code[p_obj.pass_code] = p_obj

    def authenticate(
        self, role: str, username: str, password: str
    ) -> dict[str, str]:
        clean_role = role.strip().lower()
        clean_user = username.strip()
        if clean_role == "admin":
            admin_id = clean_user.upper()
            if self.admin_accounts.get(admin_id) != password:
                raise ValueError("Invalid Admin ID or password.")
            return {"role": "admin", "id": admin_id, "user": admin_id}

        if clean_role == "member":
            cred = self.member_credentials.get(clean_user.lower())
            if not cred or cred["password"] != password:
                raise ValueError("Invalid Member username or password.")
            return {
                "role": "member",
                "id": cred["member_id"],
                "user": clean_user.lower(),
            }

        raise ValueError("Role must be 'admin' or 'member'.")

    def register_member(
        self,
        actor: dict[str, str] | None,
        member_id: str,
        full_name: str,
        plan_type: str,
        days: int,
        login_username: str,
        login_password: str,
    ) -> Member:
        if not actor or actor.get("role") != "admin":
            raise GymSystemError(
                "Unauthorized: Only admins can register members."
            )

        mid = member_id.strip().upper()
        name = full_name.strip()
        plan = plan_type.strip() or "Monthly"
        login_user = login_username.strip().lower()
        login_pwd = login_password.strip()

        if not mid or mid in self.members:
            raise ValueError("Member ID must be unique and non-empty.")
        if not name:
            raise ValueError("Full name cannot be empty.")
        if days <= 0:
            raise ValueError("Duration must be greater than zero days.")
        if not login_user or login_user in self.member_credentials:
            raise ValueError("Login username must be unique and non-empty.")
        if len(login_pwd) < 4:
            raise ValueError("Password must be at least 4 characters long.")

        member = Member(
            mid, name, plan, date.today() + timedelta(days=days), True
        )
        self.members[mid] = member
        self.member_credentials[login_user] = {
            "password": login_pwd,
            "member_id": mid,
        }
        self.storage.save_members(list(self.members.values()))
        return member

    def issue_pass(
        self,
        actor: dict[str, str] | None,
        requested_member_id: str,
        hours: int,
    ) -> PhonePass:
        if not actor or actor.get("role") not in {"admin", "member"}:
            raise GymSystemError(
                "Unauthorized: Sign in as a Member or Admin to issue passes."
            )
        if hours <= 0 or hours > 24:
            raise ValueError("Duration must be between 1 and 24 hours.")

        clean_req = requested_member_id.strip().upper()
        mid = (
            actor["id"]
            if actor["role"] == "member"
            else (clean_req or actor["id"])
        )

        member = self.members.get(mid)
        if not member:
            raise InvalidMemberError(f"Member '{mid}' not found.")
        if not member.is_membership_valid():
            raise GymSystemError(
                f"Membership for {member.full_name} ({mid}) is "
                "inactive or expired."
            )

        p_obj = PhonePass(
            pass_id=f"P{len(self.passes_by_code) + 1001}",
            member_id=mid,
            expires_at=datetime.now() + timedelta(hours=hours),
        )
        self.passes_by_code[p_obj.pass_code] = p_obj
        self.last_issued_code = p_obj.pass_code
        self.last_issued_qr = build_pass_qr_svg(
            f"{p_obj.pass_code}|{mid}", 126
        )
        return p_obj

    def scan_entry(self, pass_code: str) -> str:
        code = pass_code.strip().upper()
        p_obj = self.passes_by_code.get(code)
        mid = p_obj.member_id if p_obj else "UNKNOWN"
        try:
            if not p_obj:
                raise InvalidPassError(f"Pass '{code}' not recognized.")
            member = self.members.get(p_obj.member_id)
            if not member:
                raise InvalidMemberError(f"Member '{mid}' not found.")
            msg = self.gate.process_entry(member, p_obj, code)
            self.storage.record_access_event(mid, code, "ENTRY", "GRANTED")
            return msg
        except GymSystemError as exc:
            self.storage.record_access_event(mid, code, "ENTRY", "DENIED")
            raise exc

    def scan_exit(self, member_id: str) -> str:
        mid = member_id.strip().upper()
        try:
            msg = self.gate.process_exit(mid)
            self.storage.record_access_event(
                mid, "EXIT-SCAN", "EXIT", "GRANTED"
            )
            return msg
        except GymSystemError as exc:
            self.storage.record_access_event(
                mid, "EXIT-SCAN", "EXIT", "DENIED"
            )
            raise exc

    def get_scoped_records(
        self, actor: dict[str, str] | None
    ) -> tuple[str, list[PhonePass], list[dict[str, str]]]:
        if not actor or actor.get("role") not in {"admin", "member"}:
            raise GymSystemError(
                "Unauthorized: Sign in as a Member or Admin to view records."
            )

        all_logs = self.storage.load_access_logs()
        all_passes = list(self.passes_by_code.values())

        if actor["role"] == "admin":
            today_str = date.today().isoformat()
            scoped_logs = [
                r
                for r in all_logs
                if r.get("timestamp", "").startswith(today_str)
            ]
            return (
                f"Admin View: All Passes & Today's Logs ({today_str})",
                all_passes,
                scoped_logs,
            )

        member_id = actor["id"]
        scoped_logs = [r for r in all_logs if r.get("member_id") == member_id]
        scoped_passes = [p for p in all_passes if p.member_id == member_id]
        return (
            f"Member View: Passes & Logs for {member_id}",
            scoped_passes,
            scoped_logs,
        )
