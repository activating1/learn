# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: OTP Authentication & Session Management

### The Problem

V1 sends OTP synchronously via SMS in the request path:
- Login request blocked for 1-3 seconds while SMS sends
- SMS provider failure = login failure (tight coupling)
- No rate limiting → brute-force 6-digit OTP in ~500K attempts
- OTP stored in PostgreSQL → unnecessary DB load for ephemeral data
- No session management → JWT with no revocation mechanism

### Naive Approach

```python
def send_otp(phone):
    otp = random.randint(100000, 999999)
    db.insert("otp_store", phone=phone, otp=otp)  # PostgreSQL write
    twilio.send_sms(phone, f"OTP: {otp}")           # Blocks 1-3 seconds!
    return {"message": "sent"}
```

### Optimized: Redis-Backed OTP with Async SMS + Rate Limiting

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    OTP AUTHENTICATION FLOW                                   │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: Request OTP                                                       │
│  ┌──────────┐    ┌──────────────┐    ┌─────────┐    ┌──────────────┐      │
│  │ Customer │───►│  Auth Service │───►│  Redis  │───►│ Kafka:       │      │
│  │ App      │    │              │    │         │    │ sms-outbound │      │
│  │          │◄───│ 1. Rate check│    │ OTP +   │    └──────┬───────┘      │
│  │ "OTP     │    │ 2. Gen OTP   │    │ TTL 5m  │           │              │
│  │  sent"   │    │ 3. Store Redis│   │ Rate    │           ▼              │
│  │ (100ms)  │    │ 4. Kafka emit │   │ counter │    ┌──────────────┐      │
│  └──────────┘    │ 5. Return     │   └─────────┘    │  SMS Worker  │      │
│                  │    immediately │                   │  (Twilio)    │      │
│                  └──────────────┘                    │              │      │
│                                                      │  Async send  │      │
│                                                      │  with retry  │      │
│                                                      └──────────────┘      │
│                                                                             │
│  Step 2: Verify OTP                                                        │
│  ┌──────────┐    ┌──────────────┐    ┌─────────┐                          │
│  │ Customer │───►│  Auth Service │───►│  Redis  │                          │
│  │ App      │    │              │    │         │                          │
│  │          │◄───│ 1. Rate check│    │ GET otp │                          │
│  │ JWT +    │    │    (5 tries) │    │ Compare │                          │
│  │ refresh  │    │ 2. GET OTP   │    │ Delete  │                          │
│  │          │    │ 3. Compare   │    │ on match│                          │
│  └──────────┘    │ 4. Issue JWT │    └─────────┘                          │
│                  │ 5. Delete OTP│                                          │
│                  └──────────────┘                                          │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Implementation

```python
class OTPService:
    OTP_TTL = 300         # 5 minutes
    MAX_SENDS = 3         # Max 3 OTPs per phone per 5 minutes
    MAX_VERIFY_ATTEMPTS = 5  # Max 5 verification attempts per OTP

    def send_otp(self, phone: str) -> dict:
        # 1. Rate limit: max 3 OTP sends per 5 minutes per phone
        rate_key = f"otp_rate:{phone}"
        current_count = redis.incr(rate_key)
        if current_count == 1:
            redis.expire(rate_key, 300)
        if current_count > self.MAX_SENDS:
            raise RateLimited("Too many OTP requests. Try again in 5 minutes.")

        # 2. Generate 6-digit OTP
        otp = f"{secrets.randbelow(1000000):06d}"

        # 3. Store in Redis with TTL (NOT in PostgreSQL)
        otp_token = f"otk_{uuid4().hex[:12]}"
        redis.setex(f"otp:{otp_token}", self.OTP_TTL, json.dumps({
            "phone": phone,
            "otp": otp,
            "attempts": 0
        }))

        # 4. Async SMS via Kafka (don't block the response!)
        kafka.produce("sms-outbound", {
            "phone": phone,
            "message": f"Your login OTP is {otp}. Valid for 5 minutes.",
            "type": "OTP",
            "priority": "HIGH"
        })

        # 5. Return immediately (~100ms total)
        return {
            "otp_token": otp_token,
            "expires_in_seconds": self.OTP_TTL,
            "retry_after_seconds": 30
        }

    def verify_otp(self, phone: str, otp: str, otp_token: str) -> dict:
        # 1. Load OTP from Redis
        otp_data = redis.get(f"otp:{otp_token}")
        if not otp_data:
            raise InvalidOTP("OTP expired or invalid token")

        otp_data = json.loads(otp_data)

        # 2. Rate limit verification attempts
        if otp_data["attempts"] >= self.MAX_VERIFY_ATTEMPTS:
            redis.delete(f"otp:{otp_token}")
            raise RateLimited("Too many incorrect attempts. Request a new OTP.")

        # 3. Increment attempt counter
        otp_data["attempts"] += 1
        redis.setex(f"otp:{otp_token}", redis.ttl(f"otp:{otp_token}"),
                     json.dumps(otp_data))

        # 4. Verify
        if otp_data["phone"] != phone or otp_data["otp"] != otp:
            raise InvalidOTP(f"Incorrect OTP. {self.MAX_VERIFY_ATTEMPTS - otp_data['attempts']} attempts remaining.")

        # 5. OTP correct — delete it (one-time use)
        redis.delete(f"otp:{otp_token}")

        # 6. Get or create user
        user = get_or_create_user(phone)

        # 7. Issue JWT + refresh token
        access_token = jwt.encode({
            "user_id": user.user_id,
            "exp": datetime.utcnow() + timedelta(days=1)
        }, private_key, algorithm="RS256")

        refresh_token = secrets.token_urlsafe(64)
        redis.setex(f"refresh:{refresh_token}", 86400 * 30, user.user_id)  # 30 days

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user
        }
```

