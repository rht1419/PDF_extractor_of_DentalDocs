import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from functools import lru_cache

load_dotenv()

client_id = os.getenv("GOOGLE_CLIENT_ID")
client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
google_sheet_id = os.getenv("GOOGLE_SHEET_ID")

class Settings(BaseSettings):
    APP_NAME: str = "PDF Automation Backend"
    GOOGLE_SHEETS_CREDENTIALS_FILE: str = "credential.json"
    GOOGLE_SHEET_ID: str | None = google_sheet_id
    ALLOWED_ORIGINS: list = ["*"]  # Restrict in production
    GOOGLE_CLIENT_ID: str | None = client_id
    GOOGLE_CLIENT_SECRET: str | None = client_secret

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings():
    return Settings()
