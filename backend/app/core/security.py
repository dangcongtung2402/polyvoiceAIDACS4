import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid


PASSWORD_ITERATIONS = 600_000


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${_b64encode(salt)}${_b64encode(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            _b64decode(salt),
            int(iterations),
        )
        return hmac.compare_digest(_b64encode(digest), expected)
    except (ValueError, TypeError):
        return False


def _create_token(
    user_id: uuid.UUID,
    secret_key: str,
    expires_seconds: int,
    scope: str,
) -> str:
    header = _b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64encode(
        json.dumps(
            {
                "sub": str(user_id),
                "exp": int(time.time()) + expires_seconds,
                "scope": scope,
            },
            separators=(",", ":"),
        ).encode()
    )
    signature = _b64encode(
        hmac.new(secret_key.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    )
    return f"{header}.{payload}.{signature}"


def create_access_token(user_id: uuid.UUID, secret_key: str, expires_seconds: int) -> str:
    return _create_token(user_id, secret_key, expires_seconds, "access")


def create_network_ticket(user_id: uuid.UUID, secret_key: str, expires_seconds: int) -> str:
    return _create_token(user_id, secret_key, expires_seconds, "network")


def _decode_token(token: str, secret_key: str, expected_scope: str) -> uuid.UUID:
    try:
        header, payload, signature = token.split(".")
        header_value = json.loads(_b64decode(header))
        if header_value != {"alg": "HS256", "typ": "JWT"}:
            raise ValueError("Invalid header")
        expected = _b64encode(
            hmac.new(
                secret_key.encode(), f"{header}.{payload}".encode(), hashlib.sha256
            ).digest()
        )
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")
        claims = json.loads(_b64decode(payload))
        if int(claims["exp"]) <= int(time.time()):
            raise ValueError("Expired token")
        if claims.get("scope", "access") != expected_scope:
            raise ValueError("Invalid token scope")
        return uuid.UUID(claims["sub"])
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid or expired access token") from error


def decode_access_token(token: str, secret_key: str) -> uuid.UUID:
    return _decode_token(token, secret_key, "access")


def decode_network_ticket(token: str, secret_key: str) -> uuid.UUID:
    return _decode_token(token, secret_key, "network")
