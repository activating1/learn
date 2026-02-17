# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our food delivery platform. We start simple to expose the bottlenecks that will guide our deep-dive optimizations.

**Philosophy**: Start simple, identify problems, then optimize with clear justification.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
  │  Customer App│    │  Rider App   │    │ Restaurant   │
  │  (Mobile)    │    │  (Mobile)    │    │ Dashboard    │
  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
         │                   │                    │
         └───────────────────┼────────────────────┘
                             │ All HTTP traffic
                             ▼
                   ┌──────────────────┐
                   │   Monolith API   │
                   │   Server         │
                   │                  │
                   │ • Auth (OTP)     │
                   │ • Restaurant     │
                   │   Search         │
                   │ • Order CRUD     │
                   │ • Rider Location │
                   │ • Tracking       │
                   │ • Notifications  │
                   │   (sync SMS)     │
                   └────────┬─────────┘
                            │
                            │ All reads/writes
                            ▼
                   ┌──────────────────┐
                   │  PostgreSQL      │
                   │  (Single DB)     │
                   │                  │
                   │ • users          │
                   │ • restaurants    │
                   │ • menu_items     │
                   │ • orders         │
                   │ • riders         │
                   │ • rider_locations│
                   │ • otp_store      │
                   └──────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **Monolith API** | Handle all requests: auth, search, orders, tracking, notifications | Single Node.js/Python process |
| **PostgreSQL** | Store everything: users, restaurants, orders, rider locations, OTPs | Single database |
| **SMS Provider** | Send OTPs and notifications (called synchronously) | Twilio (inline HTTP call) |

---

## 4. Request Flows

### 4.1 OTP Login (Naive)

```python
@app.post("/auth/otp/send")
def send_otp(phone: str):
    otp = random.randint(100000, 999999)
    db.execute("INSERT INTO otp_store (phone, otp, expires_at) VALUES (%s, %s, NOW() + INTERVAL '5 min')",
               phone, otp)
    # Synchronous SMS send — blocks the request
    twilio.send_sms(phone, f"Your OTP is {otp}")  # 1-3 seconds!
    return {"message": "OTP sent"}

@app.post("/auth/otp/verify")
def verify_otp(phone: str, otp: str):
    record = db.query("SELECT * FROM otp_store WHERE phone = %s AND otp = %s AND expires_at > NOW()",
                       phone, otp)
    if not record:
        return 422, "Invalid OTP"
    # No rate limiting — vulnerable to brute force!
    token = jwt.encode({"user_id": get_or_create_user(phone)})
    return {"access_token": token}
```

### 4.2 Restaurant Search (Naive)

```sql
SELECT *, 
    (6371 * acos(cos(radians(:lat)) * cos(radians(latitude)) 
     * cos(radians(longitude) - radians(:lng)) 
     + sin(radians(:lat)) * sin(radians(latitude)))) AS distance_km
FROM restaurants
WHERE is_active = true AND is_open = true
HAVING distance_km < 5
ORDER BY distance_km ASC
LIMIT 20;

-- Problem: Full table scan with Haversine on every query
-- 500K restaurants × trigonometry per row = 2-5 seconds
```

### 4.3 Place Order (Naive)

```python
@app.post("/orders")
def place_order(data):
    # 1. Create order
    order = db.insert_order(data)
    
    # 2. Charge payment (synchronous — 2-5s)
    payment_result = payment_gateway.charge(data.payment_method, order.total)
    
    # 3. Find nearest rider (SQL query on ALL riders)
    rider = db.query("""
        SELECT * FROM riders
        WHERE is_online = true AND is_busy = false
        ORDER BY ST_Distance(
            ST_MakePoint(current_lng, current_lat),
            ST_MakePoint(:restaurant_lng, :restaurant_lat)
        )
        LIMIT 1
    """)
    
    # 4. Assign rider
    db.execute("UPDATE riders SET is_busy = true, current_order_id = %s WHERE rider_id = %s",
               order.id, rider.id)
    
    # 5. Send notifications (synchronous — 3-5s each!)
    twilio.send_sms(rider.phone, "New delivery!")
    twilio.send_sms(restaurant.phone, "New order!")
    twilio.send_push(user.device_token, "Order placed!")
    
    return order  # Customer waited 10+ seconds!
```

