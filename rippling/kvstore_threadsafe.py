"""
Thread-Safe KV Store with Nested Transaction Support

Key Concepts:
1. Thread-Local Transactions - Each thread has its own transaction stack
2. Read-Write Lock - Concurrent reads, exclusive writes to global store
3. Lock per commit/rollback - Atomic operations on global store

═══════════════════════════════════════════════════════════════════════════════
APPROACHES TO THREAD SAFETY:
═══════════════════════════════════════════════════════════════════════════════

┌─────────────────────────────────────────────────────────────────────────────┐
│ Approach 1: SIMPLE LOCK (Mutex)                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│ Pros: Simple to implement                                                   │
│ Cons: No concurrency - all operations are serialized                        │
│ Use: Low contention scenarios                                               │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ Approach 2: READ-WRITE LOCK (RWLock)                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│ Pros: Multiple concurrent readers, exclusive writer                         │
│ Cons: Slightly more complex                                                 │
│ Use: Read-heavy workloads                                                   │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ Approach 3: THREAD-LOCAL TRANSACTIONS + LOCK ON COMMIT                      │
├─────────────────────────────────────────────────────────────────────────────┤
│ Pros: Transactions are isolated per thread, only lock on commit             │
│ Cons: Conflicts possible at commit time                                     │
│ Use: Transaction-heavy workloads (what we implement here)                   │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ Approach 4: MVCC (Multi-Version Concurrency Control)                        │
├─────────────────────────────────────────────────────────────────────────────┤
│ Pros: Readers never block writers, high concurrency                         │
│ Cons: Complex, memory overhead for versions                                 │
│ Use: High-concurrency databases (PostgreSQL, MySQL InnoDB)                  │
└─────────────────────────────────────────────────────────────────────────────┘

═══════════════════════════════════════════════════════════════════════════════
"""
from sortedcontainers import SortedList
import threading
from typing import Any
from contextlib import contextmanager


# ═══════════════════════════════════════════════════════════════════
# TOMBSTONE SENTINEL
# ═══════════════════════════════════════════════════════════════════
class ReadWriteLock:
    def __init__(self):
        self._lock = threading.Lock()
        self.read_lock = threading.Condition(self._lock)
        self.write_lock = threading.Condition(self._lock)

        self.read_threads = 0
        self.write_threads = 0

    def acquire_read(self):
        with self.read_lock:
            while self.write_threads:
                self.read_lock.wait()

            self.read_threads += 1

    def release_read(self):
        with self.read_lock:
            self.read_threads -= 1

            if not self.read_threads:
                self.write_lock.notify_all()

    def acquire_write(self):
        with self.write_lock:
            while self.read_threads or self.write_threads:
                self.write_lock.wait()
            self.write_threads += 1

    def release_write(self):
        with self.write_lock:
            self.write_threads -= 1

            self.write_lock.notify_all()
            self.read_lock.notify_all()






class _Tombstone:
    """Singleton sentinel to mark deleted keys."""
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __repr__(self):
        return "<DELETED>"


DELETED = _Tombstone()


# ═══════════════════════════════════════════════════════════════════
# READ-WRITE LOCK
# ═══════════════════════════════════════════════════════════════════

class ReadWriteLock:
    """
    A lock that allows multiple readers OR a single writer.
    - Multiple threads can hold the read lock simultaneously
    - Only one thread can hold the write lock (exclusive)
    - Writers block readers and vice versa
    """
    
    def __init__(self):
        self._read_ready = threading.Condition(threading.Lock())
        self._readers = 0
        self._writers_waiting = 0
        self._writer_active = False
    
    def acquire_read(self):
        """Acquire the read lock (shared)."""
        with self._read_ready:
            # Wait if a writer is active or waiting (writer priority)
            while self._writer_active or self._writers_waiting > 0:
                self._read_ready.wait()
            self._readers += 1
    
    def release_read(self):
        """Release the read lock."""
        with self._read_ready:
            self._readers -= 1
            if self._readers == 0:
                self._read_ready.notify_all()
    
    def acquire_write(self):
        """Acquire the write lock (exclusive)."""
        with self._read_ready:
            self._writers_waiting += 1
            while self._readers > 0 or self._writer_active:
                self._read_ready.wait()
            self._writers_waiting -= 1
            self._writer_active = True
    
    def release_write(self):
        """Release the write lock."""
        with self._read_ready:
            self._writer_active = False
            self._read_ready.notify_all()
    
    @contextmanager
    def read_lock(self):
        """Context manager for read lock."""
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()
    
    @contextmanager
    def write_lock(self):
        """Context manager for write lock."""
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()


