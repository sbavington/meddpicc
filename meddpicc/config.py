# path: meddpicc/config.py
from __future__ import annotations
import os
from dataclasses import dataclass

def _bool(env: str, default: bool = False) -> bool:
    v = os.getenv(env)
    return default if v is None else v.lower() in {"1", "true", "yes", "on"}

@dataclass
class Config:
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret")
    SQLALCHEMY_DATABASE_URI: str | None = os.getenv("SQLALCHEMY_DATABASE_URI")
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    TESTING: bool = _bool("TESTING", False)
