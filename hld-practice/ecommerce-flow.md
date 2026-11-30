# E-commerce LLD: How Each API Works, in Code

This is the code-level companion to [the architecture doc](ecommerce-architecture.md). It walks through every API operation and background job with pseudo-code that includes the real `if / else` branches.

Each step has two kinds of callout:

> **In production:** how a real system would harden this step.

> 🧠 **Remember:** the one-line lesson, phrased as "we do X so that Y can't happen".

The code is illustrative Python and PostgreSQL, not a real library. It is a plausible design, not Amazon's or Flipkart's actual code.

---

## 0. The whole journey at a glance

```text
FLASH SHOPPER                          SYSTEM
─────────────                          ──────
1. Join queue      POST /sales/{id}/queue-entries   → Redis sorted set (random place)
2. Poll status     GET  /sales/{id}/queue-entries/me → "waiting #48,213" ... "admitted + grant"
                                       [Admission controller pops a batch every second]
3. Buy             POST /orders  (+grant)           → hold coins (inventory shard), then create order (order shard)
4. Pay             POST /orders/{id}/payments       → provider call, outside any DB transaction
5. Bank replies    POST /webhooks/{provider}        → claim hold → order "paid"
                                                       or refund if hold already expired
6. Check           GET  /orders/{id}                → paid / pending_payment / cancelled

BACKGROUND JOBS: expiry worker (releases overdue holds) · replenisher (re-mints coins)
                 payment reconciler (resolves "unknown" payments) · outbox relay (events → Kafka)
```

A **regular shopper** skips steps 1 and 2. Everything else is identical.

**Tables** (from the architecture doc, section 3): `inventory_pool`, `reservation_unit` (coins), `reservation` (receipts), `limit_rule`, `purchase_limit_usage`, `customer_order`, `payment_attempt`, `payment_event`, `outbox_message`. `customer_order` also stores `pool_id`, `reservation_id`, and `hold_expires_at`.

---

## 1. Shared building blocks

### 1.1 Errors with one shape

```python
class ApiError(Exception):
    def __init__(self, http_status, code, message="", retry_after=None, cacheable=True):
        self.http_status, self.code, self.message = http_status, code, message
        self.retry_after = retry_after
        self.cacheable = cacheable           # may the idempotency layer store this answer?

    def to_response(self):
        body = {"code": self.code, "message": self.message}
        if self.retry_after:
            body["retry_after_seconds"] = self.retry_after
        return Response(self.http_status, body)

# Permanent answers: retrying with the same key will never change them.
LIMIT_REACHED = lambda: ApiError(409, "LIMIT_REACHED", "You've bought the maximum for this sale")
SOLD_OUT      = lambda: ApiError(410, "SOLD_OUT", "This item is sold out")
# Temporary answers: retrying later might succeed, so NEVER cache them.
ALL_RESERVED  = lambda s: ApiError(409, "ALL_RESERVED", "All units are on hold", retry_after=s, cacheable=False)
RATE_LIMITED  = lambda s: ApiError(429, "RATE_LIMITED", retry_after=s, cacheable=False)
```

### 1.2 Idempotency: the first line of defence against double clicks

```python
def idempotent(handler):
    def wrapper(req, *args):
        key = req.headers.get("Idempotency-Key")
        if not key:
            raise ApiError(400, "IDEMPOTENCY_KEY_REQUIRED")

        acct, body_hash = req.account_id, sha256(req.raw_body)
        record = idem_store.get(acct, key)

        if record:
            if record.body_hash != body_hash:
                raise ApiError(422, "IDEMPOTENCY_KEY_REUSED", "Same key, different request")
            if record.state == "in_progress":
                raise ApiError(409, "REQUEST_IN_PROGRESS", retry_after=1, cacheable=False)
            return record.response                       # replay the stored answer

        if not idem_store.start(acct, key, body_hash):   # insert-if-absent; lost a race with ourselves
            raise ApiError(409, "REQUEST_IN_PROGRESS", retry_after=1, cacheable=False)

        try:
            response = handler(req, *args)
            idem_store.finish(acct, key, response)       # store success
            return response
        except ApiError as e:
            if e.cacheable:
                idem_store.finish(acct, key, e.to_response())   # store permanent failure
            else:
                idem_store.clear(acct, key)                     # temporary failure: allow a retry
            raise
        except Exception:
            idem_store.clear(acct, key)                         # crash: allow a retry
            raise
    return wrapper
```

> **In production:** the idempotency store is a table in the order database (or Redis backed by it) with a TTL of about 24 hours. It's keyed by `(account_id, key)` so one shopper can't replay another's key.

