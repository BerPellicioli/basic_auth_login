from sqlmodel import SQLModel, Field, Relationship, and_, select
from typing import List, Optional
from datetime import datetime
import pendulum
import uuid
from sqlmodel.ext.asyncio.session import AsyncSession

class PermissionGroup(SQLModel, table=True):
    __tablename__ = "permission_groups"

    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=255, primary_key=True)
    name: str = Field(max_length=255, nullable=False, unique=True)
    active: bool = Field(default=True)

    # Relacionamento
    permissions: List["Permission"] = Relationship(back_populates="group")

    def to_list(self) -> dict:
        return self.model_dump()

    def to_select_options(self) -> dict:
        return {
            "label": self.name,
            "value": self.uuid
        }

class UserPermission(SQLModel, table=True):
    __tablename__ = "user_permissions"

    permission_uuid: str = Field(foreign_key="permissions.uuid", primary_key=True, max_length=255)
    user_uuid: str = Field(foreign_key="users.uuid", primary_key=True, max_length=255)

    def to_list(self) -> dict:
        return self.model_dump()

class Permission(SQLModel, table=True):
    __tablename__ = "permissions"

    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=255, primary_key=True)
    name: Optional[str] = Field(default=None, max_length=255, unique=True)
    normalized_name: Optional[str] = Field(default=None, max_length=255)
    active: bool = Field(default=True)
    group_uuid: Optional[str] = Field(default=None,foreign_key="permission_groups.uuid")

    # Relacionamento
    group: Optional["PermissionGroup"] = Relationship(back_populates="permissions")
    users: List["Users"] = Relationship(back_populates="permissions", link_model=UserPermission)

    def to_list(self) -> dict:
        return self.model_dump()

    def to_select_options(self) -> dict:
        return {
            "label": self.normalized_name,
            "value": self.uuid
        }

class Users(SQLModel, table=True):
    __tablename__ = "users"

    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=36, primary_key=True)
    first_name: str = Field(max_length=50, nullable=False)
    last_name: str = Field(max_length=50, nullable=False)
    full_name: str = Field(max_length=100, nullable=False)
    email: str = Field(max_length=255, unique=True, nullable=False)
    password: str = Field(max_length=130, nullable=False)
    profile_picture: Optional[str] = Field(default=None)
    master: bool = Field(default=False)
    admin: bool = Field(default=False)
    active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: pendulum.now("America/Sao_Paulo"))
    first_login: Optional[datetime] = Field(nullable=True)
    last_login: Optional[datetime] = Field(nullable=True)
    terms_accepted_at: Optional[datetime] = Field(nullable=True)
    token_version: int = Field(default=0, nullable=False)

    # Relacionamento
    permissions: List["Permission"] = Relationship(back_populates="users", link_model=UserPermission)

    async def is_user_online(self, session: AsyncSession) -> bool:
        """Verifica se existe alguma sessão ativa e não expirada para este usuário"""
        query = select(UsersSession.uuid).where(and_(UsersSession.user_uuid == self.uuid, UsersSession.active == True, UsersSession.token_version == self.token_version))

        result = await session.exec(query)
        return result.first() is not None

    async def to_list(self, session: AsyncSession) -> dict:
        data = self.model_dump()

        # Removo a senha do retorno
        data.pop("password", None)

        # Defino o online
        data["online"] = await self.is_user_online(session)

        return data

class UsersSession(SQLModel, table=True):
    __tablename__ = "users_session"

    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), max_length=36, nullable=False, primary_key=True)
    user_uuid:  str = Field(max_length=36, foreign_key="users.uuid", nullable=False)
    token_version: int = Field(nullable=False)
    expires_at: datetime = Field(nullable=False)
    active: bool = Field(default=True, nullable=False)