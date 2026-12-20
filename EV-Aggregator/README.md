# EV Aggregator

> **Version 2.1** · Start with [the Windows guide](START-HERE.md) and [the final demonstration checklist](docs/FINAL-CHECKLIST.md).

A peer-to-peer EV charging and smart energy management project for drivers, charging hosts and administrators. The React interface talks to FastAPI. SQLAlchemy uses SQLite for a local demonstration or PostgreSQL for shared development. Prisma manages the PostgreSQL schema.

**Start with the demo.** The package contains the source and dependency lockfiles. It deliberately leaves out private configuration, customer data, uploaded documents, model caches and machine-specific installed packages. Keep the original project and its private files in a separate folder.

## Run on Windows in VS Code

1. Extract the ZIP into a new short path such as `C:\Projects\EV-Aggregator`. Open the folder containing `start.ps1`, `backend`, `frontend` and `prisma` in VS Code.
2. Use Terminal → New Terminal → PowerShell. Python 3.12 and Node.js 24 are the reference versions. The original machine has Python 3.14. Try that first if already installed. If a Python wheel is unavailable, use the alternative below.
3. Paste just this command. No virtual environment activation or permanent execution policy change is needed.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

The first run needs internet access for Python and npm dependencies. The script creates `backend\venv`, installs the frontend, seeds fictional records in `backend\ev_demo_local.db` if necessary, checks FastAPI, then starts Vite. The process stays open while the website runs. Open [EV Aggregator](http://localhost:5173/login) and choose an academic demo role. The API at [port 8000](http://127.0.0.1:8000/) returns JSON. Use [status](http://localhost:5173/api/v1/status) to check the database driver through Vite. Press Ctrl+C in the terminal to stop. Closing a browser tab leaves the servers running.

For a fresh environment with Python 3.12 installed alongside 3.14, use a new extraction. Alternatively, with the server stopped, **rename** the failed virtual environment folder first. Retain the existing database.

```powershell
py -3.12 -m venv .\backend\venv
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Demo -Install
```

## Give a short demonstration

1. Sign in as **EV User**. Open Charging Map. Pick two points with the pin controls or enter a latitude and longitude pair in each field. Click a suggestion to confirm. Drag the markers or swap the endpoints. Online suggestions and in-app road directions require a Geoapify key. With no key, use the OpenStreetMap directions link for two confirmed pins. The map tiles and external directions require internet access.
2. The freshly seeded **My Bookings** list includes an accepted demonstration slot. Use Directions to open its pin. Return to My Bookings, start charging, advance 15 minutes, refresh once, stop, choose simulated checkout, and download the PDF receipt. This example is time limited. If it has expired or was already used, make a new booking.
3. To exercise the full workflow, use separate browser profiles for each role. In the host account, submit an application if needed, using fictional evidence only. In the admin account, review it. In the approved host account, create a station, choose and confirm its actual demo pin and address, check ports and availability, then set pricing limits.
4. As a driver, add a compatible vehicle and request a future slot at that station. As its host, accept or reject the request. A successful acceptance reveals the private location to the booking owner. Complete a session, payment and review. Check host earnings, energy estimates and the admin transaction record. A rejected or cancelled slot becomes available again.
5. Ask the assistant about recent bookings, nearby charging, earnings or platform counts using the appropriate role. The default local assistant uses ChromaDB and account data. Never enter credentials, sensitive documents or payment information in chat.

The demonstration uses simulated telemetry, fictional sample stations and simulated payments. No physical charger is operated and no funds move. Demo login also grants access to a demo administrator. Only use it with synthetic data.

## Use Supabase and optional services

See [Database setup and approval](docs/DATABASE.md) before running any schema command. [API keys and verification](docs/INTEGRATIONS.md) covers Geoapify, Gemini, Razorpay test mode, SMTP and application secrets. Use one private root `.env`. Keep provider secrets out of Vite and Git. Rotate credentials that were included in a shared archive before using a shared deployment.

| Launcher option | What happens |
|---|---|
| `-Demo` | Local SQLite, fictional roles, simulated payments, local assistant, email delivery disabled. May use the Geoapify key if configured. |
| `-Demo -Lan` | Same demo with Vite listening on the local network. |
| `-Setup` | Installs Python and root npm packages, prepares the private root environment, then exits. No table changes. |
| `-Check` | Validates and generates Prisma locally and inspects PostgreSQL read-only. |
| No options | Checks PostgreSQL and starts the full stack if ready. Demo login disabled. |
| `-BrowserTest` | Fresh disposable SQLite database for Playwright. Keep the terminal open during tests. |
| `-Install` | Reinstall dependencies for the selected mode. |

## Trusted Wi-Fi and GPS

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Demo -Lan
```

Use the Network URL printed by Vite on a phone on the same trusted Wi-Fi. Only allow the private network firewall profile for port 5173. Keep port 8000 on loopback. Never use the phone's localhost to reach the computer. Vite proxies `/api` and `/ws`. If a firewall or client isolation blocks access, test localhost first. Avoid public Wi-Fi and port forwarding.

For phone GPS, serve HTTPS with a locally trusted development certificate containing the computer's LAN IP in its subject alternative names. Install only the issuing public CA on the test device and remove it after testing. Keep the private key outside this repository. Use separate web TLS files. The Supabase CA is for PostgreSQL only.

```powershell
$env:EV_TLS_CERT = "C:\DevCerts\ev-lan.pem"
$env:EV_TLS_KEY = "C:\DevCerts\ev-lan-key.pem"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Demo -Lan
```

Open the HTTPS network URL and allow location. A certificate warning means the browser cannot verify the site. Fix trust or use manual pins. Clear both EV_TLS variables before HTTP-only browser tests. Chromium desktop GPS can also use localhost.

## Testing and handoff

- [Testing, troubleshooting and deployment](docs/TESTING.md)
- [Architecture, database relationships and workflow](docs/ARCHITECTURE.md)
- [Verification report and outstanding work](PROJECT_PROGRESS.md)
- [Exact source file changes](docs/CHANGES.md)