### 4.4 Rider Location Update (Naive)

```python
@app.post("/rider/location")
def update_location(rider_id, lat, lng):
    db.execute("UPDATE rider_locations SET lat = %s, lng = %s, updated_at = NOW() WHERE rider_id = %s",
               lat, lng, rider_id)
    # 300K writes/sec to PostgreSQL — will crush the DB
```

### 4.5 Tracking (Naive)

```python
@app.get("/orders/{order_id}/tracking")
def get_tracking(order_id):
    # Customer polls every 4 seconds
    order = db.query("SELECT * FROM orders WHERE order_id = %s", order_id)
    rider_loc = db.query("SELECT * FROM rider_locations WHERE rider_id = %s", order.rider_id)
    return {"rider_location": rider_loc}
    
# 5M active orders × poll every 4s = 1.25M QPS to DB (!)
```

---

## 5. Problems with V1 Architecture

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Sync OTP via    │  Login takes 3-5s.   │  SMS send blocks the HTTP    │
│  SMS in request path │  SMS failure = login  │  response. No rate limiting  │
│                      │  failure.            │  = brute-force vulnerable.   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Haversine on    │  2-5 second search.  │  Full table scan with trig   │
│  every restaurant    │  No geo-index.       │  on 500K rows. No caching.   │
│  (full table scan)   │                      │  No fuzzy text search.       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: Sync payment +  │  Order placement     │  Payment (3s) + rider query  │
│  rider assignment +  │  takes 10+ seconds   │  (1s) + 3 SMS sends (5s)    │
│  notifications in    │  Customer drops out   │  = 10+ seconds blocking.    │
│  order path          │  if slow.            │                               │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: 300K rider      │  PostgreSQL can't    │  UPDATE on every rider every │
│  location writes/sec │  handle 300K writes/ │  4 seconds. DB connection    │
│  to PostgreSQL       │  sec. DB dies.       │  pool exhausted.             │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: Polling for     │  1.25M QPS to DB.    │  Each tracking client polls  │
│  tracking (no push)  │  Massive waste.      │  every 4s. DB reads for     │
│                      │  Stale by 4 seconds. │  data that barely changes.   │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: No order state  │  Invalid transitions │  Can deliver a cancelled     │
│  machine             │  possible. No audit  │  order. No formal lifecycle. │
│                      │  trail.              │  Race conditions on cancel.  │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: Monolith        │  One bug crashes     │  Auth, search, orders,       │
│  does everything     │  everything. Can't   │  tracking, payments — all    │
│                      │  scale independently.│  in one process.             │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

### Problem Impact Summary

| Problem | Current State | Target State | Gap |
|---------|-------------|-------------|-----|
| P1: OTP login | 3-5s (sync SMS) | < 200ms (async) | 15-25x too slow |
| P2: Search | 2-5s (Haversine scan) | < 300ms (geo-index) | 7-17x too slow |
| P3: Place order | 10+ seconds | < 500ms (async) | 20x too slow |
| P4: Location writes | DB crashes at 300K/s | 300K writes/sec (Redis) | Architectural change |
| P5: Tracking | 1.25M QPS polling | WebSocket push (0 QPS) | Eliminate polling entirely |
| P6: Order state | Free-form UPDATE | Enforced FSM | New capability |
| P7: Scale | Monolith (single process) | Microservices (independent) | Architectural change |

---

## 6. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: OTP Authentication & Session Management                       │
│  Solve: P1 (Sync OTP)                                                      │
│                                                                              │
│  Deep Dive 2: Restaurant Discovery & Geo-Search                             │
│  Solve: P2 (Full table Haversine scan)                                     │
│                                                                              │
│  Deep Dive 3: Order Lifecycle State Machine                                 │
│  Solve: P3 (Sync everything in order path), P6 (No state machine)         │
│                                                                              │
│  Deep Dive 4: Real-Time Delivery Tracking                                   │
│  Solve: P4 (300K writes/sec to DB), P5 (Polling for tracking)             │
│                                                                              │
│  Deep Dive 5: Notification Pipeline                                         │
│  Solve: P1 (Sync SMS), P3 (Sync notifications in order path)              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
