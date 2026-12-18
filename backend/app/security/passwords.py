"""Password hashing with bcrypt. Plain passwords are never stored or logged."""
import bcrypt

_MAX_BYTES = 72  # bcrypt ignores (or, in newer versions, rejects) anything longer


def hash_password(password: str, rounds: int = 12) -> str:
    raw = password.encode("utf-8")
    if not raw or len(raw) > _MAX_BYTES:
        raise ValueError(f"password must be 1 to {_MAX_BYTES} bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if not raw or len(raw) > _MAX_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except ValueError:  # malformed hash
        return False
