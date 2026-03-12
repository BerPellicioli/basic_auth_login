from typing import List, Optional
import pendulum
from sqlmodel import select, update
from app.core.auth import pwd_context, create_access_token, verify_password
from fastapi import HTTPException, status
from sqlmodel.ext.asyncio.session import AsyncSession
from app.core.logger import logger
import time

from .schemas import LoginInput
from app.features.user.models import Users, UsersSession, UsersSession

class AuthService:
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    async def authenticate_user(self, data: LoginInput, session: AsyncSession) -> str:
        log_execution_start = time.perf_counter()
        query = await session.exec(select(Users).where(Users.email == data.email))
        user: Optional[Users] = query.one_or_none()

        # Verifica se o usuário existe e se a senha confere
        if not user or not verify_password(data.password, user.password):
            await logger.create(message="Tentativa de login com credenciais inválidas", execution_start=log_execution_start, summary="Login", stacklevel=3, extra={"input_data": data.email}, status_code=status.HTTP_401_UNAUTHORIZED)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas")

        # Verifica se o usuário está ativo
        if not user.active:
            await logger.create(message="Tentativa de login com usuário inativo", execution_start=log_execution_start, summary="Login", stacklevel=3, extra={"input_data": data.email}, status_code=status.HTTP_401_UNAUTHORIZED)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativado")

        # Gero o que o token retorna
        token_data = {
            "sub": user.uuid,
            "token_version": user.token_version
        }

        access_token, expire = create_access_token(token_data)

        if access_token:
            now = pendulum.now("America/Sao_Paulo")
            # Defino o primeiro acesso caso não exista
            if not user.first_login:
                user.first_login = now 

            # Defino o último acesso
            user.last_login = now

            session.add(user)

            # Invalida todas as sessões antigas
            await session.exec(update(UsersSession).where(UsersSession.user_uuid == user.uuid, UsersSession.active == True).values(active=False))

            # Adiciono uma sessão nova
            new_session = UsersSession(
                user_uuid=user.uuid,
                token_version=user.token_version,
                expires_at=expire.in_timezone("UTC")
            )
            session.add(new_session)

            await session.commit()

        return access_token if access_token else False

    async def logout_user(self, data, session: AsyncSession):
        log_execution_start = time.perf_counter()
        try:
            query = await session.exec(select(Users).where(Users.uuid == data["uuid"]))
            user: Users = query.one_or_none()

            if user:
                # Desativa todas sessões ativas
                await session.exec(update(UsersSession).where(UsersSession.user_uuid == user.uuid, UsersSession.active == True).values(active=False))

                user.token_version += 1
                session.add(user)
                await session.commit()
        except Exception as e:
            if data["email"]:
                await logger.create(message="Tentativa de logout", execution_start=log_execution_start, summary="Logout", error=e, stacklevel=3, extra={"input_data": data["email"]}, status_code=status.HTTP_200_OK)
            else:
                await logger.create(message="Tentativa de matar sessão", execution_start=log_execution_start, summary="Logout", error=e, stacklevel=3, extra={"input_data": data["uuid"]}, status_code=status.HTTP_200_OK)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao efetuar logout")