> 🧠 **Remember:** this layer is a convenience, not the real guarantee. The real guarantee is the **unique constraints in the database** (`reservation(checkout_id, pool_id)`, `customer_order(checkout_id)`). If this layer is wiped, retries are still safe. **Never cache a temporary error**, otherwise a shopper who saw "all reserved" could never succeed with that key.

### 1.3 Routing to the right database

```python
SHARD_MAP = {"pool_flash_shoe": "inv-flash-01"}        # hot pools get their own shard

def inventory_db(pool_id):
    return connect(SHARD_MAP.get(pool_id) or f"inv-shard-{hash(pool_id) % 16:02d}")

def order_db(account_id):
    return connect(f"ord-shard-{hash(account_id) % 16:02d}")
```

> 🧠 **Remember:** inventory is sharded by **pool** (so one hold is one local transaction), and orders by **account** ("my orders" stays on one shard).

---

## 2. `GET /v1/products/{product_id}`: browse without touching inventory

```python
def get_product(req, product_id):
    product = redis.get(f"product:{product_id}")
    if product is None:
        product = catalog_replica.load_product(product_id)      # product + SKUs + live offers
        if product is None:
            raise ApiError(404, "PRODUCT_NOT_FOUND")
        redis.set(f"product:{product_id}", product, ex=300)

    for offer in product.offers:
        offer.availability = redis.get(f"avail:{offer.id}") or "unknown"   # hint only
        if offer.sale_id:
            offer.sale = sale_cache.get(offer.sale_id)          # upcoming / live / sold_out, starts_at

    return Response(200, product, headers={"Cache-Control": "public, max-age=30"})
```

> **In production:** the CDN serves most of these responses. During a flash sale, the page that says "live / sold out" is cached for a few seconds at the edge, so the origin sees almost none of the 800K req/s.

> 🧠 **Remember:** a product page **never** reads the inventory database. "In stock" is a hint that can be a few seconds stale. The real check happens at `POST /orders`.

---

## 3. `POST /v1/sales/{sale_id}/queue-entries`: join the waiting room

```python
def join_queue(req, sale_id):
    acct = req.account_id
    sale = sale_cache.get(sale_id)
    if sale is None:
        raise ApiError(404, "SALE_NOT_FOUND")
    if sale.status in ("sold_out", "closed"):
        raise ApiError(410, "SALE_OVER")

    # Cheap checks first, expensive checks later
    if not rate_limiter.allow(f"join:{acct}", limit=5, per_seconds=60):
        raise RATE_LIMITED(30)
    risk = bot_detector.score(req)                    # device, IP reputation, behaviour, account age
    if risk >= BLOCK_THRESHOLD:
        raise ApiError(403, "BLOCKED")
    if risk >= CHALLENGE_THRESHOLD and not req.passed_challenge:
        raise ApiError(403, "CHALLENGE_REQUIRED")     # app shows a captcha, then retries

    now = time.time()
    if now < sale.starts_at:
        score = random.random()                       # lobby: random order among early joiners
    else:
        score = 1.0 + (now - sale.starts_at)          # late joiners: behind the lobby, in arrival order

    queue = queue_key(sale_id, acct)
    redis.zadd(queue, {acct: score}, nx=True)         # nx: joining twice keeps your FIRST place

    return Response(202, {
        "status": "waiting",
        "message": "Your place will be set when the sale starts" if now < sale.starts_at else None,
        "poll_after_seconds": jitter(10),
    })
```

```python
QUEUE_SHARDS = 32
def queue_key(sale_id, acct):
    return f"q:{sale_id}:{hash(acct) % QUEUE_SHARDS}"   # spread one giant queue over 32 Redis keys
```

> **In production:**
> - One sorted set with 20 million members would sit on one Redis node as a hot key. Splitting it into 32 sub-queues spreads both memory and traffic.
> - Because everyone in the lobby gets a random score, popping evenly from all 32 sub-queues is still fair.
> - The join endpoint sits behind the WAF and bot checks, so most junk never gets here.

> 🧠 **Remember:**
> - **`nx=True`**: joining from 5 devices doesn't give you 5 places.
> - **A random score in the lobby**: the fastest internet connection doesn't win.
> - **The queue holds no stock.** It only decides who may *try*.

---

## 4. `GET /v1/sales/{sale_id}/queue-entries/me`: "Am I in yet?"

