"""Configuration de l'application, lue depuis les variables d'environnement."""

import os
from dataclasses import dataclass
from pathlib import Path


def load_env_file(path: Path) -> None:
    """Charge un fichier ``.env`` (lignes ``NOM=valeur``) dans l'environnement.

    Une variable déjà définie dans le terminal garde sa valeur : le fichier
    ne fait que compléter. Sans fichier, rien ne change (cas de Docker, où
    Compose transmet lui-même le ``.env``).
    """
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = (part.strip() for part in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(name, value)


@dataclass(frozen=True)
class Settings:
    """Paramètres de l'application.

    Chaque champ peut être surchargé par une variable d'environnement
    préfixée par ``SUBTITLER_`` (ex : ``SUBTITLER_DATA_DIR``).
    """

    data_dir: Path = Path("data")
    default_model: str = "whisper-medium.en"
    default_language: str = "en"
    device: str = "cuda:0"
    workers: int = 2
    max_upload_mb: int = 500
    max_jobs_per_user: int = 5
    retention_days: int = 183  # 6 mois
    enable_speakers: bool = False
    diarization_model: str = "pyannote/speaker-diarization-3.1"
    hf_token: str | None = None
    admin_username: str | None = None
    admin_password: str | None = None
    allow_signup: bool = True
    session_days: int = 7
    login_max_attempts: int = 5  # échecs de connexion tolérés avant blocage temporaire
    login_lockout_minutes: int = 15
    secure_cookies: bool = False  # True derrière HTTPS : le cookie de session n'est jamais envoyé en clair

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "subtitler.db"

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        return cls(
            data_dir=Path(env.get("SUBTITLER_DATA_DIR", cls.data_dir)),
            default_model=env.get("SUBTITLER_DEFAULT_MODEL", cls.default_model),
            default_language=env.get("SUBTITLER_DEFAULT_LANGUAGE", cls.default_language),
            device=env.get("SUBTITLER_DEVICE", cls.device),
            workers=int(env.get("SUBTITLER_WORKERS", cls.workers)),
            max_upload_mb=int(env.get("SUBTITLER_MAX_UPLOAD_MB", cls.max_upload_mb)),
            max_jobs_per_user=int(env.get("SUBTITLER_MAX_JOBS_PER_USER", cls.max_jobs_per_user)),
            retention_days=int(env.get("SUBTITLER_RETENTION_DAYS", cls.retention_days)),
            enable_speakers=env.get("SUBTITLER_ENABLE_SPEAKERS", "").lower() in ("1", "true", "yes"),
            diarization_model=env.get("SUBTITLER_DIARIZATION_MODEL", cls.diarization_model),
            hf_token=env.get("SUBTITLER_HF_TOKEN", cls.hf_token),
            admin_username=env.get("SUBTITLER_ADMIN_USERNAME", cls.admin_username),
            admin_password=env.get("SUBTITLER_ADMIN_PASSWORD", cls.admin_password),
            allow_signup=env.get("SUBTITLER_ALLOW_SIGNUP", "true").lower() in ("1", "true", "yes"),
            session_days=int(env.get("SUBTITLER_SESSION_DAYS", cls.session_days)),
            login_max_attempts=int(env.get("SUBTITLER_LOGIN_MAX_ATTEMPTS", cls.login_max_attempts)),
            login_lockout_minutes=int(env.get("SUBTITLER_LOGIN_LOCKOUT_MINUTES", cls.login_lockout_minutes)),
            secure_cookies=env.get("SUBTITLER_SECURE_COOKIES", "").lower() in ("1", "true", "yes"),
        )
