from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession
from urllib.parse import quote_plus

from app.core.config import settings

password = quote_plus(settings.DB_PASSWORD)
DATABASE_URL = f"mysql+aiomysql://{settings.DB_USER}:{password}@{settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}"

# Cria o engine async
engine = create_async_engine(
    DATABASE_URL,
    echo=False, # True apenas em debug
    pool_pre_ping=True, # Evita conexões mortas
)

async_session = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)
