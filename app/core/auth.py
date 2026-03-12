from fastapi import HTTPException, status
from jose import JWTError, jwt
from passlib.context import CryptContext
import pendulum
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Crio o token de login
def create_access_token(data: dict) -> str:
    # Pego o token
    to_encode = data.copy()

    # Defino a expiração do token
    expire = pendulum.now("America/Sao_Paulo").add(minutes=(settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire.int_timestamp})

    # Encripto o token
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt, expire

# Verifico o token de login
def verify_token(token: str) -> str:
    # Tento decodificar o token
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido ou expirado")

# Crio o hash da senha
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

# Verifico a senha
def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)
