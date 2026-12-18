from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.user import User
from repositories.users import UserRepository

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived_key = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=64,
    )
    return "$".join(
        (
            "scrypt",
            str(_SCRYPT_N),
            str(_SCRYPT_R),
            str(_SCRYPT_P),
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(derived_key).decode("ascii"),
        )
    )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt_value, key_value = password_hash.split("$")
        if (
            algorithm != "scrypt"
            or int(n) != _SCRYPT_N
            or int(r) != _SCRYPT_R
            or int(p) != _SCRYPT_P
        ):
            return False
        salt = base64.b64decode(salt_value, validate=True)
        expected_key = base64.b64decode(key_value, validate=True)
        if len(salt) != 16 or len(expected_key) != 64:
            return False
        actual_key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected_key),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual_key, expected_key)


def register_user(session: Session, email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    if not _EMAIL_PATTERN.fullmatch(normalized_email):
        raise ValueError("Saisissez une adresse e-mail valide.")
    if len(normalized_email) > 254:
        raise ValueError("L’adresse e-mail est trop longue.")
    if len(password) < 12:
        raise ValueError("Le mot de passe doit contenir au moins 12 caractères.")
    if len(password) > 1024:
        raise ValueError("Le mot de passe est trop long.")
    repository = UserRepository(session)
    if repository.get_by_email(normalized_email):
        raise ValueError("Un compte existe déjà pour cette adresse e-mail.")
    try:
        return repository.create(normalized_email, hash_password(password))
    except IntegrityError as exc:
        session.rollback()
        raise ValueError("Un compte existe déjà pour cette adresse e-mail.") from exc


def authenticate(session: Session, email: str, password: str) -> User | None:
    user = UserRepository(session).get_by_email(email.strip().lower())
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user