```python
def queue_status(req, sale_id):
    acct = req.account_id
    sale = sale_cache.get(sale_id)

    # 1. Admitted? Hand back the grant.
    grant = redis.get(f"grant:{sale_id}:{acct}")
    if grant:
        return Response(200, {"status": "admitted", "grant": grant.token,
                              "grant_expires_at": grant.expires_at})

    # 2. Sale over?
    if sale.status == "sold_out":
        return Response(200, {"status": "sold_out"})

    # 3. Still in line?
    rank = redis.zrank(queue_key(sale_id, acct), acct)
    if rank is None:
        return Response(200, {"status": "not_in_queue"})     # never joined, or the grant expired unused

    ahead = rank * QUEUE_SHARDS                               # approximate place across all sub-queues
    return Response(200, {
        "status": "waiting",
        "people_ahead_approx": ahead,
        "poll_after_seconds": jitter(poll_interval(ahead)),
    })

def poll_interval(ahead):
    if ahead > 100_000: return 30      # far back: check rarely
    if ahead > 10_000:  return 10
    return 3                           # close to the front: check often

def jitter(seconds):
    return seconds * random.uniform(0.8, 1.2)
```

> **In production:** this is the busiest endpoint of a flash sale (about 80K req/s). It only touches Redis, and the response tells the client when to ask again.

> 🧠 **Remember:** **the server decides the polling interval, with random jitter.** If 20 million phones polled every second at the same moment, that alone would be 20 million req/s even if nobody bought anything.

---

## 5. The admission controller: who gets in, and how many

This is a background loop with one leader per sale. It is not an API.

```python
OVERBOOK      = 1.2      # admit 20% more than free stock, since some admitted people won't buy
GRANT_TTL     = 120      # an admitted shopper has 2 minutes to tap Buy
MAX_PER_TICK  = 2_000    # never exceed what the flash checkout workers can handle per second

def admission_loop(sale_id):
    while True:
        if not leader_lock.hold(f"admit:{sale_id}", ttl=5):
            sleep(1); continue                                # another instance is the leader

        sale = sale_store.get(sale_id)
        if sale.status != "live":
            sleep(1); continue

        s = inventory.pool_stats(sale.pool_id)                 # in_jar, on_hold, sold, can_mint
        free = s.in_jar + s.can_mint

        if free == 0 and s.on_hold == 0:
            sale_store.mark_sold_out(sale_id)                  # everyone polling now sees "sold_out"
            return
        if free == 0:
            sleep(1); continue                                 # all on hold: wait for expiries

        now = time.time()
        redis.zremrangebyscore(f"grants:{sale_id}", 0, now)    # forget expired grants
        outstanding = redis.zcard(f"grants:{sale_id}")         # admitted, haven't bought yet

        budget = min(int(free * OVERBOOK) - outstanding, MAX_PER_TICK)
        if budget <= 0:
            sleep(1); continue                                 # enough people already have passes

        for acct in pop_evenly(sale_id, budget):               # round-robin over the 32 sub-queues
            token = sign_grant(sale_id, acct, expires_at=now + GRANT_TTL)
            redis.set(f"grant:{sale_id}:{acct}", token, ex=GRANT_TTL)
            redis.zadd(f"grants:{sale_id}", {acct: now + GRANT_TTL})
        sleep(1)
```

```python
def sign_grant(sale_id, acct, expires_at):
    payload = {"sale": sale_id, "acct": acct, "exp": expires_at}
    return base64(payload) + "." + hmac_sha256(GRANT_SECRET, payload)   # verifiable without Redis

def verify_grant(token, sale_id, acct):
    payload, sig = split(token)
    if hmac_sha256(GRANT_SECRET, payload) != sig: return "invalid"
    if payload["sale"] != sale_id or payload["acct"] != acct: return "invalid"
    if payload["exp"] < time.time(): return "expired"
    return "ok"
```

**Example tick:** 600 coins are in the jar, `can_mint` is 0, and 500 grants are outstanding. So `budget = min(720 − 500, 2000) = 220`, and 220 more people get in.

> **In production:**
> - `OVERBOOK` and `MAX_PER_TICK` are tuned from live metrics: how many admitted people actually buy, and checkout p99 latency.
> - If p99 rises, the controller slows down automatically.
> - The grant is **signed**, so checkout can verify it without calling Redis.

> 🧠 **Remember:**
> - **Admission matches free stock, not demand.** The flash shard sees about 1–2K checkouts/s however many millions are waiting.
> - **"All on hold" is not "sold out".** Keep the queue waiting, because holds may expire.
> - **A grant isn't stock.** It only lets you *try*. Reusing a grant can't get you extra units; the per-person limit row stops that (section 6).

---

## 6. `POST /v1/orders`: the most important call

### 6.1 The API handler (orchestrator)

