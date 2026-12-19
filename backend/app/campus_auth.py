"""The ONE place where Zero Mile asks "who is calling?".

Right now it trusts two headers sent by the React app (X-User-Ref, X-User-Role), and ONLY when
ZEROMILE_DEMO_AUTH=1 is set in .env. That is fine on your laptop, but anyone could fake a header,
so it is switched off by default. Before any real deployment, replace the body of `caller()` with
a call to your own JWT dependency and return Caller(user_id, role). Nothing else needs to change.
"""
import os
from typing import NamedTuple, Optional

from fastapi import Depends, Header, HTTPException


class Caller(NamedTuple):
    ref: str   # who they are (matches what the frontend sends as the user id)
    role: str  # STUDENT, MENTOR, HOD or ADMIN


def demo_auth_enabled() -> bool:
    return os.getenv("ZEROMILE_DEMO_AUTH", "").strip().lower() in {"1", "true", "yes"}


def caller(x_user_ref: Optional[str] = Header(None), x_user_role: Optional[str] = Header(None)) -> Caller:
    if not demo_auth_enabled():
        raise HTTPException(
            503,
            "Zero Mile is not connected to login yet. Add ZEROMILE_DEMO_AUTH=1 to .env for local demos, "
            "or plug your JWT dependency into app/campus_auth.py.",
        )
    ref = (x_user_ref or "").strip()[:64]
    if not ref:
        raise HTTPException(401, "Please sign in again.")
    return Caller(ref, (x_user_role or "STUDENT").strip().upper())


def _only(*roles: str):
    def dependency(who: Caller = Depends(caller)) -> Caller:
        if who.role not in roles:
            raise HTTPException(403, "This action is for college staff only.")
        return who
    return dependency


staff = _only("HOD", "MENTOR", "ADMIN")
hod = _only("HOD", "ADMIN")
