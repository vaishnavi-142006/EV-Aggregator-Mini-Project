"""Read-only connection and model inspection. No account data or URLs printed."""

from pathlib import Path
import sys, re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect, text
from app.core.config import settings, BASE_DIR
import app.models
from app.database.base import Base


def check():
    from app.database.connection import engine

    if "CHANGE_ME" in settings.DIRECT_URL or "YOUR_PROJECT_REF" in settings.DIRECT_URL:
        raise SystemExit("Missing DIRECT_URL. Use the root .env or start.ps1 -Demo.")
    expected = set(
        re.findall(
            r'@@map\("([^"]+)"\)', (BASE_DIR.parent / "prisma/schema.prisma").read_text(encoding="utf8")
        )
    )
    if expected != set(Base.metadata.tables):
        raise SystemExit("Prisma and SQLAlchemy table names disagree.")
    print("Backend driver:", engine.dialect.name, "| Models:", len(expected))
    if engine.dialect.name != "postgresql":
        raise SystemExit("SQLite is active. Use a fresh terminal or clear a stale DIRECT_URL override.")
    with engine.connect() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        if db.scalar(text("SELECT 1")) != 1:
            raise SystemExit("Database ping failed.")
        print("PostgreSQL reachable. Verified TLS requested:", settings.database_requires_ssl)
        meta = inspect(db)
        tables = set(meta.get_table_names(schema="public"))
        missing = expected - tables
        print(
            "Expected tables present:",
            len(expected & tables),
            "Other public tables:",
            len(tables - expected),
        )
        if missing:
            print("Missing:", ", ".join(sorted(missing)))
            raise SystemExit(3 if not tables else 4)
        issues = []
        for name, table in Base.metadata.tables.items():
            cols = {c["name"] for c in meta.get_columns(name, schema="public")}
            if cols != set(table.columns.keys()):
                issues.append((name, "columns"))
            if set(meta.get_pk_constraint(name, schema="public")["constrained_columns"]) != {
                c.name for c in table.primary_key
            }:
                issues.append((name, "primary key"))
            fks = {
                (f["constrained_columns"][0], f["referred_table"])
                for f in meta.get_foreign_keys(name, schema="public")
            }
            if {(f.parent.name, f.column.table.name) for f in table.foreign_keys} - fks:
                issues.append((name, "foreign keys"))
            indexes = meta.get_indexes(name, schema="public")
            if any(
                c.unique and not any(i["unique"] and i["column_names"] == [c.name] for i in indexes)
                for c in table.columns
            ):
                issues.append((name, "unique indexes"))
        print("Model differences:", issues or "none")
        risk = (
            db.execute(
                text("""SELECT DISTINCT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          JOIN pg_roles r ON r.rolname IN ('anon','authenticated') WHERE n.nspname='public' AND c.relkind='r'
          AND has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE')""")
            )
            .scalars()
            .all()
        )
        print("Data API grants:", sorted(expected.intersection(risk)) or "none detected")
        uncovered = set(
            db.execute(
                text("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
          WHERE n.nspname='public' AND c.relkind='r' AND NOT c.relrowsecurity""")
            ).scalars()
        )
        print("Missing RLS:", sorted(expected & uncovered) or "none")
        if (
            issues
            or expected.intersection(risk)
            or (expected & uncovered and "supabase" in (engine.url.host or ""))
        ):
            raise SystemExit(5)
        print("Database checks passed.")


if __name__ == "__main__":
    try:
        check()
    except Exception as exc:
        cause = getattr(exc, "orig", exc)
        detail = cause.args[0] if cause.args and isinstance(cause.args[0], dict) else {}
        print(
            "Connection or inspection failed:",
            type(cause).__name__,
            detail.get("C", ""),
            getattr(cause, "verify_message", ""),
        )
        raise SystemExit(
            "Check the pooler target, encoded password, certificate path and network. See README."
        )
