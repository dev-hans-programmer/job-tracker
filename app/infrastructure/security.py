import asyncio
import hashlib
import hmac
import secrets
import time
from uuid import UUID

from app.domain.errors import AuthenticationError

TOKEN_TTL_SECONDS = 900
SALT_BYTES = 16
KEY_BYTES = 32


def derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=2**16,
        r=8,
        p=2,
        dklen=KEY_BYTES,
        maxmem=96 * 1024 * 1024,
    )


class ScryptPasswords:
    def __init__(self) -> None:
        self.slots = asyncio.BoundedSemaphore(2)

    async def _derive(self, password: str, salt: bytes) -> bytes:
        async with self.slots:
            work = asyncio.create_task(asyncio.to_thread(derive, password, salt))
            try:
                return await asyncio.shield(work)
            except asyncio.CancelledError:
                await work
                raise

    async def hash(self, password: str) -> str:
        salt = secrets.token_bytes(SALT_BYTES)
        key = await self._derive(password, salt)
        return f"scrypt-v1${salt.hex()}${key.hex()}"

    async def verify(self, password: str, encoded: str | None) -> bool:
        if encoded is None:
            await self._derive(password, bytes(SALT_BYTES))
            return False
        try:
            version, salt_hex, key_hex = encoded.split("$")
            salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(key_hex)
        except ValueError:
            return False
        if version != "scrypt-v1" or len(salt) != SALT_BYTES:
            return False
        if len(expected) != KEY_BYTES:
            return False
        return hmac.compare_digest(await self._derive(password, salt), expected)


class SignedTokens:
    def __init__(self, key: bytes) -> None:
        if len(key) != KEY_BYTES:
            raise ValueError("Token signing key must be 32 random bytes encoded as hex")
        self.key = key

    def _signature(self, claims: str) -> str:
        return hmac.digest(self.key, claims.encode(), "sha256").hex()

    def issue(self, user_id: UUID) -> str:
        expires = int(time.time()) + TOKEN_TTL_SECONDS
        claims = f"jt1.{user_id.hex}.{expires}"
        return f"{claims}.{self._signature(claims)}"

    def subject(self, token: str) -> UUID:
        if len(token) > 128 or not token.isascii():
            raise AuthenticationError()
        try:
            version, subject, expires, signature = token.split(".")
            if version != "jt1" or not hmac.compare_digest(
                signature, self._signature(f"{version}.{subject}.{expires}")
            ):
                raise AuthenticationError()
            if int(expires) <= time.time():
                raise AuthenticationError()
            return UUID(hex=subject)
        except ValueError:
            raise AuthenticationError() from None
