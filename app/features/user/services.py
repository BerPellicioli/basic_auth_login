import random
import string
from fastapi import HTTPException, status, UploadFile
from typing import Optional
from sqlmodel import select, asc, update
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import selectinload
import uuid
import os
from app.core.config import settings
from app.core.auth import hash_password
from app.core.logger import logger
import time

from app.features.general_services.aws import S3Service, WorkMailService
from app.features.general_services.schemas import AwsCreateEmail
from app.features.utils import apply_filters, paginate_query
from app.schemas import AuthenticatedUser
from .schemas import PermissionGroupInput, PermissionGroupUpdate, PermissionInput, PermissionUpdate, UserPermissionInput, UserInput, UserUpdate
from .models import PermissionGroup, Permission, UserPermission, Users

class PermissionGroupService:
    async def create_group(self, data: PermissionGroupInput, session: AsyncSession, current_user: AuthenticatedUser) -> dict:
        log_execution_start = time.perf_counter()
        # Consulto se o grupo já existe
        query = await session.exec(select(PermissionGroup).where(PermissionGroup.name == data.name))
        permission_group: Optional[PermissionGroup] = query.one_or_none()

        if permission_group:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Este grupo de permissão já existe")

        # Caso não exista, crio um novo
        ## Faço o insert
        new_permission = PermissionGroup(
            name=data.name,
        )
        session.add(new_permission)
        await session.flush()

        try:
            await logger.create(message="Criou um grupo de permissão", execution_start=log_execution_start, summary="Criação de grupo de permissão", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_200_OK)
            await session.commit()
        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao criar um grupo de permissão", execution_start=log_execution_start, summary="Criação de grupo de permissão", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao criar o grupo")

        return {"detail": f"Grupo de permissão {data.name} criado com sucesso !"}

    async def get_groups(self, session: AsyncSession, filters: dict | None = None) -> dict:
        filters = filters or {}        

        # Consulto os grupos
        query = select(PermissionGroup)

        # Aplico os filtros
        query = apply_filters(
            query=query,
            model=PermissionGroup,
            query_params=filters,
            allowed_filters={
                "name": "name",
            },
        )
        query = query.order_by(asc(PermissionGroup.name))

        # Paginação
        page = filters.get('page', 1)
        page_size = filters.get('page_size', 20)
        result = await paginate_query(session=session, query=query, serializer=PermissionGroup.to_list, page=page, page_size=page_size)

        return result

    async def get_group(self, session: AsyncSession, uuid: str) -> dict:
        # Consulto o grupo
        query = select(PermissionGroup).where(PermissionGroup.uuid == uuid)
        result = await session.exec(query)
        group: PermissionGroup | None = result.one_or_none()

        if not group:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo não encontrado")

        return group.to_list()

    async def get_permission_group_select(self, session: AsyncSession) -> list[dict]:
        # Consulto os  grupos de permissões
        query = select(PermissionGroup).order_by(asc(PermissionGroup.name))
        result = await session.exec(query)
        permission_groups: list[PermissionGroup] = result.all()

        if not permission_groups:
            return []

        return [permission_group.to_select_options() for permission_group in permission_groups]

    async def update_group(self, session: AsyncSession, current_user: AuthenticatedUser, data: PermissionGroupUpdate, group_uuid: str) -> dict:
        log_execution_start = time.perf_counter()
        # Consulto o grupo
        query = select(PermissionGroup).where(PermissionGroup.uuid == group_uuid)
        result = await session.exec(query)
        group: PermissionGroup | None = result.one_or_none()

        if not group:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo não encontrado")

        # Removo valores que não estão sendo atualiado e vejo se sobrou algo
        update_data = data.model_dump(exclude_unset=True, exclude_none=True)
        if not update_data:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nenhum campo enviado para atualização")

        try:
            deactivate_group = False

            # Realizo o update
            for field, value in update_data.items():
                if field == 'active' and value == False:
                    deactivate_group = True
                setattr(group, field, value)
            session.add(group)

            # Se o grupo for desativado, desativo também todas as permissões atribuídas e ele
            if deactivate_group:
                await session.exec(update(Permission).where(Permission.group_uuid == group.uuid).values(active=False))
            await logger.create(message="Atualizou um grupo de permissão", execution_start=log_execution_start, summary="Atualização de grupo de permissão", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump(), "group_uuid": group_uuid}, status_code=status.HTTP_200_OK)
            await session.commit()
            return {"detail": f"Grupo de permissão {group.name} atualizado com sucesso !"}
        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao atualizar um grupo de permissão", execution_start=log_execution_start, summary="Atualização de grupo de permissão", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump(), "group_uuid": group_uuid}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao atualizar o grupo")