```python
@idempotent
def create_order(req):
    acct = req.account_id
    items = req.body["items"]
    if len(items) != 1:
        raise ApiError(400, "ONE_ITEM_PER_ORDER")             # keeps this LLD simple (see note)
    offer_id, qty = items[0]["offer_id"], items[0]["qty"]

    # --- 1. Validate the offer and the sale ---
    offer = offer_cache.get(offer_id)
    if offer is None or not offer.is_live(now()):
        raise ApiError(410, "OFFER_NOT_AVAILABLE")
    if qty < 1 or qty > offer.max_qty_per_order:
        raise ApiError(400, "INVALID_QUANTITY")

    pool = pool_cache.get(offer.pool_id)
    if pool.status != "open":
        raise ApiError(409, "SALE_NOT_OPEN", retry_after=5, cacheable=False)

    if pool.admission_mode == "waiting_room":
        verdict = verify_grant(req.headers.get("X-Sale-Grant"), offer.sale_id, acct)
        if verdict == "invalid":
            raise ApiError(403, "NO_GRANT", "Join the queue first")
        if verdict == "expired":
            raise ApiError(403, "GRANT_EXPIRED", "Your turn expired, rejoin the queue")

    checkout_id = stable_id(acct, req.headers["Idempotency-Key"])   # same key → same id, forever

    # --- 2. Hold the stock FIRST (inventory shard) ---
    try:
        hold = inventory.reserve(pool.id, acct, checkout_id, qty)
    except LimitReachedError:
        raise LIMIT_REACHED()
    except SoldOutError:
        raise SOLD_OUT()
    except AllReservedError as e:
        raise ALL_RESERVED(e.retry_after)

    # --- 3. Then create the order (order shard) ---
    order = orders.create_pending(
        checkout_id=checkout_id, account_id=acct, offer=offer, qty=qty,
        pool_id=pool.id, reservation_id=hold.reservation_id, hold_expires_at=hold.expires_at,
    )                                                          # INSERT ... ON CONFLICT (checkout_id) DO NOTHING

    if pool.admission_mode == "waiting_room":
        redis.zrem(f"grants:{offer.sale_id}", acct)            # grant used: free a slot for the next person

    return Response(201, present(order))
```

**Why hold first and create the order second:**

| If we crash... | What's left behind | Outcome |
|---|---|---|
| ...after the hold, before the order | A hold with no order | The retry (same key) returns the same hold and creates the order. With no retry, the hold **expires by itself** in 3 minutes. |
| ...after both | Both exist | The retry returns the stored response, or `ON CONFLICT` returns the same order. |

> **In production:**
> - **Multi-item carts:** hold each pool one by one in a fixed order. If any hold fails, release the ones already taken. Never block one transaction across shards.
> - **Flash orders** are usually limited to one line item, which avoids all of that.

> 🧠 **Remember:**
> - **Hold first, order second.** A crash can only leave behind a hold that cleans itself up.
> - **`checkout_id` comes from the idempotency key**, so every retry lands on the same rows.

### 6.2 `inventory.reserve`: the transaction that prevents overselling

```python
def reserve(pool_id, acct, checkout_id, qty):
    for attempt in (1, 2):
        try:
            return _reserve_tx(pool_id, acct, checkout_id, qty)
        except RetrySameCheckout:
            return _reserve_tx(pool_id, acct, checkout_id, qty)    # step A now finds the twin's receipt
        except JarEmpty:
            if attempt == 1 and replenish(pool_id) > 0:
                continue                                # minted fresh coins: try once more
            raise classify_empty(pool_id, qty)          # decide what to tell the shopper


def _reserve_tx(pool_id, acct, checkout_id, qty):
    db = inventory_db(pool_id)
    with db.transaction():                              # PostgreSQL default: READ COMMITTED

        # A. Same checkout seen before? Return the same receipt (no new coins taken).
        r = db.one("""SELECT * FROM reservation WHERE checkout_id = %s AND pool_id = %s""",
                   checkout_id, pool_id)
        if r:
            return r

        # B. Per-person limit. Lock MY row first, so my phone and laptop take turns.
        rule = db.one("SELECT * FROM limit_rule WHERE pool_id = %s", pool_id)
        if rule:
            db.run("""INSERT INTO purchase_limit_usage (limit_rule_id, account_id, on_hold_qty, bought_qty)
                      VALUES (%s, %s, 0, 0) ON CONFLICT DO NOTHING""", rule.id, acct)
            u = db.one("""SELECT on_hold_qty, bought_qty FROM purchase_limit_usage
                          WHERE limit_rule_id = %s AND account_id = %s FOR UPDATE""", rule.id, acct)
            if u.on_hold_qty + u.bought_qty + qty > rule.max_per_account:
                raise LimitReachedError()

        # C. Grab coins nobody else is holding, and delete them from the jar.
        coins = db.all("""DELETE FROM reservation_unit
                          WHERE (pool_id, unit_id) IN (
                              SELECT pool_id, unit_id FROM reservation_unit
                              WHERE pool_id = %s ORDER BY unit_id LIMIT %s
                              FOR UPDATE SKIP LOCKED)
                          RETURNING unit_id""", pool_id, qty)
        if len(coins) < qty:
            raise JarEmpty()                            # rollback puts the coins back in the jar

        # D. Write the receipt.
        try:
            r = db.one("""INSERT INTO reservation (checkout_id, account_id, pool_id, qty, status, expires_at)
                          VALUES (%s, %s, %s, %s, 'active', now() + interval '3 minutes')
                          RETURNING *""", checkout_id, acct, pool_id, qty)
        except UniqueViolation:
            raise RetrySameCheckout()                   # a twin request won; caller re-reads its receipt

        # E. Update my guest-list counts.
        if rule:
            db.run("""UPDATE purchase_limit_usage SET on_hold_qty = on_hold_qty + %s
                      WHERE limit_rule_id = %s AND account_id = %s""", qty, rule.id, acct)
        return r


def classify_empty(pool_id, qty):
    s = pool_stats(pool_id)
    if s.can_mint > 0:
        return AllReservedError(retry_after=1)          # someone else is refilling right now
    if s.on_hold > 0:
        return AllReservedError(retry_after=10)         # holds may expire and come back
    return SoldOutError()
```

