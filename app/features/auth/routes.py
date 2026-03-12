from fastapi import APIRouter, Request, Depends
from fastapi.security import OAuth2PasswordBearer
from sqlmodel.ext.asyncio.session import AsyncSession
from app.core.deps import get_session, require_permissions

from .schemas import LoginInput, TokenOutput
from app.features.auth.services import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

@router.post(
    path="/login",
    response_model=TokenOutput
)
async def login(data: LoginInput, session: AsyncSession = Depends(get_session)):
    """
    Realizo o login do usuário
    """
    auth_service = AuthService()
    access_token = await auth_service.authenticate_user(data, session)

    return TokenOutput(access_token=access_token, token_type="bearer")

@router.post(
    path="/logout",
    dependencies=[Depends(require_permissions())]
)
async def logout(request: Request, session: AsyncSession = Depends(get_session)):
    user_data = getattr(request.state, "user", None)

    auth_service = AuthService()
    await auth_service.logout_user(user_data, session)

    return {"detail": "Logout realizado com sucesso"}

@router.post(
    path="/kill-session/{user_uuid}",
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def kill_session(user_uuid: str, session: AsyncSession = Depends(get_session)):
    user_data = {"uuid": user_uuid}

    auth_service = AuthService()
    await auth_service.logout_user(user_data, session)

    return {"detail": "Logout realizado com sucesso"}