### Security: Brute-Force Protection

```
6-digit OTP = 1,000,000 possibilities

Without protection:
  Attacker tries all 1M in seconds → guaranteed crack

With protection:
  • 5 attempts per OTP token → 5 / 1,000,000 = 0.0005% chance
  • 3 OTP sends per 5 minutes per phone → max 15 attempts per 5 min
  • OTP expires in 5 minutes → time-boxed window
  • Attempt counter per token (not global) → can't spread across tokens
```

### Performance Comparison

| Metric | V1 (Sync SMS + DB) | Redis OTP + Async SMS |
|--------|-------------------|----------------------|
| OTP send latency | 1-3 seconds | ~100ms |
| SMS failure impact | Login fails | Login succeeds; SMS retried async |
| Storage | PostgreSQL (overkill) | Redis with TTL (auto-cleanup) |
| Brute-force protection | None | 5 attempts/token + 3 sends/5min |
| OTP cleanup | Manual DB cleanup job | Auto-expire via Redis TTL |
| Throughput | ~100 OTP/sec (DB limit) | 10,000+ OTP/sec (Redis) |

### Architecture Improvement

```
V1:  App → API (generate OTP) → DB write → SMS send (1-3s) → return

V2:  App → Auth Service → Redis (OTP + TTL) → Kafka → return (100ms)
                                                   │
                                                   └→ SMS Worker (async, with retry)
```

---

## Deep Dive 2: Restaurant Discovery & Geo-Search

### The Problem