**What each line protects against:**

| Step | Without it... |
|---|---|
| A. Look up the receipt | A double-click takes 4 units instead of 2 |
| B. Lock the usage row | Phone and laptop both pass the limit check at the same instant |
| C. `SKIP LOCKED` | Every buyer waits in line on the same rows |
| C. `len(coins) < qty` → roll back | A shopper asking for 2 gets 1 silently, or coins leak |
| D. Unique key on the receipt | Two identical retries racing past step A both take coins |
| One transaction around A–E | A crash between "took coins" and "wrote receipt" loses units |

**Lock order is always the same: usage row → coins → receipt.** Claim and release (section 8) use the same order, so two transactions can never wait on each other in a circle. Shopify fixed its deadlocks the same way.

> **In production:**
> - Keep this transaction to a few milliseconds.
> - No network calls inside it. No payment calls, no other services.
> - Tag the query (`/* conn_tag:flash_reserve */`) so you can see who is holding database connections. Shopify found connections, not this query, were the real limit.

> 🧠 **Remember:** **coins and the receipt live and die together in one transaction.** That single rule is why we never oversell.

---

## 7. `POST /v1/orders/{order_id}/payments`: start paying

```python
PAY_SAFETY_SECONDS = 15        # don't start a payment that can't finish before the hold ends

@idempotent
def start_payment(req, order_id):
    acct = req.account_id
    order = orders.get(order_id)                       # primary DB, not a replica
    if order is None or order.account_id != acct:
        raise ApiError(404, "ORDER_NOT_FOUND")         # never reveal other people's orders

    if order.status == "paid":
        return Response(200, {"status": "paid"})
    if order.status == "cancelled":
        raise ApiError(410, "ORDER_CANCELLED")
    if order.hold_expires_at <= now() + PAY_SAFETY_SECONDS:
        raise ApiError(410, "HOLD_EXPIRED", "Your hold ran out, please try again")

    live = payments.find_in_flight(order_id)           # one live attempt per order at a time
    if live:
        return Response(202, present_payment(live))

    attempt = payments.create(order_id=order_id, amount=order.total, method=req.body["method"],
                              idempotency_key=f"pay:{order_id}:{payments.count(order_id) + 1}")

    # The provider call happens OUTSIDE any database transaction.
    try:
        p = provider.create_payment(
            amount=attempt.amount, method=attempt.method,
            idempotency_key=attempt.idempotency_key,
            metadata={"order_id": order_id},
            timeout_seconds=3,
        )
        payments.set(attempt.id, status="pending", provider_ref=p.id)
        return Response(202, {"payment_id": attempt.id, "status": "pending", "redirect_url": p.next_action_url})

    except ProviderTimeout:
        payments.set(attempt.id, status="unknown")     # did it go through? we don't know yet
        return Response(202, {"payment_id": attempt.id, "status": "processing"})

    except ProviderDeclined as e:
        payments.set(attempt.id, status="failed", reason=e.reason)
        raise ApiError(402, "PAYMENT_DECLINED", "Try another method", cacheable=False)
```

