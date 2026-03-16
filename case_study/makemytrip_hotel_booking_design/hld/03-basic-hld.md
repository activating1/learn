# 🏗️ Basic HLD (V1 - Naive)

[← API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## V1 Architecture — The Simple Monolith

Let's start with the simplest architecture that works and identify every problem.

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                     │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐    │
│  │  Web App │  │ Mobile   │  │ Mobile   │  │ Hotel Partner Portal │    │
│  │ (React)  │  │ (iOS)    │  │(Android) │  │  (Inventory Mgmt)   │    │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────────┬──────────┘    │
└───────┼──────────────┼──────────────┼───────────────────┼──────────────┘
        │              │              │                   │
        └──────────────┴──────────────┴───────────────────┘
                                │
                          ┌─────┴─────┐
                          │   Nginx   │
                          │   (LB)    │
                          └─────┬─────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
              ┌─────┴─────┐         ┌──────┴──────┐
              │  App      │         │  App        │
              │  Server   │         │  Server     │
              │  (Node/   │         │  (Node/     │
              │   Django) │         │   Django)   │
              └─────┬─────┘         └──────┬──────┘
                    │                       │
                    └───────────┬───────────┘
                                │
                    ┌───────────┴───────────┐
                    │                       │
              ┌─────┴─────┐         ┌──────┴──────┐
              │PostgreSQL │         │   Redis     │
              │  (Single  │         │  (Session   │
              │  Primary) │         │   Cache)    │
              └───────────┘         └─────────────┘
```

### Component Responsibilities

| Component | Responsibility |
|-----------|---------------|
| Nginx (LB) | Load balancing across app servers, SSL termination |
| App Server | ALL business logic: search, booking, payment, inventory |
| PostgreSQL | Single database for everything: hotels, inventory, bookings, users, payments |
| Redis | Session storage, basic caching |

---

## Request Flows

### Flow 1: Hotel Search

```
Client → Nginx → App Server → PostgreSQL (complex JOIN query) → Response

SQL executed:
  SELECT h.*, MIN(rp.base_price) as starting_price,
         SUM(i.available_rooms) as rooms_available
  FROM hotels h
  JOIN room_types rt ON h.hotel_id = rt.hotel_id
  JOIN rate_plans rp ON rt.room_type_id = rp.room_type_id
  JOIN inventory i ON rt.room_type_id = i.room_type_id
  WHERE h.city = 'Mumbai'
    AND i.date BETWEEN '2024-07-15' AND '2024-07-17'
    AND i.available_rooms > 0
    AND h.star_rating >= 4
  GROUP BY h.hotel_id
  ORDER BY starting_price ASC
  LIMIT 20 OFFSET 0;

Latency: 800ms - 3s (depending on data size and concurrent queries)
```

### Flow 2: Initiate Booking (Create Hold)

```
Client → Nginx → App Server:

  BEGIN TRANSACTION;

    -- Check availability
    SELECT available_rooms FROM inventory
    WHERE room_type_id = 'rt_xxx' AND date IN ('2024-07-15', '2024-07-16', '2024-07-17')
    FOR UPDATE;    -- Row-level lock

    -- If available, decrement availability and increment held
    UPDATE inventory
    SET held_rooms = held_rooms + 1,
        available_rooms = available_rooms - 1
    WHERE room_type_id = 'rt_xxx' AND date IN ('2024-07-15', '2024-07-16', '2024-07-17');

    -- Create booking record
    INSERT INTO bookings (...) VALUES (...);

    -- Create booking_rooms record
    INSERT INTO booking_rooms (...) VALUES (...);

  COMMIT;

  -- Schedule hold expiry (setTimeout / cron)
  scheduleHoldExpiry(booking_id, 10 minutes);

Response: booking with status = HOLD
```

### Flow 3: Payment & Confirmation

```
Client → Nginx → App Server:

  1. Validate booking is in HOLD status and hold hasn't expired
  2. Update status to PENDING_PAYMENT
  3. Call Payment Gateway (Razorpay/PayU) API
  4. Wait for gateway response (sync call, blocks 2-5 seconds)
  5. If SUCCESS:
     - Update booking status to CONFIRMED
     - Convert held_rooms to booked_rooms in inventory
     - Send confirmation email (inline, blocks further)
     - Send SMS (inline, blocks further)
  6. If FAILED:
     - Update booking status to FAILED
     - Release held rooms (increment available, decrement held)
```

### Flow 4: Cancellation

```
Client → Nginx → App Server:

  BEGIN TRANSACTION;

    -- Get booking details
    SELECT * FROM bookings WHERE booking_id = 'bkg_xxx';

    -- Calculate refund based on cancellation policy
    refund_amount = calculateRefund(booking, policy);

    -- Update booking status
    UPDATE bookings SET status = 'CANCELLED', refund_amount = refund_amount;

    -- Release rooms back to inventory
    UPDATE inventory
    SET booked_rooms = booked_rooms - 1,
        available_rooms = available_rooms + 1
    WHERE room_type_id = 'rt_xxx' AND date IN (...);

    -- Initiate refund via payment gateway (sync call)
    refund_response = paymentGateway.refund(payment_id, refund_amount);

    -- Record refund
    UPDATE payments SET status = 'REFUNDED', refund_id = refund_response.id;

  COMMIT;

  -- Send cancellation email (inline)
  sendCancellationEmail(booking);
```

---

## 🚨 Problems with V1

### Problem 1: Search is Brutally Slow

| Issue | Impact |
|-------|--------|
| Complex JOINs across hotels, room_types, rate_plans, inventory | 800ms-3s per query |
| No full-text search capability | Can't search "beach resort near airport" |
| No geo-spatial indexing | Distance-based search requires calculating distance for every hotel |
| Filters + sorting on RDBMS = table scans | Gets worse as data grows |
| Search and booking queries hit same DB | Booking transactions slow down searches |

**Why this matters**: 3s search latency = users leave. Target is < 500ms P99.

### Problem 2: Double Booking is Possible

| Scenario | What Happens |
|----------|-------------|
| Two users book the last room simultaneously | Both read `available_rooms = 1`, both try to book |
| `FOR UPDATE` lock helps but... | Lock contention under high concurrency (flash sales) |
| Hold expiry via cron/setTimeout | If server crashes, holds never expire; rooms stuck forever |
| Race condition window | Between reading availability and locking, another transaction can slip in |

**Why this matters**: Guest arrives, hotel says "no room available" — worst possible UX, legal liability.

### Problem 3: Payment Processing is Fragile

| Issue | Impact |
|-------|--------|
| Synchronous gateway call blocks worker thread | 2-5s per payment; at 500 bookings/sec = 2500 blocked threads |
| No idempotency handling | Network retry = double charge |
| Gateway timeout mid-payment | Money deducted but booking not confirmed — worst case |
| No payment status reconciliation | Lost payments go undetected |
| Inline email/SMS sends | Further blocks the response; if email service down, booking fails |

**Why this matters**: Payment failures at scale = revenue loss + customer trust damage.

### Problem 4: Single PostgreSQL is a Bottleneck

| Issue | Impact |
|-------|--------|
| Search queries (read-heavy) compete with booking transactions (write-heavy) | Lock contention, both slow down |
| Single primary = single point of failure | DB down = entire platform down |
| Inventory table gets 1.8B rows (180-day window) | Index bloat, slow queries |
| No horizontal scaling | Can't add more DB nodes for more throughput |
| Backup/maintenance impacts production | Vacuum, reindex = latency spikes |

**Why this matters**: 5K search QPS + 500 booking QPS on a single DB = inevitable failure at peak.

### Problem 5: No Async Processing

| Issue | Impact |
|-------|--------|
| Email/SMS sent inline during booking | Booking response delayed by 1-2s; email service down = booking fails |
| Hold expiry relies on app server memory | Server restart = orphaned holds, rooms stuck |
| Inventory updates from hotels processed inline | Slow API response for hotel partners |
| No event-driven architecture | Can't add new features (analytics, notifications) without touching booking code |

**Why this matters**: Tight coupling means one failure cascades. Email service down shouldn't break bookings.

### Problem 6: No Caching Strategy

| Issue | Impact |
|-------|--------|
| Every search hits PostgreSQL | 5K QPS to DB; most searches are repeated (Mumbai hotels, Goa hotels) |
| Hotel metadata fetched on every request | Same hotel info served 10K times/day, always from DB |
| No CDN for static assets | Photos, hotel descriptions served from app servers |
| Price/availability always from DB | Even for browse-only users who won't book |

**Why this matters**: 80% of searches are for the same popular destinations. DB is doing redundant work.

---

## Summary: V1 vs What We Need

| Aspect | V1 (Naive) | Target |
|--------|-----------|--------|
| Search Latency | 800ms - 3s | < 500ms P99 |
| Booking Throughput | ~50/sec | 500/sec peak |
| Availability | Single DB = SPOF | 99.99% |
| Double Booking | Possible under race conditions | Zero tolerance |
| Payment Handling | Sync, fragile | Async, idempotent, reconciled |
| Scalability | Vertical only | Horizontal |
| Hold Expiry | In-memory timer (unreliable) | Durable, survives crashes |
| Notifications | Inline (blocking) | Async (non-blocking) |

These problems set up our deep dives in the next section.

---

**Next** → [⚡ Deep Dives](04-deep-dives.md)
