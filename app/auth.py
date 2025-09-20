import os, time, hmac, hashlib, base64
from fastapi import Request
from fastapi.responses import RedirectResponse

SECRET = os.environ.get("APP_SECRET_KEY", "dev-secret")
SHARED_PW = os.environ.get("APP_SHARED_PASSWORD", "changeme")
COOKIE = "lab_auth"
TTL_SECONDS = 60*60*12  # 12h

def _sign(payload: str) -> str:
    sig = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(sig).decode().rstrip("=")

def make_cookie() -> str:
    exp = str(int(time.time()) + TTL_SECONDS)
    payload = f"ok|{exp}"
    return f"{payload}|{_sign(payload)}"

def valid_cookie(value: str) -> bool:
    try:
        ok, exp, sig = value.split("|")
        if ok != "ok": return False
        if _sign(f"{ok}|{exp}") != sig: return False
        return int(exp) >= int(time.time())
    except Exception:
        return False

async def password_gate(request: Request, call_next):
    path = request.url.path
    if path.startswith("/login") or path.startswith("/static"):
        return await call_next(request)
    cookie = request.cookies.get(COOKIE)
    if cookie and valid_cookie(cookie):
        return await call_next(request)
    return RedirectResponse(url="/login", status_code=307)

def set_cookie(resp):
    # flip secure=True when you put HTTPS in front
    resp.set_cookie(COOKIE, make_cookie(), httponly=True, secure=False, samesite="lax", max_age=TTL_SECONDS)
