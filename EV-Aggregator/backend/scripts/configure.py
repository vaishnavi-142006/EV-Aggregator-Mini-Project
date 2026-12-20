"""Create a portable root .env without reading or echoing any passwords to the terminal."""

from pathlib import Path
import secrets
from dotenv import dotenv_values, set_key

root = Path(__file__).resolve().parents[2]
target = root / ".env"
if not target.exists():
    with target.open("x", encoding="utf8") as stream:
        stream.write((root / ".env.example").read_text(encoding="utf8"))
    target.chmod(0o600)
values = dotenv_values(target, interpolate=False)
for key in ("JWT_SECRET_KEY", "CSRF_SECRET_KEY"):
    if not values.get(key) or values[key].startswith("CHANGE_ME"):
        set_key(str(target), key, secrets.token_hex(48))
ca = root / "supabase-ca.crt"
if ca.is_file() and (not values.get("DB_SSL_CA_FILE") or not (root / values["DB_SSL_CA_FILE"]).is_file()):
    set_key(str(target), "DB_SSL_CA_FILE", ca.name)
print("Prepared the root .env. Valid existing credentials have been preserved.")
print(
    "Set DIRECT_URL privately in VS Code, check the CA path, then use -Check. No database changes made."
)
