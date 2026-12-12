from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    BOT_TOKEN: str
    CHANNEL_ID: int          # ID закрытого канала (начинается с -100...)
    ADMIN_IDS: list[int]            # Telegram ID владельца
    SUB_PRICE_XTR: int = 45  # Цена подписки в звездах

    DB_HOST: str
    DB_PORT: int
    DB_USER: str
    DB_PASSWORD: str
    DB_NAME: str
    SUPPORT_CONTACT: str = '@Vermishe'
    SUPPORT_CONTACT_2: str = '@DetektivKot'

    @property
    def database_url(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
