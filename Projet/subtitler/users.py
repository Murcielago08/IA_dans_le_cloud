"""Comptes utilisateurs et sessions de connexion, stockés dans SQLite.

Les mots de passe sont hachés avec scrypt (bibliothèque standard) ; seule
l'empreinte SHA-256 des jetons de session est conservée, pour qu'une fuite
de la base ne permette pas de se connecter à la place d'un utilisateur.
"""

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
"""

# Colonnes ajoutées après la première version, créées au démarrage si absentes.
_ADDED_COLUMNS = {
    "disabled_at": "TEXT",
}

_SCRYPT = {"n": 2**14, "r": 8, "p": 1}
_USERNAME = re.compile(r"[A-Za-z0-9._-]{3,32}")
MIN_PASSWORD_LENGTH = 8


class UserError(ValueError):
    """Nom d'utilisateur ou mot de passe refusé."""


class AccountDisabled(UserError):
    """Bon mot de passe, mais compte désactivé par l'administrateur."""


@dataclass
class User:
    id: str
    username: str
    is_admin: bool
    created_at: datetime
    disabled_at: datetime | None = None

    @property
    def is_active(self) -> bool:
        return self.disabled_at is None


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    _, salt, expected = stored.split("$")
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    return hmac.compare_digest(digest.hex(), expected)


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise UserError(f"Mot de passe trop court ({MIN_PASSWORD_LENGTH} caractères minimum)")


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _row_to_user(row: sqlite3.Row) -> User:
    return User(
        id=row["id"],
        username=row["username"],
        is_admin=bool(row["is_admin"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        disabled_at=datetime.fromisoformat(row["disabled_at"]) if row["disabled_at"] else None,
    )


class UserStore:
    def __init__(self, db_path: Path, session_lifetime: timedelta = timedelta(days=7)):
        self.db_path = db_path
        self.session_lifetime = session_lifetime
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(_SCHEMA)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
            for name, definition in _ADDED_COLUMNS.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, username: str, password: str, is_admin: bool = False) -> User:
        username = username.strip()
        if not _USERNAME.fullmatch(username):
            raise UserError("Identifiant invalide : 3 à 32 caractères, lettres, chiffres, « . », « - » ou « _ »")
        check_password(password)
        user = User(id=uuid.uuid4().hex, username=username, is_admin=is_admin, created_at=_now())
        try:
            with self._connect() as db:
                db.execute(
                    "INSERT INTO users (id, username, password_hash, is_admin, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (user.id, user.username, hash_password(password), int(is_admin),
                     user.created_at.isoformat()),
                )
        except sqlite3.IntegrityError:
            raise UserError("Cet identifiant est déjà utilisé") from None
        return user

    def ensure_admin(self, username: str, password: str) -> None:
        """Crée le compte administrateur configuré s'il n'existe pas encore.

        S'il existe, il retrouve ses droits et est réactivé : le compte
        configuré permet toujours de reprendre la main sur l'administration.
        """
        with self._connect() as db:
            row = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            if row:
                db.execute("UPDATE users SET is_admin = 1, disabled_at = NULL WHERE id = ?", (row["id"],))
                return
        self.create(username, password, is_admin=True)

    def get(self, user_id: str) -> User | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_user(row) if row else None

    def all(self) -> list[User]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM users ORDER BY username COLLATE NOCASE").fetchall()
        return [_row_to_user(row) for row in rows]

    def usernames(self, user_ids: set[str]) -> dict[str, str]:
        """Identifiant de chaque utilisateur, pour afficher le propriétaire des jobs."""
        if not user_ids:
            return {}
        placeholders = ", ".join("?" * len(user_ids))
        with self._connect() as db:
            rows = db.execute(
                f"SELECT id, username FROM users WHERE id IN ({placeholders})", tuple(user_ids),
            ).fetchall()
        return {row["id"]: row["username"] for row in rows}

    def authenticate(self, username: str, password: str) -> User | None:
        """Utilisateur correspondant, ``None`` si le mot de passe est faux.

        Lève :class:`AccountDisabled` si le compte est désactivé.
        """
        with self._connect() as db:
            row = db.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
        if row is None or not verify_password(password, row["password_hash"]):
            return None
        user = _row_to_user(row)
        if not user.is_active:
            raise AccountDisabled("Ce compte est désactivé : contactez l'administrateur")
        return user

    def check_current_password(self, user_id: str, password: str) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        return row is not None and verify_password(password, row["password_hash"])

    def set_password(self, user_id: str, password: str, keep_token: str | None = None) -> None:
        """Change le mot de passe et ferme les sessions ouvertes, sauf ``keep_token``."""
        check_password(password)
        with self._connect() as db:
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))
            db.execute(
                "DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                (user_id, _hash_token(keep_token) if keep_token else ""),
            )

    def set_admin(self, user_id: str, is_admin: bool) -> None:
        with self._connect() as db:
            db.execute("UPDATE users SET is_admin = ? WHERE id = ?", (int(is_admin), user_id))

    def set_active(self, user_id: str, active: bool) -> None:
        """Désactive (déconnecte aussitôt) ou réactive un compte ; ses traitements sont conservés."""
        with self._connect() as db:
            db.execute(
                "UPDATE users SET disabled_at = ? WHERE id = ?",
                (None if active else _now().isoformat(), user_id),
            )
            if not active:
                db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    def open_session(self, user: User) -> str:
        token = secrets.token_urlsafe(32)
        with self._connect() as db:
            db.execute("DELETE FROM sessions WHERE expires_at < ?", (_now().isoformat(),))
            db.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (_hash_token(token), user.id, (_now() + self.session_lifetime).isoformat()),
            )
        return token

    def user_for_token(self, token: str) -> User | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id"
                " WHERE token_hash = ? AND expires_at > ? AND users.disabled_at IS NULL",
                (_hash_token(token), _now().isoformat()),
            ).fetchone()
        return _row_to_user(row) if row else None

    def close_session(self, token: str) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))


class LoginThrottle:
    """Bloque temporairement la connexion après trop d'échecs.

    Le compteur porte sur le couple (adresse IP, identifiant) : un attaquant
    ne peut pas essayer des mots de passe en boucle, sans pouvoir non plus
    bloquer le compte d'un autre depuis sa propre adresse. Gardé en mémoire :
    il repart de zéro au redémarrage du serveur.
    """

    def __init__(self, max_failures: int = 5, window: timedelta = timedelta(minutes=15)):
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[tuple[str, str], list[datetime]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(address: str, username: str) -> tuple[str, str]:
        return address, username.strip().lower()

    def _recent(self, key: tuple[str, str], now: datetime) -> list[datetime]:
        failures = [moment for moment in self._failures.get(key, []) if now - moment < self.window]
        if failures:
            self._failures[key] = failures
        else:
            self._failures.pop(key, None)
        return failures

    def retry_after(self, address: str, username: str) -> int:
        """Secondes à attendre avant un nouvel essai, 0 si la connexion est permise."""
        now = _now()
        with self._lock:
            failures = self._recent(self._key(address, username), now)
        if len(failures) < self.max_failures:
            return 0
        return max(1, int((failures[0] + self.window - now).total_seconds()) + 1)

    def failed(self, address: str, username: str) -> None:
        key = self._key(address, username)
        now = _now()
        with self._lock:
            self._failures[key] = [*self._recent(key, now), now]

    def succeeded(self, address: str, username: str) -> None:
        with self._lock:
            self._failures.pop(self._key(address, username), None)
