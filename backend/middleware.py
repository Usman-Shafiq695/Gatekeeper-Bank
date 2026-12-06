from fastapi import Request
from starlette.concurrency import run_in_threadpool

from database import SessionLocal
from models import VisitLog
from netutil import SERVER_IP, classify, get_client_ip
from security import decode_token

SKIP_PREFIXES = ("/docs", "/redoc", "/openapi.json", "/favicon.ico")


def _user_id_from_cookie(request: Request) -> int | None:
    token = request.cookies.get("token")
    if not token:
        return None
    payload = decode_token(token)
    if payload is None:
        return None
    try:
        return int(payload["sub"])
    except (KeyError, ValueError):
        return None


def _write_log(entry: dict) -> None:
    try:
        with SessionLocal() as db:
            db.add(VisitLog(**entry))
            db.commit()
    except Exception:
        pass  # logging must never break the app


async def visit_logger(request: Request, call_next):
    path = request.url.path
    if path.startswith(SKIP_PREFIXES):
        return await call_next(request)

    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        ip = get_client_ip(request)
        entry = {
            "client_ip": ip,
            "server_ip": SERVER_IP,
            "scope": classify(ip),
            "method": request.method,
            "path": path[:300],
            "status_code": status,
            "user_id": _user_id_from_cookie(request),
        }
        await run_in_threadpool(_write_log, entry)