from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,        # Постоянно открытых соединений
    max_overflow=30,     # Максимум временных соединений на пике (итого 50 из 100 возможных в Postgres)
    pool_timeout=15,      # Ждем свободный слот в очереди до 15 секунд
    connect_args={"ssl": "require"}
)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
