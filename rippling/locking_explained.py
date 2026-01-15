"""
═══════════════════════════════════════════════════════════════════════════════
UNDERSTANDING LOCKS, TRANSACTIONS, AND THREAD SAFETY
═══════════════════════════════════════════════════════════════════════════════

Three different concepts that often get confused:

1. APPLICATION-LEVEL LOCKS (Mutex/Thread Safety)
   → Protects in-memory data structures from concurrent thread access
   → Used in YOUR Python/Java code
   
2. DATABASE TRANSACTIONS (ACID)
   → Groups multiple SQL operations into one atomic unit
   → Managed by the DATABASE (PostgreSQL, MySQL)
   
3. DATABASE ROW LOCKS
   → Prevents concurrent modification of specific rows
   → Managed by the DATABASE

═══════════════════════════════════════════════════════════════════════════════
"""

# ═══════════════════════════════════════════════════════════════════════════════
# LEVEL 1: APPLICATION-LEVEL MUTEX (Thread Safety)
# ═══════════════════════════════════════════════════════════════════════════════
"""
WHAT: Protects in-memory data (Python dicts, lists, objects)
WHERE: Your application code
WHY: Python threads share memory, can corrupt data without locks

Example: Two threads updating a counter
"""

import threading
import time

# ─────────────────────────────────────────────────────────────────────────────
# WITHOUT MUTEX - RACE CONDITION!
# ─────────────────────────────────────────────────────────────────────────────

class UnsafeCounter:
    def __init__(self):
        self.count = 0
    
    def increment(self):
        # This is NOT atomic! It's actually 3 operations:
        # 1. Read count
        # 2. Add 1
        # 3. Write count
        current = self.count      # Thread 1 reads 0
        time.sleep(0.0001)        # Thread 2 also reads 0 (race!)
        self.count = current + 1  # Both write 1, should be 2!


def demo_unsafe_counter():
    print("=" * 60)
    print("DEMO: Unsafe Counter (No Lock)")
    print("=" * 60)
    
    counter = UnsafeCounter()
    threads = []
    
    for _ in range(100):
        t = threading.Thread(target=counter.increment)
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    print(f"Expected: 100, Got: {counter.count}")
    print(f"Lost updates: {100 - counter.count}")
    print()


# ─────────────────────────────────────────────────────────────────────────────
# WITH MUTEX - SAFE!
# ─────────────────────────────────────────────────────────────────────────────

class SafeCounter:
    def __init__(self):
        self.count = 0
        self.lock = threading.Lock()  # Mutex!
    
    def increment(self):
        with self.lock:  # Only ONE thread can be here at a time
            current = self.count
            time.sleep(0.0001)
            self.count = current + 1


def demo_safe_counter():
    print("=" * 60)
    print("DEMO: Safe Counter (With Mutex)")
    print("=" * 60)
    
    counter = SafeCounter()
    threads = []
    
    for _ in range(100):
        t = threading.Thread(target=counter.increment)
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    print(f"Expected: 100, Got: {counter.count}")
    print(f"Lost updates: {100 - counter.count}")
    print()


# ═══════════════════════════════════════════════════════════════════════════════
# LEVEL 2: DATABASE TRANSACTIONS (ACID)
# ═══════════════════════════════════════════════════════════════════════════════
"""
WHAT: Groups multiple SQL operations into ONE atomic unit
WHERE: Database (PostgreSQL, MySQL, etc.)
WHY: Either ALL operations succeed, or NONE do (no partial state)

Django's transaction.atomic() wraps operations in a DB transaction.
"""

# Pseudo-code showing what happens:

"""
# ─────────────────────────────────────────────────────────────────────────────
# WITHOUT TRANSACTION - PARTIAL STATE!
# ─────────────────────────────────────────────────────────────────────────────

def transfer_money_unsafe(from_account, to_account, amount):
    # Step 1: Deduct from sender
    from_account.balance -= amount
    from_account.save()  # COMMITTED TO DB!
    
    # ⚡ CRASH HERE! Server dies, power outage, etc.
    
    # Step 2: Add to receiver (NEVER HAPPENS!)
    to_account.balance += amount
    to_account.save()
    
# Result: Money disappeared! Sender lost $100, receiver got $0.


# ─────────────────────────────────────────────────────────────────────────────
# WITH TRANSACTION - ALL OR NOTHING!
# ─────────────────────────────────────────────────────────────────────────────

from django.db import transaction

def transfer_money_safe(from_account, to_account, amount):
    with transaction.atomic():  # BEGIN TRANSACTION
        # Step 1: Deduct from sender
        from_account.balance -= amount
        from_account.save()  # NOT committed yet, just in transaction
        
        # ⚡ CRASH HERE!
        
        # Step 2: Add to receiver
        to_account.balance += amount
        to_account.save()
    # COMMIT - Only now both changes are saved
    
# If crash happens: ROLLBACK - both changes are undone.
# Money is safe!
"""