# ═══════════════════════════════════════════════════════════════════
# THREAD-SAFE KV STORE
# ═══════════════════════════════════════════════════════════════════

class ThreadSafeKVStore:
    """
    Thread-safe KV Store with nested transaction support.
    
    Thread Safety Strategy:
    1. Each thread has its own transaction stack (thread-local)
    2. Global store protected by read-write lock
    3. Reads during transaction don't need lock (reading own stack first)
    4. Commit/Rollback acquire write lock when touching global store
    """
    
    def __init__(self):
        self._store: dict[str, Any] = {}
        self._lock = ReadWriteLock()
        
        # Thread-local storage for transaction stacks
        # Each thread gets its own independent transaction stack
        self._local = threading.local()
    
    def _get_transaction_stack(self) -> list[dict[str, Any]]:
        """Get the transaction stack for the current thread."""
        if not hasattr(self._local, 'transaction_stack'):
            self._local.transaction_stack = []
        return self._local.transaction_stack
    
    def set(self, key: str, val: Any) -> None:
        """Set a key to a value."""
        stack = self._get_transaction_stack()
        
        if stack:
            # In a transaction - write to thread-local stack (no lock needed)
            stack[-1][key] = val
        else:
            # No transaction - write directly to global store (need write lock)
            with self._lock.write_lock():
                self._store[key] = val
    
    def get(self, key: str) -> Any:
        """Get a key's value."""
        stack = self._get_transaction_stack()
        
        # First check thread-local transaction stack (no lock needed)
        for trx in reversed(stack):
            if key in trx:
                value = trx[key]
                return None if value is DELETED else value
        
        # Fall back to global store (need read lock)
        with self._lock.read_lock():
            return self._store.get(key)
    
    def delete(self, key: str) -> None:
        """Delete a key."""
        stack = self._get_transaction_stack()
        
        if stack:
            # In a transaction - mark as deleted in thread-local stack
            stack[-1][key] = DELETED
        else:
            # No transaction - delete from global store
            with self._lock.write_lock():
                self._store.pop(key, None)
    
    def begin(self) -> None:
        """Start a new transaction for the current thread."""
        stack = self._get_transaction_stack()
        stack.append({})
    
    def rollback(self) -> None:
        """Rollback the current transaction for this thread."""
        stack = self._get_transaction_stack()
        if not stack:
            raise RuntimeError("No transaction to be rolled back.")
        stack.pop()
    
    def commit(self) -> None:
        """Commit the current transaction for this thread."""
        stack = self._get_transaction_stack()
        if not stack:
            raise RuntimeError("Commit not allowed")
        
        last_transaction_data = stack.pop()
        
        if stack:
            # Nested: merge into parent transaction (no lock needed)
            stack[-1].update(last_transaction_data)
        else:
            # Outermost: apply to global store (need write lock)
            with self._lock.write_lock():
                for key, value in last_transaction_data.items():
                    if value is DELETED:
                        self._store.pop(key, None)
                    else:
                        self._store[key] = value
    
    def in_transaction(self) -> bool:
        """Check if current thread is in a transaction."""
        return len(self._get_transaction_stack()) > 0
    
    def transaction_depth(self) -> int:
        """Get current transaction nesting depth for this thread."""
        return len(self._get_transaction_stack())


# ═══════════════════════════════════════════════════════════════════
# ALTERNATIVE: SIMPLE LOCK VERSION (for comparison)
# ═══════════════════════════════════════════════════════════════════

