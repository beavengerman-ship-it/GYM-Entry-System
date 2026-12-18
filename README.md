# Gym Phone Entry System

A modular Python application for managing gym memberships, time-bound phone
entry passes with QR codes, role-based access control (RBAC), gate occupancy
tracking, entry/exit scans, and CSV persistence for the B100 module. Both the
command-line interface (`main.py`) and browser UI (`web_app.py`) share their
business logic through `auth_service.py`.

## Repository
`https://github.com/beavengerman-ship-it/GYM-Entry-System.git`

## Architecture & Feature Parity
- **Single Source of Truth (`auth_service.py`):** Centralizes role-based
  authentication, member registration, pass issuance, SVG QR generation,
  record scoping (members see their own records; admins see full audit data),
  and gate entry/exit workflows.
- **CLI & Web Parity:** `GymEntryApp` (`main.py`) and `GymWebHandler`
  (`web_app.py`) expose the same core operations—entry scans, exit scans,
  account login/logout, pass issuance, and scoped records—with admin-only
  member registration.
- **Compliance:** All `.py` modules are written to stay within PEP 8 line-length
  limits (≤ 79 characters) and compile cleanly with `py_compile`.

## Project Structure
- `auth_service.py`: Shared service layer (`GymAccessService` and
  `build_pass_qr_svg`) for RBAC, pass issuance, scoped logs, and gate control.
- `main.py`: Interactive CLI menu (`GymEntryApp`) connected to
  `GymAccessService`.
- `web_app.py`: Standard-library HTTP browser UI (`GymWebHandler`) using
  cookie-backed sessions and role-gated panels.
- `member.py`: `Member` class for membership validity, renewal, deactivation,
  and CSV serialization.
- `phone_pass.py`: `PhonePass` class for pass code generation, expiration
  checks, validation, and revocation.
- `gate_controller.py`: `GateController` class for occupancy limits, entry/exit
  state transitions, and gate status.
- `storage.py`: `StorageManager` class for reading/writing `members.csv` and
  appending `access_logs.csv` with error handling.
- `exceptions.py`: Custom domain exceptions (`GymSystemError` and subclasses).
- `data/members.csv`: Member records and fixture data.
- `data/access_logs.csv`: Timestamped entry and exit event log.

## Requirements
- Python 3.x (standard library only; no external `pip` packages required)
- PowerShell (or equivalent terminal) on Windows, macOS, or Linux

## How to Run
From the project root directory:

### Command-Line Interface (CLI)
```powershell
py main.py
```

### Browser Interface (Web UI)
```powershell
py web_app.py
```
Then open `http://127.0.0.1:8000` in your browser.

## Roles & Access Scope
- **Guest:** Can perform gate entry and exit scans and sign in.
- **Member:** Can issue their own phone passes with QR codes and view their own
  scoped passes and access logs.
- **Admin:** Can register members with single logins, issue passes for any
  member, and inspect full pass and access-log audit records.

## Persistence & Verification
- Member and access-log state is persisted in `data/members.csv` and
  `data/access_logs.csv`. Restore fixture CSVs if you want a clean reset after
  smoke testing.
- Syntax check:
  ```powershell
  py -m py_compile auth_service.py main.py web_app.py gate_controller.py member.py phone_pass.py storage.py
  ```
