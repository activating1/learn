"""
KV Store with Nested Transaction Support (Stack-based TOMBSTONE approach)

Rules:
- store = committed (global) dict
- tx_stack = [layer1, layer2, ...] where the last is the current transaction
- Each layer stores only changes made inside that transaction:
  - k -> "value" means set/updated in that txn
  - k -> TOMBSTONE means deleted in that txn
- GET checks layers from top → bottom → then global store
- COMMIT merges top layer into parent (or global if outermost)
- ROLLBACK discards top layer
"""

from typing import Any


# Sentinel object for deleted keys - NOT None (which is a valid value)
class _Tombstone:
    """Sentinel to mark deleted keys. Distinct from None."""
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __repr__(self):
        return "<DELETED>"


DELETED = _Tombstone()


class KVStore:
    def __init__(self):
        self.transaction_stack: list[dict[str, Any]] = []
        self.store: dict[str, Any] = {}

    def set(self, key: str, val: Any) -> None:
        """Set a key to a value. If in a transaction, write to top layer."""
        if self.transaction_stack:
            self.transaction_stack[-1][key] = val
            return
        self.store[key] = val

    def begin(self) -> None:
        """Start a new transaction (can be nested)."""
        self.transaction_stack.append({})

    def rollback(self) -> None:
        """Rollback the current transaction, discarding all changes."""
        if not self.transaction_stack:
            raise RuntimeError("No transaction to be rolled back.")
        self.transaction_stack.pop()

    def commit(self) -> None:
        """
        Commit the current transaction.
        - If nested: merge into parent layer
        - If outermost: apply to global store
        """
        if not self.transaction_stack:
            raise RuntimeError("Commit not allowed")

        last_transaction_data = self.transaction_stack.pop()

        if self.transaction_stack:
            # Nested: merge into parent transaction
            self.transaction_stack[-1].update(last_transaction_data)
            return

        # Outermost: apply to global store
        for key, value in last_transaction_data.items():
            if value is DELETED:
                self.store.pop(key, None)  # Remove key from store
            else:
                self.store[key] = value

    def get(self, key: str) -> Any:
        """
        Get a key's value.
        Checks transaction layers (top to bottom), then global store.
        Returns None if not found or deleted.
        """
        for trx in reversed(self.transaction_stack):
            if key in trx:
                value = trx[key]
                return None if value is DELETED else value

        return self.store.get(key)

    def delete(self, key: str) -> None:
        """
        Delete a key.
        If in a transaction, mark as DELETED (tombstone).
        If outside transaction, remove from global store.
        """
        if self.transaction_stack:
            self.transaction_stack[-1][key] = DELETED
            return
        self.store.pop(key, None)

    def debug_print_stack(self) -> None:
        """Print the current state of the store and transaction stack."""
        print("\n┌─────────────────────────────────────────────")
        print(f"│ Global Store: {self.store}")
        print("├─────────────────────────────────────────────")
        if not self.transaction_stack:
            print("│ Transaction Stack: (empty)")
        else:
            for i, layer in enumerate(self.transaction_stack):
                prefix = "└──" if i == len(self.transaction_stack) - 1 else "├──"
                print(f"│ {prefix} Txn {i+1}: {layer}")
        print("└─────────────────────────────────────────────\n")


# ═══════════════════════════════════════════════════════════════════
# TEST SUITE
# ═══════════════════════════════════════════════════════════════════

