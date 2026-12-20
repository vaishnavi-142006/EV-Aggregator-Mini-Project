# EV Aggregator • Android setup

This folder is an add-on for EV-Aggregator-Final.zip, version 2.1. It does not contain the full application or an APK. It uses the existing green lightning logo. It adds the manifest and service worker during the Docker build. The local Windows launcher stays unchanged.

## 1. Add the folder

Copy the whole pwa folder next to backend, frontend and start.ps1. In VS Code, open a PowerShell terminal in that directory. Check that the original project files are already on GitHub and that git remote -v points at your own repository.

Run one command at a time.

    git add -- pwa
    git diff --cached --stat
    git commit -m "Add PWA and Render deployment for EV Aggregator"
    git push -u origin main

Before committing, check that only the intended files are staged. Do not commit .env, database credentials, certificates, API keys or Android signing files.

## 2. Check the database

Use a private test database with fictional data. The service expects a configured Supabase PostgreSQL database with the project tables. It does not set them up automatically. If you have only run the SQLite demo, follow docs/DATABASE.md in the project first. If your local .env and certificate are configured, check the schema from the folder containing start.ps1.

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Check

Resolve any schema warnings before deploying. Do not reset an existing database or run the demo seeder on it. Use a dedicated test project if you are unsure. The server runs the project's normal background maintenance tasks.

## 3. Deploy one web service

At https://dashboard.render.com select New > Web Service. Connect the GitHub repository and choose main. Set the language to Docker. If the GitHub home page contains the EV-Aggregator folder, enter EV-Aggregator as Root Directory. If it already shows frontend, backend and pwa, leave Root Directory empty. Set Dockerfile Path to ./pwa/Dockerfile and Docker Build Context Directory to the project root (.). Leave Docker Command empty. Use /health for the health check.

In Environment add the following three private values before deployment.

- DIRECT_URL — PostgreSQL connection string from Supabase > Connect. For IPv4 use the session pooler on port 5432. Keep the project reference in the username. Replace the password placeholder with the URL-encoded database password. Do not include surrounding quotes.
- JWT_SECRET_KEY — a newly generated random secret of at least 32 characters.
- CSRF_SECRET_KEY — a separate newly generated random secret of at least 32 characters.

Use Render's secret generator if available, or run the following locally twice, using a different output for each key. Keep these values private and stable across deployments.

    python -c "import secrets; print(secrets.token_hex(32))"

In Render's Secret Files section add supabase-ca.crt with the full PEM text of the trusted CA certificate from your Supabase project. The entry point looks for /etc/secrets/supabase-ca.crt. Never disable certificate checks.

The image uses production mode, HTTPS cookies and no demo login. It uses the Render public URL for the frontend and WebSocket origin. When using a custom domain, set FRONTEND_URL to its HTTPS origin without a trailing slash. The / route serves the React app. /api/v1 and /ws stay on the same host.

Create the service. Check the logs if it does not start. The ML and ChromaDB dependencies can need more memory than a small instance provides. Free instances can sleep and lose local uploads. Store important documents in durable storage before collecting real data. Email delivery, routing, external AI and payment providers need their own setup as described in docs/INTEGRATIONS.md. The local simulated checkout is disabled in production.

## 4. Check the HTTPS site

Visit the public URL on your phone. Confirm that /login survives a page refresh, /api/v1/status returns database_connected true, database_driver postgresql and demo_mode false, and /manifest.webmanifest returns JSON. Test sign-in, station discovery and a test booking. Use the permissions prompt to test location. The service worker provides an offline message. Bookings and account access require internet.

## 5. Package the Android app

Visit https://www.pwabuilder.com and enter the live HTTPS site address. Fix any blocking errors. Choose Package for stores > Android > Generate Package > Google Play. Suggested settings are EV Aggregator, com.vaishnavi.evaggregator, start path / and version code 1. Choose a new signing key for the first build only. Download and extract the package. Store the signing key, passwords and complete ZIP privately. For future signed APKs reuse the same key and package ID and increase the version code.

## 6. Verify and install

Create the .well-known directory under pwa/public if missing. Copy only the generated assetlinks.json there. From the directory containing start.ps1 run the following.

    git add -- pwa/public/.well-known/assetlinks.json
    git commit -m "Verify the Android app domain"
    git push origin main

Wait for Render to redeploy or trigger a manual deploy of the latest commit. Open /.well-known/assetlinks.json on your HTTPS site. It should return JSON with your Android package ID and signing fingerprint. If you publish through Google Play App Signing later, include Google's app signing certificate fingerprint as well.

Transfer the signed .apk to your Android phone and open it. For a direct test, a Play Store listing is unnecessary. Share only the signed APK with testers. Check login, GPS, bookings and updates on the phone.

## References

- https://github.com/pwa-builder/PWABuilder/blob/main/docs/builder/android.md
- https://render.com/docs/docker
- https://render.com/docs/configure-environment-variables
- https://render.com/docs/free
- https://supabase.com/docs/guides/database/connecting-to-postgres
