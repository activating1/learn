import threading
from contextlib import contextmanager
from collections import defaultdict
from uuid import UUID


class LockManager:
    """
    Per-book lock manager to prevent race conditions during inventory operations.
    Uses sorted lock acquisition to prevent deadlocks when locking multiple books.
    """

    def __init__(self):
        self._locks: dict[UUID, threading.Lock] = defaultdict(threading.Lock)
        self._master_lock = threading.Lock()  # Protects _locks dict creation

    def _get_lock(self, book_id: UUID) -> threading.Lock:
        """Get or create a lock for a specific book."""
        with self._master_lock:
            if book_id not in self._locks:
                self._locks[book_id] = threading.Lock()
            return self._locks[book_id]

    def acquire(self, book_id: UUID) -> None:
        """Acquire lock for a single book."""
        self._get_lock(book_id).acquire()

    def release(self, book_id: UUID) -> None:
        """Release lock for a single book."""
        self._get_lock(book_id).release()

    def acquire_multiple(self, book_ids: list[UUID]) -> None:
        """Acquire locks for multiple books in sorted order to prevent deadlocks."""
        for book_id in sorted(book_ids, key=str):
            self.acquire(book_id)

    def release_multiple(self, book_ids: list[UUID]) -> None:
        """Release locks for multiple books."""
        for book_id in book_ids:
            self.release(book_id)


@contextmanager
def locked_books(lock_manager: LockManager, book_ids: list[UUID]):
    """
    Context manager for safely acquiring and releasing locks on multiple books.
    Ensures locks are always released even if an exception occurs.
    """
    sorted_ids = sorted(book_ids, key=str)
    lock_manager.acquire_multiple(sorted_ids)
    try:
        yield
    finally:
        lock_manager.release_multiple(sorted_ids)