class SimpleLockKVStore:
    """
    Simpler thread-safe version using a single lock.
    All operations are serialized - simple but less concurrent.
    """
    
    def __init__(self):
        self._store: dict[str, Any] = {}
        self._lock = threading.RLock()  # Reentrant lock
        self._local = threading.local()
    
    def _get_transaction_stack(self) -> list[dict[str, Any]]:
        if not hasattr(self._local, 'transaction_stack'):
            self._local.transaction_stack = []
        return self._local.transaction_stack
    
    def set(self, key: str, val: Any) -> None:
        with self._lock:
            stack = self._get_transaction_stack()
            if stack:
                stack[-1][key] = val
            else:
                self._store[key] = val
    
    def get(self, key: str) -> Any:
        with self._lock:
            stack = self._get_transaction_stack()
            for trx in reversed(stack):
                if key in trx:
                    value = trx[key]
                    return None if value is DELETED else value
            return self._store.get(key)
    
    def delete(self, key: str) -> None:
        with self._lock:
            stack = self._get_transaction_stack()
            if stack:
                stack[-1][key] = DELETED
            else:
                self._store.pop(key, None)
    
    def begin(self) -> None:
        with self._lock:
            self._get_transaction_stack().append({})
    
    def rollback(self) -> None:
        with self._lock:
            stack = self._get_transaction_stack()
            if not stack:
                raise RuntimeError("No transaction to be rolled back.")
            stack.pop()
    
    def commit(self) -> None:
        with self._lock:
            stack = self._get_transaction_stack()
            if not stack:
                raise RuntimeError("Commit not allowed")
            
            last_transaction_data = stack.pop()
            if stack:
                stack[-1].update(last_transaction_data)
            else:
                for key, value in last_transaction_data.items():
                    if value is DELETED:
                        self._store.pop(key, None)
                    else:
                        self._store[key] = value


# ═══════════════════════════════════════════════════════════════════
# TEST SUITE
# ═══════════════════════════════════════════════════════════════════

import time
import random


def test_thread_isolation():
    """Test that each thread has isolated transactions."""
    print("\n" + "=" * 60)
    print("Test: Thread Isolation")
    print("=" * 60)
    
    store = ThreadSafeKVStore()
    store.set("shared", "initial")
    
    results = {}
    errors = []
    
    def thread_work(thread_id):
        try:
            # Each thread starts a transaction
            store.begin()
            
            # Set thread-specific value
            store.set("shared", f"thread_{thread_id}")
            time.sleep(0.01)  # Simulate work
            
            # Each thread should see its own value
            value = store.get("shared")
            results[thread_id] = value
            
            # Rollback - don't affect global
            store.rollback()
        except Exception as e:
            errors.append((thread_id, str(e)))
    
    # Start multiple threads
    threads = []
    for i in range(5):
        t = threading.Thread(target=thread_work, args=(i,))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    # Verify each thread saw its own value
    for tid, value in results.items():
        expected = f"thread_{tid}"
        assert value == expected, f"Thread {tid} saw {value}, expected {expected}"
        print(f"  Thread {tid}: saw '{value}' ✓")
    
    # Global store should be unchanged
    assert store.get("shared") == "initial", "Global store was modified!"
    print(f"  Global store: '{store.get('shared')}' (unchanged) ✓")
    
    assert not errors, f"Errors occurred: {errors}"
    print("✓ Thread isolation test passed")


def test_concurrent_writes():
    """Test concurrent writes to different keys."""
    print("\n" + "=" * 60)
    print("Test: Concurrent Writes")
    print("=" * 60)
    
    store = ThreadSafeKVStore()
    num_threads = 10
    writes_per_thread = 100
    
    def writer(thread_id):
        for i in range(writes_per_thread):
            key = f"key_{thread_id}_{i}"
            store.set(key, f"value_{thread_id}_{i}")
    
    threads = [threading.Thread(target=writer, args=(i,)) for i in range(num_threads)]
    
    start = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.time() - start
    
    # Verify all writes succeeded
    total_keys = num_threads * writes_per_thread
    for tid in range(num_threads):
        for i in range(writes_per_thread):
            key = f"key_{tid}_{i}"
            expected = f"value_{tid}_{i}"
            assert store.get(key) == expected, f"Key {key} has wrong value"
    
    print(f"  {total_keys} writes completed in {elapsed:.3f}s")
    print(f"  Throughput: {total_keys/elapsed:.0f} writes/sec")
    print("✓ Concurrent writes test passed")


