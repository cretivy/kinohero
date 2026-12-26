from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str = ""
    bot_username: str = "K1noHeroBot"
    webapp_url: str = "http://localhost:8000"
    gemini_api_key: str = ""
    database_url: str = "sqlite+aiosqlite:///./kino_bot.db"
    dev_mode: bool = False

    min_friends_to_unlock_duels: int = 4
    min_friends_for_inviter_duel: int = 2
    reveal_stars_price: int = 5
    reveal_invites_required: int = 5
    vip_free_telegram_ids: list[int] = [5021541734]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
