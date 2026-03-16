# ⚡ Deep Dives

[← Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Table of Contents

1. [Deep Dive 1: Inventory & Availability Management](#deep-dive-1-inventory--availability-management)
2. [Deep Dive 2: Concurrency Control & Double Booking Prevention](#deep-dive-2-concurrency-control--double-booking-prevention)
3. [Deep Dive 3: Search & Geo-Filtering Architecture](#deep-dive-3-search--geo-filtering-architecture)
4. [Deep Dive 4: Booking Flow & Payment Processing](#deep-dive-4-booking-flow--payment-processing)
5. [Deep Dive 5: Dynamic Pricing, Coupons & Caching](#deep-dive-5-dynamic-pricing-coupons--caching)
6. [Deep Dive 6: Compound Search Query Optimization (Dates + Guests + Location)](#deep-dive-6-compound-search-query-optimization-dates--guests--location)

---

## Deep Dive 1: Inventory & Availability Management

### The Problem

Room inventory is the **heart of the booking platform**. Every search, every booking, every cancellation touches inventory. Getting it wrong means either double bookings (overselling) or showing rooms as unavailable when they're not (underselling = lost revenue).

### Naive Approach (V1 Problems)

In V1, inventory is a single PostgreSQL table with a row per (room_type × date):

```
inventory table: 1.8 billion rows (10M rooms × 180 days)

Every search query:
  SELECT ... FROM inventory WHERE room_type_id IN (...) AND date BETWEEN ... AND available_rooms > 0

Every booking:
  UPDATE inventory SET booked_rooms = booked_rooms + 1, available_rooms = available_rooms - 1
  WHERE room_type_id = ... AND date IN (...)
```

**Problems:**
- 1.8B rows in a single table — indexes bloat, queries slow
- Search reads and booking writes on same table — lock contention
- `available_rooms` is a **derived value** (total - booked - held) stored as a column — can drift out of sync
- Hold expiry via app-level timers — unreliable

### Optimized Solution

#### 1. Separate Read and Write Paths (CQRS)

```
┌─────────────────────────────────────────────────────────────┐
│                    INVENTORY ARCHITECTURE                     │
└─────────────────────────────────────────────────────────────┘

  WRITE PATH (Bookings, Cancellations, Hotel Updates)
  ───────────────────────────────────────────────────

  ┌──────────┐     ┌──────────────┐     ┌──────────────────┐
  │ Booking  │────►│ Inventory    │────►│  PostgreSQL      │
  │ Service  │     │ Service      │     │  (Source of      │
  └──────────┘     │ (writes)     │     │   Truth)         │
                   └──────┬───────┘     │                  │
                          │             │  inventory table  │
                          │             │  (partitioned by  │
                          │             │   date range)     │
                          │             └──────────────────┘
                          │
                          │ publish event
                          ▼
                   ┌──────────────┐
                   │    Kafka     │
                   │ (inventory   │
                   │  events)     │
                   └──────┬───────┘
                          │
                          │ consume
                          ▼
  READ PATH (Search, Hotel Detail)
  ────────────────────────────────

  ┌──────────────┐     ┌──────────────────┐
  │ Availability │────►│     Redis        │
  │ Updater      │     │  (availability   │
  │ (consumer)   │     │   cache)         │
  └──────────────┘     └──────────────────┘
                              │
                              │ read by
                              ▼
                       ┌──────────────┐
                       │ Search       │
                       │ Service      │
                       └──────────────┘
```

#### 2. PostgreSQL Table Partitioning

Partition the inventory table by date range (monthly) to keep partition sizes manageable:

```sql
CREATE TABLE inventory (
    inventory_id UUID PRIMARY KEY,
    hotel_id UUID NOT NULL,
    room_type_id UUID NOT NULL,
    date DATE NOT NULL,
    total_rooms INT NOT NULL,
    booked_rooms INT NOT NULL DEFAULT 0,
    held_rooms INT NOT NULL DEFAULT 0,
    price_override DECIMAL(10,2),
    is_closed BOOLEAN DEFAULT FALSE,
    version INT NOT NULL DEFAULT 0,   -- optimistic locking
    CONSTRAINT available_check CHECK (booked_rooms + held_rooms <= total_rooms)
) PARTITION BY RANGE (date);

-- Monthly partitions
CREATE TABLE inventory_2024_07 PARTITION OF inventory
    FOR VALUES FROM ('2024-07-01') TO ('2024-08-01');
CREATE TABLE inventory_2024_08 PARTITION OF inventory
    FOR VALUES FROM ('2024-08-01') TO ('2024-09-01');

-- Composite index for fast lookups
CREATE INDEX idx_inv_room_date ON inventory (room_type_id, date);
CREATE INDEX idx_inv_hotel_date ON inventory (hotel_id, date);
```

**Benefits:**
- Each partition has ~10M rows (vs 1.8B) — queries 100x faster
- Old partitions (past dates) can be archived to cold storage
- Partition pruning: query for July dates only scans July partition
- Can vacuum/reindex partitions independently

#### 3. Redis Availability Cache

For search queries, read from Redis instead of PostgreSQL:

```
Redis key structure:

  avail:{hotel_id}:{room_type_id}:{date} → {available: 6, price: 15000}

  Example:
  avail:htl_taj_mum_001:rt_taj_dlx_sea_001:2024-07-15 → {"available": 6, "price": 15000}
  avail:htl_taj_mum_001:rt_taj_dlx_sea_001:2024-07-16 → {"available": 5, "price": 16000}
  avail:htl_taj_mum_001:rt_taj_dlx_sea_001:2024-07-17 → {"available": 8, "price": 14000}

  TTL: 5 minutes (auto-refresh from Kafka events)
```

**Search reads Redis** (microseconds) instead of PostgreSQL (milliseconds). Cache is refreshed on every inventory change via Kafka events.

#### 4. Durable Hold Expiry

Instead of in-memory timers, use a **delayed message in a queue**:

```
When booking is held:
  1. Write booking with status=HOLD, hold_expires_at = now() + 10 min
  2. Publish to Kafka/SQS delayed queue: {booking_id, action: EXPIRE_HOLD, delay: 10 min}

When delayed message fires:
  1. Hold Expiry Worker reads the message
  2. Checks if booking is still in HOLD status (might have been paid already)
  3. If still HOLD → release rooms, update status to EXPIRED
  4. If already CONFIRMED → ignore (no-op)
```

This survives server restarts because the message is in a durable queue.

### Architecture Improvement

| Metric | Before (V1) | After (Deep Dive 1) |
|--------|-------------|---------------------|
| Inventory table size per partition | 1.8B rows | ~10M rows |
| Search availability lookup | 50-200ms (PG query) | < 1ms (Redis) |
| Hold expiry reliability | In-memory timer (lost on crash) | Durable delayed queue |
| Read/write contention | High (same table) | None (CQRS) |
| Data drift risk | High (denormalized `available_rooms`) | Low (CHECK constraint + events) |

---

## Deep Dive 2: Concurrency Control & Double Booking Prevention

### The Problem

When multiple users try to book the last available room simultaneously, we must guarantee that **exactly one** succeeds and others get a clean "room unavailable" error. This is especially critical during:
- Flash sales (thousands of concurrent booking attempts)
- Popular hotels with few rooms left
- Long weekends / holiday season

### Naive Approach (V1 Problems)

```
User A reads: available_rooms = 1
User B reads: available_rooms = 1  (before A's transaction commits)
User A books: UPDATE available_rooms = 0  ✓
User B books: UPDATE available_rooms = -1  ← DOUBLE BOOKING!
```

Even with `FOR UPDATE` (pessimistic lock), the lock scope is too broad — locking all dates for a room type blocks unrelated bookings.

### Optimized Solution: Layered Concurrency Control

#### Layer 1: Database-Level Constraint (Safety Net)

```sql
ALTER TABLE inventory ADD CONSTRAINT no_overbooking
    CHECK (booked_rooms + held_rooms <= total_rooms);
```

If any concurrent transaction tries to oversell, PostgreSQL rejects it with a constraint violation. This is the **last line of defense** — it should never be hit if application-level controls work correctly, but it guarantees safety.

#### Layer 2: Optimistic Locking with Version Column

```sql
-- Each inventory row has a version column
-- Booking service reads version, then does conditional update

-- Step 1: Read
SELECT available_rooms, version
FROM inventory
WHERE room_type_id = 'rt_xxx' AND date = '2024-07-15';
-- Returns: available_rooms = 1, version = 42

-- Step 2: Conditional update (only if version hasn't changed)
UPDATE inventory
SET held_rooms = held_rooms + 1,
    version = version + 1
WHERE room_type_id = 'rt_xxx'
  AND date = '2024-07-15'
  AND version = 42
  AND (booked_rooms + held_rooms + 1) <= total_rooms;

-- Returns: rows_affected = 1 (success) or 0 (someone else got it first)
```

If `rows_affected = 0`, the room was taken. Return "ROOM_UNAVAILABLE" to the user — no waiting, no retrying.

**Why optimistic over pessimistic?**
- No lock held during payment (which takes 2-5s)
- No deadlocks between concurrent transactions
- Fast path: most bookings succeed without contention (only last few rooms are contested)
- Failed attempt gets instant response, not a lock wait

#### Layer 3: Redis Pre-Check (Fast Rejection)

Before even hitting PostgreSQL, do a quick availability check in Redis:

```
function initiateBooking(request):
    for each date in request.dates:
        available = redis.get("avail:{hotel}:{room}:{date}")
        if available <= 0:
            return Error("ROOM_UNAVAILABLE")  // fast rejection, no DB hit

    // Redis says available — proceed to DB for authoritative check
    result = db.optimisticUpdate(...)
    if result.rowsAffected == 0:
        return Error("ROOM_UNAVAILABLE")  // lost race at DB level

    // Success — update Redis immediately
    for each date in request.dates:
        redis.decr("avail:{hotel}:{room}:{date}")

    return Success(booking)
```

This creates a **fast rejection funnel**:

```
1000 concurrent attempts for last room
    │
    ▼
Redis pre-check: 990 rejected instantly (< 1ms)
    │
    ▼ 10 pass Redis check (race window)
    │
DB optimistic lock: 9 get rows_affected = 0 (instant rejection)
    │
    ▼ 1 succeeds
    │
DB constraint: safety net (never reached in normal operation)
```

#### Layer 4: Multi-Date Atomicity

A booking for 3 nights must hold rooms for ALL 3 dates or NONE. Partial holds are unacceptable.

```sql
-- Single UPDATE for all dates in one statement (atomic)
WITH availability_check AS (
    SELECT date,
           (total_rooms - booked_rooms - held_rooms) as available
    FROM inventory
    WHERE room_type_id = 'rt_xxx'
      AND date IN ('2024-07-15', '2024-07-16', '2024-07-17')
    FOR UPDATE  -- lock only these 3 rows
)
UPDATE inventory
SET held_rooms = held_rooms + 1,
    version = version + 1
WHERE room_type_id = 'rt_xxx'
  AND date IN ('2024-07-15', '2024-07-16', '2024-07-17')
  AND (booked_rooms + held_rooms + 1) <= total_rooms;

-- Check: did we update exactly 3 rows?
-- If rows_affected != 3: ROLLBACK (at least one date is full)
-- If rows_affected == 3: COMMIT
```

### Idempotency

The `idempotency_key` in the booking request prevents duplicate bookings from retries:

```sql
-- Before creating a booking, check idempotency
SELECT booking_id, status FROM bookings
WHERE idempotency_key = 'idem_xyz789';

-- If found: return existing booking (don't create new one)
-- If not found: proceed with booking creation
```

### Architecture Improvement

| Metric | Before (V1) | After (Deep Dive 2) |
|--------|-------------|---------------------|
| Double booking risk | Possible under race conditions | Zero (3-layer defense) |
| Concurrent booking handling | Lock contention, timeouts | Optimistic lock, fast rejection |
| Failed attempt response time | 1-5s (waiting for lock) | < 10ms (Redis rejection) |
| Multi-date atomicity | Not guaranteed | Single atomic UPDATE |
| Retry safety | Duplicate bookings possible | Idempotency key prevents duplicates |

---

## Deep Dive 3: Search & Geo-Filtering Architecture

### The Problem

Hotel search is the most frequently hit API (5K QPS peak). Users expect:
- Geo-based search ("hotels near Gateway of India")
- Complex filters (price range, star rating, amenities, meal plan, free cancellation)
- Full-text search ("beach resort with pool near airport")
- Sorting by price, rating, distance, popularity
- All in < 500ms

PostgreSQL with JOINs across 4+ tables cannot deliver this at scale.

### Naive Approach (V1 Problems)

```sql
-- V1: Single PostgreSQL query with JOINs and geo calculation
SELECT h.*,
    MIN(rp.base_price) as min_price,
    (6371 * acos(cos(radians(18.92)) * cos(radians(h.latitude))
     * cos(radians(h.longitude) - radians(72.83))
     + sin(radians(18.92)) * sin(radians(h.latitude)))) AS distance_km
FROM hotels h
JOIN room_types rt ON h.hotel_id = rt.hotel_id
JOIN rate_plans rp ON rt.room_type_id = rp.room_type_id
JOIN inventory i ON rt.room_type_id = i.room_type_id
WHERE h.city = 'Mumbai'
    AND i.date BETWEEN '2024-07-15' AND '2024-07-17'
    AND i.available_rooms > 0
    AND h.star_rating >= 4
    AND h.amenities @> '["pool", "wifi"]'
    AND rp.base_price BETWEEN 5000 AND 20000
GROUP BY h.hotel_id
HAVING distance_km < 10
ORDER BY min_price ASC
LIMIT 20;

-- Performance: 800ms-3s, full table scans, no geo index
```

### Optimized Solution: Elasticsearch + Redis

#### Architecture

```
┌───────────────────────────────────────────────────────────────┐
│                      SEARCH ARCHITECTURE                       │
└───────────────────────────────────────────────────────────────┘

  ┌──────────────┐
  │  Search API  │
  │  Service     │
  └──────┬───────┘
         │
         │  1. Query ES for matching hotels
         ▼
  ┌──────────────────────────┐
  │   Elasticsearch Cluster  │
  │                          │
  │  Index: hotels           │
  │  - hotel metadata        │
  │  - geo_point (lat/lng)   │
  │  - amenities             │
  │  - star_rating           │
  │  - user_rating           │
  │  - hotel_type            │
  │  - popularity_score      │
  │                          │
  │  Nested: room_types      │
  │  - starting_price        │
  │  - meal_plans            │
  │  - cancellation_type     │
  └──────────┬───────────────┘
             │
             │  2. For matched hotels, fetch live availability
             ▼
  ┌──────────────────────────┐
  │   Redis                  │
  │                          │
  │  avail:{hotel}:{room}:   │
  │   {date} → count + price │
  │                          │
  │  Lookup: O(1) per key    │
  └──────────────────────────┘
```

#### Elasticsearch Index Mapping

```json
{
  "mappings": {
    "properties": {
      "hotel_id": {"type": "keyword"},
      "name": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
      "description": {"type": "text"},
      "city": {"type": "keyword"},
      "state": {"type": "keyword"},
      "country_code": {"type": "keyword"},
      "location": {"type": "geo_point"},
      "star_rating": {"type": "float"},
      "user_rating": {"type": "float"},
      "review_count": {"type": "integer"},
      "amenities": {"type": "keyword"},
      "hotel_type": {"type": "keyword"},
      "popularity_score": {"type": "float"},
      "starting_price": {"type": "float"},
      "photo_thumbnail": {"type": "keyword", "index": false},
      "room_types": {
        "type": "nested",
        "properties": {
          "room_type_id": {"type": "keyword"},
          "name": {"type": "text"},
          "min_price": {"type": "float"},
          "meal_plans": {"type": "keyword"},
          "cancellation_type": {"type": "keyword"},
          "max_occupancy": {"type": "integer"}
        }
      }
    }
  }
}
```

#### Search Query Flow

```
Step 1: Elasticsearch query (geo + filters + text)
  - Geo filter: within 25km of user's search location
  - Filters: star rating, amenities, hotel type, price range
  - Full-text: match hotel name/description
  - Sort: by price, rating, distance, or relevance
  - Returns: top 20 hotel IDs + metadata
  - Latency: ~50-100ms

Step 2: Redis availability lookup (batch)
  - For each of 20 hotels, check availability for requested dates
  - MGET avail:htl_1:rt_1:2024-07-15, avail:htl_1:rt_1:2024-07-16, ...
  - Filter out hotels with zero availability
  - Latency: ~5-10ms (batch MGET)

Step 3: Assemble response
  - Merge ES metadata + Redis availability/price
  - Apply final price sorting (if sorting by live price)
  - Return to client
  - Latency: ~5ms

Total: ~60-120ms (vs 800ms-3s with PostgreSQL)
```

#### Keeping Elasticsearch in Sync

```
PostgreSQL (source of truth) → Kafka (change events) → ES Sync Worker → Elasticsearch

Events that trigger re-index:
  - Hotel metadata updated (name, amenities, rating)
  - New hotel onboarded
  - Room type added/removed
  - Price significantly changed (update starting_price)
  - Hotel deactivated

Sync latency: < 30 seconds (near real-time via Kafka)
```

#### Autocomplete with Elasticsearch

```json
{
  "suggest": {
    "hotel-suggest": {
      "prefix": "taj",
      "completion": {
        "field": "name.suggest",
        "size": 10,
        "contexts": {
          "country": "IN"
        }
      }
    }
  }
}
```

With a `completion` suggester field, autocomplete responds in < 20ms.

### Architecture Improvement

| Metric | Before (V1) | After (Deep Dive 3) |
|--------|-------------|---------------------|
| Search latency | 800ms - 3s | 60-120ms |
| Geo search | Haversine formula (full scan) | ES geo_point (indexed, O(log n)) |
| Full-text search | Not possible | ES full-text with analyzers |
| Filter combinations | Multiple JOINs, table scans | ES inverted index, sub-100ms |
| Autocomplete | LIKE query (200ms) | ES completion suggester (< 20ms) |
| Search/booking isolation | Same DB, contention | Separate systems, no contention |

---

## Deep Dive 4: Booking Flow & Payment Processing

### The Problem

The booking flow is a multi-step process: hold → payment → confirmation. Each step can fail, and we need to handle failures gracefully without losing money, rooms, or trust.

Key challenges:
- Payment gateway is **external** — can timeout, return ambiguous responses
- Network retries can cause **duplicate charges**
- Hold can expire **during** payment processing
- Email/SMS services can fail — shouldn't block booking
- Need an **audit trail** for every state transition

### Naive Approach (V1 Problems)

V1 does everything synchronously in a single request:

```
Client → App Server:
  1. Hold rooms (DB transaction)
  2. Call payment gateway (sync, 2-5s) ← BLOCKS
  3. If success: update booking to CONFIRMED
  4. Send email (sync) ← BLOCKS
  5. Send SMS (sync) ← BLOCKS
  6. Return response

Total: 5-10 seconds per booking
```

If payment gateway times out: is money charged? Is booking confirmed? Unknown state.

### Optimized Solution: Event-Driven Booking State Machine

#### Architecture

```
┌───────────────────────────────────────────────────────────────────┐
│                    BOOKING FLOW ARCHITECTURE                       │
└───────────────────────────────────────────────────────────────────┘

  ┌──────────┐    ┌──────────────┐    ┌──────────────┐
  │  Client  │───►│  API Gateway │───►│  Booking     │
  │          │    │              │    │  Service     │
  └──────────┘    └──────────────┘    └──────┬───────┘
                                             │
                        ┌────────────────────┼────────────────────┐
                        │                    │                    │
                        ▼                    ▼                    ▼
                 ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
                 │ Inventory    │   │  PostgreSQL  │   │   Kafka      │
                 │ Service      │   │ (bookings,   │   │ (booking     │
                 │ (hold/release│   │  payments)   │   │  events)     │
                 │  rooms)      │   └──────────────┘   └──────┬───────┘
                 └──────────────┘                              │
                                              ┌────────────────┼────────┐
                                              │                │        │
                                              ▼                ▼        ▼
                                       ┌───────────┐  ┌──────────┐  ┌──────────┐
                                       │ Payment   │  │Notificat │  │Analytics │
                                       │ Worker    │  │ion Worker│  │ Worker   │
                                       │           │  │          │  │          │
                                       │ Razorpay  │  │ Email    │  │ BI/Data  │
                                       │ PayU      │  │ SMS      │  │ Pipeline │
                                       │ Stripe    │  │ Push     │  │          │
                                       └───────────┘  └──────────┘  └──────────┘
```

#### Step-by-Step Flow

```
Step 1: INITIATE BOOKING (synchronous, fast)
─────────────────────────────────────────────
  Client → POST /api/v1/bookings
    │
    ├─ Check idempotency_key → if exists, return existing booking
    ├─ Redis pre-check: rooms available?
    ├─ DB: optimistic lock → hold rooms (all dates atomically)
    ├─ DB: create booking record (status = HOLD)
    ├─ Kafka: publish BookingCreated event
    ├─ Kafka: publish delayed ExpireHold event (10 min delay)
    └─ Return booking_id, hold_expires_at

  Latency: < 500ms
  Client starts a 10-minute countdown timer


Step 2: SUBMIT PAYMENT (async handoff)
───────────────────────────────────────
  Client → POST /api/v1/bookings/{id}/pay
    │
    ├─ Validate booking status == HOLD
    ├─ Validate hold not expired
    ├─ DB: update status to PENDING_PAYMENT
    ├─ Kafka: publish PaymentRequested event (with idempotency_key)
    └─ Return: payment_id, poll_url for status

  Latency: < 200ms (no gateway call yet!)


Step 3: PAYMENT PROCESSING (async worker)
──────────────────────────────────────────
  Payment Worker consumes PaymentRequested event:
    │
    ├─ Check idempotency_key in payments table
    │   └─ If payment already exists with SUCCESS → skip (idempotent)
    │
    ├─ Call Payment Gateway (Razorpay) with idempotency_key
    │   │
    │   ├─ SUCCESS:
    │   │   ├─ DB: insert payment record (status = SUCCESS)
    │   │   ├─ DB: update booking status to CONFIRMED
    │   │   ├─ DB: convert held_rooms to booked_rooms in inventory
    │   │   ├─ Kafka: publish BookingConfirmed event
    │   │   └─ Redis: update availability cache
    │   │
    │   ├─ FAILED:
    │   │   ├─ DB: insert payment record (status = FAILED)
    │   │   ├─ DB: update booking status to FAILED
    │   │   ├─ Release held rooms
    │   │   ├─ Kafka: publish BookingFailed event
    │   │   └─ Redis: update availability cache (rooms back)
    │   │
    │   └─ TIMEOUT / AMBIGUOUS:
    │       ├─ DB: insert payment record (status = PROCESSING)
    │       ├─ Schedule gateway status check (poll every 30s for 5 min)
    │       └─ Do NOT release rooms yet — wait for definitive answer
    │
    └─ Gateway status poll resolves → proceed with SUCCESS or FAILED path


Step 4: NOTIFICATIONS (async, fully decoupled)
────────────────────────────────────────────────
  Notification Worker consumes BookingConfirmed event:
    │
    ├─ Send confirmation email with booking voucher
    ├─ Send SMS with booking code
    ├─ Send push notification
    └─ If any fails → retry with backoff (does NOT affect booking)

  Notification Worker consumes BookingFailed event:
    │
    └─ Send "booking failed" notification with retry link
```

#### Payment Idempotency in Detail

```
                    ┌──────────────────────────────────────┐
                    │        IDEMPOTENCY FLOW              │
                    └──────────────────────────────────────┘

  Request with idempotency_key = "idem_pay_xyz789"

  ┌─────────────────────┐
  │ Check payments table │
  │ WHERE idempotency_   │
  │ key = 'idem_pay_     │
  │ xyz789'              │
  └──────────┬──────────┘
             │
        Found?
        ┌────┴────┐
        │         │
       YES        NO
        │         │
        ▼         ▼
  ┌───────────┐  ┌───────────────────┐
  │ Return    │  │ Create payment    │
  │ existing  │  │ record with       │
  │ payment   │  │ status=INITIATED  │
  │ result    │  │                   │
  │           │  │ Call gateway with │
  │ (no new   │  │ same idempotency  │
  │  charge)  │  │ key               │
  └───────────┘  └───────────────────┘

  Even if gateway is called twice with same idempotency_key,
  the gateway itself won't charge twice (Razorpay/Stripe support this).
```

#### Hold Expiry — Durable & Reliable

```
When booking is created with HOLD status:

  1. DB: booking.hold_expires_at = now() + 10 minutes
  2. Kafka delayed queue / SQS with delay:
     publish({booking_id, action: EXPIRE_HOLD}, delay = 10 min)

When expire message fires (10 min later):

  Hold Expiry Worker:
    booking = db.get(booking_id)

    if booking.status == HOLD:
        // Still not paid — expire it
        db.updateStatus(booking_id, EXPIRED)
        inventoryService.releaseHold(booking.rooms, booking.dates)
        kafka.publish(BookingExpired event)
        redis.updateAvailability(...)

    else if booking.status == PENDING_PAYMENT:
        // Payment in progress — extend hold by 5 more minutes
        kafka.publish({booking_id, EXPIRE_HOLD}, delay = 5 min)

    else if booking.status == CONFIRMED:
        // Already paid — no-op
        return

    else:
        // FAILED or CANCELLED — rooms already released
        return
```

### Architecture Improvement

| Metric | Before (V1) | After (Deep Dive 4) |
|--------|-------------|---------------------|
| Booking API response time | 5-10s (sync payment + email) | < 500ms (async handoff) |
| Payment failure handling | Ambiguous state, possible double charge | Idempotent, definitive resolution |
| Gateway timeout handling | Unknown state | Poll + reconcile |
| Notification failure impact | Blocks booking confirmation | Zero impact (fully decoupled) |
| Hold expiry reliability | In-memory timer (lost on crash) | Durable queue, crash-safe |
| Audit trail | None | Full event log in Kafka |

---

## Deep Dive 5: Dynamic Pricing, Coupons & Caching

### The Problem

Hotel pricing is not static. Prices change based on:
- **Demand**: Prices spike during Diwali, New Year, summer holidays
- **Occupancy**: As rooms fill up, remaining rooms get more expensive
- **Day of week**: Weekends vs weekdays
- **Lead time**: Last-minute bookings vs advance bookings
- **Competition**: Competitor pricing

Additionally, coupons, bank offers, and loyalty discounts modify the final price. The pricing must be:
- Fast to compute (part of search results)
- Consistent between search and checkout (no bait-and-switch)
- Auditable (why did the user see this price?)

### Naive Approach (V1 Problems)

V1 uses a single `base_price` in the rate plan table. No dynamic adjustment, no demand-based pricing. Coupons are validated inline during booking (slow query per coupon).

### Optimized Solution

#### 1. Tiered Pricing Model

```
Final Price = Base Price × Seasonal Multiplier × Demand Multiplier × Day-of-Week Multiplier
              - Coupon Discount
              + Taxes (GST)

┌────────────────────────────────────────────────────────────────┐
│                    PRICING ENGINE                               │
└────────────────────────────────────────────────────────────────┘

  ┌──────────────┐
  │  Rate Plan   │  base_price = ₹10,000/night
  │  (per room   │
  │   type)      │
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Seasonal    │  December (peak) = 1.5x → ₹15,000
  │  Multiplier  │  July (monsoon) = 0.8x → ₹8,000
  │  (by date    │
  │   range)     │
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Demand      │  Occupancy > 80% = 1.3x → ₹19,500
  │  Multiplier  │  Occupancy < 30% = 0.9x → ₹7,200
  │  (by current │
  │   occupancy) │
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Day-of-Week │  Weekend (Fri-Sat) = 1.2x
  │  Multiplier  │  Weekday = 1.0x
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Price       │  Hotel sets: min ₹6,000, max ₹25,000
  │  Guardrails  │  Computed price clamped to this range
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Coupon /    │  MMTDEAL20 = 20% off (max ₹2,000)
  │  Discount    │  HDFCFEST = ₹1,500 off with HDFC card
  └──────┬───────┘
         │
         ▼
  ┌──────────────┐
  │  Final Price │  + 18% GST for rooms > ₹7,500/night
  │  + Tax       │  + 12% GST for rooms ≤ ₹7,500/night
  └──────────────┘
```

#### 2. Price Caching Strategy

```
                    ┌───────────────────────────────┐
                    │        CACHING LAYERS          │
                    └───────────────────────────────┘

  Layer 1: CDN (CloudFront)
  ─────────────────────────
  What:    Hotel metadata, photos, static descriptions
  TTL:     24 hours
  Hit rate: ~95% for hotel detail page metadata

  Layer 2: Redis (Application Cache)
  ───────────────────────────────────
  What:    Computed prices per room_type × date
           Availability counts
           Coupon definitions
  TTL:     5 minutes for prices, 1 minute for availability
  Hit rate: ~80% for search results

  Key structure:
    price:{hotel_id}:{room_type_id}:{date} → ₹15,000
    avail:{hotel_id}:{room_type_id}:{date} → 6
    coupon:{code} → {type: "percent", value: 20, max_discount: 2000, ...}

  Layer 3: Local In-Memory (Guava/Caffeine)
  ──────────────────────────────────────────
  What:    Hot hotel data, seasonal multiplier tables
  TTL:     1 minute
  Hit rate: ~60% for top 1000 hotels
```

#### 3. Price Consistency (Search → Checkout)

**Problem**: User sees ₹15,000 on search page, clicks "Book Now", and at checkout it says ₹18,000. Bad UX.

**Solution**: Price locking via **price token**:

```
Search API response includes a price_token:
{
  "hotel_id": "htl_taj_mum_001",
  "starting_price": 15000,
  "price_token": "pt_eyJhbGciOiJIUzI1NiJ9..."  // signed JWT
}

price_token contains:
{
  "hotel_id": "htl_taj_mum_001",
  "room_type_id": "rt_taj_dlx_sea_001",
  "rate_plan_id": "rp_taj_dlx_bf_001",
  "price_per_night": 15000,
  "computed_at": "2024-06-20T14:25:00Z",
  "expires_at": "2024-06-20T14:40:00Z"  // 15 min validity
}

At booking time:
  1. Client sends price_token with booking request
  2. Server verifies JWT signature (not tampered)
  3. If not expired: honor the price (even if live price changed)
  4. If expired: recompute price, show updated price to user
```

#### 4. Coupon Validation Architecture

```
┌──────────────────────────────────────────────────┐
│              COUPON SERVICE                        │
└──────────────────────────────────────────────────┘

  Coupon Definition (in DB + cached in Redis):
  {
    "code": "MMTDEAL20",
    "type": "PERCENTAGE",
    "value": 20,
    "max_discount": 2000,
    "min_booking_value": 5000,
    "valid_from": "2024-06-01",
    "valid_until": "2024-06-30",
    "max_uses_total": 100000,
    "max_uses_per_user": 1,
    "applicable_hotel_types": ["HOTEL", "RESORT"],
    "applicable_cities": ["Mumbai", "Goa", "Delhi"],
    "payment_method_restriction": null,
    "is_active": true
  }

  Validation flow:
    1. Redis: fetch coupon definition (< 1ms)
    2. Check: is code valid? (date range, active)
    3. Check: is user eligible? (usage count from Redis counter)
    4. Check: does booking qualify? (min value, city, hotel type)
    5. Compute discount: min(booking_value × 20%, ₹2,000)
    6. Redis INCR: increment usage counter (atomic)

  Usage tracking:
    coupon_usage:{code}:total → 45231  (atomic counter)
    coupon_usage:{code}:user:{user_id} → 1  (per-user counter)
```

#### 5. Price Recomputation Pipeline

When pricing inputs change, prices in Redis need updating:

```
Triggers for price recomputation:
  1. Hotel updates base price → Kafka event → Price Worker → Update Redis
  2. Occupancy crosses threshold (e.g., 80%) → Inventory event → Price Worker
  3. Seasonal calendar changes → Scheduled job (daily) → Batch update Redis
  4. New coupon launched → Coupon service → Invalidate affected cached prices

Price Worker:
  consumes PriceRecomputeRequired events from Kafka
  for each affected (hotel, room_type, date):
    new_price = pricingEngine.compute(hotel, roomType, date)
    redis.set("price:{hotel}:{room}:{date}", new_price, TTL=5min)
    elasticsearch.updatePartial(hotel_id, {starting_price: min_across_rooms})
```

### Architecture Improvement

| Metric | Before (V1) | After (Deep Dive 5) |
|--------|-------------|---------------------|
| Price computation | Static base_price only | Dynamic multi-factor pricing |
| Price retrieval (search) | DB query per request | Redis cache (< 1ms) |
| Price consistency (search→book) | Not guaranteed | Price token (JWT, 15 min) |
| Coupon validation | Inline DB query (50ms) | Redis lookup + atomic counter (< 5ms) |
| Static content serving | From app server | CDN (< 20ms globally) |
| Cache hit rate | 0% (no cache) | ~80% for prices, ~95% for static |

---

## Deep Dive 6: Compound Search Query Optimization (Dates + Guests + Location)

### The Problem

A hotel search request carries four tightly coupled parameters:

```
{
  "location": "Goa" or {lat: 15.49, lng: 73.82},
  "check_in": "2024-12-24",
  "check_out": "2024-12-27",     // 3 nights
  "guests": {"adults": 2, "children": 1},
  "rooms_needed": 1
}
```

To answer this query the system must:
1. **Resolve location** → find all hotels in that area
2. **Check availability** → the room must be free on **every** night in the date range (not just one)
3. **Match occupancy** → the room must support 2 adults + 1 child
4. **Intersect** all three constraints and return results sorted by price/rating/distance

Each constraint individually is cheap. The **intersection** across millions of (hotel × room_type × date) combinations is where things get expensive. A naive JOIN-based approach scans billions of rows and times out.

### Why This Is Hard — The Combinatorial Explosion

```
Scale of the problem:

  Hotels in India                     ~200,000
  Avg room types per hotel            5
  Total room types                    1,000,000
  Search window (next 180 days)       180
  Inventory rows (room_type × date)   180,000,000

  A 3-night search must verify availability on ALL 3 dates for each room type.
  That's up to 3,000,000 row checks just for hotels in a single city.
```

### Naive Approach (V1 — The Problem Query)

```sql
SELECT h.hotel_id, h.name, h.star_rating,
       rt.room_type_id, rt.name AS room_name,
       MIN(rp.base_price) AS price_per_night,
       COUNT(DISTINCT i.date) AS available_nights
FROM hotels h
  JOIN room_types rt ON h.hotel_id = rt.hotel_id
  JOIN rate_plans rp ON rt.room_type_id = rp.room_type_id
  JOIN inventory i  ON rt.room_type_id = i.room_type_id
WHERE h.city = 'Goa'
  AND rt.max_adults >= 2
  AND rt.max_children >= 1
  AND i.date IN ('2024-12-24', '2024-12-25', '2024-12-26')
  AND (i.total_rooms - i.booked_rooms - i.held_rooms) >= 1
GROUP BY h.hotel_id, rt.room_type_id
HAVING COUNT(DISTINCT i.date) = 3   -- available on ALL 3 nights
ORDER BY price_per_night ASC
LIMIT 20;
```

**Why it fails at scale:**

| Issue | Impact |
|-------|--------|
| 4-table JOIN on 180M inventory rows | Query planner chooses nested loop → O(n³) |
| `HAVING COUNT = 3` forces full group aggregation | Can't short-circuit on first unavailable date |
| No geo index — `city = 'Goa'` is a string match | Hotels near Goa border but listed under different city are missed |
| `MIN(rp.base_price)` computed per query | Redundant computation on every search |
| Single PostgreSQL instance | All search + booking load on same DB |
| **Latency: 2-8 seconds** | Unacceptable for search |

### Optimized Solution: Multi-Stage Query Pipeline

The key insight: **decompose the monolithic query into stages, each using the data store best suited for that filter type.**

```
┌──────────────────────────────────────────────────────────────────────┐
│              COMPOUND SEARCH — MULTI-STAGE PIPELINE                    │
└──────────────────────────────────────────────────────────────────────┘

  User query: Goa, Dec 24-27, 2A+1C, 1 room

  ┌────────────────────────────────────────────────────────────────────┐
  │ STAGE 1: Location + Metadata Filtering         [Elasticsearch]     │
  │                                                                    │
  │  "Give me hotel IDs in Goa that have rooms fitting 2A+1C"          │
  │   Input:  location, guest count, static filters                    │
  │   Output: ~500 candidate hotel+room_type pairs                     │
  │   Cost:   ~30-50ms (inverted index + geo_point)                    │
  └────────────────────────────┬───────────────────────────────────────┘
                               │ 500 (hotel_id, room_type_id) pairs
                               ▼
  ┌────────────────────────────────────────────────────────────────────┐
  │ STAGE 2: Date-Range Availability Check              [Redis]        │
  │                                                                    │
  │  "Of these 500 rooms, which have availability on ALL 3 nights?"    │
  │   Input:  500 room_type_ids × 3 dates = 1,500 Redis keys          │
  │   Output: ~80 room types with full-range availability              │
  │   Cost:   ~3-8ms (pipelined MGET)                                  │
  └────────────────────────────┬───────────────────────────────────────┘
                               │ 80 available (hotel, room_type) pairs
                               ▼
  ┌────────────────────────────────────────────────────────────────────┐
  │ STAGE 3: Pricing + Sorting + Pagination         [Redis + Memory]   │
  │                                                                    │
  │  "Compute total price for 3 nights, sort, return top 20"           │
  │   Input:  80 room types × 3 dates (prices from Redis)             │
  │   Output: 20 hotels, sorted by price/rating/distance               │
  │   Cost:   ~2-5ms                                                   │
  └────────────────────────────┬───────────────────────────────────────┘
                               │ 20 hotels with full details
                               ▼
  ┌────────────────────────────────────────────────────────────────────┐
  │ STAGE 4: Response Assembly                      [Application]      │
  │                                                                    │
  │  Merge hotel metadata (from ES) + live price + availability        │
  │  Attach price_token (JWT) for each result                          │
  │   Cost:   ~2-3ms                                                   │
  └────────────────────────────────────────────────────────────────────┘

  Total latency: ~40-70ms  (vs 2-8 seconds with monolithic SQL)
```

### Stage 1 Deep Dive: Location + Guest Filtering in Elasticsearch

#### How Location Search Actually Works

Location input comes in three forms. Each resolves differently:

```
Form 1: City/Region name — "Goa", "Mumbai"
  → ES keyword filter: {"term": {"city": "Goa"}}
  → Exact match on pre-indexed city field

Form 2: Specific landmark — "Hotels near Gateway of India"
  → Geocode "Gateway of India" to (18.9220, 72.8347) via Google Maps API
  → ES geo_distance filter within 10km radius
  → Results sorted by distance

Form 3: Map viewport — User drags map to a bounding box
  → ES geo_bounding_box filter with top-left and bottom-right coordinates
  → Returns all hotels within the visible rectangle
```

#### Elasticsearch Uses a Geo-Index (Not Haversine Scans)

When we index `"location": {"type": "geo_point"}`, Elasticsearch stores each hotel's coordinates in a **BKD tree** (Block K-Dimensional tree). This is the same spatial index structure used by PostGIS and Lucene.

```
How BKD tree works for geo_point:

  1. All hotel coordinates are projected to a 2D plane
  2. Points are recursively split by alternating dimensions (lat, then lng)
  3. Leaf nodes contain small clusters of nearby points

  Query: "Find hotels within 10km of (15.49, 73.82)"
    → Compute bounding box around the circle
    → Traverse BKD tree, prune branches outside the box
    → For remaining candidates, compute exact distance
    → Complexity: O(√n) average, vs O(n) for full scan

  For 200K hotels: ~450 comparisons instead of 200,000
```

#### Guest/Occupancy Filtering with Nested Documents

Room types are stored as **nested documents** inside the hotel document. This is critical because guest capacity is a property of the room type, not the hotel.

```json
{
  "hotel_id": "htl_resort_goa_001",
  "name": "Taj Fort Aguada",
  "city": "Goa",
  "location": {"lat": 15.49, "lon": 73.77},
  "star_rating": 5,
  "room_types": [
    {
      "room_type_id": "rt_001",
      "name": "Deluxe Sea View",
      "max_adults": 2,
      "max_children": 1,
      "max_occupancy": 3,
      "base_price": 18000,
      "meal_plans": ["CP", "MAP"],
      "cancellation_type": "FREE"
    },
    {
      "room_type_id": "rt_002",
      "name": "Premium Suite",
      "max_adults": 3,
      "max_children": 2,
      "max_occupancy": 5,
      "base_price": 35000,
      "meal_plans": ["CP", "MAP", "AP"],
      "cancellation_type": "FREE"
    }
  ]
}
```

The compound Elasticsearch query for Stage 1:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "geo_distance": {
            "distance": "25km",
            "location": {"lat": 15.49, "lon": 73.82}
          }
        }
      ],
      "filter": [
        {"term": {"is_active": true}},
        {
          "nested": {
            "path": "room_types",
            "query": {
              "bool": {
                "must": [
                  {"range": {"room_types.max_adults": {"gte": 2}}},
                  {"range": {"room_types.max_children": {"gte": 1}}}
                ]
              }
            },
            "inner_hits": {
              "size": 10,
              "_source": ["room_types.room_type_id", "room_types.base_price"]
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "_geo_distance": {
        "location": {"lat": 15.49, "lon": 73.82},
        "order": "asc",
        "unit": "km"
      }
    }
  ],
  "size": 500
}
```

**Why nested and not flat?** If room types were flat fields (arrays), ES can't correlate `max_adults >= 2` AND `max_children >= 1` to the **same** room type. A hotel with Room A (max_adults=3, max_children=0) and Room B (max_adults=1, max_children=2) would incorrectly match. Nested documents enforce per-room-type filtering.

`inner_hits` returns only the matching room types, so we know exactly which room_type_ids to check availability for in Stage 2.

### Stage 2 Deep Dive: Date-Range Availability in Redis

#### The Core Challenge — ALL Dates Must Be Available

A 3-night stay (Dec 24, 25, 26) is only valid if the room has availability on **every single night**. One sold-out night invalidates the entire stay.

#### Data Model in Redis

```
Key pattern:
  avail:{hotel_id}:{room_type_id}:{date} → available_count

Example (Deluxe Sea View at Taj Fort Aguada, 10 rooms total):
  avail:htl_resort_goa_001:rt_001:2024-12-24 → 6
  avail:htl_resort_goa_001:rt_001:2024-12-25 → 4
  avail:htl_resort_goa_001:rt_001:2024-12-26 → 0   ← SOLD OUT on Dec 26
  avail:htl_resort_goa_001:rt_001:2024-12-27 → 8
```

In this example, a Dec 24-27 stay fails because Dec 26 has zero availability, even though the other dates are fine.

#### Pipelined MGET for Batch Lookup

Stage 1 returned 500 (hotel, room_type) pairs. For a 3-night stay, that's 1,500 keys to look up. Redis handles this efficiently with pipelining:

```
Pseudocode:

function checkDateRangeAvailability(candidates, checkIn, checkOut, roomsNeeded):
    dates = generateDateRange(checkIn, checkOut)  // [Dec 24, 25, 26]
    numNights = dates.length

    // Build all keys in one batch
    keys = []
    for each (hotelId, roomTypeId) in candidates:
        for each date in dates:
            keys.push("avail:{hotelId}:{roomTypeId}:{date}")

    // Single round-trip to Redis (1,500 keys)
    values = redis.mget(keys)   // returns [6, 4, 0, 8, 3, 5, 2, ...]

    // Process results — check ALL dates for each room type
    availableRooms = []
    idx = 0
    for each (hotelId, roomTypeId) in candidates:
        minAvailability = ∞
        for i in range(numNights):
            count = parseInt(values[idx]) or 0
            minAvailability = min(minAvailability, count)
            idx++

        if minAvailability >= roomsNeeded:
            availableRooms.push({hotelId, roomTypeId, minAvail: minAvailability})

    return availableRooms   // ~80 results from 500 candidates
```

**Performance**: Redis MGET of 1,500 keys takes ~3-5ms (pipelined, all in memory). No network round-trip per key.

**Key insight**: `minAvailability` across all dates determines if the stay is possible. If any date has 0, the room type is rejected.

#### Optimization: Short-Circuit on First Unavailable Date

For long stays (7-14 nights), checking all dates is wasteful if the first date is already sold out. Use a Lua script to stop early:

```lua
-- Redis Lua script: check_date_range.lua
-- Returns minimum availability across all dates, short-circuits on 0

local min_avail = math.huge
for i, key in ipairs(KEYS) do
    local val = tonumber(redis.call('GET', key)) or 0
    if val < tonumber(ARGV[1]) then
        return -1  -- short-circuit: not enough rooms on this date
    end
    if val < min_avail then
        min_avail = val
    end
end
return min_avail
```

For a room that's sold out on Dec 26, this returns after checking 3 keys instead of all 14.

#### Alternative Data Model: Bitmap-Based Availability

For extremely high QPS or very long date ranges, a bitmap approach can be faster:

```
Instead of one key per date, store a bitmap per room type for the next 180 days:

  Key: avail_bitmap:{hotel_id}:{room_type_id}
  Value: 180-bit bitmap where bit[i] = 1 if day i has availability

  Bit 0 = today, Bit 1 = tomorrow, ..., Bit 179 = 180 days from now

  Check-in Dec 24 (day offset 45), Check-out Dec 27 (day offset 48):
    Check bits 45, 46, 47 → all must be 1

  Redis command:
    BITCOUNT avail_bitmap:htl_001:rt_001 45 47
    → if result == 3, all 3 nights are available
```

**Trade-off**: Bitmaps lose the exact available count (only know available/not-available). Good for a fast first pass; exact counts fetched in Stage 3 only for surviving candidates.

### Stage 3 Deep Dive: Pricing Across Date Range

Once we know which room types are available for all dates, compute the total stay cost:

```
For each surviving (hotel, room_type):
    totalPrice = 0
    for each date in [checkIn ... checkOut-1]:
        nightPrice = redis.get("price:{hotel}:{room}:{date}")
        totalPrice += nightPrice

    result = {
        hotelId,
        roomTypeId,
        pricePerNight: totalPrice / numNights,   // average for display
        totalPrice: totalPrice,                    // for sorting
        availableRooms: minAvail                   // from Stage 2
    }
```

Prices are pre-computed by the Pricing Engine (Deep Dive 5) and cached in Redis. No computation at query time — just lookups.

**Sorting** happens in application memory on the ~80 surviving results (trivial cost):

```
Sort options:
  - Price (low to high):   sort by totalPrice ASC
  - Price (high to low):   sort by totalPrice DESC
  - Rating:                sort by user_rating DESC (from ES)
  - Distance:              sort by distance_km ASC (from ES geo_distance)
  - Popularity:            sort by popularity_score DESC (from ES)
```

### How Data Is Stored — Schema Design Decisions

#### PostgreSQL (Source of Truth)

```sql
-- Hotels table: static metadata, rarely changes
CREATE TABLE hotels (
    hotel_id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    state VARCHAR(100),
    country_code CHAR(2) DEFAULT 'IN',
    latitude DECIMAL(10, 7) NOT NULL,
    longitude DECIMAL(10, 7) NOT NULL,
    star_rating SMALLINT,
    amenities JSONB,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_hotels_city ON hotels (city) WHERE is_active = TRUE;
CREATE INDEX idx_hotels_geo ON hotels USING GIST (
    ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)
);

-- Room types: semi-static, changes when hotel updates configuration
CREATE TABLE room_types (
    room_type_id UUID PRIMARY KEY,
    hotel_id UUID REFERENCES hotels(hotel_id),
    name VARCHAR(255) NOT NULL,
    max_adults SMALLINT NOT NULL,
    max_children SMALLINT NOT NULL DEFAULT 0,
    max_occupancy SMALLINT NOT NULL,
    total_rooms INT NOT NULL,
    bed_type VARCHAR(50),
    room_size_sqft INT,
    amenities JSONB
);
CREATE INDEX idx_rt_hotel ON room_types (hotel_id);
CREATE INDEX idx_rt_occupancy ON room_types (max_adults, max_children);

-- Inventory: high-write table, partitioned by month
-- One row per (room_type × date)
CREATE TABLE inventory (
    inventory_id UUID PRIMARY KEY,
    room_type_id UUID NOT NULL,
    hotel_id UUID NOT NULL,
    date DATE NOT NULL,
    total_rooms INT NOT NULL,
    booked_rooms INT NOT NULL DEFAULT 0,
    held_rooms INT NOT NULL DEFAULT 0,
    version INT NOT NULL DEFAULT 0,
    CONSTRAINT no_overbooking CHECK (booked_rooms + held_rooms <= total_rooms)
) PARTITION BY RANGE (date);

CREATE INDEX idx_inv_room_date ON inventory (room_type_id, date);
CREATE INDEX idx_inv_hotel_date ON inventory (hotel_id, date);
```

**Why this schema instead of a single denormalized table?**

| Approach | Pros | Cons |
|----------|------|------|
| Single denormalized table (hotel + room + inventory) | One query fetches everything | 180M+ row table; hotel metadata duplicated per date row; updates propagate to millions of rows |
| Normalized (3 tables) | Hotel metadata updated once; inventory partitioned and lean | JOINs needed — but we avoid JOINs entirely by not querying PG for search |

We use normalized tables in PostgreSQL as the source of truth but **never query PG for user-facing search**. The search path reads from Elasticsearch + Redis, which hold denormalized views of the same data.

#### Elasticsearch (Search Index)

```
Document granularity: ONE document per hotel (with nested room types)
Why not one document per room type?
  → Hotel-level attributes (location, star_rating) would be duplicated
  → Updating hotel metadata means updating N documents instead of 1
  → Nested queries handle room-level filtering correctly

Index settings:
  - 5 primary shards (for ~200K hotels)
  - 1 replica per shard (for read throughput and HA)
  - Refresh interval: 30 seconds (near real-time sync from Kafka)
```

#### Redis (Availability + Price Cache)

```
Data layout:

  Availability (per room_type per date):
    Key:   avail:{hotel_id}:{room_type_id}:{YYYY-MM-DD}
    Value: integer (available room count)
    TTL:   5 minutes (refreshed via Kafka consumer on every booking/cancellation)

  Price (per room_type per date):
    Key:   price:{hotel_id}:{room_type_id}:{YYYY-MM-DD}
    Value: integer (price in paise for precision)
    TTL:   5 minutes

  Memory estimation:
    1M room_types × 180 days = 180M keys (availability)
    1M room_types × 180 days = 180M keys (price)
    Total: 360M keys
    Avg key size: ~60 bytes, avg value: ~8 bytes
    Total memory: ~360M × 68 bytes ≈ 24 GB
    → fits in a Redis Cluster with 4 nodes (8 GB each)
```

### Handling Multi-Room Bookings (2 Rooms for 4 Adults)

When a family needs 2 rooms, the availability check changes:

```
Query: Goa, Dec 24-27, 4 adults 2 children, 2 rooms

Stage 1 (ES): Find rooms where max_adults >= 2 (per room) or max_adults >= 4 (single large room)
              → return room types that can fit the group across 1 or 2 rooms

Stage 2 (Redis): For each room type, check minAvailability >= 2 (need 2 rooms, not 1)
                 → "avail:htl_001:rt_001:2024-12-24" must be >= 2 on ALL dates

This is handled by passing roomsNeeded=2 to the availability check function.
The minAvailability threshold changes from >= 1 to >= 2.
```

### Query Optimization Summary

```
┌──────────────────────────────────────────────────────────────────┐
│                WHY EACH STAGE EXISTS                              │
└──────────────────────────────────────────────────────────────────┘

  Without staged pipeline:
    200,000 hotels × 5 room_types × 3 nights = 3,000,000 checks
    All against PostgreSQL with JOINs = 2-8 seconds

  With staged pipeline:
    Stage 1 (ES):     200,000 → 500 candidates      (geo + occupancy filter)
    Stage 2 (Redis):  500 → 80 candidates            (date-range availability)
    Stage 3 (Redis):  80 → 20 results                (pricing + sort + paginate)

  Each stage reduces the candidate set by ~5-10x.
  Each stage uses the optimal data store for its filter type.

  ┌────────────────┬──────────────────────┬──────────────────────────┐
  │ Filter Type    │ Best Data Store      │ Why                      │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Location       │ Elasticsearch        │ BKD tree / geo_point     │
  │                │                      │ index, O(√n) lookup      │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Guest capacity │ Elasticsearch        │ Nested document query,   │
  │                │                      │ correlated per room type │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Star rating,   │ Elasticsearch        │ Inverted index, instant  │
  │ amenities,     │                      │ filtering on keyword     │
  │ hotel type     │                      │ fields                   │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Date-range     │ Redis                │ O(1) per key, pipelined  │
  │ availability   │                      │ MGET, real-time updates  │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Dynamic price  │ Redis                │ Pre-computed, O(1)       │
  │ per night      │                      │ lookup per date          │
  ├────────────────┼──────────────────────┼──────────────────────────┤
  │ Full-text      │ Elasticsearch        │ Text analyzers,          │
  │ search         │                      │ BM25 scoring             │
  └────────────────┴──────────────────────┴──────────────────────────┘
```

### Edge Cases

#### 1. Check-in Today (Same-Day Booking)

Availability must reflect rooms that have been checked out today but not yet cleaned. Hotels update inventory via the Hotel Admin Panel, but there's a lag.

**Solution**: For same-day bookings, add a `same_day_cutoff_hour` per hotel (e.g., 14:00). After the cutoff, today's inventory is frozen and new same-day bookings are blocked.

#### 2. Long Stay (30+ Nights)

A 30-night search means checking 30 Redis keys per room type. With 500 candidates, that's 15,000 keys.

**Solution**: Redis MGET handles this fine (~10ms for 15K keys). But the Lua short-circuit script helps most here — if a room is sold out on night 3, we skip the remaining 27 checks.

#### 3. Flexible Date Search ("Cheapest 3 nights in December")

The user doesn't specify exact dates — they want the cheapest window.

**Solution**: Precompute a `min_3night_price` per room type for each possible check-in date in December (28 windows). Store in Redis as:

```
flex_price:{hotel}:{room}:3night:2024-12-01 → 42000
flex_price:{hotel}:{room}:3night:2024-12-02 → 43500
...
```

A background job recomputes these daily. The search query filters by `flex_price < budget` and sorts by `flex_price`.

#### 4. Location Ambiguity ("Goa" Means Different Things)

"Goa" could mean North Goa beaches, South Goa, or Panaji city center. Different users expect different results.

**Solution**: Use a **location hierarchy** in Elasticsearch:

```json
{
  "location_hierarchy": {
    "country": "India",
    "state": "Goa",
    "region": "North Goa",
    "city": "Calangute",
    "locality": "Baga Beach"
  }
}
```

When user searches "Goa", match at state level. When they search "Baga Beach", match at locality level. Elasticsearch's multi-level keyword fields handle this with a single query.

### Architecture Improvement

| Metric | Before (Monolithic SQL) | After (Multi-Stage Pipeline) |
|--------|------------------------|------------------------------|
| Search latency | 2-8 seconds | 40-70ms |
| Location filtering | String match `city = 'Goa'` | Geo BKD tree index O(√n) |
| Date range check | `HAVING COUNT = 3` (full aggregation) | Pipelined MGET + short-circuit |
| Guest filtering | JOIN with room_types table | ES nested document query |
| Candidate reduction | None (all rows scanned) | 200K → 500 → 80 → 20 |
| Data store per filter | All on PostgreSQL | ES (metadata) + Redis (live data) |
| Multi-room booking | Complex sub-query | `minAvail >= roomsNeeded` |
| Long stays (30 nights) | 30-way JOIN or loop | 30 Redis keys in single MGET |

---

**Next** → [📊 Final HLD](05-final-hld.md)
