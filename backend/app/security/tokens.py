"""Minimal HS256 JWT implementation using the Python standard library."""
import base64, hashlib, hmac, json, time
from app.config import get_settings

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def create_access_token(user_id: int, role: str, expires_minutes: int | None = None) -> str:
    s = get_settings()
    header = _b64(json.dumps({"alg":"HS256","typ":"JWT"}, separators=(",",":")).encode())
    now = int(time.time())
    payload = _b64(json.dumps({"sub":str(user_id),"role":role,"iat":now,
        "exp":now+60*(expires_minutes or s.access_token_expire_minutes)}, separators=(",",":")).encode())
    signing = f"{header}.{payload}".encode()
    sig = hmac.new(s.jwt_secret.encode(), signing, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64(sig)}"

def decode_access_token(token: str) -> dict:
    try:
        h,p,sig = token.split(".")
        header = json.loads(base64.urlsafe_b64decode(h+"==="))
        payload = json.loads(base64.urlsafe_b64decode(p+"==="))
        if header.get("alg") != "HS256" or int(payload["exp"]) <= int(time.time()):
            raise ValueError("expired or unsupported token")
        expected = hmac.new(get_settings().jwt_secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest()
        actual = base64.urlsafe_b64decode(sig+"===")
        if not hmac.compare_digest(expected, actual): raise ValueError("bad signature")
        return payload
    except Exception as exc:
        raise ValueError("Invalid or expired access token") from exc
