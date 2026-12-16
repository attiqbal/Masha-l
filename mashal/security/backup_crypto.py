"""Encrypted backups: a lost USB stick must not give away children's records.

Each school has one backup key. `mashal-ops backup-key init` makes it from a random recovery
code that is shown once, written on paper and kept sealed away from the hub (see
docs/operations/BACKUP_RESTORE.md). The hub keeps the derived key in
MASHAL_HOME/keys/backup-key.json (mode 0600) so the nightly and USB backups need nobody to type
anything. It protects backups that leave the hub, not the hub itself. A new hub
that has lost the old one gets the key back with `mashal-ops backup-key recover`, from the code.

File format (``.tar.enc``)::

    header   "MASHALBK" | version (1 byte) | key id (8) | code salt (16) | file salt (16)
    chunks   AES-256-GCM over 1 MiB pieces of the backup tar

Every file has its own key, HMAC-SHA256(school key, file salt). The nonce of chunk i is i (11
bytes) plus a last-chunk flag, and the header is authenticated with every chunk, so a chunk that
is changed, reordered, dropped or cut off makes the whole file fail to open.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"MASHALBK"
VERSION = 1
HEADER_LEN = len(MAGIC) + 1 + 8 + 16 + 16
CHUNK = 1 << 20
TAG = 16
KEY_FILE = "backup-key.json"
RECOVERY_CODE_ENV = "MASHAL_BACKUP_RECOVERY_CODE"
_SCRYPT = {"n": 2**15, "r": 8, "p": 1}
# Crockford base32: no I, L, O or U, so the code is easy to read back from paper.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_CONFUSABLE = str.maketrans({"I": "1", "L": "1", "O": "0", "U": "V"})


class BackupKeyError(ValueError):
    pass


@dataclass(frozen=True)
class BackupKey:
    key: bytes
    salt: bytes

    @property
    def key_id(self) -> bytes:
        return key_id(self.key)


def key_id(key: bytes) -> bytes:
    return hashlib.sha256(b"mashal-backup-key-id" + key).digest()[:8]


def new_recovery_code() -> str:
    """30 characters in 6 groups (150 bits), e.g. 7KQ2M-..."""
    chars = "".join(secrets.choice(_ALPHABET) for _ in range(30))
    return "-".join(chars[i : i + 5] for i in range(0, 30, 5))


def normalise_code(code: str) -> str:
    text = "".join(ch for ch in code.upper() if ch.isalnum()).translate(_CONFUSABLE)
    if len(text) != 30 or any(ch not in _ALPHABET for ch in text):
        raise BackupKeyError("A recovery code is 30 letters and digits, in 6 groups of 5.")
    return text


def derive(code: str, salt: bytes) -> BackupKey:
    raw = hashlib.scrypt(
        normalise_code(code).encode(), salt=salt, dklen=32, maxmem=64 << 20, **_SCRYPT
    )
    return BackupKey(raw, salt)


def key_path(home: Path) -> Path:
    return Path(home) / "keys" / KEY_FILE


def save_key(home: Path, key: BackupKey) -> Path:
    path = key_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(
            {
                "version": VERSION,
                "key": key.key.hex(),
                "salt": key.salt.hex(),
                "key_id": key.key_id.hex(),
            },
            fh,
        )
    os.replace(tmp, path)
    return path


def load_key(home: Path) -> BackupKey | None:
    path = key_path(home)
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    key = BackupKey(bytes.fromhex(data["key"]), bytes.fromhex(data["salt"]))
    if key.key_id.hex() != data.get("key_id"):
        raise BackupKeyError(f"{path} is damaged: its key does not match its id.")
    return key


def init_key(home: Path, force: bool = False) -> tuple[str, BackupKey]:
    """Make the school's backup key. Returns the recovery code: show it once, never store it."""
    if key_path(home).exists() and not force:
        raise BackupKeyError("This hub already has a backup key.")
    code = new_recovery_code()
    key = derive(code, secrets.token_bytes(16))
    save_key(home, key)
    return code, key


def is_encrypted(path: Path) -> bool:
    with Path(path).open("rb") as fh:
        return fh.read(len(MAGIC)) == MAGIC


def _file_key(key: bytes, file_salt: bytes) -> bytes:
    return hmac.new(key, b"mashal-backup-file" + file_salt, hashlib.sha256).digest()


def _nonce(i: int, last: bool) -> bytes:
    return i.to_bytes(11, "big") + (b"\x01" if last else b"\x00")


def read_header(path: Path) -> tuple[bytes, bytes, bytes, bytes]:
    """(header bytes, key id, code salt, file salt)."""
    with Path(path).open("rb") as fh:
        header = fh.read(HEADER_LEN)
    if len(header) != HEADER_LEN or not header.startswith(MAGIC):
        raise BackupKeyError(f"{Path(path).name} is not an encrypted Masha'l backup.")
    if header[len(MAGIC)] != VERSION:
        raise BackupKeyError(f"{Path(path).name} uses an unknown encryption version.")
    o = len(MAGIC) + 1
    return header, header[o : o + 8], header[o + 8 : o + 24], header[o + 24 : o + 40]


def encrypt_file(src: Path, dest: Path, key: BackupKey) -> None:
    file_salt = secrets.token_bytes(16)
    header = MAGIC + bytes([VERSION]) + key.key_id + key.salt + file_salt
    aes = AESGCM(_file_key(key.key, file_salt))
    with Path(src).open("rb") as fin, Path(dest).open("wb") as fout:
        fout.write(header)
        i = 0
        chunk = fin.read(CHUNK)
        while True:
            nxt = fin.read(CHUNK)
            last = not nxt
            fout.write(aes.encrypt(_nonce(i, last), chunk, header))
            if last:
                break
            chunk, i = nxt, i + 1
        fout.flush()
        os.fsync(fout.fileno())


def find_key(path: Path, home: Path | None) -> BackupKey:
    """The key that opens `path`: this hub's own, or one made from the recovery code in
    MASHAL_BACKUP_RECOVERY_CODE (used when restoring onto a new hub)."""
    _, kid, salt, _ = read_header(path)
    if home is not None:
        own = load_key(home)
        if own is not None and hmac.compare_digest(own.key_id, kid):
            return own
    code = os.environ.get(RECOVERY_CODE_ENV)
    if code:
        key = derive(code, salt)
        if hmac.compare_digest(key.key_id, kid):
            return key
        raise BackupKeyError("That recovery code does not open this backup.")
    raise BackupKeyError(
        f"{Path(path).name} was encrypted with another school key. On a new hub run "
        "`mashal-ops backup-key recover` with the school's recovery code first."
    )


def decrypt_file(src: Path, dest: Path, key: BackupKey) -> None:
    header, kid, _, file_salt = read_header(src)
    if not hmac.compare_digest(kid, key.key_id):
        raise BackupKeyError("Wrong key for this backup.")
    aes = AESGCM(_file_key(key.key, file_salt))
    with Path(src).open("rb") as fin, Path(dest).open("wb") as fout:
        fin.seek(HEADER_LEN)
        i = 0
        block = fin.read(CHUNK + TAG)
        while True:
            nxt = fin.read(CHUNK + TAG)
            last = not nxt
            try:
                fout.write(aes.decrypt(_nonce(i, last), block, header))
            except InvalidTag as exc:
                raise BackupKeyError(
                    f"{Path(src).name} is damaged or was changed (part {i + 1} does not check)."
                ) from exc
            if last:
                break
            block, i = nxt, i + 1
