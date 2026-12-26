"""Remembers visitors' own data for a short time, behind a secret key.

Uploaded files and connected databases both use it, so the rules for keys, limits
and deleting exist only once.
"""

import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock


class DataMissingError(Exception):
    """There is nothing with this key, or it was already deleted."""


class DataLimitError(Exception):
    """There is no room for more. The message is safe to show to the user."""


@dataclass
class _Entry[T]:
    item: T
    visitor: str
    created_at: float
    used_at: float


class TemporaryStore[T]:
    def __init__(
        self,
        *,
        close: Callable[[T], None],  # Called for everything that is removed.
        max_items: int,
        max_per_visitor: int,
        max_idle_seconds: float,
        max_age_seconds: float,
        key_prefix: str = "",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._close = close
        self._max_items = max_items
        self._max_per_visitor = max_per_visitor
        self._max_idle_seconds = max_idle_seconds
        self._max_age_seconds = max_age_seconds
        self._key_prefix = key_prefix
        self._clock = clock
        self._entries: dict[str, _Entry[T]] = {}
        self._lock = Lock()  # Requests run in parallel threads.

    def __len__(self) -> int:
        return len(self._entries)

    def check_space(self, visitor: str) -> None:
        self.remove_expired()
        with self._lock:
            self._check_space(visitor)

    def add(self, item: T, visitor: str) -> str:
        """Store the item and return the secret key that opens it."""
        key = self._key_prefix + secrets.token_urlsafe(32)
        now = self._clock()
        with self._lock:
            self._check_space(visitor)
            self._entries[_hash(key)] = _Entry(item, visitor, created_at=now, used_at=now)
        return key

    def get(self, key: str) -> T:
        self.remove_expired()
        with self._lock:
            entry = self._entries.get(_hash(key))
            if entry is None:
                raise DataMissingError
            entry.used_at = self._clock()
            return entry.item

    def delete(self, key: str) -> None:
        with self._lock:
            entry = self._entries.pop(_hash(key), None)
        if entry is not None:
            self._close(entry.item)

    def remove_expired(self) -> None:
        now = self._clock()
        with self._lock:
            expired = [
                name for name, entry in self._entries.items()
                if now - entry.used_at > self._max_idle_seconds
                or now - entry.created_at > self._max_age_seconds
            ]
            removed = [self._entries.pop(name) for name in expired]
        for entry in removed:
            self._close(entry.item)

    def _check_space(self, visitor: str) -> None:
        own = sum(entry.visitor == visitor for entry in self._entries.values())
        if own >= self._max_per_visitor:
            raise DataLimitError(
                f"You already use {own} of these. Remove one, or try again later."
            )
        if len(self._entries) >= self._max_items:
            raise DataLimitError("The free server is full right now. Please try again later.")


def _hash(key: str) -> str:
    """We only keep a fingerprint of the key, in the same way as with passwords."""
    return hashlib.sha256(key.encode()).hexdigest()
