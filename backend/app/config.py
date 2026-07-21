from pathlib import Path
from shutil import which

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load configuration from environment variables or a .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    stockfish_path: str = "/opt/homebrew/bin/stockfish"
    stockfish_depth: int = 15
    cors_origins: str = "http://localhost:3000"
    database_path: str = "data/chess_coach.db"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    gemini_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def use_supabase_database(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_service_role_key.strip())

    @property
    def resolved_stockfish_path(self) -> str:
        configured = self.stockfish_path.strip()
        if configured and Path(configured).exists():
            return configured

        for candidate in (
            which("stockfish"),
            "/usr/games/stockfish",
            "/usr/bin/stockfish",
            "/usr/local/bin/stockfish",
            "/opt/homebrew/bin/stockfish",
        ):
            if candidate and Path(candidate).exists():
                return candidate

        return configured or "stockfish"


settings = Settings()