class PermissionService:
    async def create_permission(self, data: PermissionInput, session: AsyncSession, current_user: AuthenticatedUser) -> dict:
        log_execution_start = time.perf_counter()
        # Consulto se a permissão já existe
        query = await session.exec(select(Permission).where(Permission.normalized_name == data.normalized_name))
        permission: Optional[Permission] = query.one_or_none()
        if permission:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A permissão já existe")

        # Consulto se o grupo de permissão já existe
        query2 = await session.exec(select(PermissionGroup).where(PermissionGroup.uuid == data.group_uuid))
        permission_group: Optional[PermissionGroup] = query2.one_or_none()
        if not permission_group:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="O grupo da permissão não existe")

        if not permission_group.active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="O grupo da permissão está inativado")

        # Caso não exista, crio um novo
        ## Faço o insert
        try:
            new_permission = Permission(
                name=data.name,
                normalized_name=data.normalized_name,
                group_uuid=data.group_uuid,
            )
            session.add(new_permission)
            await session.flush()

            await session.commit()
            await logger.create(message="Criou uma permissão", execution_start=log_execution_start, summary="Criação de permissão", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_200_OK)

            return {"detail": f"Permissão {data.normalized_name} criada com sucesso !"}
        except Exception as e:
            session.rollback()
            await logger.create(message="Erro ao criar uma permissão", execution_start=log_execution_start, summary="Criação de permissão", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro na criação da permissão")

    async def get_permissions(self, session: AsyncSession, filters: dict | None = None) -> dict:
        filters = filters or {}

        # Consulto as permissões
        query = select(Permission)

        # Aplico os filtros
        query = apply_filters(
            query=query,
            model=Permission,
            query_params=filters,
            allowed_filters={
                "normalized_name": "normalized_name",
                "active": "active",
                "group_uuid": "group_uuid",
            },
            exact_match_fields={"active", "group_uuid"},
        )
        query = query.order_by(asc(Permission.group_uuid), asc(Permission.normalized_name))

        # Paginação
        page = filters.get('page', 1)
        page_size = filters.get('page_size', 20)
        result = await paginate_query(session=session, query=query, serializer=Permission.to_list, page=page, page_size=page_size)

        return result

    async def get_permission(self, session: AsyncSession, uuid: str) -> dict:
        # Consulto a permissão
        query = select(Permission).where(Permission.uuid == uuid)
        result = await session.exec(query)
        permission: Permission | None = result.one_or_none()

        if not permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permissão não encontrada")

        return permission.to_list()

    async def get_permission_select(self, session: AsyncSession, uuid: str) -> list[dict]:
        # Consulto as permissões
        query = select(Permission).where(Permission.active == True, Permission.group_uuid == uuid).order_by(asc(Permission.name))
        result = await session.exec(query)
        permissions: list[Permission] = result.all()

        if not permissions:
            return []

        return [permission.to_select_options() for permission in permissions]

    async def update_permission(self, session: AsyncSession, data: PermissionUpdate, current_user: AuthenticatedUser, permission_uuid: str) -> dict:
        log_execution_start = time.perf_counter()
        # Consulto a permissão
        query = select(Permission).where(Permission.uuid == permission_uuid)
        result = await session.exec(query)
        permission: Permission | None = result.one_or_none()

        if not permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permissão não encontrado")

        # Removo valores que não estão sendo atualiado e vejo se sobrou algo
        update_data = data.model_dump(exclude_unset=True, exclude_none=True)
        if not update_data:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nenhum campo enviado para atualização")

        try:
            # Realizo o update
            for field, value in update_data.items():
                setattr(permission, field, value)
            session.add(permission)

            await session.commit()
            await logger.create(message="Atualizou uma permissão", execution_start=log_execution_start, summary="Atualização de permissão", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_200_OK)
            return {"detail": f"Permissão {permission.normalized_name} atualizada com sucesso !"}
        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao atualizar uma permissão", execution_start=log_execution_start, summary="Atualização de permissão", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao atualizar a permissão")


