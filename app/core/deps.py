from typing import AsyncGenerator, List

from fastapi import Depends, HTTPException, Request, status
from sqlmodel import func, select
from app.database.connection import async_session
from app.features.user.models import UserPermission
from app.schemas import AuthenticatedUser

# Faço a conexão com o banco
async def get_session() -> AsyncGenerator:
    async with async_session() as session:
        yield session

# Verificador de permissões
def require_permissions(*permission_uuids: str, only_master: bool = False, only_admin: bool = False):
    # Validação de configuração
    if only_master and only_admin:
        raise HTTPException(status_code=status.HTTP_406_NOT_ACCEPTABLE, detail="Master e Admin não podem ser Verdadeiras juntas")

    async def checker(request: Request, session=Depends(get_session)):
        user = getattr(request.state, "user", None)

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não autenticado")

        # Apenas master
        if only_master:
            if not user.get("master"):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permissão insuficiente")
            return

        # Apenas admin
        if only_admin:
            if not user.get("admin"):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permissão insuficiente")
            return

        # Sem permissões exigidas → apenas autenticado
        if not permission_uuids:
            return

        # Verifica se TODAS as permissões estão associadas
        permission_verify = select(func.count()).select_from(UserPermission).where(UserPermission.user_uuid == user["uuid"], UserPermission.permission_uuid.in_(permission_uuids))

        permission_result = await session.exec(permission_verify)
        count = permission_result.one()

        if count != len(permission_uuids):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permissão insuficiente")

    return checker

# Pego os dados do usuário logado
async def get_current_user(request: Request) -> AuthenticatedUser:
    user = getattr(request.state, "user", None)

    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não autenticado")

    return AuthenticatedUser(**user)