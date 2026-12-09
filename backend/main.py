import os
import socket

from netutil import SERVER_IP, classify, get_client_ip

from routers import admin, auth

from middleware import visit_logger

from routers import accounts, admin, auth

from routers import auth

from models import Base

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from sqlalchemy import text

from database import engine

load_dotenv()

app = FastAPI()

app.middleware("http")(visit_logger)

try:
    Base.metadata.create_all(bind=engine)
except Exception as e:
    print("Warning: could not create tables:", type(e).__name__)

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    problems = [
        {"field": ".".join(str(p) for p in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=400,
        content={"success": False, "error": "Invalid input", "details": problems},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": exc.detail},
    )


@app.exception_handler(Exception)
async def server_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": "Internal server error"},
    )

SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")

app.include_router(auth.router)

app.include_router(admin.router)

app.include_router(accounts.router)

def db_is_up() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@app.get("/api/v1/ping")
def ping():
    return {"success": True, "data": {"message": "pong"}}


@app.get("/api/v1/health")
def health():
    return {
        "success": True,
        "data": {
            "hostname": socket.gethostname(),
            "ip": SERVER_IP,
            "database": db_is_up(),
        },
    }


@app.get("/api/v1/whoami")
def whoami(request: Request):
    client_ip = request.client.host
    local = client_ip == "127.0.0.1" or client_ip == SERVER_IP
    return {
        "success": True,
        "data": {
            "client_ip": client_ip,
            "server_ip": SERVER_IP,
            "result": "LOCAL" if local else "REMOTE",
        },
    }

@app.get("/api/v1/test-500")
def test_500():
    raise RuntimeError("deliberate test error")