> **In production:**
> - A **timeout doesn't mean failure.** The bank may have charged the shopper. Mark the attempt `unknown` and let the reconciler (section 11) ask the provider.
> - **Never release the hold just because a call timed out.**
> - A **decline doesn't release the hold either.** The shopper can try another card while the timer runs.

> 🧠 **Remember:**
> - **Never hold a database transaction open while waiting on a bank.** It would lock rows and use up connections for seconds.
> - **The provider idempotency key means a retry never charges twice.**

---

## 8. `POST /v1/webhooks/{provider}`: the bank tells us what happened

```python
def provider_webhook(req, provider_name):
    if not provider.verify_signature(req):              # reject fakes
        return Response(401)

    ev = provider.parse(req)
    is_new = db_payments.run("""INSERT INTO payment_event (provider, provider_event_id, payment_ref, type, received_at)
                                VALUES (%s, %s, %s, %s, now()) ON CONFLICT DO NOTHING""",
                             provider_name, ev.id, ev.payment_ref, ev.type)
    if not is_new:
        return Response(200)                            # duplicate letter: already handled

    queue.enqueue("process_payment_event", provider_name, ev.id)   # reply fast; process async
    return Response(200)


def process_payment_event(provider_name, event_id):
    ev = payment_events.get(provider_name, event_id)
    attempt = payments.by_provider_ref(ev.payment_ref)
    if attempt is None:
        payment_events.mark(ev, "unmatched")            # reconciler will sort it out
        return
    order = orders.get(attempt.order_id)

    if ev.type == "payment.succeeded":
        payments.advance(attempt.id, "succeeded")       # only moves forward, never back
        if order.status == "paid":
            pass                                        # already done (duplicate path)
        elif inventory.claim(order.pool_id, order.reservation_id):
            orders.mark_paid(order.id)                  # UPDATE ... WHERE status = 'pending_payment'
        else:
            payments.refund(attempt.id, reason="hold_expired")     # paid too late: refund
            orders.mark_cancelled(order.id, reason="paid_after_hold_expired")

    elif ev.type == "payment.failed":
        payments.advance(attempt.id, "failed")
        # Do NOT release here. The shopper may retry with another method before the timer ends.

    elif ev.type == "refund.succeeded":
        payments.advance(attempt.id, "refunded")

    payment_events.mark(ev, "processed")
```

### 8.1 `inventory.claim`: turn a hold into a sale

```python
def claim(pool_id, reservation_id):
    db = inventory_db(pool_id)
    with db.transaction():
        r = db.one("SELECT * FROM reservation WHERE reservation_id = %s", reservation_id)
        rule = db.one("SELECT * FROM limit_rule WHERE pool_id = %s", pool_id)

        if rule:   # same lock order as reserve: usage row first
            db.one("""SELECT 1 FROM purchase_limit_usage
                      WHERE limit_rule_id = %s AND account_id = %s FOR UPDATE""", rule.id, r.account_id)
        r = db.one("SELECT * FROM reservation WHERE reservation_id = %s FOR UPDATE", reservation_id)

        if r.status == "claimed":
            return True                                 # already claimed (duplicate event)
        if r.status == "released":
            return False                                # expiry or cancel won the race
        if r.expires_at <= db.one("SELECT clock_timestamp()"):
            return False                                # timer ran out; expiry worker hasn't run yet

        db.run("UPDATE reservation SET status = 'claimed' WHERE reservation_id = %s", reservation_id)
        if rule:
            db.run("""UPDATE purchase_limit_usage
                      SET on_hold_qty = on_hold_qty - %s, bought_qty = bought_qty + %s
                      WHERE limit_rule_id = %s AND account_id = %s""", r.qty, r.qty, rule.id, r.account_id)
        db.run("""INSERT INTO outbox_message (topic, payload)
                  VALUES ('reservation.claimed', %s)""", json(r))
        return True
```

**The last-second race.** Priya's payment arrives at 22:02:59.9, and the expiry worker reaches her receipt at 22:03:00.1. Both lock the **same receipt row**, so one goes first:

| Who wins | Receipt | Priya |
|---|---|---|
| Claim first | `claimed` → the worker sees "not active" and skips it | Gets her shoes |
| Expiry first | `released` → claim returns False | Refunded |

Either way, the unit is counted exactly once.

> **In production:** reply `200` to the webhook within milliseconds and do the work on a queue. Providers retry slow or failed webhooks, and the inbox table makes those retries harmless.

> 🧠 **Remember:**
> - **A browser redirect is not proof of payment.** Only the verified webhook, or a provider lookup, counts.
> - **Paid after the hold expired means refund.** Never take the unit back from someone else.
> - **The inbox de-duplicates by event ID.** The same letter twice changes nothing.

