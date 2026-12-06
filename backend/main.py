import os
import socket

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from sqlalchemy import text

from database import engine

load_dotenv()

app = FastAPI()

SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")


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