# PostgreSQL and Supabase

The packaged schema has 32 models. Prisma 6.19.3 remains pinned. New relations connect the existing nullable reviewer and refund processor IDs to users with ON DELETE SET NULL. No application tables were removed. The database on the user's Supabase project was neither inspected live nor modified during packaging. The earlier successful SSL connection only established connectivity. A healthy SQLite response also says nothing about Supabase readiness.

## Configure privately

1. Stop earlier servers. Open the new project root in a fresh VS Code PowerShell terminal. If `Test-Path Env:DIRECT_URL` returns True, check the source of the override. Use `Remove-Item Env:DIRECT_URL` to clear it in this terminal only. Never print the URL.
2. In the [Supabase dashboard](https://supabase.com/dashboard), choose the intended project. Obtain its database CA and save it as `supabase-ca.crt` beside `start.ps1`. An existing CA from the same project is suitable if still current. Verify the extension with `Test-Path .\supabase-ca.crt`.
3. Prepare the local files.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Setup
```

4. Edit only the **root** `.env` in VS Code. Keep its newly generated application secrets. Set `DB_SSL_CA_FILE=supabase-ca.crt` and `DB_SSL_VERIFY=true`. Change `DIRECT_URL` to the current project URI under Connect. Use the session pooler on port 5432 for an IPv4 connection or the direct endpoint if available. The session username includes the project reference. Replace the placeholder locally with the percent-encoded database password exactly once. Never put a password in a command, screenshot or Git commit. The example below has placeholders only.

```dotenv
DIRECT_URL="postgresql://postgres.PROJECT_REF:ENCODED_PASSWORD@SESSION_POOLER_HOST:5432/postgres?sslmode=require&sslaccept=strict&sslcert=../supabase-ca.crt"
DB_SSL_CA_FILE=supabase-ca.crt
DB_SSL_VERIFY=true
ENABLE_DEMO_LOGIN=false
```

The Prisma certificate parameter is relative to the schema directory. The Python CA path is relative to the project root. Python strips Prisma-specific URL parameters for pg8000 and verifies Supabase TLS. If Prisma fails to locate the CA, check the CLI working directory and supply a URL-encoded absolute certificate path with forward slashes. Never switch off certificate verification. See [Prisma PostgreSQL connection details](https://www.prisma.io/docs/orm/overview/databases/postgresql) and [Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres).

5. Save. Run the read-only check. Some metadata queries can take time over a network.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Check
```

The script runs root `npm.cmd ci` when missing, `npm.cmd run prisma:validate`, `npm.cmd run prisma:generate`, and `.\backend\venv\Scripts\python.exe .\backend\scripts\doctor.py`. Prisma generation writes local client files. The doctor checks connectivity, public table names, columns by name, primary keys, mapped foreign keys, single-column uniqueness, RLS flags and Data API role grants. It does not certify every type, policy or composite index. Compare the full schema and policies before deploying.

## Approval checkpoint

**No schema command runs automatically on Supabase.** The owner must confirm the target and approve the change first. Exit 3 from the doctor means no public tables were detected. Exit 4 means a partial or unrelated schema. Exit 5 indicates differences or security checks that need attention. A permissions error or an invisible schema must be investigated before assuming the database is empty.

### Dedicated empty development project only

Proposed work after approval is to create the 32 tables with primary keys, sequences, indexes and relations, enable RLS on those tables, and revoke public Data API privileges. Use a dedicated development project. Disable the Data API while provisioning to avoid a window of public access. Confirm there is no unrelated data. Preview the proposed SQL locally using the pinned CLI.

```powershell
.\node_modules\.bin\prisma.cmd migrate diff --from-empty --to-schema-datamodel .\prisma\schema.prisma --script
```

**Only after owner approval**, run the following in the root. If Prisma warns about any destructive change, stop. Never accept data loss.

```powershell
npm.cmd run prisma:push
```

Review `database/secure-public-tables.sql` and execute that file in the correct project's SQL Editor. It scopes RLS and revocations to the 32 named tables. No anonymous or authenticated browser policies are needed because FastAPI performs all application queries server-side. Leave the Data API disabled if unused. The server connection must have the intended permissions under RLS. Use a dedicated least-privilege role and reviewed policies for deployment. Keep privileged credentials server-side. Repeat `-Check` and require all 32 tables, no differences, no exposed grants and no missing RLS. See [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security).

### Existing or populated project

Do not run db push on a populated database. Back up the database through the platform or a verified logical dump and test restoring it to an isolated staging database. Retain a copy of grants and policies. Compare the actual schema on staging to `prisma/schema.prisma`. The supplied `database/review-existing.sql` only addresses the two missing relations in the original schema. Check for existing equivalent constraints with different names and for orphaned values. Resolve these with the owner before applying any change. Both foreign keys are validated in a transaction with a lock timeout. Review unrelated differences and write a separate migration for them. Compare application behaviour and permissions on staging before approving a maintenance window. Check existing API consumers before applying revocations.

If validation fails, roll back the open transaction. After commit, use the verified pre-change backup and prior app version on a recovery target, verify the restored data and grants, and switch back with the owner's approval. Never delete user data to force validation. Keep the original SQLite demo separate. No automatic import is performed.

## Run the checked project

Create the first administrator once, replacing the example email with an address controlled by the project owner. Enter the password at the hidden prompt.

```powershell
.\backend\venv\Scripts\python.exe .\backend\scripts\create_admin.py --email "admin@example.com"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Check [backend health](http://127.0.0.1:8000/health) and [frontend proxy status](http://localhost:5173/api/v1/status). Expect `database_driver=postgresql`, `database_connected=true` and `demo_mode=false`. Register a test driver, restart the normal launcher, then sign back in. The record should persist. Never run the demo seeder, cleanup scripts or browser tests against Supabase.