class UserPermissionService:
    async def get_user_permissions(self, session: AsyncSession, user_uuid: str) -> dict:
        # Consulto a permissão
        query = select(UserPermission).where(UserPermission.user_uuid == user_uuid)
        result = await session.exec(query)
        user_permissions: list[UserPermission] = result.all()

        permissions_list = []

        if not user_permissions:
            return permissions_list

        query = (select(Permission).join(UserPermission, Permission.uuid == UserPermission.permission_uuid).where(UserPermission.user_uuid == user_uuid))
        result = await session.exec(query)
        permissions = result.all()

        permissions_list = [{"value": perm.uuid, "label": perm.normalized_name} for perm in permissions]

        return permissions_list

    async def update_user_permission(self, session: AsyncSession, data: UserPermissionInput, current_user: AuthenticatedUser, user_uuid: str) -> dict:
        log_execution_start = time.perf_counter()
        # Consulto a permissão
        query = select(Permission).where(Permission.uuid == data.permission_uuid)
        result = await session.exec(query)
        permission: Permission | None = result.one_or_none()

        if not permission:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permissão não encontrado")

        # Consulto a permissão do usuário
        query2 = select(UserPermission).where(UserPermission.user_uuid == user_uuid, UserPermission.permission_uuid == data.permission_uuid)
        result2 = await session.exec(query2)
        user_permission: UserPermission | None = result2.one_or_none()

        try:
            # Caso exista, eu removo a permissão. Senão adiciono
            if user_permission:
                await session.delete(user_permission)
                await logger.create(message="Removeu uma permissão de um usuário", execution_start=log_execution_start, summary="Atualização de permissão de usuário", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_200_OK)
            else:
                new_user_permission = UserPermission(
                    user_uuid=user_uuid,
                    permission_uuid=data.permission_uuid,
                )
                session.add(new_user_permission)
                await logger.create(message="Adicionou uma permissão a um usuário", execution_start=log_execution_start, summary="Atualização de permissão de usuário", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_200_OK)

            await session.commit()
            complement_text = "removida do" if user_permission else "adicionada ao"
            return {"detail": f"Permissão {permission.normalized_name} {complement_text} usuário com sucesso !"}
        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao atualizar uma permissão de um usuário", execution_start=log_execution_start, summary="Atualização de permissão de usuário", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao atualizar a permissão do usuário")


