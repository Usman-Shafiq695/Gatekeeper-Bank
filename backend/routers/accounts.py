import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from database import get_db
from deps import get_current_user
from models import Account, Transaction, User
from schemas import AmountRequest, TransferRequest

router = APIRouter(prefix="/api/v1", tags=["bank"])


def account_dict(a: Account) -> dict:
    return {
        "id": a.id,
        "account_number": a.account_number,
        "balance": a.balance,
        "status": a.status,
    }


def tx_dict(t: Transaction) -> dict:
    return {
        "id": t.id,
        "kind": t.kind,
        "from_account_id": t.from_account_id,
        "to_account_id": t.to_account_id,
        "amount": t.amount,
        "status": t.status,
        "created_at": t.created_at.isoformat(),
    }


def new_account_number(db: Session) -> str:
    while True:
        number = "".join(secrets.choice("0123456789") for _ in range(12))
        if db.scalar(select(Account.id).where(Account.account_number == number)) is None:
            return number


def lock_own_account(db: Session, account_id: int, user: User) -> Account:
    acc = db.scalar(
        select(Account)
        .where(Account.id == account_id, Account.user_id == user.id)
        .with_for_update()
    )
    if acc is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return acc


@router.post("/accounts", status_code=201)
def create_account(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    acc = Account(user_id=user.id, account_number=new_account_number(db))
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return {"success": True, "data": account_dict(acc)}


@router.get("/accounts")
def my_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Account).where(Account.user_id == user.id).order_by(Account.id)
    ).all()
    return {"success": True, "data": [account_dict(a) for a in rows]}


@router.post("/accounts/{account_id}/deposit")
def deposit(
    account_id: int,
    data: AmountRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = lock_own_account(db, account_id, user)
    if acc.status != "active":
        raise HTTPException(status_code=403, detail="Account is frozen")
    acc.balance += data.amount
    db.add(
        Transaction(
            kind="deposit",
            to_account_id=acc.id,
            amount=data.amount,
            client_ip=request.client.host,
        )
    )
    db.commit()
    return {"success": True, "data": account_dict(acc)}


@router.post("/accounts/{account_id}/withdraw")
def withdraw(
    account_id: int,
    data: AmountRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = lock_own_account(db, account_id, user)
    if acc.status != "active":
        raise HTTPException(status_code=403, detail="Account is frozen")
    if acc.balance < data.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    acc.balance -= data.amount
    db.add(
        Transaction(
            kind="withdraw",
            from_account_id=acc.id,
            amount=data.amount,
            client_ip=request.client.host,
        )
    )
    db.commit()
    return {"success": True, "data": account_dict(acc)}


@router.post("/transfers", status_code=201)
def transfer(
    data: TransferRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    to_id = db.scalar(
        select(Account.id).where(Account.account_number == data.to_account_number)
    )
    if to_id is None:
        raise HTTPException(status_code=404, detail="Receiver account not found")
    if to_id == data.from_account_id:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same account")

    locked = db.scalars(
        select(Account)
        .where(Account.id.in_([data.from_account_id, to_id]))
        .order_by(Account.id)
        .with_for_update()
    ).all()
    accounts = {a.id: a for a in locked}

    sender = accounts.get(data.from_account_id)
    receiver = accounts.get(to_id)
    if sender is None or sender.user_id != user.id:
        raise HTTPException(status_code=404, detail="Account not found")
    if sender.status != "active" or receiver.status != "active":
        raise HTTPException(status_code=403, detail="Account is frozen")
    if sender.balance < data.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")

    sender.balance -= data.amount
    receiver.balance += data.amount
    tx = Transaction(
        kind="transfer",
        from_account_id=sender.id,
        to_account_id=receiver.id,
        amount=data.amount,
        client_ip=request.client.host,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return {"success": True, "data": tx_dict(tx)}


@router.get("/accounts/{account_id}/statement")
def statement(
    account_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = db.scalar(
        select(Account).where(Account.id == account_id, Account.user_id == user.id)
    )
    if acc is None:
        raise HTTPException(status_code=404, detail="Account not found")
    rows = db.scalars(
        select(Transaction)
        .where(
            or_(
                Transaction.from_account_id == acc.id,
                Transaction.to_account_id == acc.id,
            )
        )
        .order_by(Transaction.id.desc())
    ).all()
    return {"success": True, "data": [tx_dict(t) for t in rows]}

@router.delete("/accounts/{account_id}")
def delete_account(
    account_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    acc = lock_own_account(db, account_id, user)
    if acc.balance != 0:
        raise HTTPException(
            status_code=400, detail="Balance must be zero to delete an account"
        )
    used = db.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            or_(
                Transaction.from_account_id == acc.id,
                Transaction.to_account_id == acc.id,
            )
        )
    )
    if used:
        raise HTTPException(
            status_code=400,
            detail="Account has transaction history and cannot be deleted",
        )
    db.delete(acc)
    db.commit()
    return {"success": True, "data": {"message": "Account deleted"}}