from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=1, max_length=72)
    new_password: str = Field(min_length=8, max_length=72)

class AmountRequest(BaseModel):
    amount: int = Field(gt=0, le=100_000_000)


class TransferRequest(BaseModel):
    from_account_id: int
    to_account_number: str = Field(pattern=r"^[0-9]{12}$")
    amount: int = Field(gt=0, le=100_000_000)

class UpdateProfileRequest(BaseModel):
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")