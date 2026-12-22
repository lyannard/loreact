from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=False)


class EmailInput(Strict):
    email: EmailStr


class Credentials(EmailInput):
    factorCode: str | None = Field(default=None,max_length=64)
    password: SecretStr = Field(min_length=1, max_length=128)


class Signup(Credentials):
    policyVersion: str = Field(min_length=1, max_length=120)
    consent: Literal[True]

    @field_validator('password')
    @classmethod
    def strong_password(cls, value):
        if len(value.get_secret_value()) < 12:
            raise ValueError('Use at least 12 characters')
        return value


class PendingAddress(Strict):
    email: EmailStr | None = None


class Verification(PendingAddress):
    factorCode: str | None = Field(default=None,max_length=64)
    code: str = Field(pattern=r'^[0-9]{6}$')


class Recovery(Verification):
    email: EmailStr
    newPassword: SecretStr = Field(min_length=12, max_length=128)


class ProfileUpdate(Strict):
    name: str = Field(min_length=1, max_length=80)
    jobTitle: str = Field(max_length=80)
    theme: Literal['light', 'dark']
    notifications: bool

    @field_validator('name', 'jobTitle')
    @classmethod
    def strip_text(cls, value):
        value = value.strip()
        if any(ord(c) < 32 for c in value):
            raise ValueError('Control characters are not allowed')
        return value

    @field_validator('name')
    @classmethod
    def nonblank(cls, value):
        if not value:
            raise ValueError('Display name is required')
        return value


class PasswordUpdate(Strict):
    currentPassword: SecretStr = Field(min_length=1, max_length=128)
    newPassword: SecretStr = Field(min_length=12, max_length=128)


class Consent(Strict):
    policyVersion: str = Field(min_length=1, max_length=120)
    consent: Literal[True]


class DeletionRequest(Strict):
    currentPassword: SecretStr = Field(min_length=1, max_length=128)
    confirmation: Literal['DELETE']


class EmailChange(EmailInput):
    currentPassword: SecretStr = Field(min_length=1, max_length=128)


class ConfirmEmail(EmailInput):
    code: str = Field(pattern=r'^[0-9]{6}$')


class CancelDeletion(Strict):
    currentPassword: SecretStr = Field(min_length=1, max_length=128)
