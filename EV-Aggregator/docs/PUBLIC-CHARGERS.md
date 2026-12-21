# Public charging networks and administrator access

## Try the new search

After deploying, sign in as a driver and open **Find Chargers → Public networks**. Use the GPS icon, a locality result, or the pin icon. With a pin, tap the map to place it. Choose a radius and press **Search public chargers**. The default centre is Davanagere.

- **Nearest first** uses straight-line distance. **Directions** opens Google Maps with the destination.
- **Lowest known price** puts missing prices last. It compares energy rates alone. Travel costs and other operator fees can change your total.
- **Free ports confirmed** hides stations without a recent positive reading. Clear the filter to include stations where the provider has no data. Hours alone never indicate a free port.
- Search by operator, area or station name within the returned results. Data coverage varies. Links to operator pages are independent of the results and filters.
- **Host stations** still uses the project database for slot booking. Turning on **Verified Hosts Only** hides every demo listing. The admin table separates listing status from charger availability.

## Data sources and privacy

Use the existing backend GEOAPIFY_API_KEY setting in Render. Enable Places API access on that key. Never add it to the frontend. No Prisma migration, new subscription, APK rebuild or extra npm package is required by this change.

[Geoapify Places](https://apidocs.geoapify.com/docs/places/) receives the chosen coordinates and radius on search and returns up to 40 indexed locations. Place autocomplete also uses Geoapify. The search supports 1–100 km. Opening the map loads OpenStreetMap tiles. Directions shares the destination with Google Maps. The general directory does not confirm operator prices, booking rights, vehicle compatibility or access. Confirm before driving.

[VDYUT](https://vdyut.in/map-feed) supplies its public locations, connector states and INR tariffs. The backend fetches this feed without sending your position, shares a snapshot for 60 seconds and filters locally. Press **Refresh results** for a new check. A reading older than three minutes is treated as unknown. The energy rate includes the published GST when one unambiguous tariff applies. There is no guaranteed coverage in a particular city. Other operators do not supply live readings to this version.

To exercise the VDYUT integration, paste `19.786388, 74.070314` in **Search near**, select the coordinate suggestion and search within 5 km. This is the Gonde site in Maharashtra. The result depends on current operator coverage. To try your own area afterwards, select GPS and search again.

The read-only API is POST /api/v1/places/public-chargers. Signed-in accounts can make up to 12 searches per minute per server process. It never creates stations, reservations or payments. A failed provider produces a notice and the other provider's results remain available.

## Check admin access in VS Code

Use a fresh PowerShell terminal in the folder containing backend and frontend. If the repository has an EV-Aggregator subfolder, enter it first. Your local .env must use the same Supabase project as Render. Keep passwords, connection strings, signing keys, reset links and .env private. Do not run the demo launcher for these checks.

If you have no backend virtual environment, prepare it once.

```powershell
python -m venv .\backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
```

The standard check only reads your email's role and status.

```powershell
.\backend\venv\Scripts\python.exe .\backend\scripts\check_admin.py
```

- **Active administrator** — use the regular [Sign In page](https://ev-aggregator.onrender.com/login). If you forgot your password, use [Forgot password](https://ev-aggregator.onrender.com/forgot-password). Check spam and wait for the timer if rate limited.
- **Driver or host** — use your separate admin email. A password reset preserves the existing role.
- **No account or sample admin** — check the database and email. Only the project owner should create an administrator. With a new, unused email you control, use the command below. You will be prompted for the password privately. Use 8–128 characters with uppercase, lowercase, a digit and a special character.
- **Suspended or inactive** — ask an authorized administrator to review the account.
- **Database connection failed** — compare the project in DIRECT_URL with Render. Check that DB_SSL_CA_FILE, if set, points to your local Supabase CA certificate. Keep TLS verification enabled.

```powershell
$adminEmail = Read-Host "New administrator email"
.\backend\venv\Scripts\python.exe .\backend\scripts\create_admin.py --email $adminEmail
```

If an active administrator cannot receive the reset email, check the Render service plan. [Free Render web services](https://render.com/docs/free) block outbound SMTP ports 25, 465 and 587. A configured flag does not prove email delivery.

The owner can optionally send the same single-use reset link from their computer. Configure local SMTP settings and set FRONTEND_URL to https://ev-aggregator.onrender.com in the private .env. Confirm both the site and recipient at the prompt. The link expires after 30 minutes. Only the existing active admin address is eligible. The script never prints the link and cannot promote a driver or host.

```powershell
.\backend\venv\Scripts\python.exe .\backend\scripts\check_admin.py --email-reset
```

Never enable public demo admin access. No deployment is needed for an account change made in the same database.
