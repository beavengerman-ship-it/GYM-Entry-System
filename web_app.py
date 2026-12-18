"""Role-based browser UI for the Phone-Based Gym Entry System."""

from html import escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
import secrets
from urllib.parse import parse_qs, urlparse

from auth_service import GymAccessService, build_pass_qr_svg
from exceptions import GymSystemError


SERVICE = GymAccessService()
SESSIONS: dict[str, dict[str, str]] = {}
VALID_SECTIONS = {"entry", "exit", "login", "register", "issue", "records"}


class GymWebHandler(BaseHTTPRequestHandler):
    """Serves role-gated sections backed by GymAccessService."""

    def _get_session(self) -> dict[str, str] | None:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return None
        cookie = SimpleCookie()
        cookie.load(raw_cookie)
        morsel = cookie.get("gym_session")
        if not morsel:
            return None
        return SESSIONS.get(morsel.value)

    def _redirect(
        self, section: str, set_token: str | None = None, clear: bool = False
    ) -> None:
        target = section if section in VALID_SECTIONS else "entry"
        self.send_response(303)
        self.send_header("Location", f"/?section={target}")
        if set_token:
            self.send_header(
                "Set-Cookie",
                f"gym_session={set_token}; Path=/; HttpOnly; SameSite=Lax",
            )
        elif clear:
            self.send_header(
                "Set-Cookie",
                "gym_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
            )
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/":
            self.send_error(404)
            return

        session = self._get_session()
        role = session["role"] if session else "guest"
        actor_id = session["id"] if session else ""

        query = parse_qs(parsed.query)
        active_section = query.get("section", ["entry"])[0]
        if active_section not in VALID_SECTIONS:
            active_section = "entry"

        if role in {"admin", "member"}:
            records_scope, visible_passes, visible_logs = (
                SERVICE.get_scoped_records(session)
            )
        else:
            records_scope = "Sign in as a Member or Admin to view records."
            visible_passes = []
            visible_logs = []

        log_rows = "".join(
            f"<tr><td>{escape(r.get('timestamp', ''))}</td>"
            f"<td>{escape(r.get('member_id', ''))}</td>"
            f"<td><code>{escape(r.get('pass_code', ''))}</code></td>"
            f"<td>{escape(r.get('action', ''))}</td>"
            f"<td><b>{escape(r.get('status', ''))}</b></td></tr>"
            for r in reversed(visible_logs)
        )
        pass_rows = "".join(
            f"<tr><td>{escape(p.member_id)}</td>"
            f"<td><code>{escape(p.pass_code)}</code></td>"
            f"<td>{build_pass_qr_svg(f'{p.pass_code}|{p.member_id}', 72)}"
            f"</td>"
            f"<td>{p.expires_at.strftime('%Y-%m-%d %H:%M:%S')}</td></tr>"
            for p in visible_passes
        )

        latest_pass_box = ""
        if SERVICE.last_issued_code and SERVICE.last_issued_qr:
            latest_pass_box = f"""
    <div class="pass-preview">
      <div>
        <div class="pass-label">Latest Generated Pass</div>
        <div class="pass-code">
        <code>{escape(SERVICE.last_issued_code)}</code></div>
      </div>
      <div>{SERVICE.last_issued_qr}</div>
    </div>"""

        banner_bg = "#e8f5e9" if SERVICE.banner_ok else "#ffebee"
        banner_fg = "#1b5e20" if SERVICE.banner_ok else "#b71c1c"
        checked_in = ", ".join(SERVICE.gate.checked_in_members) or "None"

        if session:
            auth_badge = (
                f"Signed in as <b>{escape(session['user'])}</b> "
                f"({escape(role.upper())} - {escape(actor_id)})"
            )
            logout_html = (
                '<form method="post" action="/logout" style="display:inline;">'
                '<button type="submit" class="mini-btn">Logout</button></form>'
            )
        else:
            auth_badge = "Not signed in (Guest Gate Access)"
            logout_html = ""

        register_tab = ""
        if role == "admin":
            register_tab = (
                '<button type="button" class="tab-btn" data-target="register" '
                'onclick="openSection(\'register\')">Register Member (Admin)'
                "</button>"
            )

        issue_tab = ""
        if role in {"admin", "member"}:
            issue_tab = (
                '<button type="button" class="tab-btn" data-target="issue" '
                'onclick="openSection(\'issue\')">Issue Pass</button>'
            )

        records_tab = ""
        if role in {"admin", "member"}:
            records_tab = (
                '<button type="button" class="tab-btn" data-target="records" '
                'onclick="openSection(\'records\')">Passes & Logs</button>'
            )

        register_panel = ""
        if role == "admin":
            register_panel = """
  <div id="panel-register" class="section-panel">
    <h2>Admin: Register Member & Create Single Login</h2>
    <form method="post" action="/register">
      <label>Member ID</label>
      <input name="member_id" placeholder="e.g. M004" required>
      <label>Full Name</label>
      <input name="full_name" placeholder="Full Name" required>
      <label>Plan Type</label>
      <select name="plan_type">
        <option>Monthly</option>
        <option>Quarterly</option>
        <option>Annual</option>
      </select>
      <label>Duration (Days)</label>
      <input name="days" type="number" value="30" min="1" required>
      <label>Single Member Login Username</label>
      <input name="login_username" placeholder="e.g. m004_user" required>
      <label>Member Password</label>
      <input name="login_password" type="password" required>
      <button type="submit" class="action-btn">
      Create Member & Login
      </button>
    </form>
  </div>"""

        issue_panel = ""
        if role == "admin":
            issue_panel = f"""
  <div id="panel-issue" class="section-panel">
    <h2>Admin: Issue Phone Pass</h2>
    <form method="post" action="/issue">
      <label>Member ID</label>
      <input name="member_id" placeholder="e.g. M001" required>
      <label>Valid Duration (Hours)</label>
      <input name="hours" type="number" value="2" min="1" max="24" required>
      <button type="submit" class="action-btn">Generate Pass & QR</button>
    </form>
    {latest_pass_box}
  </div>"""
        elif role == "member":
            issue_panel = f"""
  <div id="panel-issue" class="section-panel">
    <h2>Issue My Phone Pass ({escape(actor_id)})</h2>
    <form method="post" action="/issue">
      <label>Member ID</label>
      <input name="member_id" value="{escape(actor_id)}" readonly>
      <label>Valid Duration (Hours)</label>
      <input name="hours" type="number" value="2" min="1" max="24" required>
      <button type="submit" class="action-btn">
      Generate My Pass & QR
      </button>
    </form>
    {latest_pass_box}
  </div>"""

        records_panel = ""
        if role in {"admin", "member"}:
            records_panel = f"""
  <div id="panel-records" class="section-panel">
    <h2>{escape(records_scope)}</h2>
    <h3>Active Passes</h3>
    <table>
      <tr>
      <th>Member ID</th><th>Pass Code</th>
      <th>QR Code</th><th>Expires</th>
      </tr>
      {pass_rows or '<tr><td colspan="4">No passes found.</td></tr>'}
    </table>
    <h3>Access Logs</h3>
    <table>
      <tr>
      <th>Timestamp</th><th>Member</th><th>Pass</th>
      <th>Action</th><th>Status</th>
      </tr>
      {log_rows or '<tr><td colspan="5">No logs found.</td></tr>'}
    </table>
  </div>"""

        page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Gym Phone Entry System</title>
