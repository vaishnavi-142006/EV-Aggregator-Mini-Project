import re
from typing import Tuple


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Enforce strong password rules: >=8 chars, upper, lower, digit, special."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r"[A-Z]", password):
        return False, "Password must include at least one uppercase letter"
    if not re.search(r"[a-z]", password):
        return False, "Password must include at least one lowercase letter"
    if not re.search(r"\d", password):
        return False, "Password must include at least one digit"
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=/\\\[\]]", password):
        return False, "Password must include at least one special character"
    return True, "OK"
