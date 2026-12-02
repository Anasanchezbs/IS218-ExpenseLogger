"""Password hashing and session tokens, using only the Python standard library.

Decision (Review 2): the plan named Argon2 via pwdlib, but packages could not be
installed in the build environment. OWASP's Password Storage Cheat Sheet lists
scrypt as an acceptable option when Argon2id is not available, and Python's
hashlib includes scrypt. Plain passwords are never stored.
"""
import hashlib
import hmac
import secrets

# scrypt cost settings: N=2**14 (CPU/memory cost), r=8, p=1, as in the Python docs example.
_N, _R, _P, _DKLEN = 2**14, 8, 1, 32


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=_DKLEN)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt_hex),
            n=int(n), r=int(r), p=int(p), dklen=len(bytes.fromhex(digest_hex)),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    """Only a hash of the session token is stored, so a copied database can't be used to log in."""
    return hashlib.sha256(token.encode()).hexdigest()
