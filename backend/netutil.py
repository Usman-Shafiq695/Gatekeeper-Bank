import os

from dotenv import load_dotenv
from fastapi import Request

load_dotenv()

SERVER_IP = os.getenv("SERVER_IP", "127.0.0.1")

# Login defense settings
MAX_FAILED_LOGINS = 5
FAILED_WINDOW_MINUTES = 15


def get_client_ip(request: Request) -> str:
    # Phase 3: behind Nginx, read X-Forwarded-For here, but only if
    # request.client.host is our own Nginx (the header can be faked).
    return request.client.host if request.client else "unknown"


def classify(ip: str) -> str:
    return "LOCAL" if ip == "127.0.0.1" or ip == SERVER_IP else "REMOTE"