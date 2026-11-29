# E-commerce Architecture: Regular Shopping and Flash Sales at 1M req/s

One platform that handles everyday shopping, big sale days, and flash sales. To keep it simple, **all stock sits in one place** (one warehouse).

This is a plausible design for explaining at interview depth. It is **not** how Amazon, Flipkart, or Walmart actually build it; they don't publish that. The inventory model borrows ideas from Shopify's public write-up on moving reservations from Redis to MySQL ([Shopify Engineering](https://shopify.engineering/scaling-inventory-reservations)). The tables below are our own adaptation, not Shopify's actual schema.

**How to read the code:** SQL is PostgreSQL. Python is illustrative pseudo-code, not a real library.

---

## 1. Functional requirements

1. Browse and search products, and see the price and an "in stock" status.
2. Add items to a cart. A cart does **not** hold stock.
3. Checkout: hold the item for a few minutes while the shopper pays.
4. Pay through external payment providers.
5. Turn a paid hold into a sale and create the order.
6. Run different kinds of sale on the same platform:
   - **Regular:** normal price, no limit.
   - **Sale day (e.g. Black Friday):** special price, stock set aside, optional per-person limit.
   - **Flash sale:** e.g. 10,000 units, a waiting room, a per-person limit, and a short hold.

## 2. Non-functional requirements

| Requirement | Target |
|---|---|
| Traffic | **200K req/s normal, 1M req/s peak** (all requests at the edge) |
| Correctness | **Never oversell.** Never charge twice. Per-person limits always hold. |
| Latency | Product page under 100 ms (mostly cache). Checkout hold under 200 ms p99. |
| Availability | Browsing stays up even if checkout struggles. If unsure about stock, **pause sales rather than oversell**. |
| Isolation | A flash sale must not slow down regular checkout. |
| Fairness | Flash buyers get a fair place in line, and bots are filtered. |

### Where the 1M req/s comes from (assumption)

| Request type | Share | At 1M peak | At 200K normal |
|---|---:|---:|---:|
| Browse, product page, search | 80% | 800K | 160K |
| Cart | 8% | 80K | 16K |
| Flash waiting-room status | 8% | 80K | ~0 |
| Checkout (hold attempts) | 2% | 20K | 4K |
| Payment calls and webhooks | 1% | 10K | 2K |
| Login, account, other | 1% | 10K | 2K |

**The key point:** about 90% of traffic is reads, and only about 2% writes to inventory. The design problem is **serving huge reads cheaply while protecting a small write path that must be correct**.

---

## 3. Entities (final models)

### The big idea in one picture

- A **pool** is a labelled bin of stock: "Flash sale: 10,000 shoes".
- The bin's available units are kept as **loose coins in a jar** (`reservation_unit`). One row is one unit you can grab right now.
- At checkout you grab coins and get an **IOU receipt** (`reservation`) with a 3-minute timer.
- You also have **your line on the guest list** (`purchase_limit_usage`), which counts how many you hold and have bought.
- A **replenisher** keeps refilling the jar from the bin, calculating from scratch how many coins are missing.

### 3.1 Catalog and selling

**`product`** (the shop-window display)
- **Fields:** product_id PK, name, description, status
- **What it is:** the thing customers browse, e.g. "Pulse Running Shoe". It has no price and no stock.

**`sku`** (the exact item on the shelf)
- **Fields:** sku_id PK, product_id FK, attributes (size, color), status
- **What it is:** "Pulse, black, size 9". This is what we count and ship.
- **Without it:** you can't tell whether size 9 is in stock.

**`offer`** (the price tag)
- **Fields:** offer_id PK, sku_id FK, pool_id FK, price, starts_at, ends_at, priority, status
- **What it is:** "₹7,000 in the flash sale, paid for from the flash pool". The same SKU can carry a ₹10,000 regular tag at the same time.
- **Why it has `pool_id`:** the tag says which bin pays for it, so flash buyers can never take regular stock.
- **Why it has `priority`:** when several tags are live, the highest-priority open one is shown.

### 3.2 Inventory

**`sku_inventory`** (the stock room's master count)
- **Fields:** sku_id PK, total_qty, unallocated_qty
- **What it is:** "We own 50,000 size-9 shoes, and 0 of them are not assigned to any bin."
- **When it changes:** only when stock arrives or is assigned to a pool. **Never during checkout.**

**`inventory_pool`** (the labelled bin and its rules)
- **Fields:** pool_id PK, sku_id FK, type (regular / black_friday / flash), allocated_qty, token_cap, admission_mode (none / waiting_room), status (preparing / open / paused / closed)
- **What it is:** "Flash sale bin: 10,000 shoes. Keep at most `token_cap` coins in the jar at once."
- **Why there's no `sold_qty` or "remaining" counter:** every checkout and payment would have to update it, which makes this one row a hotspot. These numbers are **computed** instead:

```text
sold            = SUM(qty) of reservations with status 'claimed'
on hold         = SUM(qty) of reservations with status 'active'
in jar          = COUNT(*) of reservation_unit rows
not yet minted  = allocated_qty − sold − on hold − in jar
```

- **When it changes:** only when someone sets up, resizes, opens, or closes the sale. Checkout only reads it, and in PostgreSQL readers never block writers.

**`reservation_unit`** (loose coins in the jar)
- **Fields:** (pool_id, unit_id) PK, nothing else
- **What it is:** each row is one unit someone can grab right now. With `token_cap = 1,000`, the jar holds up to 1,000 coins even if the bin has 10,000 units.
- **Why there are no other fields:** a coin doesn't care about price, buyer, or timer. Its existence is the available unit.
- **Why the key starts with `pool_id`:** the database goes straight to this pool's coins. In MySQL, Shopify found this also halves the locks per unit; in PostgreSQL the primary-key index gives the same direct lookup.

**`reservation`** (the IOU receipt)
- **Fields:** reservation_id PK, checkout_id, account_id, pool_id FK, qty, status (active / claimed / released), expires_at, created_at
- **Constraints:** UQ(checkout_id, pool_id); index on (pool_id, status, expires_at)
- **What it is:** "Priya took 2 units from Pool 50 at 22:00, and her hold ends at 22:03."
- **Why we need it after deleting coins:** the deleted coins can't be grabbed by anyone else, but we still need to know **who** took them and **when the timer runs out**.
- **Why one row and not one per unit:** units are interchangeable, so one summary row with `qty = 2` is enough.
- **Why the unique `(checkout_id, pool_id)`:** a double-click or network retry finds the existing receipt instead of taking 4 units.

| Event | Status | Effect on the counts |
|---|---|---|
| Checkout succeeds | `active` | Counts as "on hold" |
| Payment succeeds | `claimed` | Counts as "sold", permanently (even if later refunded) |
| Payment fails, shopper cancels, or expiry | `released` | Drops out of both sums, so the next replenish mints those units again |

### 3.3 Limits and admission

**`limit_rule`** (the sign on the bin)
- **Fields:** limit_rule_id PK, pool_id FK, max_per_account
- **What it is:** "Max 2 per customer" for the flash pool. A regular pool has no rule.

**`purchase_limit_usage`** (your line on the guest list)
- **Fields:** (limit_rule_id, account_id) PK, on_hold_qty, bought_qty
- **What it is:** "Priya: 2 on hold, 0 bought". There is one row per person per rule, whatever the limit.
- **Why we need it:** Priya's phone and laptop can grab *different* coins at the same instant, and coins can't stop that. Checkout **locks her row first**, so her two devices run one after the other, and checks `on_hold + bought + requested ≤ max`.
- **Why it isn't a hotspot:** each row belongs to one person, so only that person's own requests compete for it.

**`queue_ticket`** (your place in line, stored in Redis)
- **Fields:** pool_id, account_id, position, status (waiting / admitted), grant_expires_at
- **What it is:** "Priya is number 48,213 in line." It holds no stock. When she's admitted she gets a short-lived **grant** that lets her call checkout.

### 3.4 Orders and payments

**`customer_order`** (the bill)
- **Fields:** order_id PK, account_id, checkout_id UQ, total, status (pending_payment / paid / cancelled)

**`order_item`** (a line on the bill)
- **Fields:** order_item_id PK, order_id FK, offer_id FK, sku_id, qty, unit_price
- `unit_price` is copied from the offer, so a later price change doesn't rewrite her bill.

**`payment_attempt`** (our note of talking to the bank)
- **Fields:** payment_id PK, order_id FK, provider_ref, idempotency_key UQ, amount, status (pending / succeeded / failed / refunded)
- `idempotency_key` means a retry never charges twice.

**`payment_event`** (the bank's letters, de-duplicated)
- **Fields:** (provider, provider_event_id) PK, payment_id, type, received_at, processed_at
- Banks can send the same webhook twice, and this table makes the second copy a no-op.

**`outbox_message`** (the "tell others later" tray)
- **Fields:** message_id PK, topic, payload, created_at, published_at
- It is written in the same transaction as a change, and a relay publishes it to Kafka.

### 3.5 How the numbers always add up

```text
sku_inventory.total_qty = unallocated_qty + SUM(allocated_qty of that SKU's pools)

pool.allocated_qty      =  COUNT(reservation_unit rows)          -- in the jar
                        +  SUM(qty WHERE status = 'active')       -- on hold
                        +  SUM(qty WHERE status = 'claimed')      -- sold
                        +  not yet minted                         -- still in the bin
```

**Example: one shoe SKU, 50,000 units**

| Row | Values |
|---|---|
| `sku_inventory` | total 50,000, unallocated 0 |
| Regular pool | allocated 40,000, token_cap 1,000. The jar holds 1,000 coins; 39,000 are not yet minted. |
| Flash pool | allocated 10,000, token_cap 10,000. All 10,000 coins are minted before the sale. |

### 3.6 Which rows each action writes

| Action | Rows written | Pool row written? |
|---|---|---|
| Checkout | Delete N coins, insert 1 receipt, update the buyer's own usage row | **No** |
| Payment succeeds | Receipt becomes `claimed`; buyer's usage row | **No** |
| Payment fails or expires | Receipt becomes `released`; buyer's usage row | **No** |
| Replenish (background) | Insert new coins | **No** (read only) |
| Set up or resize a sale | Pool and `sku_inventory` | Yes, rarely |

Every write on the hot path lands on a coin, a receipt, or one person's own row. **No row is shared by everyone.**

---

## 4. APIs

| API | What it does |
|---|---|
| `GET /products/{id}` | Product, offers, and an availability hint. Cached. |
| `GET /search?q=` | Search results. |
| `PUT /cart/items` | Add, update, or remove cart items. No stock held. |
| `POST /flash/{pool_id}/queue` | Join the waiting room. Returns a ticket. |
| `GET /flash/{pool_id}/queue/status` | Waiting or admitted. When admitted, returns a short-lived grant. |
| `POST /checkouts` (header `Idempotency-Key`) | Hold stock and create a pending order. Returns `checkout_id` and `expires_at`. Flash checkouts must include the grant. |
| `POST /checkouts/{id}/payments` | Start paying for that hold. |
| `POST /webhooks/{provider}` | The provider reports a payment result. |
| `GET /orders/{id}` | Order and payment status. This is the source of truth, not the browser redirect. |

Every write API takes an idempotency key, so a retry after a timeout gets the same result instead of doing the work twice.

```http
POST /checkouts
Idempotency-Key: 7f3c-priya-phone-001
{ "offer_id": "offer_flash_shoe", "qty": 2, "grant": "g_abc123" }

201 Created
{ "checkout_id": "chk_91", "status": "holding", "expires_at": "2026-11-29T22:03:00Z" }
```

---

## 5. High-level design (version 1)

![Version 1 architecture](hld-v1.png)

The simple version is a load balancer, a few services, and **one PostgreSQL database** holding everything. Checkout is one transaction: check the limit, grab coins, write the receipt and the pending order, then commit.

This version is **correct** and easy to explain, but it doesn't survive 1M req/s. The deep dives below show what breaks and what we add. The inventory rules from section 3 stay the same throughout; only where things run changes.

---

## 6. Deep dives: what breaks at scale, and what we add

### 6.1 Reads drown the database

**Problem:** 800K browse and search req/s against one database is impossible.

**Example:** a single PostgreSQL primary might serve tens of thousands of simple reads per second. 800K is far beyond that, and every checkout would queue behind browse traffic.

**Fix:**
- **CDN** for images, pages, and product JSON. Product data changes rarely, so a ~90% hit rate is realistic, which leaves about 80K req/s reaching our servers.
- **Redis cache** in front of the catalog database, with **read replicas** for cache misses.
- **Search index** (Elasticsearch) for search instead of SQL `LIKE`.

```python
def get_product(product_id):
    key = f"product:{product_id}"
    cached = redis.get(key)
    if cached:
        return cached                                   # ~95% of origin reads end here
    product = catalog_replica.query("SELECT ... FROM product JOIN sku ... WHERE product_id = %s", product_id)
    redis.set(key, product, ex=300)                     # 5-minute TTL; catalog changes rarely
    return product
```

### 6.2 "In stock?" on every page would hammer inventory

**Problem:** if every product view asked the inventory database "how many left?", 800K reads would land on the one place we most need to keep calm.

**Fix:** an **availability hint** in Redis, one small value per offer. A background job recomputes it every second or two from the inventory shard, and product pages read only the hint.

```sql
-- run per pool by a background job, NOT by product pages
SELECT
  (SELECT COUNT(*) FROM reservation_unit WHERE pool_id = :p)                                AS in_jar,
  (SELECT COALESCE(SUM(qty),0) FROM reservation WHERE pool_id = :p AND status = 'active')   AS on_hold,
  (SELECT COALESCE(SUM(qty),0) FROM reservation WHERE pool_id = :p AND status = 'claimed')  AS sold,
  allocated_qty
FROM inventory_pool WHERE pool_id = :p;
```

```python
def hint(in_jar, on_hold, sold, allocated):
    free = allocated - sold - on_hold          # coins in jar + not yet minted
    if free > 100:  return "in_stock"
    if free > 0:    return "low_stock"
    if on_hold > 0: return "all_reserved"      # some holds may expire and come back
    return "sold_out"

redis.set(f"avail:{offer_id}", hint(...), ex=5)
```

**Trade-off:** the hint can be a few seconds stale. That's fine, because checkout does the real check. The page is a hint, never a promise.

### 6.3 Inventory writes: the hot-row problem, and why we use coins

**Problem 1: one row per item becomes one queue.** Suppose the flash shoe were stored as a single row, `available = 10000`. Every checkout does "take 2 if available ≥ 2" on that row, and the database lets only one transaction change a row at a time.

```text
If each checkout holds the row lock for ~2 ms:
1 row  →  ~500 checkouts per second, maximum
```

With 2,000 admitted shoppers per second, 1,500 of them wait in line on one lock. Latency jumps to seconds, requests time out and retry, and things get worse.

**Fix: one row per unit, grabbed with `SKIP LOCKED`.** Instead of one counter, the jar holds many coin rows. Each shopper grabs whichever coins nobody else is currently holding, so nobody waits.

```text
reservation_unit                         Priya (qty 2) and Rahul (qty 1) arrive together
pool_id  unit_id
50       1   ← Priya locks it
50       2   ← Priya locks it
50       3   ← Rahul: 1 and 2 are locked, SKIP them, lock 3
50       4
...
```

```sql
-- "Give me 2 coins nobody else is holding, and remove them from the jar"
DELETE FROM reservation_unit
WHERE (pool_id, unit_id) IN (
    SELECT pool_id, unit_id
    FROM reservation_unit
    WHERE pool_id = :pool_id
    ORDER BY unit_id
    LIMIT :qty
    FOR UPDATE SKIP LOCKED          -- don't wait for coins someone else is grabbing
)
RETURNING unit_id;
```

If fewer than `qty` coins come back, roll back so the grabbed coins return to the jar, and see 6.5 for what to tell the shopper.

**Why coins rather than our earlier "100 buckets of 100":** both are correct. Coins fit a one-or-two-per-order flash sale exactly, `SKIP LOCKED` removes the "pick a random bucket and retry" logic, and there's a public large-scale precedent (Shopify).

**Problem 2: 20K holds per second is too much for one database.** Suppose one primary comfortably runs about 5,000 short write transactions per second (a planning assumption, not a benchmark). We would need four times that.

**Fix: shard by `pool_id`.** Each pool lives on exactly one shard, together with its coins, receipts, and limit-usage rows. A checkout touches only that shard, so it stays **one local transaction**.

```python
SHARD_MAP = {"pool_50_flash_shoe": "inv-flash-01"}        # explicit placement for hot pools

def shard_for(pool_id):
    return SHARD_MAP.get(pool_id) or f"inv-shard-{hash(pool_id) % 16:02d}"
```

| Shard key | What happens |
|---|---|
| `pool_id` ✅ | Coins, receipts, and usage for a pool are together, so checkout is one local transaction. |
| `account_id` | Priya's receipt would be on "her" shard, but the coins are shared by everyone. Every checkout would cross shards. |
| `unit_id` | Coins for one pool would be scattered, so one grab would touch many shards. |

**Problem 3: the flash sale slows down unrelated items.** If the flash pool hashes onto a shard that also hosts 2,000 regular pools, the opening rush uses up that shard's CPU and connections. Someone buying a kettle waits 3 seconds.

**Fix:** give the hot pool its **own shard** (`inv-flash-01` above). The flash rush can max it out without touching anyone else.

**Why not keep stock in Redis?**

```text
Crash between steps:            Redis failover:
1. Redis DECR stock → 9,998     Primary takes the last 40 units, dies before
2. App crashes before writing   copying them. Replica takes over still showing 40.
   the receipt                  We sell those 40 again → OVERSOLD.
→ 2 units vanish (undersold)
```

Shopify describes the same class of problem: Redis and the database disagreeing after a failure, causing overselling or underselling. They moved reservations into the same database as the ledger. We do the same: **grabbing coins and writing the receipt happen in one PostgreSQL transaction, so either both happen or neither does.** Redis stays for the waiting room, rate limits, and hints.

### 6.4 The checkout transaction, step by step

This runs on the pool's shard. Locks are always taken in the **same order** (usage row, then coins, then receipt). Shopify fixed deadlocks the same way, by making every operation touch tables in one consistent order.

```python
def reserve(pool_id, account_id, checkout_id, qty):
    db = connect(shard_for(pool_id))
    with db.transaction():                                   # PostgreSQL default: READ COMMITTED

        # 1. Seen this checkout before? Return the same receipt.
        existing = db.one("SELECT * FROM reservation WHERE checkout_id = %s AND pool_id = %s",
                          checkout_id, pool_id)
        if existing:
            return existing

        # 2. Is the sale open? (read only, never blocks)
        pool = db.one("SELECT status FROM inventory_pool WHERE pool_id = %s", pool_id)
        if pool.status != "open":
            raise SaleNotOpen()

        # 3. Per-person limit: lock MY guest-list row so my phone and laptop take turns.
        rule = db.one("SELECT * FROM limit_rule WHERE pool_id = %s", pool_id)
        if rule:
            db.run("""INSERT INTO purchase_limit_usage (limit_rule_id, account_id, on_hold_qty, bought_qty)
                      VALUES (%s, %s, 0, 0) ON CONFLICT DO NOTHING""", rule.id, account_id)
            usage = db.one("""SELECT on_hold_qty, bought_qty FROM purchase_limit_usage
                              WHERE limit_rule_id = %s AND account_id = %s
                              FOR UPDATE""", rule.id, account_id)
            if usage.on_hold_qty + usage.bought_qty + qty > rule.max_per_account:
                raise LimitReached()

        # 4. Grab coins nobody else is holding.
        grabbed = db.all("""DELETE FROM reservation_unit
                            WHERE (pool_id, unit_id) IN (
                                SELECT pool_id, unit_id FROM reservation_unit
                                WHERE pool_id = %s ORDER BY unit_id LIMIT %s
                                FOR UPDATE SKIP LOCKED)
                            RETURNING unit_id""", pool_id, qty)
        if len(grabbed) < qty:
            raise JarEmpty()               # transaction rolls back, so coins go back in the jar

        # 5. Write the IOU receipt.
        res = db.one("""INSERT INTO reservation (checkout_id, account_id, pool_id, qty, status, expires_at)
                        VALUES (%s, %s, %s, %s, 'active', now() + interval '3 minutes')
                        RETURNING *""", checkout_id, account_id, pool_id, qty)

        # 6. Update my guest-list counts.
        if rule:
            db.run("""UPDATE purchase_limit_usage SET on_hold_qty = on_hold_qty + %s
                      WHERE limit_rule_id = %s AND account_id = %s""", qty, rule.id, account_id)
        return res
```

If two retries with the same `checkout_id` race past step 1 together, the unique key on `reservation` makes one insert fail. That transaction rolls back, its coins return to the jar, and the caller re-reads and returns the receipt that won.

**What happens in common cases** (flash pool, max 2 per person):

| Who | What happens | Rows written |
|---|---|---|
| Priya, phone, qty 2 | New usage row (0/0), grabs coins 1–2, receipt R1 | 2 coins deleted, R1 inserted, usage 2/0 |
| Rahul, qty 1, same instant | His own usage row; skips locked coins 1–2 and grabs coin 3; receipt R2 | 1 coin deleted, R2 inserted |
| Priya, laptop, qty 1 | Waits for her own usage row; sees 2 + 0 + 1 > 2 | **Rejected**, no coins touched |
| Priya's phone retries after a timeout | Step 1 finds R1 | Nothing; returns R1 |

### 6.5 The replenisher: refilling the jar from scratch

**Problem:** the jar holds at most `token_cap` coins. As people grab them, it empties, and released holds need to come back as coins.

**Fix:** a replenisher works out **from scratch** how many coins are missing and mints them. No running counter is ever updated, so the pool row is never written.

```text
can_mint = allocated_qty − sold − on_hold − in_jar
to_mint  = min(can_mint, token_cap − in_jar)
```

**Example:**

| | Value |
|---|---:|
| allocated_qty | 10,000 |
| sold (claimed) | 7,950 |
| on hold (active) | 1,200 |
| in jar | 50 |
| **can_mint** | 10,000 − 7,950 − 1,200 − 50 = **800** |
| to_mint | min(800, 1,000 − 50) = **800** |

When Priya's payment fails, only her receipt changes (`active` → `released`). On the next run, "on hold" is 2 lower, so `can_mint` is 2 higher and 2 fresh coins appear. Nobody touched the pool row.

```python
def replenish(pool_id):
    db = connect(shard_for(pool_id))
    with db.transaction():
        # Only ONE replenisher per pool at a time. If two ran together, both would mint the same 800.
        if not db.one("SELECT pg_try_advisory_xact_lock(%s)", pool_lock_id(pool_id)):
            return                                       # someone else is already refilling

        # One statement = one consistent snapshot of jar + receipts.
        row = db.one("""
            SELECT p.allocated_qty, p.token_cap,
                   (SELECT COUNT(*) FROM reservation_unit u WHERE u.pool_id = p.pool_id)      AS in_jar,
                   (SELECT COALESCE(SUM(qty),0) FROM reservation r
                     WHERE r.pool_id = p.pool_id AND r.status IN ('active','claimed'))       AS held_or_sold
            FROM inventory_pool p WHERE p.pool_id = %s""", pool_id)

        can_mint = row.allocated_qty - row.held_or_sold - row.in_jar
        to_mint  = min(can_mint, row.token_cap - row.in_jar)
        if to_mint <= 0:
            return

        db.run("""INSERT INTO reservation_unit (pool_id, unit_id)
                  SELECT %s, nextval('unit_id_seq') FROM generate_series(1, %s)""", pool_id, to_mint)
```

**Two safety rules (without them it can oversell):**

1. **Count every `active` receipt, even if its timer has passed.** Only `released` receipts stop counting. Otherwise a payment confirming at 22:02:59.9 and a replenisher running at 22:03:00.1 (which sees the hold as expired) could both win. The units would be sold *and* back in the jar. Units return only after the expiry worker flips the receipt to `released` (6.9), and that worker and the payment claim lock the same receipt row, so only one can win.
2. **Compute it in one statement, under the per-pool lock.** Two separate queries could miss a checkout that happens between them (coin already deleted, receipt not yet counted), making `can_mint` one too high. While the replenisher runs, checkouts move coins into holds, claims move holds into sold, and releases only *lower* the true number. None of them can make the computed number unsafe.

**When it runs:** every few hundred milliseconds per open pool, and also when a checkout finds the jar empty but `can_mint > 0`. Shopify does a similar inline refill, letting one request refill while others wait. For the flash pool we mint all 10,000 coins **before** the sale, so during the rush the replenisher only re-mints released units.

**What to tell a shopper when the jar is empty:**

| Jar | On hold | can_mint | Shopper sees |
|---|---|---|---|
| empty | any | > 0 | Refill now, then retry once |
| empty | > 0 | 0 | "All units reserved. Some may free up shortly." |
| empty | 0 | 0 | **Sold out** |

### 6.6 The flash spike: millions arrive in the same second

**Problem:** even on its own shard, the flash pool can't take millions of checkout attempts, and almost all of them would fail anyway, since only 10,000 units exist.

**Fix: filter at the edge, queue, and admit in batches.**

- **Edge:** a WAF, bot detection, and rate limits per account, device, and network drop junk before it costs anything.
- **Waiting room (Redis):** people join before the sale opens. When entry closes, each gets a **random** position, so the fastest internet doesn't win.

```python
# Joining (before the sale): random score = fair, not fastest-click-wins
redis.zadd(f"queue:{pool_id}", {account_id: random.random()}, nx=True)   # nx: joining twice does nothing
```

- **Admission controller:** every second it looks at how much stock is free and lets in a matching batch.

```python
def admit_batch(pool_id):
    s = inventory_stats(pool_id)                          # in_jar, on_hold, can_mint from the shard
    free = s.in_jar + s.can_mint
    batch = min(MAX_BATCH, int(free * 1.2))               # a little extra, since some won't buy
    for account_id, _ in redis.zpopmin(f"queue:{pool_id}", batch):
        redis.set(f"grant:{pool_id}:{account_id}", "ok", ex=120)   # 2-minute pass to call checkout
```

- **Checkout requires the grant:** `if not redis.get(f"grant:{pool_id}:{acct}"): reject`. Using Redis here is safe because the grant only decides who may *try*. Stock correctness is still decided in PostgreSQL.
- **Status polls** come from the edge, with the client told how long to wait plus some random jitter. Without jitter, 20 million clients polling every second would be 20 million req/s even if nobody buys.

**Result:** the flash shard sees perhaps **1,000–2,000 checkouts per second**. That rate is set by admission, not demand, and it's plenty for 10,000 units.

### 6.7 Orders and carts outgrow the database

**Problem:** 20K checkouts per second, each writing order rows, is too much for one database, and carts are read and written constantly.

**Fix:**
- **Orders sharded by `account_id`**, so "my orders" stays on one shard.
- **Carts in a key-value store** (DynamoDB- or Cassandra-like) keyed by account. Carts need no joins and hold no stock.

### 6.8 Inventory and orders now live on different shards

**Problem:** version 1 wrote the receipt and the order in one transaction. Now inventory is sharded by pool and orders by account, so they usually live on different databases. One transaction can no longer cover both.

**Fix:** a **checkout orchestrator** runs the steps one by one, each made safe to retry by using the same `checkout_id`:

```python
def checkout(account_id, offer, qty, idempotency_key, grant):
    checkout_id = stable_id(account_id, idempotency_key)        # same key → same checkout_id

    # 1. Pending order on the ORDER shard (insert-or-return-existing on checkout_id)
    order = orders.create_pending(checkout_id, account_id, offer, qty)

    # 2. Hold stock on the INVENTORY shard (6.4; returns the existing receipt on retry)
    res = inventory.reserve(offer.pool_id, account_id, checkout_id, qty)

    # 3. Remember the deadline on the order
    orders.mark_holding(checkout_id, res.expires_at)
    return {"checkout_id": checkout_id, "expires_at": res.expires_at}
```

If the orchestrator crashes after step 2, a retry with the same key repeats safely. If nobody retries, the hold simply **expires** and the stock comes back. The timer is our safety net, so a crash can never lock stock forever.

### 6.9 Payments, claim, and expiry

**Problem:** providers take seconds, time out, and send duplicate or late webhooks. Calling them inside a database transaction would hold connections and locks for seconds.

**Fix: hold first, pay outside any transaction, then claim.**

```python
def pay(checkout_id):
    attempt = payments.create(checkout_id, idempotency_key=f"pay:{checkout_id}")   # retry = same charge
    provider.charge(attempt.amount, idempotency_key=attempt.idempotency_key)        # NOT inside a DB transaction

def on_webhook(event):
    inserted = db.run("""INSERT INTO payment_event (provider, provider_event_id, payment_id, type, received_at)
                         VALUES (%s, %s, %s, %s, now()) ON CONFLICT DO NOTHING""", ...)
    if not inserted:
        return                                       # duplicate letter from the bank: ignore
    if event.type == "payment_succeeded":
        ok = inventory.claim(event.reservation_id)
        if ok: orders.mark_paid(event.checkout_id)
        else:  payments.refund(event.payment_id)     # hold had already expired: refund, never steal stock
    elif event.type == "payment_failed":
        inventory.release(event.reservation_id, reason="payment_failed")
```

**Claim (payment succeeded):** lock the guest-list row, then the receipt. Claim only if the receipt is still active and on time.

```sql
BEGIN;
SELECT * FROM purchase_limit_usage WHERE limit_rule_id = :rule AND account_id = :acct FOR UPDATE;
SELECT * FROM reservation WHERE reservation_id = :r FOR UPDATE;
-- continue only if status = 'active' AND expires_at > clock_timestamp()
UPDATE reservation SET status = 'claimed' WHERE reservation_id = :r;
UPDATE purchase_limit_usage SET on_hold_qty = on_hold_qty - :qty, bought_qty = bought_qty + :qty
 WHERE limit_rule_id = :rule AND account_id = :acct;
INSERT INTO outbox_message (topic, payload) VALUES ('reservation.claimed', :json);
COMMIT;
```

**Release (payment failed, cancelled, or expired):** same locks. Only the receipt and the usage row change. **No coins are inserted here**, because the replenisher mints them on its next run; if release also inserted coins, units would be minted twice.

```sql
BEGIN;
SELECT * FROM purchase_limit_usage WHERE limit_rule_id = :rule AND account_id = :acct FOR UPDATE;
SELECT * FROM reservation WHERE reservation_id = :r FOR UPDATE;
-- continue only if status = 'active'; otherwise someone already resolved it, so do nothing
UPDATE reservation SET status = 'released' WHERE reservation_id = :r;
UPDATE purchase_limit_usage SET on_hold_qty = on_hold_qty - :qty
 WHERE limit_rule_id = :rule AND account_id = :acct;
COMMIT;
```

**Expiry worker:** one per shard. It finds overdue holds using the (pool_id, status, expires_at) index and releases each one.

```python
def expire_overdue(pool_id):
    due = db.all("""SELECT reservation_id FROM reservation
                    WHERE pool_id = %s AND status = 'active' AND expires_at < now()
                    ORDER BY expires_at LIMIT 500""", pool_id)
    for r in due:
        inventory.release(r.reservation_id, reason="expired")    # one small transaction each
```

**The race on the last second.** Priya's payment arrives at 22:02:59.9, and the expiry worker reaches her receipt at 22:03:00.1. Both lock the **same receipt row**, so they run one after the other:
- If **claim** goes first, the receipt becomes `claimed`. The worker then sees "not active" and does nothing.
- If the **worker** goes first, the receipt becomes `released`. The claim then sees "not active", returns false, and Priya is refunded.

Either way, the unit is counted exactly once.

**Priya's whole journey, with the counts** (flash pool, max 2):

| Time | Event | Jar | On hold | Sold | Priya's usage (hold/bought) |
|---|---|---:|---:|---:|---|
| 22:00 | Checkout qty 2 (R1) | 9,998 | 2 | 0 | 2 / 0 |
| 22:03 | Doesn't pay; expiry releases R1 | 9,998 | 0 | 0 | 0 / 0 |
| 22:03.5 | Replenisher mints 2 | 10,000 | 0 | 0 | 0 / 0 |
| 22:05 | Checkout qty 2 again (R2) | 9,998 | 2 | 0 | 2 / 0 |
| 22:06 | Pays; R2 claimed | 9,998 | 0 | 2 | 0 / 2 |
| 22:07 | Tries again | rejected: 0 + 2 + 1 > 2 | | | |

### 6.10 Many systems need to hear about changes

**Problem:** search, the availability hint, fulfilment, emails, and analytics all care about claims and orders. Calling them all during checkout makes checkout slow and fragile.

**Fix:** write an **outbox row** in the same transaction as the change (see the claim SQL above). A relay publishes outbox rows to **Kafka**, and consumers update their own systems. If anything crashes, the outbox row is still there and gets sent later.

```python
def relay(shard):
    for msg in shard.all("SELECT * FROM outbox_message WHERE published_at IS NULL ORDER BY created_at LIMIT 1000"):
        kafka.send(msg.topic, msg.payload, key=msg.message_id)            # consumers de-dupe by message_id
        shard.run("UPDATE outbox_message SET published_at = now() WHERE message_id = %s", msg.message_id)
```

### 6.11 Connections and isolation (the lesson Shopify learned)

**Problem:** Shopify reports that its real ceiling wasn't the reservation query. It was **database connections** held too long elsewhere in checkout. A perfect query can't help if the app can't get a connection.

**Fix:**
- **Keep transactions tiny.** Never call payment providers, other services, or anything slow inside a database transaction.
- **Separate connection budgets** (e.g. through a pooler such as PgBouncer) for regular checkout, flash checkout, expiry, and the replenisher.
- **Tag queries** so you can see who holds connections, e.g. `/* conn_tag:flash_reserve */ DELETE FROM reservation_unit ...`.
- **Separate worker pools** for regular and flash checkout, plus the dedicated flash shard (6.3).
- **Load shedding by priority** at the gateway: drop recommendations first, protect checkout and payment.
- **Measure regular checkout latency** during every flash sale. It is a launch criterion.

### 6.12 A region or database fails

- **Reads are served everywhere:** CDN, caches, and search replicas.
- **Each inventory shard has one writer region** with a synchronous standby. On failover, fence off the old writer so it can't keep writing.
- **If you can't be sure the new writer has every committed hold, pause that pool's sales and reconcile.** Pausing is better than overselling.

---

## 7. Final architecture (after all deep dives)

![Final architecture](hld-final.png)

**One flash checkout, end to end:**

1. Priya loads the page from the **CDN**; the "in stock" badge comes from the **Redis availability hint**.
2. **Edge checks** filter bots, and she joins the **waiting room** with a random position.
3. The **admission controller** sees free stock and admits a batch, so Priya gets a 2-minute grant.
4. The **API gateway** routes her checkout to the **flash checkout workers**.
5. The **orchestrator** creates a pending order on the **order shard**, then calls the **inventory service**. On the **dedicated flash shard**, one transaction locks her usage row, grabs 2 coins with `SKIP LOCKED`, and writes receipt R1.
6. The **payment service** charges her through the provider, outside any transaction, with an idempotency key.
7. The provider's webhook lands in the **webhook inbox**. Claim marks R1 `claimed`, and an **outbox** row goes to **Kafka**, so consumers refresh the hint, search, and fulfilment.
8. If she never pays, the **expiry worker** releases R1 and the **replenisher** mints 2 fresh coins for the next person.

A **regular checkout** follows the same path without the waiting room or limit check, using the regular workers and regular shards. Its pool keeps about 1,000 coins in the jar, and the replenisher tops it up from the bin.

---

## 8. Version 1 vs final

| Concern | Version 1 | Final |
|---|---|---|
| Browse reads | Database | CDN, Redis, read replicas, search index |
| "In stock" on pages | Database | Redis hint recomputed from the shard every second or two |
| Hot item | One row, one lock | Coin rows grabbed with `SKIP LOCKED` |
| Inventory capacity | One database | Sharded by `pool_id`, plus a dedicated flash shard |
| "How many left" counters | Updated on every sale | Computed from scratch; pool row never written on the hot path |
| Flash spike | Hits checkout directly | Edge filtering, waiting room, admission in batches |
| Orders and carts | Same database | Orders sharded by account; carts in a key-value store |
| Checkout across databases | One transaction | Orchestrator, retry-safe `checkout_id`, hold expiry as safety net |
| Payments | Inline call | Outside transactions, idempotent, webhook inbox, refund if late |
| Downstream updates | Direct calls | Outbox, Kafka, consumers |
| Connections | Shared | Budgets per workload, tiny transactions, tagged queries |
| Failure | Single database | Multi-region reads, one writer per shard, pause rather than oversell |

**What never changes:** grabbing stock and writing the receipt happen together in one PostgreSQL transaction. A hold has a timer. A per-person row stops one person from taking too many. Payment turns a hold into a sale only while that hold is still active.

**Assumptions to validate:** the traffic mix, the ~90% CDN hit rate, ~5K write transactions/s per primary, the token cap of 1,000, and admission rates of 1–2K/s are planning numbers, not measurements. Load tests decide the real values. Test the opening rush, **the last few units**, and the expiry-versus-payment race.