class UserService:
    @staticmethod
    def generate_valid_password():
        from app.features.user.schemas import PASSWORD_SPECIAL_CHARS, UserValidation
        while True:
            # Garante pelo menos um de cada tipo necessário
            lower = random.choice(string.ascii_lowercase)
            upper = random.choice(string.ascii_uppercase)
            digit = random.choice(string.digits)
            symbol = random.choice(PASSWORD_SPECIAL_CHARS)

            # Preenche o restante da senha (8 a 20 caracteres)
            remaining_length = random.randint(4, 16)  # total final 8-20
            all_chars = string.ascii_letters + string.digits + PASSWORD_SPECIAL_CHARS
            remaining = ''.join(random.choices(all_chars, k=remaining_length))

            # Junta tudo e embaralha
            password_list = list(lower + upper + digit + symbol + remaining)
            random.shuffle(password_list)
            password = ''.join(password_list)

            # Valida a senha
            try:
                UserValidation.validate_password(password)
                return password
            except Exception:
                continue

    async def create_user(self, data: UserInput, session: AsyncSession, current_user: AuthenticatedUser) -> dict:
        log_execution_start = time.perf_counter()
        aws_email = WorkMailService()
        # Consulto se o usuário existe
        query = await session.exec(select(Users).where(Users.email == data.email))
        user: Optional[Users] = query.one_or_none()
        if user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="O usuário já existe")

        try:
            # Gera senha
            raw_password = self.generate_valid_password()

            # Caso não exista, crio um novo
            ## Faço o insert
            new_user = Users(
                first_name=data.first_name,
                last_name=data.last_name,
                full_name=f'{data.first_name} {data.last_name}',
                email=data.email,
                password=hash_password(raw_password),
                profile_picture=settings.DEFAULT_PROFILE_PICTURE,
            )
            session.add(new_user)
            await session.flush()

        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao criar um usuário", execution_start=log_execution_start, summary="Criação de usuário", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao criar o usuário")

        try:
            # Faço o envio do login para o e-mail caso tenha dado tudo certo.
            email_subject = "Acesso ao Site"

            email_body = f"""
            <html>
            <body>
                <p>Olá {new_user.full_name},</p>
                <p>Você recebeu acesso ao Site.</p>
                <p>Para acessar, clique no link abaixo:</p>
                <p><a href="">Acessar Portal</a></p>
                <p>Sua senha de acesso é <b>{raw_password}</b></p>
                <p>Para utilizar a plataforma, você precisará alterar a senha de acesso no primeiro login e aceitar os termos de condições.</p>
                </br>
                <p>Atenciosamente, Equipe ...</p>
            </body>
            </html>
            """

            email_data= AwsCreateEmail(
                to_addresses=[data.email]
            )

            send_email = aws_email.send_email(email_subject, email_body, email_data)

            if send_email['code'] != 201:
                raise

            await session.commit()
            await logger.create(message="Criou um usuário", execution_start=log_execution_start, summary="Criação de usuário", user_uuid=current_user.uuid, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_201_CREATED)
            return {"detail": f"Usuário {new_user.full_name} criado com sucesso !"}
        except Exception as e:
            await session.rollback()
            await logger.create(message="Erro ao enviar o e-mail de criação de usuário", execution_start=log_execution_start, summary="Criação de usuário", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump()}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao enviar o e-mail de criação de usuário")

    async def get_users(self, session: AsyncSession, filters: dict | None = None) -> dict:
        filters = filters or {}

        # Consulto os usuários
        query = select(Users)

        # Aplico os filtros
        query = apply_filters(
            query=query,
            model=Users,
            query_params=filters,
            allowed_filters={
                "full_name": "full_name",
                "master": "master",
                "admin": "admin",
                "active": "active",
                "online": "online",
            },
            exact_match_fields={"master", "admin", "active", "online"},
        )
        query = query.order_by(asc(Users.admin), asc(Users.full_name))

        # Paginação
        page = filters.get('page', 1)
        page_size = filters.get('page_size', 20)

        async def user_serializer(user: Users):
            return await user.to_list(session)

        result = await paginate_query(session=session, query=query, serializer=user_serializer, page=page, page_size=page_size)

        return result

    async def get_user(self, session: AsyncSession, uuid: str) -> dict:
        # Consulto o usuário
        query = select(Users).where(Users.uuid == uuid)
        result = await session.exec(query)
        user: Users | None = result.one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

        return await user.to_list(session)

    async def get_me(self, session: AsyncSession, current_user: AuthenticatedUser) -> dict:
        # Consulto o usuário
        query = select(Users).where(Users.uuid == current_user.uuid)
        result = await session.exec(query)
        user: Users | None = result.one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

        return await user.to_list(session)

    async def update_user(self, session: AsyncSession, data: UserUpdate, current_user: AuthenticatedUser, image: UploadFile | None, user_uuid: str) -> dict:
        log_execution_start = time.perf_counter()
        s3_service = S3Service()
        aws_link = None
        # Consulto o usuário
        query = select(Users).where(Users.uuid == user_uuid)
        result = await session.exec(query)
        user: Users | None = result.one_or_none()

        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")

        # Removo valores que não estão sendo atualiado e vejo se sobrou algo
        update_data = data.model_dump(exclude_unset=True, exclude_none=True)
        if not update_data and not image:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nenhum campo enviado para atualização")

        ## Faço o upload da imagem
        if image:
            filename = f'{user.uuid}_{str(uuid.uuid4())[:4].upper()}'
            file_extension = os.path.splitext(image.filename)[1].lower()
            if image.content_type not in {'image/png', 'image/jpeg', 'image/gif'}:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Extensão de arquivo não suportada: {file_extension}. Use apenas JPG, JPEG, GIF ou PNG.")

            try:
                aws_link = await s3_service.upload_file('orbit-sync', 'users/user/images', filename, image, file_extension=file_extension, session=session)
            except Exception as e:
                await session.rollback()
                await logger.create(message="Erro ao atualizar um usuário", execution_start=log_execution_start, summary="Atualização de usuário", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump(exclude={"password"})}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
                raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao realizar upload da imagem")

        # Realizo o update
        try:
            for field, value in update_data.items():
                if field == "password":
                    value = hash_password(value)
                setattr(user, field, value)

            if "first_name" in update_data or "last_name" in update_data:
                user.full_name = f"{user.first_name} {user.last_name}"

            if aws_link:
                user.profile_picture = aws_link

            session.add(user)

            await session.commit()

            return {"detail": f"Usuário {user.full_name} atualizada com sucesso !"}
        except Exception:
            await session.rollback()
            await logger.create(message="Erro ao atualizar um usuário", execution_start=log_execution_start, summary="Atualização de usuário", user_uuid=current_user.uuid, error=e, stacklevel=3, extra={"input_data": data.model_dump(exclude={"password"})}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

            if aws_link:
                s3_service.delete_file(aws_link)

            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao atualizar o usuário")
