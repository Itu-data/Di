import base64
import os
import hmac
import hashlib
import time


def _normalise_secret(secret: str) -> bytes:
    padding = '=' * ((8 - len(secret) % 8) % 8)
    return base64.b32decode((secret + padding).upper())


def generate_secret() -> str:
    return base64.b32encode(os.urandom(16)).decode('utf-8').replace('=', '')


def totp_token(secret: str, interval: int = 30, digits: int = 6, for_time: int | None = None) -> str:
    if not secret:
        raise ValueError('Secret is required for TOTP generation')
    key = _normalise_secret(secret)
    timestamp = int((for_time or time.time()) // interval)
    msg = timestamp.to_bytes(8, 'big')
    h = hmac.new(key, msg, hashlib.sha1).digest()
    offset = h[-1] & 0x0F
    code = (int.from_bytes(h[offset:offset + 4], 'big') & 0x7fffffff) % (10 ** digits)
    return f'{code:0{digits}d}'


def verify_totp(secret: str, token: str, window: int = 1) -> bool:
    if not secret or not token:
        return False
    try:
        token_int = int(token)
    except ValueError:
        return False
    current_time = int(time.time())
    for offset in range(-window, window + 1):
        candidate = totp_token(secret, for_time=current_time + offset * 30)
        if int(candidate) == token_int:
            return True
    return False