def run_tests():
    """Run all test cases."""
    
    # -------------------- Phase 1: Basic KVStore --------------------
    print("=" * 60)
    print("Phase 1: Basic KVStore (no transactions)")
    print("=" * 60)

    store = KVStore()

    # Test set and get
    store.set("a", "1")
    store.set("b", "2")
    assert store.get("a") == "1", "Basic set/get failed"
    assert store.get("b") == "2", "Basic set/get failed"
    assert store.get("nonexistent") is None, "Get nonexistent should return None"

    # Test delete
    store.delete("a")
    assert store.get("a") is None, "Delete failed"
    assert "a" not in store.store, "Delete should remove key from store"

    # Test delete nonexistent key (should not crash)
    store.delete("nonexistent")  # Should not raise

    print("✓ Phase 1 tests passed\n")

    # -------------------- Phase 2: Single Transaction --------------------
    print("=" * 60)
    print("Phase 2: Single Transaction")
    print("=" * 60)

    store = KVStore()
    store.set("a", "1")

    # Test rollback
    store.begin()
    store.set("a", "2")
    assert store.get("a") == "2", "Should see transaction value"
    store.rollback()
    assert store.get("a") == "1", "Rollback should restore original"

    # Test commit
    store.begin()
    store.set("a", "3")
    store.commit()
    assert store.get("a") == "3", "Commit should persist value"

    # Test error on commit/rollback without transaction
    try:
        store.commit()
        assert False, "Should have raised error"
    except RuntimeError:
        pass  # Expected

    try:
        store.rollback()
        assert False, "Should have raised error"
    except RuntimeError:
        pass  # Expected

    print("✓ Phase 2 tests passed\n")

    # -------------------- Phase 3: Nested Transactions --------------------
    print("=" * 60)
    print("Phase 3: Nested Transactions")
    print("=" * 60)

    # Test 3.1: Basic nesting
    store = KVStore()
    store.set("a", "1")

    store.begin()               # Txn 1
    store.set("a", "2")

    store.begin()               # Txn 2 (nested)
    store.set("a", "3")
    assert store.get("a") == "3", "Should see innermost value"

    store.rollback()            # Rollback Txn 2
    assert store.get("a") == "2", "Should see Txn 1 value"

    store.commit()              # Commit Txn 1
    assert store.get("a") == "2", "Should see committed value"

    print("✓ Nested transactions basic test passed")

    # Test 3.2: Delete with transactions
    store = KVStore()
    store.set("x", "100")

    store.begin()
    store.delete("x")
    assert store.get("x") is None, "Should not see deleted key"

    store.rollback()
    assert store.get("x") == "100", "Rollback should restore deleted key"

    store.begin()
    store.delete("x")
    store.commit()
    assert store.get("x") is None, "Committed delete should persist"
    assert "x" not in store.store, "Committed delete should remove from store"

    print("✓ Delete with transactions test passed")

    # Test 3.3: Set after delete in same transaction
    store = KVStore()
    store.set("y", "original")

    store.begin()
    store.delete("y")
    assert store.get("y") is None
    store.set("y", "new")
    assert store.get("y") == "new", "Set after delete should work"
    store.commit()
    assert store.get("y") == "new"

    print("✓ Set after delete test passed")

    # Test 3.4: Deep nesting
    store = KVStore()
    store.set("deep", "0")

    for i in range(1, 6):
        store.begin()
        store.set("deep", str(i))

    assert store.get("deep") == "5"

    store.rollback()  # Remove level 5
    assert store.get("deep") == "4"

    store.commit()    # Commit level 4 → level 3
    assert store.get("deep") == "4"

    # Commit all remaining
    while len(store.transaction_stack) > 0:
        store.commit()

    assert store.get("deep") == "4"

    print("✓ Deep nesting test passed")

    # Test 3.5: Empty string values (edge case)
    store = KVStore()
    store.set("empty", "")  # Empty string is valid!
    store.begin()
    store.set("empty", "not empty")
    store.rollback()
    assert store.get("empty") == "", "Empty string should be preserved"

    print("✓ Empty string edge case passed")

    # Test 3.6: Multiple keys in same transaction
    store = KVStore()
    store.set("a", "1")
    store.set("b", "2")

    store.begin()
    store.set("a", "10")
    store.set("b", "20")
    store.set("c", "30")
    store.delete("b")

    assert store.get("a") == "10"
    assert store.get("b") is None
    assert store.get("c") == "30"

    store.rollback()

    assert store.get("a") == "1"
    assert store.get("b") == "2"
    assert store.get("c") is None

    print("✓ Multiple keys test passed\n")

    # ══════════════════════════════════════════════════════════════════
    # Phase 4: ADVANCED NESTED TRANSACTION TESTS
    # ══════════════════════════════════════════════════════════════════
    print("=" * 60)
    print("Phase 4: Advanced Nested Transaction Tests")
    print("=" * 60)

    # Test 4.1: The "messy flow" from the docstring
    print("\nTest 4.1: Messy Flow (SET→SET→SET→DELETE→BEGIN→SET→DELETE→ROLLBACK→COMMIT)")
    store = KVStore()
    
    # 0) Start - store = {}, tx_stack = []
    assert store.get("x") is None
    
    # 1) BEGIN (Txn-1 starts)
    store.begin()
    
    # 2) SET x 20
    store.set("x", "20")
    assert store.get("x") == "20"
    
    # 3) SET x 30 (overwrite)
    store.set("x", "30")
    assert store.get("x") == "30"
    
    # 4) SET x 40 (overwrite again)
    store.set("x", "40")
    assert store.get("x") == "40"
    
    # 5) DELETE x (still inside Txn-1)
    store.delete("x")
    assert store.get("x") is None, "DELETE should mark as tombstone"
    
    # 6) BEGIN (Txn-2 nested inside Txn-1)
    store.begin()
    assert store.get("x") is None, "Nested txn should see parent's tombstone"
    
    # 7) SET x 99 (inside Txn-2)
    store.set("x", "99")
    assert store.get("x") == "99", "Should see inner txn value"
    
    # 8) DELETE x (still inside Txn-2)
    store.delete("x")
    assert store.get("x") is None
    
    # 9) ROLLBACK (rollback Txn-2)
    store.rollback()
    assert store.get("x") is None, "Should see Txn-1's tombstone after rollback"
    
    # 10) COMMIT (commit Txn-1)
    store.commit()
    assert store.get("x") is None, "x should be gone"
    assert "x" not in store.store, "x should not be in store"
    
    print("✓ Messy flow test passed")

    # Test 4.2: Nested commit propagates delete
    print("\nTest 4.2: Nested Commit Propagates Delete")
    store = KVStore()
    store.set("k", "original")
    
    store.begin()           # Txn 1
    store.set("k", "txn1")
    
    store.begin()           # Txn 2
    store.delete("k")       # Delete in inner
    store.commit()          # Commit inner → should propagate delete to Txn 1
    
    assert store.get("k") is None, "Delete should propagate to parent txn"
    
    store.commit()          # Commit outer
    assert store.get("k") is None
    assert "k" not in store.store
    
    print("✓ Nested commit propagates delete test passed")

    # Test 4.3: Rollback after nested commit
    print("\nTest 4.3: Rollback After Nested Commit")
    store = KVStore()
    store.set("m", "original")
    
    store.begin()           # Txn 1
    store.set("m", "txn1")
    
    store.begin()           # Txn 2
    store.set("m", "txn2")
    store.commit()          # Commit Txn 2 → merges into Txn 1
    
    assert store.get("m") == "txn2", "After nested commit, should see merged value"
    
    store.rollback()        # Rollback Txn 1 (which now has txn2's value)
    
    assert store.get("m") == "original", "Rollback should restore original"
    
    print("✓ Rollback after nested commit test passed")

    # Test 4.4: Interleaved keys across nested transactions
    print("\nTest 4.4: Interleaved Keys Across Nested Transactions")
    store = KVStore()
    store.set("a", "a0")
    store.set("b", "b0")
    store.set("c", "c0")
    
    store.begin()               # Txn 1
    store.set("a", "a1")        # Modify a
    store.delete("c")           # Delete c
    
    store.begin()               # Txn 2
    store.set("b", "b2")        # Modify b
    store.set("c", "c2")        # Resurrect c
    store.delete("a")           # Delete a
    
    assert store.get("a") is None   # Deleted in Txn 2
    assert store.get("b") == "b2"   # Set in Txn 2
    assert store.get("c") == "c2"   # Resurrected in Txn 2
    
    store.commit()              # Commit Txn 2 → Txn 1
    
    assert store.get("a") is None   # Still deleted (merged)
    assert store.get("b") == "b2"   # Merged value
    assert store.get("c") == "c2"   # Merged resurrection
    
    store.rollback()            # Rollback Txn 1
    
    assert store.get("a") == "a0"   # Back to original
    assert store.get("b") == "b0"   # Back to original
    assert store.get("c") == "c0"   # Back to original
    
    print("✓ Interleaved keys test passed")

    # Test 4.5: Triple nesting with alternating commit/rollback
    print("\nTest 4.5: Triple Nesting with Mixed Commit/Rollback")
    store = KVStore()
    store.set("key", "level0")
    
    store.begin()               # Txn 1
    store.set("key", "level1")
    
    store.begin()               # Txn 2
    store.set("key", "level2")
    
    store.begin()               # Txn 3
    store.set("key", "level3")
    
    assert store.get("key") == "level3"
    
    store.rollback()            # Rollback Txn 3
    assert store.get("key") == "level2"
    
    store.commit()              # Commit Txn 2 → Txn 1
    assert store.get("key") == "level2"
    
    store.commit()              # Commit Txn 1 → store
    assert store.get("key") == "level2"
    
    print("✓ Triple nesting mixed test passed")

    # Test 4.6: Key created in nested transaction, parent doesn't have it
    print("\nTest 4.6: Key Created in Nested Transaction Only")
    store = KVStore()
    
    store.begin()               # Txn 1 - no keys yet
    
    store.begin()               # Txn 2
    store.set("newkey", "value")
    assert store.get("newkey") == "value"
    
    store.rollback()            # Rollback Txn 2
    assert store.get("newkey") is None, "Rolled back key should not exist"
    
    store.begin()               # Txn 2 again
    store.set("newkey", "value2")
    store.commit()              # Commit Txn 2 → Txn 1
    
    assert store.get("newkey") == "value2"
    
    store.rollback()            # Rollback Txn 1
    assert store.get("newkey") is None, "Should be gone after outer rollback"
    
    print("✓ Key created in nested transaction test passed")

    # Test 4.7: Delete non-existent key in transaction
    print("\nTest 4.7: Delete Non-Existent Key in Transaction")
    store = KVStore()
    
    store.begin()
    store.delete("ghost")       # Delete key that never existed
    assert store.get("ghost") is None
    
    store.set("ghost", "now exists")
    assert store.get("ghost") == "now exists"
    
    store.delete("ghost")
    assert store.get("ghost") is None
    
    store.commit()
    assert store.get("ghost") is None
    assert "ghost" not in store.store
    
    print("✓ Delete non-existent key test passed")

    # Test 4.8: None as a valid value (distinct from deleted)
    print("\nTest 4.8: None as a Valid Value (Distinct from Deleted)")
    store = KVStore()
    
    store.set("nullable", None)  # Explicitly set to None
    assert store.get("nullable") is None
    assert "nullable" in store.store, "Key should exist in store with None value"
    
    store.begin()
    store.set("nullable", "not none")
    assert store.get("nullable") == "not none"
    
    store.rollback()
    assert store.get("nullable") is None, "Should return to None value"
    assert "nullable" in store.store
    
    print("✓ None as valid value test passed")

    # Test 4.9: Very deep nesting (10 levels)
    print("\nTest 4.9: Very Deep Nesting (10 levels)")
    store = KVStore()
    store.set("deep", "base")
    
    depth = 10
    for i in range(depth):
        store.begin()
        store.set("deep", f"level{i}")
    
    assert store.get("deep") == f"level{depth-1}"
    assert len(store.transaction_stack) == depth
    
    # Rollback half, commit half
    for i in range(depth // 2):
        store.rollback()
    
    assert store.get("deep") == f"level{depth // 2 - 1}"
    
    for i in range(depth // 2):
        store.commit()
    
    assert store.get("deep") == f"level{depth // 2 - 1}"
    assert len(store.transaction_stack) == 0
    
    print("✓ Very deep nesting test passed")

    # Test 4.10: Commit chain with deletes at different levels
    print("\nTest 4.10: Commit Chain with Deletes at Different Levels")
    store = KVStore()
    store.set("x", "x0")
    store.set("y", "y0")
    store.set("z", "z0")
    
    store.begin()           # Txn 1
    store.delete("x")       # Delete x at level 1
    
    store.begin()           # Txn 2
    store.delete("y")       # Delete y at level 2
    store.set("x", "x2")    # Resurrect x at level 2
    
    store.begin()           # Txn 3
    store.delete("z")       # Delete z at level 3
    store.set("y", "y3")    # Resurrect y at level 3
    
    assert store.get("x") == "x2"   # Resurrected
    assert store.get("y") == "y3"   # Resurrected
    assert store.get("z") is None   # Deleted
    
    store.commit()          # Commit Txn 3 → Txn 2
    assert store.get("x") == "x2"
    assert store.get("y") == "y3"
    assert store.get("z") is None
    
    store.commit()          # Commit Txn 2 → Txn 1
    assert store.get("x") == "x2"
    assert store.get("y") == "y3"
    assert store.get("z") is None
    
    store.commit()          # Commit Txn 1 → store
    assert store.get("x") == "x2"
    assert store.get("y") == "y3"
    assert store.get("z") is None
    assert "z" not in store.store
    
    print("✓ Commit chain with deletes test passed")

    # Test 4.11: Overwrite in parent after child commit
    print("\nTest 4.11: Overwrite in Parent After Child Commit")
    store = KVStore()
    store.set("val", "original")
    
    store.begin()           # Txn 1
    
    store.begin()           # Txn 2
    store.set("val", "from_child")
    store.commit()          # val = "from_child" in Txn 1 now
    
    assert store.get("val") == "from_child"
    
    store.set("val", "overwritten_in_parent")
    assert store.get("val") == "overwritten_in_parent"
    
    store.commit()
    assert store.get("val") == "overwritten_in_parent"
    
    print("✓ Overwrite in parent after child commit test passed")

    print("\n" + "=" * 60)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 60)


if __name__ == "__main__":
    run_tests()
    
    # Demo: Visual stack printing
    print("\n\nDEMO: Visualizing the transaction stack")
    store = KVStore()
    store.set("x", "base_value")
    store.debug_print_stack()

    store.begin()
    store.set("x", "txn1_value")
    store.set("y", "new_key")
    store.debug_print_stack()

    store.begin()
    store.delete("x")
    store.set("z", "from_inner")
    store.debug_print_stack()
    
    print("After committing inner transaction:")
    store.commit()
    store.debug_print_stack()
    
    print("After committing outer transaction:")
    store.commit()
    store.debug_print_stack()