# ═══════════════════════════════════════════════════════════════════════════════
# LEVEL 3: DATABASE ROW LOCKS (SELECT FOR UPDATE)
# ═══════════════════════════════════════════════════════════════════════════════
"""
WHAT: Locks specific database ROWS so other transactions wait
WHERE: Database (PostgreSQL, MySQL, etc.)
WHY: Prevent two transactions from modifying same row simultaneously

This is PostgreSQL's internal locking - it happens automatically OR
you can request it explicitly with SELECT FOR UPDATE.
"""

# Pseudo-code showing what happens:

"""
# ─────────────────────────────────────────────────────────────────────────────
# PROBLEM: Two users buying the last ticket (same row)
# ─────────────────────────────────────────────────────────────────────────────

# WITHOUT ROW LOCK - DOUBLE BOOKING!
# ────────────────────────────────────

# User 1                              # User 2
BEGIN TRANSACTION;                    BEGIN TRANSACTION;
SELECT * FROM tickets                 SELECT * FROM tickets
  WHERE id = 1;                         WHERE id = 1;
# sees: available = 1                 # sees: available = 1

UPDATE tickets                        UPDATE tickets
  SET available = 0                     SET available = 0
  WHERE id = 1;                         WHERE id = 1;

COMMIT;                               COMMIT;

# Result: BOTH users think they got the ticket! 🎫🎫
# But only 1 ticket exists!


# ─────────────────────────────────────────────────────────────────────────────
# WITH ROW LOCK (SELECT FOR UPDATE) - SAFE!
# ─────────────────────────────────────────────────────────────────────────────

# User 1                              # User 2
BEGIN TRANSACTION;                    BEGIN TRANSACTION;
SELECT * FROM tickets                 SELECT * FROM tickets
  WHERE id = 1                          WHERE id = 1
  FOR UPDATE;  # 🔒 LOCKS THE ROW!      FOR UPDATE;
                                      # ⏳ BLOCKED! Waiting for User 1's lock...
# sees: available = 1

UPDATE tickets
  SET available = 0
  WHERE id = 1;

COMMIT;  # 🔓 Releases lock
                                      # ✅ Now User 2 can proceed
                                      # sees: available = 0
                                      # No ticket available!
                                      ROLLBACK;  # or handle "sold out"

# Result: Only User 1 gets the ticket. User 2 sees "sold out". ✅


# ─────────────────────────────────────────────────────────────────────────────
# Django: select_for_update()
# ─────────────────────────────────────────────────────────────────────────────

from django.db import transaction

def buy_ticket_safe(ticket_id, user):
    with transaction.atomic():
        # This acquires a ROW LOCK on the ticket
        ticket = Ticket.objects.select_for_update().get(id=ticket_id)
        
        if ticket.available > 0:
            ticket.available -= 1
            ticket.save()
            
            Purchase.objects.create(ticket=ticket, user=user)
            return True
        else:
            return False  # Sold out
    # Lock released when transaction ends
"""


# ═══════════════════════════════════════════════════════════════════════════════
# HOW THEY ALL WORK TOGETHER
# ═══════════════════════════════════════════════════════════════════════════════

