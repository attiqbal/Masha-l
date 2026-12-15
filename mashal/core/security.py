"""Teacher PINs and signed session cookies, using only the standard library."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path

PIN_MIN, PIN_MAX = 4, 8
MAX_FAILED_PINS = 5
LOCKOUT_MINUTES = 15
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


class PinError(ValueError):
    pass


def validate_pin(pin: str) -> str:
    if not (pin.isdigit() and PIN_MIN <= len(pin) <= PIN_MAX):
        raise PinError(f"PIN must be {PIN_MIN} to {PIN_MAX} digits")
    return pin


def hash_pin(pin: str) -> str:
    validate_pin(pin)
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode(), salt=salt, dklen=32, **_SCRYPT)
    return "scrypt${n}${r}${p}${salt}${digest}".format(
        salt=salt.hex(), digest=digest.hex(), **_SCRYPT
    )


def verify_pin(pin: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    candidate = hashlib.scrypt(
        pin.encode(), salt=bytes.fromhex(salt), dklen=32, n=int(n), r=int(r), p=int(p)
    )
    return hmac.compare_digest(candidate.hex(), digest)


def load_or_create_secret(data_dir: Path, configured: str = "") -> bytes:
    """The hub's cookie-signing key. Generated once and kept next to the database."""
    if configured:
        return configured.encode()
    path = data_dir / "secret_key"
    if path.exists():
        return path.read_bytes().strip()
    data_dir.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32).encode()
    path.write_bytes(key)
    path.chmod(0o600)
    return key


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(secret: bytes, payload: dict, max_age_s: int) -> str:
    body = dict(payload, exp=int(time.time()) + max_age_s)
    raw = _b64(json.dumps(body, separators=(",", ":"), sort_keys=True).encode())
    mac = _b64(hmac.new(secret, raw.encode(), hashlib.sha256).digest())
    return f"{raw}.{mac}"


def unsign(secret: bytes, token: str | None) -> dict | None:
    if not token or "." not in token:
        return None
    raw, mac = token.rsplit(".", 1)
    expected = _b64(hmac.new(secret, raw.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(mac, expected):
        return None
    try:
        body = json.loads(_unb64(raw))
    except ValueError:
        return None
    if not isinstance(body, dict) or body.get("exp", 0) < time.time():
        return None
    return body
