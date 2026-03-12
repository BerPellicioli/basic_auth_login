from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, status, Request
from sqlmodel.ext.asyncio.session import AsyncSession
from app.core.deps import get_current_user, get_session, require_permissions

from .services import PermissionGroupService, PermissionService, UserPermissionService, UserService
from .schemas import PermissionGroupInput, PermissionGroupUpdate, PermissionGroupItemsOutput, PermissionGroupOutput, PermissionGroupSelect, PermissionInput, PermissionUpdate, PermissionItemsOutput, PermissionOutput, PermissionSelect, UserPermissionInput, UserPermissionItemsOutput, UserInput, UserUpdate, UserItemsOutput, UserOutput
from app.schemas import AuthenticatedUser, GenericPostOutput, GenericPatchOutput

router = APIRouter(prefix="/users", tags=["User"])

@router.post(
    path="/permissions/group", 
    status_code=status.HTTP_201_CREATED,
    response_model=GenericPostOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def create_group(data: PermissionGroupInput, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Crio um grupo de permissão
    """
    permission_group_service = PermissionGroupService()
    return await permission_group_service.create_group(data, session, current_user)

@router.get(
    path="/permissions/groups", 
    status_code=status.HTTP_200_OK,
    response_model=PermissionGroupOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_groups(request: Request, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco todos os grupos de permissões
    """
    filters = dict(request.query_params)
    permission_group_service = PermissionGroupService()
    return await permission_group_service.get_groups(session, filters)

@router.get(
    path="/permissions/group/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=PermissionGroupItemsOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_group(uuid: str, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco um grupo de permissão
    """
    permission_group_service = PermissionGroupService()
    return await permission_group_service.get_group(session, uuid)

@router.patch(
    path="/permissions/group/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=GenericPatchOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def update_group(uuid: str, data: PermissionGroupUpdate, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Atualizo um grupo de permissão
    """
    permission_group_service = PermissionGroupService()
    return await permission_group_service.update_group(session, current_user, data, uuid)

@router.get(
    path="/permissions/groups-permission-options",
    status_code=status.HTTP_200_OK,
    response_model=List[PermissionGroupSelect],
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_permission_group_select(session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco todos os grupos para select
    """
    permission_group_service = PermissionGroupService()
    return await permission_group_service.get_permission_group_select(session)


@router.post(
    path="/permissions/permission", 
    status_code=status.HTTP_201_CREATED,
    response_model=GenericPostOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def create_permission(data: PermissionInput, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Crio uma permissão
    """
    permission_service = PermissionService()
    return await permission_service.create_permission(data, session, current_user)

@router.get(
    path="/permissions/permissions", 
    status_code=status.HTTP_200_OK,
    response_model=PermissionOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_permissions(request: Request, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco todas as permissões
    """
    filters = dict(request.query_params)
    permission_service = PermissionService()
    return await permission_service.get_permissions(session, filters)

@router.get(
    path="/permissions/permission/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=PermissionItemsOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_permission(uuid: str, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco uma permissão
    """
    permission_service = PermissionService()
    return await permission_service.get_permission(session, uuid)

@router.get(
    path="/permissions/permission-options/{uuid}",
    status_code=status.HTTP_200_OK,
    response_model=List[PermissionSelect],
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_permission_select(uuid: str, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco todos os grupos para select
    """
    permission_service = PermissionService()
    return await permission_service.get_permission_select(session, uuid)

@router.patch(
    path="/permissions/permission/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=GenericPatchOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def update_permission(uuid: str, data: PermissionUpdate, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Atualizo uma permissão
    """
    permission_service = PermissionService()
    return await permission_service.update_permission(session, data, current_user, uuid)


@router.get(
    path="/permissions/user-permission/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=List[UserPermissionItemsOutput],
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_user_permissions(uuid: str, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco as permissões de um usuário
    """
    user_permission_service = UserPermissionService()
    return await user_permission_service.get_user_permissions(session, uuid)

@router.patch(
    path="/permissions/user-permission/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=GenericPatchOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def update_user_permission(uuid: str, data: UserPermissionInput, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Atualizo as permissões de um usuário
    """
    user_permission_service = UserPermissionService()
    return await user_permission_service.update_user_permission(session, data, current_user, uuid)


@router.post(
    path="/user", 
    status_code=status.HTTP_201_CREATED,
    response_model=GenericPostOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def create_user(data: UserInput, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Crio um usuário
    """
    user_service = UserService()
    return await user_service.create_user(data, session, current_user)

@router.get(
    path="/users", 
    status_code=status.HTTP_200_OK,
    response_model=UserOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_users(request: Request, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco todos os usuários
    """
    filters = dict(request.query_params)
    user_service = UserService()
    return await user_service.get_users(session, filters)

@router.get(
    path="/user/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=UserItemsOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def get_user(uuid: str, session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco um usuário
    """
    user_service = UserService()
    return await user_service.get_user(session, uuid)

@router.get(
    path="/me", 
    status_code=status.HTTP_200_OK,
    response_model=UserItemsOutput,
    dependencies=[Depends(require_permissions())]
)
async def get_me(session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Busco eu
    """
    user_service = UserService()
    return await user_service.get_me(session, current_user)

@router.patch(
    path="/user/{uuid}", 
    status_code=status.HTTP_200_OK,
    response_model=GenericPatchOutput,
    dependencies=[Depends(require_permissions(only_master=True))]
)
async def update_user(uuid: str, data: UserUpdate = Depends(UserUpdate.as_form), image: UploadFile | None = File(None), session: AsyncSession = Depends(get_session), current_user: AuthenticatedUser = Depends(get_current_user)):
    """
    Atualizo um usuário
    """
    user_service = UserService()
    return await user_service.update_user(session, data, current_user, image, uuid)