from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
import os

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"


@dataclass(frozen=True)
class Settings:
    database: Path
    origins: tuple[str, ...] = ("http://127.0.0.1:8000", "http://localhost:8000")
    production: bool = False
    session_seconds: int = 8 * 3600
    request_bytes: int = 32 * 1024

    def __post_init__(self):
        if not self.origins:
            raise ValueError("Configure pelo menos uma origem confiável.")
        for origin in self.origins:
            p = urlsplit(origin)
            if p.scheme not in ("http", "https") or not p.hostname or p.path or p.query or p.fragment or p.username:
                raise ValueError("Origem inválida: use scheme://host[:porta], sem barra final.")
            if self.production and p.scheme != "https":
                raise ValueError("O modo de produção exige origens HTTPS.")
        if self.database.resolve().is_relative_to(STATIC.resolve()):
            raise ValueError("O banco não pode ficar dentro do diretório público.")
        if self.session_seconds < 60 or self.request_bytes < 4096:
            raise ValueError("Configuração inválida.")

    @property
    def hosts(self):
        return tuple(dict.fromkeys(urlsplit(origin).hostname for origin in self.origins))

    @classmethod
    def from_env(cls):
        mode = os.getenv("SPEAKUP_ENV", "development")
        if mode not in ("development", "production"):
            raise ValueError("SPEAKUP_ENV deve ser development ou production.")
        production = mode == "production"
        raw = os.getenv("SPEAKUP_ORIGINS")
        if production and not raw:
            raise ValueError("Configure SPEAKUP_ORIGINS para iniciar em produção.")
        origins = tuple(o.strip() for o in raw.split(",") if o.strip()) if raw else cls.__dataclass_fields__["origins"].default
        return cls(Path(os.getenv("SPEAKUP_DB", str(ROOT / "data" / "speakup.sqlite3"))), origins, production)