V1 computes Haversine distance on every row:
- Full table scan on 500K restaurants = 2-5 seconds per search
- No text search (can't search by dish name or restaurant name)
- No filtering on indexed columns (cuisine, rating combined with geo)
- No caching (same "restaurants near me" query repeated 1000x/min)

### Naive Approach

```sql
-- Haversine on EVERY row — O(N) with expensive trigonometry
SELECT *, haversine(lat, lng, :user_lat, :user_lng) AS distance
FROM restaurants
WHERE is_open = true
HAVING distance < 5
ORDER BY distance
LIMIT 20;
```

### Optimized: Elasticsearch Geo-Search + Redis Cache

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    RESTAURANT DISCOVERY ARCHITECTURE                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐                                                          │
│  │  Customer App│                                                          │
│  │  Search:     │                                                          │
│  │  "biryani    │                                                          │
│  │   near me"   │                                                          │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Restaurant Search Service                                    │          │
│  │                                                              │          │
│  │  1. Check Redis cache (geohash-based key)                   │          │
│  │     Key: search:{geohash6}:{filters_hash}:{page}            │          │
│  │     TTL: 5 minutes                                           │          │
│  │                                                              │          │
│  │  2. Cache MISS → Query Elasticsearch                        │          │
│  │  3. Cache result in Redis                                    │          │
│  │  4. Return to client                                         │          │
│  └───────────────────────┬──────────────────────────────────────┘          │
│                          │                                                  │
│              ┌───────────┴───────────┐                                     │
│              ▼                       ▼                                     │
│  ┌──────────────────┐    ┌──────────────────┐                             │
│  │  Redis Cache     │    │  Elasticsearch   │                             │
│  │                  │    │  Cluster          │                             │
│  │  Geohash-based   │    │                  │                             │
│  │  search cache    │    │  Index:          │                             │
│  │  TTL: 5 min      │    │  restaurants     │                             │
│  │                  │    │  • name (text)   │                             │
│  │  ~90% hit rate   │    │  • location      │                             │
│  │  for popular     │    │    (geo_point)   │                             │
│  │  areas           │    │  • cuisines      │                             │
│  └──────────────────┘    │  • rating        │                             │
│                          │  • is_open       │                             │
│                          │  • delivery_time │                             │
│                          │  • menu_items    │                             │
│                          │    (nested)      │                             │
│                          └──────────────────┘                             │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Elasticsearch Query

```python
def search_restaurants(params):
    query = {
        "bool": {
            "must": [],
            "filter": [
                # Geo-distance filter (uses geo-index — O(log N))
                {
                    "geo_distance": {
                        "distance": f"{params.radius_km}km",
                        "location": {"lat": params.lat, "lon": params.lng}
                    }
                },
                {"term": {"is_open": True}},
                {"term": {"is_active": True}}
            ]
        }
    }

    # Text search (restaurant name or dish)
    if params.q:
        query["bool"]["must"].append({
            "multi_match": {
                "query": params.q,
                "fields": ["name^3", "cuisines^2", "menu_items.name"],
                "type": "best_fields",
                "fuzziness": "AUTO"
            }
        })

    # Filters
    if params.cuisine:
        query["bool"]["filter"].append({"term": {"cuisines": params.cuisine}})
    if params.min_rating:
        query["bool"]["filter"].append({"range": {"rating": {"gte": params.min_rating}}})
    if params.is_veg is not None:
        query["bool"]["filter"].append({"term": {"has_veg_options": params.is_veg}})

    # Sorting
    sort_map = {
        "delivery_time": [{"avg_delivery_time_min": "asc"}],
        "rating": [{"rating": "desc"}],
        "cost_low": [{"avg_cost_for_two": "asc"}],
        "cost_high": [{"avg_cost_for_two": "desc"}],
        "relevance": ["_score"],
        "distance": [{"_geo_distance": {
            "location": {"lat": params.lat, "lon": params.lng},
            "order": "asc"
        }}]
    }

    return elasticsearch.search(
        index="restaurants",
        body={
            "query": query,
            "sort": sort_map.get(params.sort, ["_score"]),
            "from": params.offset,
            "size": params.limit,
        }
    )
```

### Geohash-Based Caching

```python
import geohash2

def get_cache_key(lat, lng, filters):
    """
    Geohash precision 6 = ~1.2 km × 0.6 km cell.
    Users in the same geohash cell see the same restaurants.
    """
    gh = geohash2.encode(lat, lng, precision=6)  # e.g., "tdr1w8"
    filters_hash = hashlib.md5(json.dumps(filters, sort_keys=True).encode()).hexdigest()[:8]
    return f"search:{gh}:{filters_hash}"

# Example: Two users 500m apart both searching "biryani" → same cache key → cache HIT
# Cache invalidation: TTL 5 min + event-driven on restaurant open/close
```

### Performance Comparison

| Metric | V1 (SQL Haversine) | Elasticsearch + Cache |
|--------|-------------------|----------------------|
| Search latency | 2-5 seconds | < 200ms (50ms cache hit) |
| Geo query | Full table scan O(N) | Geo-index O(log N) |
| Text search | Not supported | Fuzzy match + dish search |
| Concurrent QPS | ~200 (DB bottleneck) | 3,000+ (ES cluster + cache) |
| Cache hit rate | 0% | ~90% (popular areas) |
| Autocomplete | Not supported | Completion suggesters < 30ms |

### Architecture Improvement

```
V1:  App → API → PostgreSQL (Haversine on 500K rows = 2-5s)

V2:  App → Search Service → Redis Cache (50ms, 90% hit)
                              │ MISS
                              └→ Elasticsearch (geo_point + text + filters = 150ms)
```

---

## Deep Dive 3: Order Lifecycle State Machine

### The Problem

V1 does everything synchronously in the order placement path:
- Payment charge (2-5s) + rider search (1s) + 3 SMS sends (5s) = 10+ seconds
- No state machine: can deliver a cancelled order, can cancel a delivered order
- Race condition: customer cancels while restaurant accepts
- No formal lifecycle → hard to reason about order state

### Optimized: Async Order Pipeline + Enforced State Machine

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    ORDER STATE MACHINE                                       │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│              ┌──────────────┐                                              │
│              │   PLACED     │ Customer places order                        │
│              └──────┬───────┘                                              │
│                     │ restaurant receives                                   │
│           ┌─────────┴─────────┐                                            │
│           ▼                   ▼                                            │
│  ┌──────────────┐    ┌──────────────┐                                     │
│  │  ACCEPTED    │    │  REJECTED    │ (restaurant can't fulfill)          │
│  └──────┬───────┘    └──────────────┘                                     │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────┐                                                          │
│  │  PREPARING   │ Kitchen starts cooking                                   │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────┐                                                          │
│  │  READY_FOR   │ Food ready, waiting for rider                           │
│  │  PICKUP      │                                                          │
│  └──────┬───────┘                                                          │
│         │ rider arrives at restaurant                                       │
│         ▼                                                                   │
│  ┌──────────────┐                                                          │
│  │  PICKED_UP   │ Rider has the food                                      │
│  └──────┬───────┘                                                          │
│         │                                                                   │
│         ▼                                                                   │
│  ┌──────────────────┐                                                      │
│  │  OUT_FOR_DELIVERY │ Rider heading to customer                           │
│  └──────┬────────────┘                                                     │
│         │ rider at customer + OTP verified                                  │
│         ▼                                                                   │
│  ┌──────────────┐                                                          │
│  │  DELIVERED   │ Order complete                                           │
│  └──────────────┘                                                          │
│                                                                             │
│  CANCELLATION (from specific states only):                                 │
│  • PLACED → CANCELLED (customer cancel, full refund)                       │
│  • ACCEPTED → CANCELLED (customer cancel, partial refund)                  │
│  • PREPARING+ → CANNOT CANCEL (food already being made)                   │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Async Order Placement

```python
# Order placement is now < 500ms (sync: validate + save + payment hold)
# Everything else is async via Kafka

async def place_order(user_id: str, data: OrderRequest) -> Order:
    # === SYNC (< 500ms) ===

    # 1. Validate: restaurant open, items available, address in delivery zone
    validate_order(data)

    # 2. Calculate pricing
    pricing = calculate_pricing(data)

    # 3. Create order (status: PLACED)
    order = db.insert_order({
        "order_id": str(uuid4()),
        "user_id": user_id,
        "restaurant_id": data.restaurant_id,
        "status": "PLACED",
        "items": data.items,
        "total": pricing.total,
        "delivery_address": data.delivery_address,
        "delivery_otp": f"{secrets.randbelow(10000):04d}",
        "placed_at": datetime.utcnow(),
    })

    # 4. Payment: HOLD (not charge) — reserve funds
    payment_hold = await payment_service.hold(
        user_id=user_id,
        amount=pricing.total,
        order_id=order.order_id,
        method=data.payment_method
    )

    # 5. Emit event — everything else is async
    kafka.produce("order-events", {
        "event_type": "order.placed",
        "order_id": order.order_id,
        "restaurant_id": data.restaurant_id,
        "user_id": user_id,
        "delivery_address": data.delivery_address,
        "timestamp": datetime.utcnow().isoformat()
    })

    return order  # Customer gets response in < 500ms

    # === ASYNC (Kafka consumers handle the rest) ===
    # • Restaurant notification worker: push to restaurant dashboard
    # • Customer notification worker: "Order placed!" push notification
    # • Rider assignment worker: find & assign nearest rider (after restaurant accepts)
```

### Cancellation with State Guards

```python
CANCELLABLE_STATES = {'PLACED', 'ACCEPTED'}

async def cancel_order(order_id: str, user_id: str, reason: str):
    # Atomic check + transition with row lock
    order = db.query_with_lock("""
        SELECT * FROM orders WHERE order_id = %s FOR UPDATE
    """, order_id)

    if order.user_id != user_id:
        raise Forbidden("Not your order")

    if order.status not in CANCELLABLE_STATES:
        raise Conflict(
            f"Cannot cancel order in '{order.status}' state. "
            f"Cancellation allowed only in: {CANCELLABLE_STATES}"
        )

    # Determine refund
    if order.status == 'PLACED':
        refund_amount = order.total     # Full refund
    elif order.status == 'ACCEPTED':
        refund_amount = order.total * 0.8  # 80% refund (restaurant already started)

    # Transition
    db.execute("""
        UPDATE orders SET status = 'CANCELLED', cancelled_at = NOW(),
            cancellation_reason = %s WHERE order_id = %s
    """, reason, order_id)

    # Release payment hold + initiate refund
    await payment_service.release_and_refund(order_id, refund_amount)

    # Unassign rider if assigned
    if order.rider_id:
        db.execute("UPDATE riders SET is_busy = false, current_order_id = null WHERE rider_id = %s",
                   order.rider_id)

    kafka.produce("order-events", {
        "event_type": "order.cancelled",
        "order_id": order_id,
        "refund_amount": refund_amount,
    })
```

### Rider Assignment (Post-Accept)

```python
class RiderAssigner:
    """Assigns nearest available rider after restaurant accepts order."""

    SEARCH_RADIUS_KM = 5
    MAX_RETRIES = 3

    async def assign(self, order_id: str, restaurant_lat: float, restaurant_lng: float):
        for attempt in range(self.MAX_RETRIES):
            # 1. Find nearby available riders (Redis GEOSEARCH — O(log N))
            nearby_riders = redis.geosearch(
                "rider_locations",
                longitude=restaurant_lng,
                latitude=restaurant_lat,
                radius=self.SEARCH_RADIUS_KM,
                unit="km",
                sort="ASC",  # Nearest first
                count=10
            )

            # 2. Filter: online + not busy
            for rider_id, distance in nearby_riders:
                rider = db.get_rider(rider_id)
                if rider.is_online and not rider.is_busy:
                    # 3. Atomic claim (optimistic lock)
                    success = db.execute("""
                        UPDATE riders SET is_busy = true, current_order_id = %s
                        WHERE rider_id = %s AND is_busy = false
                        RETURNING rider_id
                    """, order_id, rider_id)

                    if success:
                        db.execute("UPDATE orders SET rider_id = %s, status = 'ACCEPTED' WHERE order_id = %s",
                                   rider_id, order_id)
                        kafka.produce("order-events", {
                            "event_type": "order.rider_assigned",
                            "order_id": order_id,
                            "rider_id": rider_id,
                            "distance_km": distance
                        })
                        return rider_id

            # No rider found → expand radius or retry after delay
            await asyncio.sleep(10)

        # All retries failed → escalate
        kafka.produce("order-events", {"event_type": "order.rider_assignment_failed", "order_id": order_id})
```

### Performance Comparison

| Metric | V1 (Sync Everything) | Async Pipeline + FSM |
|--------|---------------------|---------------------|
| Place order latency | 10+ seconds | < 500ms |
| Payment handling | Charge immediately (refund on cancel) | Hold → charge on delivery (cleaner) |
| Invalid state transitions | Possible | Enforced FSM with guards |
| Cancellation race condition | Possible | FOR UPDATE row lock |
| Rider assignment | Sync in order path | Async (after restaurant accepts) |
| Notification delivery | Sync (blocks order) | Async via Kafka |

---

## Deep Dive 4: Real-Time Delivery Tracking

### The Problem

V1's tracking approach:
- Rider location stored in PostgreSQL → 300K writes/sec will kill the DB
- Customers poll `/tracking` every 4 seconds → 1.25M QPS to DB
- Tracking is stale by up to 4 seconds (polling interval)
- No ETA calculation

### Optimized: Redis Geospatial + WebSocket Push

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    REAL-TIME TRACKING ARCHITECTURE                           │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  WRITE PATH (Rider → System):                                              │
│  ┌──────────────┐    ┌──────────────────┐    ┌─────────────────┐          │
│  │  Rider App   │───►│ Location Service  │───►│     Redis       │          │
│  │  (every 4s)  │    │                  │    │   Geospatial    │          │
│  │              │    │ 1. Validate      │    │                 │          │
│  │  POST /rider │    │ 2. GEOADD rider  │    │ GEOADD          │          │
│  │  /location   │    │    locations     │    │ rider_locations │          │
│  │              │    │ 3. PUBLISH to    │    │ {rider_id}      │          │
│  │              │    │    Redis Pub/Sub │    │ {lng} {lat}     │          │
│  └──────────────┘    │ 4. Return 200    │    │                 │          │
│                      └──────────────────┘    │ + Pub/Sub:      │          │
│                                              │ rider:{rider_id}│          │
│                      Latency: < 50ms         └─────────────────┘          │
│                      Throughput: 300K/sec                                   │
│                                                                             │
│  READ PATH (System → Customer):                                            │
│  ┌──────────────┐    ┌──────────────────┐    ┌─────────────────┐          │
│  │  Customer App│◄───│ Tracking Service  │◄───│     Redis       │          │
│  │  (WebSocket) │    │  (WebSocket      │    │   Pub/Sub       │          │
│  │              │    │   Server)        │    │                 │          │
│  │  Receives    │    │                  │    │ SUBSCRIBE       │          │
│  │  push every  │    │ 1. Customer      │    │ rider:{rider_id}│          │
│  │  4 seconds   │    │    connects via  │    │                 │          │
│  │              │    │    WebSocket     │    │ On each msg:    │          │
│  │  No polling  │    │ 2. Look up       │    │ Push to WS      │          │
│  │  required!   │    │    order.rider_id│    │ + compute ETA   │          │
│  │              │    │ 3. SUBSCRIBE to  │    │                 │          │
│  └──────────────┘    │    rider channel │    └─────────────────┘          │
│                      │ 4. Forward each  │                                  │
│                      │    location to WS│                                  │
│                      └──────────────────┘                                  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Location Ingestion (300K/sec)

```python
class LocationService:
    """Handles 300K rider location updates per second."""

    async def update_location(self, rider_id: str, lat: float, lng: float,
                               heading: int, speed: float):
        # 1. Store in Redis geospatial index (for proximity queries)
        #    O(log N) — Redis handles 300K/sec easily
        redis.geoadd("rider_locations", lng, lat, rider_id)

        # 2. Store full location data (heading, speed, timestamp)
        redis.hset(f"rider_loc:{rider_id}", mapping={
            "lat": lat, "lng": lng,
            "heading": heading, "speed": speed,
            "ts": int(time.time())
        })
        redis.expire(f"rider_loc:{rider_id}", 300)  # 5-min TTL (offline cleanup)

        # 3. Publish to Pub/Sub channel for real-time tracking
        redis.publish(f"rider:{rider_id}", json.dumps({
            "lat": lat, "lng": lng,
            "heading": heading, "speed_kmh": speed,
            "updated_at": datetime.utcnow().isoformat()
        }))

        # 4. (Optional) Batch write to TimescaleDB for historical analytics
        #    Buffered in Kafka → batch insert every 30 seconds
        kafka.produce("rider-location-history", {
            "rider_id": rider_id,
            "lat": lat, "lng": lng,
            "heading": heading, "speed": speed,
            "ts": int(time.time())
        })
```

### WebSocket Tracking Server

```python
class TrackingWebSocket:
    """Push rider location to customer via WebSocket."""

    async def handle_connection(self, websocket, order_id: str):
        # 1. Get order → rider mapping
        order = await db.get_order(order_id)
        if not order.rider_id:
            await websocket.send(json.dumps({"type": "waiting_for_rider"}))
            # Wait until rider is assigned (subscribe to order events)

        rider_id = order.rider_id

        # 2. Subscribe to rider's location channel
        pubsub = redis.pubsub()
        await pubsub.subscribe(f"rider:{rider_id}")

        # 3. Send initial location immediately
        current_loc = redis.hgetall(f"rider_loc:{rider_id}")
        if current_loc:
            eta = await self._calculate_eta(current_loc, order.delivery_address)
            await websocket.send(json.dumps({
                "type": "location_update",
                "rider_location": current_loc,
                "eta_minutes": eta
            }))

        # 4. Forward each location update to WebSocket
        try:
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    loc = json.loads(message['data'])
                    eta = await self._calculate_eta(loc, order.delivery_address)
                    await websocket.send(json.dumps({
                        "type": "location_update",
                        "rider_location": loc,
                        "eta_minutes": eta
                    }))
        finally:
            await pubsub.unsubscribe(f"rider:{rider_id}")

    async def _calculate_eta(self, rider_loc, delivery_address):
        """Simple ETA: distance / average speed."""
        distance_km = haversine(
            rider_loc['lat'], rider_loc['lng'],
            delivery_address['lat'], delivery_address['lng']
        )
        avg_speed_kmh = max(rider_loc.get('speed_kmh', 20), 10)  # Min 10 km/h
        return round((distance_km / avg_speed_kmh) * 60)  # minutes
```

### Performance Comparison

| Metric | V1 (DB write + polling) | Redis Geo + WebSocket |
|--------|------------------------|----------------------|
| Location write latency | 50-200ms (PostgreSQL) | < 5ms (Redis GEOADD) |
| Location write throughput | ~5K/sec (DB limit) | 300K+/sec (Redis) |
| Tracking: DB QPS | 1.25M (polling) | 0 (WebSocket push) |
| Tracking latency | Up to 4s stale (polling) | < 1s (push on update) |
| Nearby rider query | PostGIS (100ms+) | Redis GEOSEARCH (< 5ms) |
| Connection cost | New HTTP per poll | 1 persistent WebSocket |

---

## Deep Dive 5: Notification Pipeline

### The Problem

V1 sends all notifications synchronously:
- SMS OTP blocks login (1-3s)
- Order confirmation waits for 3 SMS sends (5s+)
- Push notification failure kills the order flow
- Only SMS — no push notifications, no in-app

### Optimized: Event-Driven Multi-Channel Notifications

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    NOTIFICATION PIPELINE                                     │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Every order state change emits a Kafka event:                             │
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Kafka Topic: order-events                                    │          │
│  │                                                              │          │
│  │  {event_type: "order.picked_up",                             │          │
│  │   order_id: "ord_abc123",                                    │          │
│  │   user_id: "usr_ravi_001",                                   │          │
│  │   rider_id: "rdr_suresh_001",                                │          │
│  │   timestamp: "2024-06-20T19:35:00Z"}                        │          │
│  └────────────────────┬─────────────────────────────────────────┘          │
│                       │                                                     │
│                       ▼                                                     │
│  ┌──────────────────────────────────────────────────────────────┐          │
│  │  Notification Router                                          │          │
│  │                                                              │          │
│  │  Maps event → notification channels:                         │          │
│  │                                                              │          │
│  │  ┌────────────────────┬─────────────────────────────────────┐│          │
│  │  │ Event              │ Channels                             ││          │
│  │  ├────────────────────┼─────────────────────────────────────┤│          │
│  │  │ auth.otp_requested │ SMS (OTP)                           ││          │
│  │  │ order.placed       │ Push (customer) + Push (restaurant) ││          │
│  │  │ order.accepted     │ Push (customer)                     ││          │
│  │  │ order.rider_assign │ Push (customer) + SMS (rider)       ││          │
│  │  │ order.picked_up    │ Push (customer)                     ││          │
│  │  │ order.out_delivery │ Push (customer) + SMS (delivery OTP)││          │
│  │  │ order.delivered    │ Push (customer) + Push (rate prompt) ││          │
│  │  │ order.cancelled    │ Push (customer) + SMS (refund info) ││          │
│  │  └────────────────────┴─────────────────────────────────────┘│          │
│  └────────────────────┬─────────────────────────────────────────┘          │
│                       │                                                     │
│            ┌──────────┼──────────┐                                         │
│            ▼          ▼          ▼                                         │
│  ┌──────────────┐ ┌──────────┐ ┌──────────────┐                          │
│  │  SMS Worker  │ │  Push    │ │  In-App      │                           │
│  │  (Twilio)    │ │  Worker  │ │  Notif Store │                           │
│  │              │ │ (FCM/    │ │              │                           │
│  │  • OTP       │ │  APNS)   │ │  Store in DB │                           │
│  │  • Delivery  │ │          │ │  for notif   │                           │
│  │    OTP       │ │  • Order │ │  center      │                           │
│  │  • Refund    │ │    status│ │              │                           │
│  │    info      │ │  • ETA   │ │              │                           │
│  │              │ │  • Offers│ │              │                           │
│  │  Retry: 3x   │ │         │ │              │                           │
│  │  with backoff│ │ Retry: 3x│ │              │                           │
│  └──────────────┘ └──────────┘ └──────────────┘                           │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Delivery OTP Flow

```python
class DeliveryOTPService:
    """Generate and verify delivery handover OTP."""

    def generate_delivery_otp(self, order_id: str) -> str:
        """Called when order status → OUT_FOR_DELIVERY."""
        otp = f"{secrets.randbelow(10000):04d}"  # 4-digit OTP

        # Store in Redis with order TTL
        redis.setex(f"delivery_otp:{order_id}", 7200, otp)  # 2-hour TTL

        # Store in order record too (for customer to see in app)
        db.execute("UPDATE orders SET delivery_otp = %s WHERE order_id = %s", otp, order_id)

        # Send SMS to customer
        kafka.produce("sms-outbound", {
            "phone": get_customer_phone(order_id),
            "message": f"Your delivery OTP is {otp}. Share with delivery partner.",
            "type": "DELIVERY_OTP",
            "priority": "HIGH"
        })

        return otp

    def verify_delivery_otp(self, order_id: str, submitted_otp: str) -> bool:
        """Rider submits OTP to confirm delivery."""
        stored_otp = redis.get(f"delivery_otp:{order_id}")
        if stored_otp and stored_otp == submitted_otp:
            redis.delete(f"delivery_otp:{order_id}")
            return True
        return False
```

### Push Notification Implementation

```python
class PushNotificationWorker:
    """Kafka consumer: sends push notifications via FCM/APNS."""

    TEMPLATES = {
        "order.placed": {
            "title": "Order Confirmed! 🎉",
            "body": "Your order from {restaurant_name} has been placed. ETA: {eta} min"
        },
        "order.accepted": {
            "title": "Restaurant Accepted ✅",
            "body": "{restaurant_name} is preparing your food!"
        },
        "order.rider_assigned": {
            "title": "Rider Assigned 🏍️",
            "body": "{rider_name} is on the way to pick up your order"
        },
        "order.picked_up": {
            "title": "Food Picked Up! 🍔",
            "body": "{rider_name} has picked up your food. Arriving in ~{eta} min"
        },
        "order.out_for_delivery": {
            "title": "On the Way! 🛵",
            "body": "Your food is on its way. Delivery OTP: {delivery_otp}"
        },
        "order.delivered": {
            "title": "Delivered! 🎊",
            "body": "Enjoy your meal! Rate your experience."
        },
    }

    async def process_event(self, event: dict):
        template = self.TEMPLATES.get(event['event_type'])
        if not template:
            return

        # Get user device tokens
        user = db.get_user(event['user_id'])
        device_tokens = db.get_device_tokens(user.user_id)

        # Build notification
        notification = {
            "title": template['title'],
            "body": template['body'].format(**event.get('metadata', {})),
            "data": {
                "order_id": event['order_id'],
                "action": "open_tracking"
            }
        }

        # Send via FCM (Android) and APNS (iOS)
        for token in device_tokens:
            try:
                if token.platform == 'ANDROID':
                    await fcm.send(token.token, notification)
                elif token.platform == 'IOS':
                    await apns.send(token.token, notification)
            except InvalidTokenError:
                db.remove_device_token(token.id)  # Clean up stale tokens
            except Exception:
                # Retry via DLQ
                kafka.produce("notification-retry", {**event, "token": token.token})
```

### Performance Comparison

| Metric | V1 (Sync SMS) | Event-Driven Pipeline |
|--------|--------------|----------------------|
| OTP send (in request) | 1-3s (blocks login) | 0ms (async, Kafka) |
| Order notifications (in request) | 5s+ (3 SMS calls) | 0ms (async) |
| SMS failure impact | Entire flow fails | Retried independently |
| Channels | SMS only | SMS + Push + In-App |
| Delivery OTP | None | 4-digit OTP via SMS + in-app |
| Throughput | ~100 notifs/sec | 10,000+ notifs/sec |

---

## Summary: All Deep Dives Impact

```
┌─────────────────────────┬──────────────────────┬──────────────────────┐
│      Deep Dive          │    Problem Solved    │    Key Metric        │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 1. OTP Auth             │ Sync SMS, no rate    │ 3s → 100ms login    │
│                         │ limit, DB for OTP    │ Brute-force blocked  │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 2. Geo-Search           │ Haversine full scan  │ 2-5s → 200ms search │
│                         │ No text/dish search  │ 90% cache hit rate   │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 3. Order State Machine  │ Sync 10s order flow  │ < 500ms placement   │
│                         │ No FSM, race conds   │ Enforced transitions │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 4. Live Tracking        │ 300K writes crush DB │ Redis: 300K w/sec   │
│                         │ 1.25M poll QPS       │ WebSocket: 0 polls   │
├─────────────────────────┼──────────────────────┼──────────────────────┤
│ 5. Notifications        │ Sync SMS blocks all  │ Async multi-channel  │
│                         │ No push, no in-app   │ SMS + Push + In-App  │
│                         │                      │ Delivery OTP         │
└─────────────────────────┴──────────────────────┴──────────────────────┘
```

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