---

## 9. `GET /v1/orders/{order_id}`: what's my status?

```python
def get_order(req, order_id):
    order = orders.get(order_id)                       # primary: the shopper must see their own latest write
    if order is None or order.account_id != req.account_id:
        raise ApiError(404, "ORDER_NOT_FOUND")

    view = present(order)
    if order.status == "pending_payment":
        if order.hold_expires_at <= now():
            view["status"] = "expired"                 # the worker will make it official in seconds
        else:
            view["seconds_left"] = int(order.hold_expires_at - now())
            attempt = payments.latest(order_id)
            if attempt and attempt.status == "unknown" and attempt.age_seconds > 20:
                reconciler.nudge(attempt.id)           # speed up resolution of an unclear payment
    return Response(200, view)
```

> 🧠 **Remember:** read the **primary**, not a replica. Right after paying, a lagging replica could still say `pending_payment` and the shopper might pay again.

---

## 10. `POST /v1/orders/{order_id}/cancel`: shopper gives up

```python
@idempotent
def cancel_order(req, order_id):
    order = orders.get(order_id)
    if order is None or order.account_id != req.account_id:
        raise ApiError(404, "ORDER_NOT_FOUND")

    if order.status == "cancelled":
        return Response(200, present(order))           # already cancelled
    if order.status == "paid":
        raise ApiError(409, "ALREADY_PAID", "Use returns instead")
    if payments.find_in_flight(order_id):
        raise ApiError(409, "PAYMENT_IN_PROGRESS", "Wait for the payment to finish",
                       retry_after=10, cacheable=False)

    inventory.release(order.pool_id, order.reservation_id, reason="customer_canceled")
    orders.mark_cancelled(order_id, reason="customer_canceled")
    return Response(200, present(orders.get(order_id)))
```

### 10.1 `inventory.release`

```python
def release(pool_id, reservation_id, reason):
    db = inventory_db(pool_id)
    with db.transaction():
        r = db.one("SELECT * FROM reservation WHERE reservation_id = %s", reservation_id)
        rule = db.one("SELECT * FROM limit_rule WHERE pool_id = %s", pool_id)
        if rule:
            db.one("""SELECT 1 FROM purchase_limit_usage
                      WHERE limit_rule_id = %s AND account_id = %s FOR UPDATE""", rule.id, r.account_id)
        r = db.one("SELECT * FROM reservation WHERE reservation_id = %s FOR UPDATE", reservation_id)

        if r.status != "active":
            return False                               # already claimed or released: do nothing

        db.run("""UPDATE reservation SET status = 'released', released_reason = %s
                  WHERE reservation_id = %s""", reason, reservation_id)
        if rule:
            db.run("""UPDATE purchase_limit_usage SET on_hold_qty = on_hold_qty - %s
                      WHERE limit_rule_id = %s AND account_id = %s""", r.qty, rule.id, r.account_id)
        db.run("""INSERT INTO outbox_message (topic, payload)
                  VALUES ('reservation.released', %s)""", json(r))
        return True
        # NOTE: no coins inserted here. The replenisher re-mints them.
```

> 🧠 **Remember:**
> - **Release does NOT put coins back.** The replenisher does. If both did it, units would be minted twice.
> - **Cancelling during an in-flight payment is refused.** Otherwise we could release the hold and *then* the charge succeeds. That would be caught by the late-payment refund in 8.1 anyway, but it's a bad experience.

---

## 11. Background jobs

### 11.1 Expiry worker (one per inventory shard)

```python
def expiry_worker(shard):
    while True:
        due = shard.all("""SELECT pool_id, reservation_id FROM reservation
                           WHERE status = 'active' AND expires_at < now()
                           ORDER BY expires_at LIMIT 500""")      # uses the (status, expires_at) index
        if not due:
            sleep(1); continue
        for row in due:
            release(row.pool_id, row.reservation_id, reason="expired")   # one small transaction each
```

The order service listens for `reservation.released` events (via the outbox and Kafka) and marks the order `cancelled`.

> 🧠 **Remember:** if the worker falls behind, stock just comes back later. It can never cause a late sale, because `claim` checks the clock itself.

### 11.2 Replenisher: refill the jar from scratch