def test_concurrent_transactions():
    """Test concurrent transactions with commits and rollbacks."""
    print("\n" + "=" * 60)
    print("Test: Concurrent Transactions")
    print("=" * 60)
    
    store = ThreadSafeKVStore()
    store.set("counter", 0)
    
    successful_commits = [0]
    lock = threading.Lock()
    
    def increment_transaction(thread_id):
        store.begin()
        
        # Read current value
        current = store.get("counter") or 0
        
        # Simulate some work
        time.sleep(random.uniform(0.001, 0.01))
        
        # Set new value
        store.set(f"thread_{thread_id}_done", True)
        
        # 50% chance to commit, 50% to rollback
        if random.random() > 0.5:
            store.commit()
            with lock:
                successful_commits[0] += 1
        else:
            store.rollback()
    
    threads = [threading.Thread(target=increment_transaction, args=(i,)) for i in range(20)]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    # Count how many thread markers were committed
    committed_count = sum(1 for i in range(20) if store.get(f"thread_{i}_done"))
    
    print(f"  20 transactions executed")
    print(f"  Commits: {successful_commits[0]}, Rollbacks: {20 - successful_commits[0]}")
    print(f"  Committed markers in store: {committed_count}")
    assert committed_count == successful_commits[0], "Mismatch in commit count"
    print("✓ Concurrent transactions test passed")


def test_nested_transactions_threaded():
    """Test nested transactions in concurrent threads."""
    print("\n" + "=" * 60)
    print("Test: Nested Transactions (Threaded)")
    print("=" * 60)
    
    store = ThreadSafeKVStore()
    store.set("base", "original")
    
    results = {}
    
    def nested_transaction_work(thread_id):
        # Level 1
        store.begin()
        store.set("base", f"level1_{thread_id}")
        
        # Level 2
        store.begin()
        store.set("base", f"level2_{thread_id}")
        
        # Level 3
        store.begin()
        store.set("base", f"level3_{thread_id}")
        
        # Read innermost
        val_l3 = store.get("base")
        
        # Rollback level 3
        store.rollback()
        val_l2 = store.get("base")
        
        # Commit level 2 to level 1
        store.commit()
        val_l1 = store.get("base")
        
        # Rollback level 1
        store.rollback()
        val_base = store.get("base")
        
        results[thread_id] = (val_l3, val_l2, val_l1, val_base)
    
    threads = [threading.Thread(target=nested_transaction_work, args=(i,)) for i in range(5)]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    for tid, (v3, v2, v1, vbase) in results.items():
        assert v3 == f"level3_{tid}", f"Thread {tid} level3 wrong"
        assert v2 == f"level2_{tid}", f"Thread {tid} level2 wrong"
        assert v1 == f"level2_{tid}", f"Thread {tid} level1 after commit wrong"
        assert vbase == "original", f"Thread {tid} base should be original"
        print(f"  Thread {tid}: L3={v3}, L2={v2}, L1={v1}, base={vbase} ✓")
    
    assert store.get("base") == "original", "Global should be unchanged"
    print("✓ Nested transactions (threaded) test passed")


def test_read_write_lock_concurrency():
    """Test that read-write lock allows concurrent reads."""
    print("\n" + "=" * 60)
    print("Test: Read-Write Lock Concurrency")
    print("=" * 60)
    
    store = ThreadSafeKVStore()
    
    # Pre-populate
    for i in range(100):
        store.set(f"key_{i}", f"value_{i}")
    
    read_count = [0]
    read_lock = threading.Lock()
    
    def reader(thread_id):
        for _ in range(1000):
            key = f"key_{random.randint(0, 99)}"
            value = store.get(key)
            assert value is not None
            with read_lock:
                read_count[0] += 1
    
    start = time.time()
    threads = [threading.Thread(target=reader, args=(i,)) for i in range(10)]
    
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    elapsed = time.time() - start
    
    print(f"  {read_count[0]} reads completed in {elapsed:.3f}s")
    print(f"  Throughput: {read_count[0]/elapsed:.0f} reads/sec")
    print("✓ Read-write lock concurrency test passed")


def run_all_tests():
    print("\n" + "█" * 60)
    print("  THREAD-SAFE KV STORE TEST SUITE")
    print("█" * 60)
    
    test_thread_isolation()
    test_concurrent_writes()
    test_concurrent_transactions()
    test_nested_transactions_threaded()
    test_read_write_lock_concurrency()
    
    print("\n" + "█" * 60)
    print("  🎉 ALL THREAD-SAFETY TESTS PASSED!")
    print("█" * 60)


if __name__ == "__main__":
    run_all_tests()