"""
┌─────────────────────────────────────────────────────────────────────────────┐
│                           YOUR APPLICATION                                  │
│                                                                             │
│   Thread 1              Thread 2              Thread 3                      │
│   ┌─────────┐          ┌─────────┐          ┌─────────┐                    │
│   │ Request │          │ Request │          │ Request │                    │
│   └────┬────┘          └────┬────┘          └────┬────┘                    │
│        │                    │                    │                          │
│   ┌────▼────────────────────▼────────────────────▼────┐                    │
│   │              APPLICATION MUTEX                     │ ← Level 1         │
│   │    Protects in-memory data (cache, counters)      │   (Your code)     │
│   └────┬────────────────────┬────────────────────┬────┘                    │
│        │                    │                    │                          │
└────────┼────────────────────┼────────────────────┼──────────────────────────┘
         │                    │                    │
         ▼                    ▼                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATABASE (PostgreSQL)                             │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                    TRANSACTION MANAGER                               │  │
│   │                                                                      │  │ ← Level 2
│   │   Transaction 1      Transaction 2      Transaction 3               │  │   (Database)
│   │   BEGIN...COMMIT     BEGIN...COMMIT     BEGIN...COMMIT              │  │
│   │                                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                      ROW-LEVEL LOCKS                                 │  │
│   │                                                                      │  │ ← Level 3
│   │   Row 1: 🔒 Locked by Txn 1                                         │  │   (Database)
│   │   Row 2: 🔓 Unlocked                                                 │  │
│   │   Row 3: 🔒 Locked by Txn 2                                         │  │
│   │                                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘


═══════════════════════════════════════════════════════════════════════════════
COMPARISON TABLE
═══════════════════════════════════════════════════════════════════════════════

┌────────────────────┬─────────────────────┬─────────────────────┬─────────────────────┐
│                    │ Application Mutex   │ DB Transaction      │ DB Row Lock         │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ WHERE              │ Your Python code    │ Database            │ Database            │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ PROTECTS           │ In-memory data      │ Multiple SQL ops    │ Specific rows       │
│                    │ (dicts, objects)    │ (atomic commit)     │ (concurrent access) │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ WHAT IT PREVENTS   │ Race conditions in  │ Partial state       │ Lost updates,       │
│                    │ application memory  │ (half-done ops)     │ double booking      │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ EXAMPLE            │ Counter increment   │ Money transfer      │ Ticket purchase     │
│                    │ Cache update        │ Order creation      │ Inventory update    │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ HOW TO USE         │ threading.Lock()    │ transaction.atomic()│ select_for_update() │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ SCOPE              │ Single process      │ Single transaction  │ Single row(s)       │
├────────────────────┼─────────────────────┼─────────────────────┼─────────────────────┤
│ BLOCKS             │ Other threads in    │ Nothing (isolation) │ Other transactions  │
│                    │ same process        │                     │ on same row         │
└────────────────────┴─────────────────────┴─────────────────────┴─────────────────────┘


═══════════════════════════════════════════════════════════════════════════════
REAL-WORLD DJANGO EXAMPLE: Buying a Product
═══════════════════════════════════════════════════════════════════════════════

# This example uses ALL THREE levels of protection:

from django.db import transaction
import threading

# Level 1: Application cache with mutex
class InventoryCache:
    def __init__(self):
        self.cache = {}
        self.lock = threading.Lock()  # MUTEX for in-memory cache
    
    def get(self, product_id):
        with self.lock:  # Thread-safe cache access
            return self.cache.get(product_id)
    
    def set(self, product_id, quantity):
        with self.lock:
            self.cache[product_id] = quantity

inventory_cache = InventoryCache()


def purchase_product(user_id, product_id, quantity):
    '''
    Purchase a product with full protection:
    - Level 1: Mutex protects the cache
    - Level 2: transaction.atomic() ensures all-or-nothing
    - Level 3: select_for_update() prevents double-selling
    '''
    
    # Level 2: Database transaction (all or nothing)
    with transaction.atomic():
        
        # Level 3: Row lock on the product
        product = Product.objects.select_for_update().get(id=product_id)
        
        # Check stock
        if product.stock < quantity:
            raise InsufficientStockError("Not enough stock")
        
        # Update stock (protected by row lock)
        product.stock -= quantity
        product.save()
        
        # Create order (part of same transaction)
        order = Order.objects.create(
            user_id=user_id,
            product=product,
            quantity=quantity
        )
        
        # Level 1: Update cache (protected by mutex)
        inventory_cache.set(product_id, product.stock)
        
        return order
    
    # Transaction commits here - if any error above, everything rolls back
"""


# ═══════════════════════════════════════════════════════════════════════════════
# POSTGRESQL ISOLATION LEVELS (BONUS)
# ═══════════════════════════════════════════════════════════════════════════════

