import uuid

from pydantic import EmailStr, Field

from app.schemas.common import ORMModel, StrictModel


class RegisterIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ]{7,20}$")
    country: str = Field(default="AO", pattern=r"^[A-Za-z]{2}$")


class VerifyEmailIn(StrictModel):
    token: str = Field(min_length=10, max_length=256)


class LoginIn(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    mfa_code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")


class RefreshIn(StrictModel):
    refresh_token: str = Field(min_length=10, max_length=256)


class TokenOut(ORMModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int


class ForgotPasswordIn(StrictModel):
    email: EmailStr


class ResetPasswordIn(StrictModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class MfaCodeIn(StrictModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class MfaSetupOut(ORMModel):
    secret: str
    otpauth_uri: str