<style>
  body {{
    font-family: system-ui, sans-serif;
    max-width: 880px;
    margin: 24px auto;
    padding: 0 16px;
    background: #f7f8fa;
    color: #1f2937;
  }}
  .top-bar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #fff;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 12px;
    font-size: 14px;
  }}
  .banner {{
    padding: 12px 16px;
    border-radius: 8px;
    background: {banner_bg};
    color: {banner_fg};
    margin-bottom: 16px;
    font-weight: 600;
  }}
  .nav-tabs {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 16px;
  }}
  .tab-btn {{
    padding: 10px 15px;
    border-radius: 8px;
    border: 1px solid #d1d5db;
    background: #fff;
    color: #111827;
    font-weight: 600;
    cursor: pointer;
  }}
  .tab-btn.active {{
    background: #111827;
    color: #fff;
    border-color: #111827;
  }}
  .mini-btn {{
    padding: 6px 12px;
    border-radius: 6px;
    background: #dc2626;
    color: #fff;
    border: none;
    font-weight: 600;
    cursor: pointer;
    margin-left: 10px;
  }}
  .section-panel {{
    display: none;
    background: #fff;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 20px;
  }}
  .section-panel.active {{
    display: block;
  }}
  .pass-preview {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border: 1px solid #e5e7eb;
    border-radius: 10px;
    padding: 14px 16px;
    margin-top: 12px;
    background: #f9fafb;
  }}
  .pass-label {{
    font-size: 12px;
    color: #6b7280;
    font-weight: 600;
  }}
  .pass-code {{
    font-size: 18px;
    margin-top: 4px;
  }}
  label {{
    display: block;
    font-size: 13px;
    font-weight: 600;
    margin-top: 10px;
  }}
  input, select, .action-btn {{
    width: 100%;
    padding: 9px 11px;
    margin-top: 6px;
    margin-bottom: 12px;
    box-sizing: border-box;
    border-radius: 7px;
    border: 1px solid #cbd5e1;
    font-size: 14px;
  }}
  .action-btn {{
    background: #111827;
    color: #fff;
    font-weight: 600;
    cursor: pointer;
    border: none;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 8px;
    margin-bottom: 18px;
  }}
  th, td {{
    text-align: left;
    padding: 8px 10px;
    border-bottom: 1px solid #e5e7eb;
    font-size: 14px;
    vertical-align: middle;
  }}
