import re
from fastapi import Form, HTTPException, status
from datetime import datetime
from pydantic import BaseModel, field_validator
from typing import List, Optional
from app.schemas import Pagination

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PASSWORD_SPECIAL_CHARS = r"!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>\/?"

class PermissionGroupInput(BaseModel):
    name: str

    @classmethod
    def as_form(cls, name: str = Form(...)):
        return cls(name=name)

class PermissionGroupUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None

    @classmethod
    def as_form(cls, name: str = Form(None)):
        return cls(name=name)

class PermissionGroupItemsOutput(BaseModel):
    uuid: str
    name: str

class PermissionGroupOutput(BaseModel):
    items: List[PermissionGroupItemsOutput]
    pagination: Pagination

class PermissionGroupSelect(BaseModel):
    label: str
    value: str


class PermissionInput(BaseModel):
    name: str
    normalized_name: str
    group_uuid: str

    @classmethod
    def as_form(cls, name: str = Form(...), normalized_name: str = Form(...), group_uuid: str = Form(...)):
        return cls(name=name, normalized_name=normalized_name, group_uuid=group_uuid)

class PermissionUpdate(BaseModel):
    name: Optional[str] = None
    normalized_name: Optional[str] = None
    active: Optional[bool] = None
    group_uuid: Optional[str] = None

    @classmethod
    def as_form(cls, name: str = Form(None), normalized_name: str = Form(None), active: bool = Form(None), group_uuid: str = Form(None)):
        return cls(name=name, normalized_name=normalized_name, active=active, group_uuid=group_uuid)

class PermissionItemsOutput(BaseModel):
    uuid: str
    name: str
    normalized_name: str
    active: bool
    group_uuid: str

class PermissionOutput(BaseModel):
    items: List[PermissionItemsOutput]
    pagination: Pagination

class PermissionSelect(BaseModel):
    label: str
    value: str


class UserPermissionInput(BaseModel):
    permission_uuid: str

    @classmethod
    def as_form(cls, permission_uuid: str = Form(...)):
        return cls(permission_uuid=permission_uuid)

class UserPermissionItemsOutput(BaseModel):
    label: str
    value: str


class UserValidation(BaseModel):
    @field_validator("first_name", check_fields=False)
    @classmethod
    def validate_first_name(cls, v: str):
        if v is None:
            return v

        v = v.strip()

        for ch in v:
            if not (ch.isalpha() or ch == " "):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nome deve conter apenas letras e espaços")

        v = " ".join(word.capitalize() for word in v.lower().split())
        return v

    @field_validator("last_name", check_fields=False)
    @classmethod
    def validate_last_name(cls, v: str):
        if v is None:
            return v

        v = v.strip()

        for ch in v:
            if not (ch.isalpha() or ch == " "):
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Sobrenome deve conter apenas letras e espaços")

        v = " ".join(word.capitalize() for word in v.lower().split())
        return v

    @field_validator("email", check_fields=False)
    @classmethod
    def validate_email(cls, v: str):
        if v is None:
            return v

        v = v.strip().lower()

        if not EMAIL_REGEX.match(v):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email em formato inválido")

        return v

    @field_validator("password", check_fields=False)
    @classmethod
    def validate_password(cls, v: str):
        if v is None:
            return v

        if not (8 <= len(v) <= 20):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha deve conter entre 8 e 20 caracteres")

        if not any(c.islower() for c in v):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha deve conter ao menos uma letra minúscula")

        if not any(c.isupper() for c in v):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha deve conter ao menos uma letra maiúscula")

        if not any(c in PASSWORD_SPECIAL_CHARS for c in v):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Senha deve conter ao menos um caractere especial")

        return v

class UserInput(UserValidation):
    first_name: str
    last_name: str
    email: str

    @classmethod
    def as_form(cls, first_name: str = Form(...), last_name: str = Form(...), email: str = Form(...)):
        return cls(first_name=first_name, last_name=last_name, email=email)

class UserUpdate(UserValidation):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    password: Optional[str] = None
    active: Optional[bool] = None

    @classmethod
    def as_form(cls, first_name: str = Form(None), last_name: str = Form(None), password: str = Form(None), active: bool = Form(None)):
        return cls(first_name=first_name, last_name=last_name, password=password, active=active)

class UserOptions(BaseModel):
    label: str
    value: str

class UserItemsOutput(BaseModel):
    uuid: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    profile_picture: str
    master: bool
    admin: bool
    active: bool
    created_at: datetime
    first_login: Optional[datetime]
    last_login: Optional[datetime]
    terms_accepted_at: Optional[datetime]
    online: bool

class UserOutput(BaseModel):
    items: List[UserItemsOutput]
    pagination: Pagination