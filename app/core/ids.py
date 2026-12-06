"""Ids in the same style Prisma uses (cuid-like: 'c' + 24 lowercase base-36 characters).

Prisma creates ids in its client, not in the database, so rows we insert need their own.
"""

import secrets
import time

_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"


def _base36(n: int) -> str:
    out = ""
    while n:
        n, r = divmod(n, 36)
        out = _ALPHABET[r] + out
    return out or "0"


def new_id() -> str:
    # Time prefix keeps ids roughly sortable, the random tail keeps them unguessable.
    stamp = _base36(int(time.time() * 1000)).rjust(8, "0")[-8:]
    tail = "".join(secrets.choice(_ALPHABET) for _ in range(16))
    return f"c{stamp}{tail}"
