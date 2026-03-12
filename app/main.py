from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.core.auth import verify_token
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession
from app.schemas import AuthenticatedUser
from app.core.logger import logger
import time

from app.core.deps import get_current_user, get_session
from app.features.user.models import Users

# Importação de rotas
from app.features.auth import routes as auth_routes
from app.features.user import routes as user_routes

# Definição do app
app = FastAPI()

# Middleware para controlar sessão
@app.middleware("http")
async def token_middleware(request: Request, call_next):
    auth_header = request.headers.get("Authorization")

    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]

        try:
            # Verifico o Token
            payload = verify_token(token)

            # Pego os dados
            user_uuid = payload.get("sub", None)
            token_version = payload.get("token_version", None)

            if not user_uuid:
                return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Usuário não localizado"})

            async for session in get_session():
                # Pego os dados do usuário
                query = await session.exec(select(Users).where(Users.uuid == user_uuid))
                user: Users = query.one_or_none()

                if not user:
                    return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Usuário inválido"})

                active_session = await user.is_user_online(session)

                if (not user.active or token_version != user.token_version) or not active_session:
                    return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Usuário inválido, ou sessão expirada"})

                # Retorno os dados relevantes para a rota
                request.state.user = {
                    "uuid": user.uuid,
                    "email": user.email,
                    "master": user.master,
                    "admin": user.admin,
                    "online": active_session,
                }

        except Exception:
            return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": "Token inválido ou expirado"})

    return await call_next(request)

# Handler global de erro
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    log_execution_start = time.perf_counter()
    current_user = getattr(request.state, "user", None)

    route = getattr(request.scope.get("route"), "path", request.url.path)

    errors = []
    error_details = []

    input_data = None
    content_type = request.headers.get("content-type", "")

    TYPE_TRANSLATIONS = {
        "string_type": "Valor deve ser um texto válido",
        "bool_type": "Valor deve ser verdadeiro ou falso",
        "missing": "Campo(s) obrigatório(s) não foram preenchidos",
    }

    try:
        if "application/json" in content_type:
            input_data = await request.json()
        elif "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
            form = await request.form()
            input_data = {}

            for key, value in form.multi_items():
                # Se for UploadFile
                if hasattr(value, "filename"):
                    input_data[key] = {"filename": value.filename, "content_type": value.content_type}
                else:
                    input_data[key] = value
        else:
            # fallback bruto
            body = await request.body()
            input_data = body.decode(errors="ignore")

    except Exception:
        input_data = "Não foi possível capturar o body"

    # Tratamento dos erros
    for error in exc.errors():
        field_path = ".".join(str(loc) for loc in error["loc"][1:])
        translated_msg = TYPE_TRANSLATIONS.get(error["type"], error["msg"])
        errors.append(translated_msg)

        error_details.append({"field": field_path, "error_type": error["type"], "original_msg": error["msg"]})

    errors = list(dict.fromkeys(errors))

    await logger.create(message="Erro de validação na requisição", execution_start=log_execution_start, summary="Validação de request", user_uuid = current_user.get("uuid") if current_user else None, stacklevel=3, extra={"route": route, "method": request.method, "input_data": input_data, "errors": errors, "validation_errors": error_details, "content_type": content_type}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)

    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": errors[0] if len(errors) == 1 else errors})

# Inclusão das rotas
app.include_router(auth_routes.router)

@app.get("/health-check", tags=["Health Check"])
async def health_check():
    return {"message": "OK"}
