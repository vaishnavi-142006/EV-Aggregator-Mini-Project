# EV Aggregator 2.1 · Start here

Open the extracted **EV-Aggregator** folder in VS Code. The Explorer should show `start.ps1`, `backend`, `frontend` and `prisma` together. Use a new folder, such as `C:\Projects\EV-Aggregator`. Keep the previous project and its private files separate.

## 1. Run a local demonstration first

Use Windows PowerShell inside VS Code. The first start needs Python, Node.js and an internet connection to install packages. Python 3.12 and Node.js 24 are the reference versions. The launcher creates its own virtual environment.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Demo
```

Wait for Vite to show its local address. Keep PowerShell open. Visit [EV Aggregator](http://localhost:5173/login) and use a demo role. The demo database is separate from Supabase. Demo mode disables email delivery, external AI and Razorpay. Use fictional data. Stop with Ctrl+C before switching modes.

## 2. Use the existing Supabase project

1. Put the trusted `supabase-ca.crt` beside `start.ps1`. Open a fresh PowerShell terminal in that folder.
2. Generate a fresh root `.env` and new local signing secrets using the command below. Existing values are preserved if a file already exists.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Setup
```

3. Open the new root `.env` in VS Code. Use the same Supabase project and updated credentials. Replace credentials exposed in previous ZIP files at their providers first. Keep new JWT and CSRF secrets consistent between instances sharing a deployment. Never commit a populated environment file.
4. Enter `DIRECT_URL` privately following [Database setup](docs/DATABASE.md). Use `DB_SSL_CA_FILE=supabase-ca.crt` and `DB_SSL_VERIFY=true`. Direct SQL access does not require Supabase client keys. This release does not change the database schema. Do not reset, push or seed the shared database.
5. Configure the services you use following [Integrations](docs/INTEGRATIONS.md). For the previous Gmail setup, pair port 465 with `SMTP_IMPLICIT_TLS=true` and a Gmail app password. Set `LLM_PROVIDER=gemini`, your new key and an enabled Gemini model. Leave `LLM_BASE_URL` empty for the built-in Gemini endpoint. Use only Razorpay test credentials.
6. Check the existing database. Continue after the checks pass.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Check
```

7. Start the connected app and keep this terminal running.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

8. Open [the app](http://localhost:5173/) and [API status](http://localhost:5173/api/v1/status). Look for `database_driver` equal to `postgresql`, `database_connected` true and `demo_mode` false. The configuration flags alone cannot confirm live delivery, AI or payment success.

## 3. Bring existing records forward carefully

Supabase retains existing rows. Uploaded documents live in the backend upload directory on the original computer. To keep access to them, privately transfer its verification subfolders to the same storage location and preserve paths. Do not put them in Git or a submission ZIP. Pending applications filed under the old checklist need an administrator to reject them with instructions to reapply. The update preserves existing approvals. Review those separately before real use.

## 4. Verify the demo

Use [Final checklist](docs/FINAL-CHECKLIST.md) for the presentation. If a port is occupied, stop the earlier launcher with Ctrl+C in its own terminal. See [Testing](docs/TESTING.md) for more checks.