"""
PostgreSQL has different isolation levels that control how transactions
see each other's changes:

┌─────────────────────┬───────────────────────────────────────────────────────┐
│ Isolation Level     │ What happens                                          │
├─────────────────────┼───────────────────────────────────────────────────────┤
│ READ UNCOMMITTED    │ Can see uncommitted changes from other transactions   │
│                     │ (PostgreSQL treats this as READ COMMITTED)            │
├─────────────────────┼───────────────────────────────────────────────────────┤
│ READ COMMITTED      │ Only sees committed changes (DEFAULT in PostgreSQL)   │
│                     │ Each query sees a new snapshot                        │
├─────────────────────┼───────────────────────────────────────────────────────┤
│ REPEATABLE READ     │ Sees the same data throughout the transaction         │
│                     │ Snapshot taken at first query                         │
├─────────────────────┼───────────────────────────────────────────────────────┤
│ SERIALIZABLE        │ Transactions behave as if run one at a time           │
│                     │ Strictest, may fail with serialization errors         │
└─────────────────────┴───────────────────────────────────────────────────────┘

Example with READ COMMITTED (default):

# Transaction 1                    # Transaction 2
BEGIN;                             BEGIN;
SELECT balance FROM accounts       
  WHERE id = 1;  # sees 100
                                   UPDATE accounts SET balance = 50
                                     WHERE id = 1;
                                   COMMIT;
                                   
SELECT balance FROM accounts
  WHERE id = 1;  # sees 50! (changed)
COMMIT;

# With REPEATABLE READ, Transaction 1 would still see 100 in the second query.
"""


# ═══════════════════════════════════════════════════════════════════════════════
# WHEN TO USE WHAT?
# ═══════════════════════════════════════════════════════════════════════════════

"""
┌─────────────────────────────────────────────────────────────────────────────┐
│ DECISION TREE                                                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ Q: Is the data in a DATABASE or IN-MEMORY?                                  │
│                                                                             │
│ ├─► DATABASE                                                                │
│ │   │                                                                       │
│ │   ├─► Need multiple operations to be atomic?                              │
│ │   │   └─► Use transaction.atomic()                                        │
│ │   │                                                                       │
│ │   └─► Need to prevent concurrent modification of same row?                │
│ │       └─► Use select_for_update()                                         │
│ │                                                                           │
│ └─► IN-MEMORY (Python dicts, objects, caches)                               │
│     │                                                                       │
│     └─► Multiple threads accessing the same data?                           │
│         └─► Use threading.Lock() or threading.RLock()                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘


┌─────────────────────────────────────────────────────────────────────────────┐
│ COMMON SCENARIOS                                                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ 1. MONEY TRANSFER                                                           │
│    └─► transaction.atomic() (all-or-nothing)                                │
│                                                                             │
│ 2. BUYING LIMITED STOCK                                                     │
│    └─► transaction.atomic() + select_for_update() (prevent overselling)     │
│                                                                             │
│ 3. UPDATING APPLICATION CACHE                                               │
│    └─► threading.Lock() (protect in-memory data)                            │
│                                                                             │
│ 4. RATE LIMITING (in-memory counter)                                        │
│    └─► threading.Lock() (protect counter)                                   │
│                                                                             │
│ 5. CREATING USER + PROFILE + SETTINGS                                       │
│    └─► transaction.atomic() (all must succeed)                              │
│                                                                             │
│ 6. INCREMENTING PAGE VIEW COUNT                                             │
│    └─► F() expressions (database handles atomically)                        │
│        PageView.objects.filter(id=1).update(count=F('count') + 1)          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
"""


if __name__ == "__main__":
    print("\n" + "█" * 60)
    print("  MUTEX vs TRANSACTION vs ROW LOCK")
    print("█" * 60)
    
    demo_unsafe_counter()
    demo_safe_counter()
    
    print("=" * 60)
    print("KEY TAKEAWAYS")
    print("=" * 60)
    print("""
1. APPLICATION MUTEX (threading.Lock)
   → Protects IN-MEMORY data (Python objects)
   → Used in YOUR code
   → Example: Cache, counters, shared objects

2. DATABASE TRANSACTION (transaction.atomic)
   → Groups SQL operations into atomic unit
   → All succeed or all fail (no partial state)
   → Example: Money transfer, order creation

3. DATABASE ROW LOCK (select_for_update)
   → Locks specific ROWS in database
   → Other transactions WAIT to modify same row
   → Example: Limited stock purchase, seat booking

4. THEY WORK TOGETHER:
   → Mutex for application-level thread safety
   → Transaction for database atomicity
   → Row lock for concurrent row access
""")