</style>
</head>
<body>
  <h1>Gym Phone Entry System ({escape(SERVICE.gate.gate_id)})</h1>
  <div class="top-bar">
    <div>
      <b>Gate:</b> {escape(SERVICE.gate.gate_status)}  | 
      <b>Occupancy:</b>
      {SERVICE.gate.get_occupancy_count()}/{SERVICE.gate.max_capacity}
       |  <b>Inside:</b> {escape(checked_in)}
    </div>
    <div>{auth_badge}{logout_html}</div>
  </div>
  <div class="banner">{escape(SERVICE.banner)}</div>

  <div class="nav-tabs">
    <button type="button" class="tab-btn" data-target="entry"
    onclick="openSection('entry')">Entry Scan</button>
    <button type="button" class="tab-btn" data-target="exit"
    onclick="openSection('exit')">Exit Scan</button>
    <button type="button" class="tab-btn" data-target="login"
    onclick="openSection('login')">Account Login</button>
    {register_tab}
    {issue_tab}
    {records_tab}
  </div>

  <div id="panel-entry" class="section-panel">
    <h2>Entry Scan</h2>
    <form method="post" action="/entry">
      <label>Phone Pass Code</label>
      <input name="pass_code" placeholder="e.g. PASS-XXXXXX" required>
      <button type="submit" class="action-btn">Process Entry</button>
    </form>
  </div>

  <div id="panel-exit" class="section-panel">
    <h2>Exit Scan</h2>
    <form method="post" action="/exit">
      <label>Member ID</label>
      <input name="member_id" placeholder="e.g. M001" required>
      <button type="submit" class="action-btn">Process Exit</button>
    </form>
  </div>

  <div id="panel-login" class="section-panel">
    <h2>Member / Admin Login</h2>
    <form method="post" action="/login">
      <label>Role</label>
      <select name="role">
        <option value="member">
        Member (Own Passes, Logs & Pass Issue)
        </option>
        <option value="admin">
        Admin (Register Members & Daily Audit)
        </option>
      </select>
      <label>Username / Admin ID</label>
      <input name="username" placeholder="e.g. m001_user or ADMIN01" required>
      <label>Password</label>
      <input name="password" type="password" required>
      <button type="submit" class="action-btn">Sign In</button>
    </form>
  </div>
  {register_panel}
  {issue_panel}
  {records_panel}

  <script>
    function openSection(name) {{
      const panels = document.querySelectorAll('.section-panel');
      const tabs = document.querySelectorAll('.tab-btn');
      panels.forEach(p => p.classList.remove('active'));
      tabs.forEach(t => t.classList.remove('active'));

      const targetPanel = document.getElementById('panel-' + name);
      const targetTab = document.querySelector(
        '.tab-btn[data-target="' + name + '"]'
      );
      if (targetPanel) {{
        targetPanel.classList.add('active');
        if (targetTab) targetTab.classList.add('active');
      }} else {{
        document.getElementById('panel-entry').classList.add('active');
        document.querySelector(
          '.tab-btn[data-target="entry"]'
        ).classList.add('active');
      }}
    }}

    openSection({active_section!r});
  </script>
