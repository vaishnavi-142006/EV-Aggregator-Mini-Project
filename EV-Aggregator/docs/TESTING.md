# Verification and troubleshooting

All PowerShell examples start in the folder containing `start.ps1`. Run the demo once to install dependencies. Stop it with Ctrl+C before starting another mode. Use fictional data only.

## Backend

```powershell
Remove-Item Env:TEST_DATABASE_URL -ErrorAction SilentlyContinue
Push-Location .\backend
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m pytest -q
Pop-Location
```

The default suite uses temporary SQLite files. `backend/tests/conftest.py` overrides settings before importing the app and avoids deleting application tables. The optional PostgreSQL run requires a disposable loopback database named `ev_test` with schema creation privileges. Set `TEST_DATABASE_URL` privately in the process environment using the `postgresql+pg8000` driver, a loopback host and no query string. Run the same pytest command without the first line. Every test creates a unique schema and removes only that schema. Clear the variable afterwards. Never use a forwarded port to a shared server. No test needs Supabase access.

## Browser, mobile layouts and frontend build

In terminal one, start a new browser-test environment for each run. The receipt scenario consumes a seeded booking. The isolated browser launcher allows ten attempts per route because seven demo sign-ins come from a single loopback address. Normal login settings stay unchanged. The script uses a unique SQLite file and the browser suite checks the database mode before it starts.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -BrowserTest
```

In a second terminal at the project root, run the following when Vite is ready. Playwright's first browser download needs internet access. Ensure `EV_TLS_CERT` and `EV_TLS_KEY` are unset for the HTTP-only test suite.

```powershell
Push-Location .\frontend
npm.cmd exec -- playwright install chromium
npm.cmd exec -- playwright test --workers=1
npm.cmd run build
npm.cmd audit
Pop-Location
npm.cmd audit
```

Check each result before continuing. The build includes the TypeScript check. The Playwright suite tests a real application on SQLite. Its route data is controlled and tile downloads are blocked to keep tests repeatable. It checks navigation, API errors, overflow and logout visibility for 20 driver pages, 22 host pages and 13 admin pages. Each test of a route checks initial rendering and navigation. Use the manual checks for actions inside forms.

## Manual acceptance

Run these on a dedicated development instance. Record the browser, screen size, provider, expected result, outcome and date. Keep locations and personal information out of screenshots.

1. Register a host. Submit a fictional document. Reject the application as an administrator. Check the remarks and resubmit. Check that unrelated drivers cannot view documents. Approve the host, register a connector at a confirmed pin and set an operating window.
2. Add a compatible vehicle as a new driver. Find the station, check the approximate address, save a favorite and compare the recommendation and calculator. Ask a second driver to request the same single-port slot at the same time. Only one pending reservation should remain.
3. Reject, cancel and expire separate pending requests. Check that their slots reopen. Accept a new one. Change the listed price and confirm the agreed booking price stays unchanged. Confirm only the entitled driver gets the exact residential address.
4. Open directions, then start the session within the accepted time window. Reload, temporarily disconnect and reconnect. Check the timer, telemetry, cost and session recovery. Stop once or allow automatic completion. Check that a failed payment can be retried and a completed payment cannot be charged again.
5. Download the receipt, compare the earnings and commission to the bill, post a review and inspect moderation and notifications. Try support, profile changes, email verification and password recovery. Verify a suspended user loses access. Check an unrelated account cannot see another driver's history.
6. Follow [the provider checks](INTEGRATIONS.md) separately. Test generated answers in all three languages, mailbox delivery and Razorpay test callbacks on a staging system. Never test with live funds.

## Live locality checks

Sign in, configure Geoapify and run the following with the actual provider. These examples are manual criteria. The automated fixtures check the handling of responses and cannot establish local provider coverage.

| Start | Destination | What to inspect |
|---|---|---|
| Vidyanagar, Davangere | MCC B Block, Davanagere | Separate neighborhood coordinates and clear labels for spelling variants |
| UBDT College of Engineering | Davanagere Railway Station | Select the correct college and station entrances and compare the road shape |
| S S Layout | Shamanur | Two localities in one city, different markers, swap and recalculate |
| Kunduvada village | Vidyanagar | Nearby rural matches and routing from an accessible road |
| Davanagere | Bengaluru | Both endpoints in frame and distance in kilometres |
| Current location | An approved station | GPS permission, private pin access, correct destination and recalculation |
| Two manually chosen pins | Drag either pin | Preserve both positions during reverse lookup and refresh directions |

Compare the road line, steps, duration and distance with a known route. Test no registered stations, a denied GPS request, a missing key and an unavailable road. Verify search by PIN code, landmark and area. Move the map focus and check nearby cards with 1, 2, 5, 10, 25, 50 and 100 km filters. The nearby radius uses geographic distance. Only the routing provider supplies road distance. When an address is ambiguous, select the full address or place a pin. Never use a city centroid as proof that a locality was found.

## Troubleshooting

| Symptom | Action |
|---|---|
| PowerShell reports that a folder or PS is an unknown command | Open the project folder in VS Code, then paste only the command inside the code block. Use `npm.cmd` on Windows. |
| Python dependency install fails | Use the Python 3.12 alternative in the README. Retry `-Demo -Install` from a short path. Check that the network permits package downloads. |
| Windows blocks a downloaded script | Inspect `start.ps1` first. The README command uses a per-process execution policy. Follow organizational restrictions on managed devices. |
| White screen or a JSON page | Use port 5173 and open `/login`. Port 8000 is the API. Check the terminal, reload with Ctrl+Shift+R, and inspect the first failing request in DevTools. Restart with `-Install` if dependencies are stale. |
| Port already occupied | Close the earlier launcher with Ctrl+C. Use `Get-NetTCPConnection -LocalPort 5173,8000 -State Listen` to identify remaining listeners. |
| 401 or 403 after a change of mode | Use a fresh browser profile or sign out. Keep one hostname throughout. Demo signing keys change after a restart. Check the cookie, origin and HTTPS configuration. |
| Database connected but data is missing | Inspect `database_driver` and `demo_mode`. SQLite, browser tests and PostgreSQL have independent data. Check the project and schema with `-Check`. |
| SSL verification or connection fails | Confirm the CA, current project URI, encoded password, host and session pooler port. Correct certificate trust. Never disable TLS checks. |
| Phone cannot reach the site or use GPS | Check Wi-Fi isolation, the private firewall profile and the exact Vite Network URL. See the README for trusted HTTPS. |
| Assistant, map, email or checkout unavailable | Restart after editing the root file, verify the mode and status flags, then check provider quotas, test keys, model or webhook setup. Keep secrets out of logs. |

## Before public deployment

- Review the full schema diff, restore a backup on staging and test the restricted server role and RLS. Keep the database and administration tools private.
- Build the frontend and serve `frontend/dist` behind HTTPS with SPA fallback to `index.html`. Route `/api` and `/ws` to FastAPI before that fallback. Forward Host and WebSocket Upgrade headers and trust forwarded headers from the reverse proxy only. Do not expose Vite as a public server.
- Configure `APP_ENV=production`, `COOKIE_SECURE=true`, `DEBUG=false` and `ENABLE_DEMO_LOGIN=false`. Use strong, independent secrets, exact HTTPS origins and a trusted sender. Review CSP and HSTS with the hosted map and payment origins. Redact provider URLs, precise GPS, cookies and authentication headers from logs.
- Use a single API worker for the in-process maintenance loop, limiter and WebSocket manager. Introduce shared rate limits, pub/sub and a single durable scheduler before scaling out. Protect uploads with private storage, malware scanning, retention rules and access monitoring. Back up both database and file storage.
- Test restore, outage recovery, accessibility, concurrency under expected load, privacy, alerting and rollback on staging. Validate the real network services. This release remains an academic simulation. Live settlement, hardware safety and physical charging need separate implementation and approval.
