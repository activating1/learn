"""
===============================================================================
PROBLEM: Implement a HashMap from Scratch (Rippling Interview Question)
===============================================================================

Build a fully-featured HashMap data structure covering:

  1. HASHING        — deterministic hash function, distributing keys uniformly.
  2. COLLISIONS     — separate chaining with linked-list buckets.
  3. RESIZING       — automatic grow (and shrink) when load factor thresholds
                      are crossed.
  4. LOAD FACTOR    — configurable; resize triggers when
                      size / capacity > load_factor_upper.
  5. CONCURRENCY    — a ConcurrentHashMap variant using per-segment striped
                      locks (inspired by Java ConcurrentHashMap) so that
                      readers/writers on different segments never block
                      each other.

OPERATIONS:
  put(key, value)    — insert or update.  Amortised O(1).
  get(key)           — lookup.  O(1) expected.
  remove(key)        — delete.  O(1) expected.
  contains(key)      — membership test.
  size()             — number of entries.
  keys() / values() / items()  — iteration helpers.

COMPLEXITY (per operation, expected):
  | Operation | Time      | Space |
  |-----------|-----------|-------|
  | put       | O(1)*     | O(1)  |
  | get       | O(1)      | O(1)  |
  | remove    | O(1)      | O(1)  |
  | resize    | O(n)      | O(n)  |
  * amortised — resize is O(n) but happens infrequently.

  Load factor α = n / capacity.
  Average chain length = α  →  O(1) when α ≤ 0.75.

DESIGN PATTERNS:
  - Strategy  — hash function is pluggable.
  - Template  — base HashMap, subclassed by ConcurrentHashMap.
  - Segment locks (striped locking) for concurrency.

===============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable, Iterator, List, Optional, Tuple


# ═══════════════════════════════════════════════════════════════════════════════
# NODE — linked-list entry for separate chaining
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Node:
    """Single entry in a hash bucket (singly-linked list)."""
    key: Any
    value: Any
    next: Optional["Node"] = None


# ═══════════════════════════════════════════════════════════════════════════════
# HASHMAP — core implementation
# ═══════════════════════════════════════════════════════════════════════════════

class HashMap:
    """
    Hash map using separate chaining for collision resolution.

    Internals
    ---------
    _buckets : list[Node | None]
        Array of bucket heads.  Each bucket is a singly-linked list of Nodes
        sharing the same bucket index.

    _size : int
        Current number of key-value pairs stored.

    _capacity : int
        Current length of the _buckets array.

    Hashing
    -------
    index = hash(key) % capacity

    Python's built-in hash() is used by default, but you can pass a custom
    hash_fn for demonstration.  We take the absolute value to avoid negative
    indices.

    Collision Resolution
    --------------------
    Separate chaining: each bucket is a linked list.  On collision, new nodes
    are prepended (O(1)).  Lookup walks the chain comparing keys.

    Resizing & Load Factor
    ----------------------
    - UPPER threshold (default 0.75): when size/capacity > upper, we DOUBLE
      the capacity and rehash every entry.
    - LOWER threshold (default 0.25): when size/capacity < lower AND capacity
      > initial capacity, we HALVE the capacity.
    - Rehash iterates all buckets, recomputing index for each node.

    Why 0.75?
    ---------
    At α = 0.75 the expected chain length is 0.75 — nearly every lookup
    inspects ≤ 1 node.  Going higher saves memory but degrades to O(n) as
    chains grow.  Going lower wastes memory.  0.75 is the classic trade-off
    (same as Java HashMap).
    """

    DEFAULT_CAPACITY = 16
    LOAD_FACTOR_UPPER = 0.75
    LOAD_FACTOR_LOWER = 0.25   # for optional shrinking

    def __init__(
        self,
        capacity: int = DEFAULT_CAPACITY,
        load_factor_upper: float = LOAD_FACTOR_UPPER,
        load_factor_lower: float = LOAD_FACTOR_LOWER,
        hash_fn: Optional[Callable[[Any], int]] = None,
    ):
        self._initial_capacity = max(capacity, 1)
        self._capacity = self._initial_capacity
        self._load_factor_upper = load_factor_upper
        self._load_factor_lower = load_factor_lower
        self._hash_fn = hash_fn or hash
        self._buckets: List[Optional[Node]] = [None] * self._capacity
        self._size = 0

    # ── hashing ────────────────────────────────────────────────────────────

    def _hash(self, key: Any) -> int:
        """Compute bucket index for *key*."""
        return abs(self._hash_fn(key)) % self._capacity

    # ── core operations ────────────────────────────────────────────────────

    def put(self, key: Any, value: Any) -> None:
        """
        Insert or update *key* with *value*.

        1. Hash key → bucket index.
        2. Walk chain: if key exists, update value in-place.
        3. Otherwise prepend a new Node (O(1)).
        4. If load factor exceeded, resize (double).
        """
        idx = self._hash(key)
        node = self._buckets[idx]

        # Walk chain — update if key exists
        while node is not None:
            if node.key == key:
                node.value = value
                return  # update, no size change
            node = node.next

        # Key not found — prepend new node
        new_node = Node(key=key, value=value, next=self._buckets[idx])
        self._buckets[idx] = new_node
        self._size += 1

        # Check if we need to grow
        if self._size / self._capacity > self._load_factor_upper:
            self._resize(self._capacity * 2)

    def get(self, key: Any, default: Any = None) -> Any:
        """
        Return value for *key*, or *default* if not found.

        Walk the chain at hash(key) % capacity, comparing keys.
        Expected O(1) when load factor ≤ 0.75.
        """
        idx = self._hash(key)
        node = self._buckets[idx]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return default

    def remove(self, key: Any) -> bool:
        """
        Remove entry for *key*.  Returns True if removed, False if not found.

        Uses a prev pointer to splice the node out of the chain.
        Optionally shrinks if load factor drops below lower threshold.
        """
        idx = self._hash(key)
        node = self._buckets[idx]
        prev = None

        while node is not None:
            if node.key == key:
                if prev is None:
                    self._buckets[idx] = node.next
                else:
                    prev.next = node.next
                self._size -= 1

                # Optional: shrink if too sparse
                if (
                    self._capacity > self._initial_capacity
                    and self._size / self._capacity < self._load_factor_lower
                ):
                    self._resize(max(self._capacity // 2, self._initial_capacity))
                return True

            prev = node
            node = node.next

        return False

    def contains(self, key: Any) -> bool:
        """Check if *key* is present.  O(1) expected."""
        sentinel = object()
        return self.get(key, sentinel) is not sentinel

    def __contains__(self, key: Any) -> bool:
        return self.contains(key)

    def __setitem__(self, key: Any, value: Any) -> None:
        self.put(key, value)

    def __getitem__(self, key: Any) -> Any:
        sentinel = object()
        val = self.get(key, sentinel)
        if val is sentinel:
            raise KeyError(key)
        return val

    def __delitem__(self, key: Any) -> None:
        if not self.remove(key):
            raise KeyError(key)

    def __len__(self) -> int:
        return self._size

    def __repr__(self) -> str:
        pairs = ", ".join(f"{k!r}: {v!r}" for k, v in self.items())
        return f"HashMap({{{pairs}}})"

    # ── resizing ───────────────────────────────────────────────────────────

    def _resize(self, new_capacity: int) -> None:
        """
        Rehash all entries into a new bucket array of *new_capacity*.

        Every node is re-indexed because index = hash(key) % capacity,
        and capacity has changed.

        Time: O(n) — visit every entry once.
        """
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * self._capacity
        self._size = 0  # re-incremented by put()

        for head in old_buckets:
            node = head
            while node is not None:
                self.put(node.key, node.value)
                node = node.next

    # ── iteration helpers ──────────────────────────────────────────────────

    def keys(self) -> List[Any]:
        return [k for k, _ in self.items()]

    def values(self) -> List[Any]:
        return [v for _, v in self.items()]

    def items(self) -> List[Tuple[Any, Any]]:
        result = []
        for head in self._buckets:
            node = head
            while node is not None:
                result.append((node.key, node.value))
                node = node.next
        return result

    def __iter__(self) -> Iterator:
        return iter(self.keys())

    # ── diagnostics ────────────────────────────────────────────────────────

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def load_factor(self) -> float:
        return self._size / self._capacity if self._capacity else 0.0

    def bucket_lengths(self) -> List[int]:
        """Return the chain length for every bucket (useful for debugging)."""
        lengths = []
        for head in self._buckets:
            count = 0
            node = head
            while node is not None:
                count += 1
                node = node.next
            lengths.append(count)
        return lengths


# ═══════════════════════════════════════════════════════════════════════════════
# CONCURRENT HASHMAP — striped-lock variant
# ═══════════════════════════════════════════════════════════════════════════════

class ConcurrentHashMap:
    """
    Thread-safe hash map using **segment-level striped locks**.

    Instead of one global lock (which serialises everything) we split the
    bucket array into N segments, each guarded by its own RLock.  Operations
    on keys that fall into different segments proceed in parallel.

    Segment selection
    -----------------
    segment_index = hash(key) % num_segments

    Each segment is a plain HashMap (single-threaded).  The
    ConcurrentHashMap delegates to the correct segment after acquiring its
    lock.

    Why striped locks?
    ------------------
    - A single lock bottlenecks all threads on every operation.
    - A lock-per-bucket is too fine-grained (memory overhead, resize
      complexity).
    - Striped locks (e.g., 16 segments) give near-linear throughput scaling
      up to ~16 concurrent writers, which is practical for most workloads.

    Resizing
    --------
    Each segment resizes independently.  A global resize (changing segment
    count) is intentionally not implemented here — in practice you'd pick a
    segment count at construction time that matches your concurrency level.

    Java's ConcurrentHashMap (pre-JDK8) uses exactly this design.
    JDK8+ uses CAS + TreeBins for even finer-grained locking.
    """

    DEFAULT_SEGMENTS = 16

    def __init__(
        self,
        num_segments: int = DEFAULT_SEGMENTS,
        segment_capacity: int = 16,
        load_factor_upper: float = 0.75,
    ):
        self._num_segments = max(num_segments, 1)
        self._segments: List[HashMap] = [
            HashMap(capacity=segment_capacity, load_factor_upper=load_factor_upper)
            for _ in range(self._num_segments)
        ]
        self._locks: List[RLock] = [RLock() for _ in range(self._num_segments)]

    # ── internal routing ───────────────────────────────────────────────────

    def _segment_index(self, key: Any) -> int:
        return abs(hash(key)) % self._num_segments

    def _get_segment_and_lock(self, key: Any) -> Tuple[HashMap, RLock]:
        idx = self._segment_index(key)
        return self._segments[idx], self._locks[idx]

    # ── public API ─────────────────────────────────────────────────────────

    def put(self, key: Any, value: Any) -> None:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            seg.put(key, value)

    def get(self, key: Any, default: Any = None) -> Any:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            return seg.get(key, default)

    def remove(self, key: Any) -> bool:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            return seg.remove(key)

    def contains(self, key: Any) -> bool:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            return seg.contains(key)

    def size(self) -> int:
        """
        Aggregate size across all segments.

        Note: this is a *snapshot* — the true size may change between
        acquiring each segment lock.  For an exact count you'd need to
        lock ALL segments simultaneously (expensive).
        """
        total = 0
        for seg, lock in zip(self._segments, self._locks):
            with lock:
                total += len(seg)
        return total

    def __len__(self) -> int:
        return self.size()

    def __setitem__(self, key: Any, value: Any) -> None:
        self.put(key, value)

    def __getitem__(self, key: Any) -> Any:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            return seg[key]  # raises KeyError if missing

    def __delitem__(self, key: Any) -> None:
        seg, lock = self._get_segment_and_lock(key)
        with lock:
            del seg[key]

    def __contains__(self, key: Any) -> bool:
        return self.contains(key)

    def items(self) -> List[Tuple[Any, Any]]:
        """Snapshot of all items (locks each segment in turn)."""
        result = []
        for seg, lock in zip(self._segments, self._locks):
            with lock:
                result.extend(seg.items())
        return result

    def keys(self) -> List[Any]:
        return [k for k, _ in self.items()]

    def values(self) -> List[Any]:
        return [v for _, v in self.items()]

    def __repr__(self) -> str:
        pairs = ", ".join(f"{k!r}: {v!r}" for k, v in self.items())
        return f"ConcurrentHashMap({{{pairs}}})"


# ═══════════════════════════════════════════════════════════════════════════════
# TESTS
# ═══════════════════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 70)
    print("TEST SUITE: HashMap Implementation")
    print("=" * 70)

    # ──────────────────────────────────────────────────────────────────────
    # Test 1: Basic put / get
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 1: Basic put / get")
    print("-" * 70)

    hm = HashMap(capacity=4)
    hm.put("name", "Alice")
    hm.put("age", 30)
    hm.put("city", "NYC")

    assert hm.get("name") == "Alice"
    assert hm.get("age") == 30
    assert hm.get("city") == "NYC"
    assert hm.get("missing") is None
    assert hm.get("missing", -1) == -1
    assert len(hm) == 3
    print(f"  {hm}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 2: Update existing key
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 2: Update existing key")
    print("-" * 70)

    hm.put("name", "Bob")
    assert hm.get("name") == "Bob"
    assert len(hm) == 3  # size unchanged
    print("  put('name', 'Bob') → updated, size still 3")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 3: Remove
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 3: Remove")
    print("-" * 70)

    assert hm.remove("age") is True
    assert hm.get("age") is None
    assert len(hm) == 2
    assert hm.remove("age") is False  # already removed
    print("  remove('age') → True, then False on retry")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 4: Contains / dunder methods
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 4: contains / __contains__ / __getitem__ / __setitem__")
    print("-" * 70)

    assert hm.contains("name")
    assert "name" in hm
    assert "age" not in hm

    hm["score"] = 100
    assert hm["score"] == 100

    try:
        _ = hm["nonexistent"]
        assert False, "Should have raised KeyError"
    except KeyError:
        pass

    del hm["score"]
    assert "score" not in hm
    print("  All dunder methods work correctly")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 5: Collision handling (force same bucket)
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 5: Collision handling")
    print("-" * 70)

    # Use tiny capacity to force collisions
    hm2 = HashMap(capacity=2)
    for i in range(10):
        hm2.put(f"key_{i}", i)

    for i in range(10):
        assert hm2.get(f"key_{i}") == i, f"Failed for key_{i}"

    print(f"  10 entries in 2 initial buckets — all retrieved correctly")
    print(f"  Bucket lengths after resize: {hm2.bucket_lengths()}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 6: Automatic resize (grow)
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 6: Automatic resize (grow)")
    print("-" * 70)

    hm3 = HashMap(capacity=4, load_factor_upper=0.75)
    print(f"  Initial capacity: {hm3.capacity}")

    for i in range(20):
        hm3.put(i, i * 10)

    print(f"  After 20 inserts: capacity={hm3.capacity}, "
          f"size={len(hm3)}, load_factor={hm3.load_factor:.2f}")
    assert hm3.capacity > 4  # must have grown
    assert hm3.load_factor <= 0.75
    assert len(hm3) == 20

    # Verify all data survived rehash
    for i in range(20):
        assert hm3.get(i) == i * 10, f"Lost key {i} during resize"
    print("  All 20 entries survived resize correctly")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 7: Automatic resize (shrink)
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 7: Automatic resize (shrink)")
    print("-" * 70)

    cap_before = hm3.capacity
    for i in range(18):
        hm3.remove(i)
    cap_after = hm3.capacity

    print(f"  Before removals: capacity={cap_before}, size=20")
    print(f"  After removing 18: capacity={cap_after}, size={len(hm3)}")
    assert cap_after < cap_before  # must have shrunk
    assert len(hm3) == 2
    assert hm3.get(18) == 180
    assert hm3.get(19) == 190
    print("  Data intact after shrink")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 8: Load factor tracking
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 8: Load factor never exceeds upper bound")
    print("-" * 70)

    hm4 = HashMap(capacity=4, load_factor_upper=0.5)
    max_lf = 0.0
    for i in range(100):
        hm4.put(i, i)
        lf = hm4.load_factor
        max_lf = max(max_lf, lf)

    # After each put, if LF was exceeded, resize happened before next put
    # So by the end the LF should be within bounds
    print(f"  100 inserts with upper=0.5")
    print(f"  Final: capacity={hm4.capacity}, load_factor={hm4.load_factor:.3f}")
    assert hm4.load_factor <= 0.5 + 1e-9
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 9: Iteration (keys, values, items)
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 9: Iteration")
    print("-" * 70)

    hm5 = HashMap()
    hm5.put("a", 1)
    hm5.put("b", 2)
    hm5.put("c", 3)

    assert set(hm5.keys()) == {"a", "b", "c"}
    assert set(hm5.values()) == {1, 2, 3}
    assert set(hm5.items()) == {("a", 1), ("b", 2), ("c", 3)}
    assert set(hm5) == {"a", "b", "c"}  # __iter__
    print(f"  keys={sorted(hm5.keys())}, values={sorted(hm5.values())}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 10: Various key types
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 10: Various key types (int, str, tuple, float)")
    print("-" * 70)

    hm6 = HashMap()
    hm6.put(42, "int key")
    hm6.put("hello", "str key")
    hm6.put((1, 2, 3), "tuple key")
    hm6.put(3.14, "float key")

    assert hm6.get(42) == "int key"
    assert hm6.get("hello") == "str key"
    assert hm6.get((1, 2, 3)) == "tuple key"
    assert hm6.get(3.14) == "float key"
    print("  All key types work correctly")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 11: Edge case — empty map
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 11: Edge cases")
    print("-" * 70)

    empty = HashMap()
    assert len(empty) == 0
    assert empty.get("x") is None
    assert empty.remove("x") is False
    assert empty.keys() == []
    assert list(empty) == []
    print("  Empty map: get=None, remove=False, keys=[], len=0")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 12: ConcurrentHashMap — basic correctness
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 12: ConcurrentHashMap — basic correctness")
    print("-" * 70)

    chm = ConcurrentHashMap(num_segments=4)
    for i in range(50):
        chm.put(f"key_{i}", i)

    assert chm.size() == 50
    for i in range(50):
        assert chm.get(f"key_{i}") == i

    chm.remove("key_0")
    assert chm.contains("key_0") is False
    assert chm.size() == 49
    print(f"  50 inserts, 1 remove → size={chm.size()}")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 13: ConcurrentHashMap — multi-threaded stress
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 13: ConcurrentHashMap — multi-threaded correctness")
    print("-" * 70)

    import threading

    chm2 = ConcurrentHashMap(num_segments=8)
    num_threads = 8
    entries_per_thread = 500
    errors = []

    def writer(thread_id: int):
        try:
            for i in range(entries_per_thread):
                key = f"t{thread_id}_k{i}"
                chm2.put(key, thread_id * 10000 + i)
        except Exception as e:
            errors.append(e)

    def reader(thread_id: int):
        try:
            for i in range(entries_per_thread):
                key = f"t{thread_id}_k{i}"
                val = chm2.get(key)
                if val is not None:
                    assert val == thread_id * 10000 + i
        except Exception as e:
            errors.append(e)

    # Phase 1: concurrent writes
    threads = [threading.Thread(target=writer, args=(t,)) for t in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(errors) == 0, f"Errors during writes: {errors}"
    expected_size = num_threads * entries_per_thread
    actual_size = chm2.size()
    assert actual_size == expected_size, f"Expected {expected_size}, got {actual_size}"
    print(f"  {num_threads} writer threads x {entries_per_thread} entries = {actual_size}")

    # Phase 2: concurrent reads
    threads = [threading.Thread(target=reader, args=(t,)) for t in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(errors) == 0, f"Errors during reads: {errors}"
    print(f"  {num_threads} reader threads verified all entries")

    # Phase 3: concurrent mixed reads + writes
    chm3 = ConcurrentHashMap(num_segments=8)

    def mixed_worker(thread_id: int):
        try:
            for i in range(200):
                key = f"m{thread_id}_k{i}"
                chm3.put(key, i)
                assert chm3.get(key) == i
                if i % 3 == 0:
                    chm3.remove(key)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=mixed_worker, args=(t,)) for t in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(errors) == 0, f"Errors during mixed ops: {errors}"
    print(f"  Mixed read/write/delete: {chm3.size()} entries remaining, no errors")
    print("  PASSED")

    # ──────────────────────────────────────────────────────────────────────
    # Test 14: ConcurrentHashMap — dunder methods
    # ──────────────────────────────────────────────────────────────────────
    print("\n" + "-" * 70)
    print("Test 14: ConcurrentHashMap — dunder methods")
    print("-" * 70)

    chm4 = ConcurrentHashMap(num_segments=2)
    chm4["x"] = 10
    chm4["y"] = 20
    assert chm4["x"] == 10
    assert "y" in chm4
    del chm4["x"]
    assert "x" not in chm4
    assert len(chm4) == 1
    print(f"  __setitem__, __getitem__, __delitem__, __contains__, __len__ all work")
    print("  PASSED")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED")
    print("=" * 70)


# ═══════════════════════════════════════════════════════════════════════════════
# DEMO
# ═══════════════════════════════════════════════════════════════════════════════

def demo():
    print("\n" + "=" * 70)
    print("DEMO: HashMap Internals")
    print("=" * 70)

    hm = HashMap(capacity=4, load_factor_upper=0.75)

    print("\n--- Inserting 12 entries into capacity-4 map (upper LF=0.75) ---")
    for i in range(12):
        hm.put(f"key_{i}", i * 10)
        print(f"  put('key_{i}', {i*10:3d})  →  "
              f"size={len(hm):2d}, capacity={hm.capacity:3d}, "
              f"LF={hm.load_factor:.3f}")

    print(f"\nBucket distribution: {hm.bucket_lengths()}")
    print(f"Max chain length: {max(hm.bucket_lengths())}")

    print("\n--- Removing 10 entries (triggers shrink) ---")
    for i in range(10):
        hm.remove(f"key_{i}")
    print(f"  After removals: size={len(hm)}, capacity={hm.capacity}, "
          f"LF={hm.load_factor:.3f}")
    print(f"  Remaining: {hm.items()}")


if __name__ == "__main__":
    run_tests()
    demo()