```python
def replenish(pool_id):
    db = inventory_db(pool_id)
    with db.transaction():
        if not db.one("SELECT pg_try_advisory_xact_lock(%s)", lock_id(pool_id)):
            return 0                                   # someone else is refilling this pool

        row = db.one("""
            SELECT p.allocated_qty, p.token_cap,
                   (SELECT COUNT(*) FROM reservation_unit u WHERE u.pool_id = p.pool_id)      AS in_jar,
                   (SELECT COALESCE(SUM(qty), 0) FROM reservation r
                     WHERE r.pool_id = p.pool_id AND r.status IN ('active', 'claimed'))      AS held_or_sold
            FROM inventory_pool p WHERE p.pool_id = %s""", pool_id)   # ONE statement = one snapshot

        can_mint = row.allocated_qty - row.held_or_sold - row.in_jar
        to_mint  = min(can_mint, row.token_cap - row.in_jar)
        if to_mint <= 0:
            return 0

        db.run("""INSERT INTO reservation_unit (pool_id, unit_id)
                  SELECT %s, nextval('unit_id_seq') FROM generate_series(1, %s)""", pool_id, to_mint)
        return to_mint

def replenisher_loop():
    while True:
        for pool_id in open_pools():
            replenish(pool_id)
        sleep(0.3)
```

> 🧠 **Remember:**
> - **Count every `active` hold, even an expired one.** It only stops counting once it's `released`. Otherwise a last-second claim and a refill could both use the same unit.
> - **One statement, one replenisher per pool.** That rules out double-minting.

### 11.3 Payment reconciler: resolve "we don't know"

```python
def payment_reconciler():
    while True:
        stuck = payments.find(status__in=["unknown", "pending"], older_than_seconds=30, limit=500)
        for a in stuck:
            result = provider.lookup(idempotency_key=a.idempotency_key)   # ask the bank directly
            if result is None:
                if a.age_seconds > 900:
                    payments.set(a.id, status="failed", reason="never_reached_provider")
                continue
            # Feed it through the SAME path as a webhook, so the logic lives in one place
            process_payment_event_from_lookup(a, result)
        sleep(10)
```

> 🧠 **Remember:** webhooks can be lost. **The reconciler asks the bank directly**, so no payment stays "unknown" forever.

### 11.4 Outbox relay

```python
def outbox_relay(shard):
    while True:
        msgs = shard.all("""SELECT * FROM outbox_message WHERE published_at IS NULL
                            ORDER BY created_at LIMIT 1000""")
        for m in msgs:
            kafka.send(m.topic, m.payload, key=m.message_id)       # consumers de-dupe by message_id
            shard.run("UPDATE outbox_message SET published_at = now() WHERE message_id = %s", m.message_id)
        if not msgs:
            sleep(0.2)
```

> 🧠 **Remember:** the event is written **in the same transaction as the change**. If the app crashes, the event is still in the table and gets sent later. Nothing is lost.

---

## 12. Cheat sheet: situation → what saves us → where

| Situation | What protects us | Section |
|---|---|---|
| Double-click on Buy | Idempotency key + unique `checkout_id` on the receipt | 1.2, 6.2 A/D |
| Phone and laptop at the same instant | Lock on the person's usage row | 6.2 B |
| Thousands grab the last units at once | `SKIP LOCKED` coins; take and record in one transaction | 6.2 C |
| App crashes mid-checkout | Hold first, order second; the hold expires on its own | 6.1 |
| Millions arrive at once | Waiting room + admission sized to free stock | 3, 5 |
| 20M phones polling | Server-chosen poll interval with jitter; Redis only | 4 |
| Bots | Rate limits, risk score, challenges before queuing | 3 |
| Joining the queue 5 times | `ZADD NX` keeps the first place | 3 |
| Reusing a grant | A grant isn't stock; the limit row caps units | 5, 6.2 B |
| Bank is slow or times out | Payment outside transactions; `unknown` + reconciler | 7, 11.3 |
| Duplicate webhooks | Inbox table keyed by event ID | 8 |
| Paid one second after expiry | Claim and expiry lock the same row; loser refunds | 8.1, 11.1 |
| Shopper sees stale "paid/pending" | Read from the primary | 9 |
| Cancel while payment in flight | Refused with `PAYMENT_IN_PROGRESS` | 10 |
| Units minted twice | Release doesn't mint; one replenisher per pool | 10.1, 11.2 |
| "All held" shown as "sold out" | `classify_empty` checks holds before saying sold out | 6.2 |
| Lost events to search or emails | Outbox in the same transaction | 11.4 |
| Deadlocks | Same lock order everywhere: usage → coins → receipt | 6.2, 8.1, 10.1 |

**The three lines to say in an interview:**
1. *"Taking stock and writing the receipt happen in one PostgreSQL transaction, so we can't oversell."*
2. *"Redis and the queue only decide who may try. The database decides who gets a unit."*
3. *"Every write is safe to retry, and every hold has a timer, so failures clean themselves up."*
