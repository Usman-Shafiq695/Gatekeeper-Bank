from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from models import Account, FailedLogin, Transaction, User, VisitLog
from netutil import FAILED_WINDOW_MINUTES, MAX_FAILED_LOGINS

from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends, HTTPException

from models import Account, Transaction, User

from database import get_db
from deps import require_admin
from models import User

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/users")
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.id)).all()
    return {
        "success": True,
        "data": [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
    }

@router.get("/accounts")
def list_accounts(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Account).order_by(Account.id)).all()
    return {
        "success": True,
        "data": [
            {
                "id": a.id,
                "user_id": a.user_id,
                "account_number": a.account_number,
                "balance": a.balance,
                "status": a.status,
            }
            for a in rows
        ],
    }


def _set_status(db: Session, account_id: int, status: str) -> dict:
    acc = db.get(Account, account_id)
    if acc is None:
        raise HTTPException(status_code=404, detail="Account not found")
    acc.status = status
    db.commit()
    return {"success": True, "data": {"id": acc.id, "status": acc.status}}


@router.post("/accounts/{account_id}/freeze")
def freeze_account(
    account_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _set_status(db, account_id, "frozen")


@router.post("/accounts/{account_id}/unfreeze")
def unfreeze_account(
    account_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return _set_status(db, account_id, "active")


@router.get("/transactions")
def list_transactions(
    admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    rows = db.scalars(select(Transaction).order_by(Transaction.id.desc())).all()
    return {
        "success": True,
        "data": [
            {
                "id": t.id,
                "kind": t.kind,
                "from_account_id": t.from_account_id,
                "to_account_id": t.to_account_id,
                "amount": t.amount,
                "client_ip": t.client_ip,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in rows
        ],
    }

@router.get("/logs")
def list_logs(
    scope: str | None = Query(default=None, pattern="^(LOCAL|REMOTE)$"),
    status_code: int | None = Query(default=None, ge=100, le=599),
    ip: str | None = Query(default=None, max_length=45),
    limit: int = Query(default=50, ge=1, le=500),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = select(VisitLog).order_by(VisitLog.id.desc()).limit(limit)
    if scope:
        q = q.where(VisitLog.scope == scope)
    if status_code:
        q = q.where(VisitLog.status_code == status_code)
    if ip:
        q = q.where(VisitLog.client_ip == ip)
    rows = db.scalars(q).all()
    return {
        "success": True,
        "data": [
            {
                "id": r.id,
                "time": r.created_at.isoformat(),
                "client_ip": r.client_ip,
                "server_ip": r.server_ip,
                "scope": r.scope,
                "method": r.method,
                "path": r.path,
                "status_code": r.status_code,
                "user_id": r.user_id,
            }
            for r in rows
        ],
    }


@router.get("/logs/summary")
def logs_summary(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(VisitLog))
    by_scope = {
        s: n
        for s, n in db.execute(
            select(VisitLog.scope, func.count()).group_by(VisitLog.scope)
        ).all()
    }
    by_status = {
        str(code): n
        for code, n in db.execute(
            select(VisitLog.status_code, func.count())
            .group_by(VisitLog.status_code)
            .order_by(VisitLog.status_code)
        ).all()
    }
    top_ips = [
        {"ip": ip, "visits": n}
        for ip, n in db.execute(
            select(VisitLog.client_ip, func.count())
            .group_by(VisitLog.client_ip)
            .order_by(func.count().desc())
            .limit(5)
        ).all()
    ]
    return {
        "success": True,
        "data": {
            "total_visits": total,
            "by_scope": by_scope,
            "by_status": by_status,
            "top_ips": top_ips,
        },
    }


@router.get("/failed-logins")
def failed_logins(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(minutes=FAILED_WINDOW_MINUTES)
    rows = db.execute(
        select(
            FailedLogin.client_ip,
            func.count(FailedLogin.id),
            func.count(FailedLogin.id).filter(FailedLogin.created_at >= since),
            func.max(FailedLogin.created_at),
        )
        .group_by(FailedLogin.client_ip)
        .order_by(func.count(FailedLogin.id).desc())
        .limit(50)
    ).all()
    return {
        "success": True,
        "data": [
            {
                "ip": ip,
                "total_failures": total,
                "recent_failures": recent,
                "blocked": recent >= MAX_FAILED_LOGINS,
                "last_attempt": last.isoformat(),
            }
            for ip, total, recent, last in rows
        ],
    }