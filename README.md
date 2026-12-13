\# Gym Phone Entry System



A modular Python CLI application for managing gym memberships, time-bound

phone entry passes, gate occupancy and entry/exit scans, and CSV persistence

for the B100 module.



\## Repository

`https://github.com/beavengerman-ship-it/GYM-Entry-System.git`



\## Project Structure

\- `main.py`: Interactive CLI menu (`GymEntryApp`) connecting members, passes,

&#x20; gate control, and CSV storage.

\- `member.py`: `Member` class for membership validity, renewal, deactivation,

&#x20; and CSV serialization.

\- `phone\_pass.py`: `PhonePass` class for pass code generation, expiration

&#x20; checks, validation, and revocation.

\- `gate\_controller.py`: `GateController` class for occupancy limits, entry/exit

&#x20; state transitions, and gate status.

\- `storage.py`: `StorageManager` class for reading/writing `members.csv` and

&#x20; appending `access\_logs.csv` with error handling.

\- `exceptions.py`: Custom domain exceptions (`GymSystemError` and subclasses).

\- `data/members.csv`: Member records.

\- `data/access\_logs.csv`: Timestamped entry and exit event log.



\## How to Run

From the project root directory in PowerShell:



```powershell

py main.py