</body>
</html>"""

        encoded = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        data = parse_qs(self.rfile.read(length).decode("utf-8"))
        session = self._get_session()
        section = "entry"

        try:
            if self.path == "/login":
                section = "login"
                role = data.get("role", ["member"])[0].strip()
                user = data.get("username", [""])[0].strip()
                pwd = data.get("password", [""])[0]
                logged_in = SERVICE.authenticate(role, user, pwd)
                token = secrets.token_hex(16)
                SESSIONS[token] = logged_in
                SERVICE.banner = (
                    f"Signed in as {logged_in['user']} "
                    f"({logged_in['role'].upper()} - {logged_in['id']})."
                )
                SERVICE.banner_ok = True
                self._redirect("records", set_token=token)
                return

            if self.path == "/logout":
                raw_cookie = self.headers.get("Cookie", "")
                if raw_cookie:
                    cookie = SimpleCookie()
                    cookie.load(raw_cookie)
                    morsel = cookie.get("gym_session")
                    if morsel:
                        SESSIONS.pop(morsel.value, None)
                SERVICE.banner = "Logged out."
                SERVICE.banner_ok = True
                self._redirect("login", clear=True)
                return

            if self.path == "/register":
                section = "register"
                mid = data.get("member_id", [""])[0].strip()
                name = data.get("full_name", [""])[0].strip()
                plan = data.get("plan_type", ["Monthly"])[0].strip()
                days = int(data.get("days", ["30"])[0])
                login_user = data.get("login_username", [""])[0].strip()
                login_pwd = data.get("login_password", [""])[0].strip()
                member = SERVICE.register_member(
                    session, mid, name, plan, days, login_user, login_pwd
                )
                SERVICE.banner = (
                    f"Registered {member.full_name} ({member.member_id}) "
                    f"with login '{login_user.lower()}'."
                )
                SERVICE.banner_ok = True

            elif self.path == "/issue":
                section = "issue"
                req_mid = data.get("member_id", [""])[0].strip()
                hours = int(data.get("hours", ["2"])[0])
                p_obj = SERVICE.issue_pass(session, req_mid, hours)
                SERVICE.banner = (
                    f"Issued {p_obj.pass_code} for {p_obj.member_id}."
                )
                SERVICE.banner_ok = True

            elif self.path == "/entry":
                section = "entry"
                code = data.get("pass_code", [""])[0].strip()
                SERVICE.banner = SERVICE.scan_entry(code)
                SERVICE.banner_ok = True

            elif self.path == "/exit":
                section = "exit"
                mid = data.get("member_id", [""])[0].strip()
                SERVICE.banner = SERVICE.scan_exit(mid)
                SERVICE.banner_ok = True
        except (GymSystemError, ValueError) as exc:
            SERVICE.banner = f"Denied / Error: {exc}"
            SERVICE.banner_ok = False

        self._redirect(section)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), GymWebHandler)
    print("Serving Gym Phone Entry System at http://127.0.0.1:8000")
    server.serve_forever()
