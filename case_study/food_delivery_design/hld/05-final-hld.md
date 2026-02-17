# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
  │  Customer App│      │  Rider App   │      │  Restaurant  │
  │  (Mobile)    │      │  (Mobile)    │      │  Dashboard   │
  └──────┬──┬────┘      └──────┬───────┘      └──────┬───────┘
         │  │ WebSocket        │ Location             │
         │  │ (tracking)       │ updates              │ Order mgmt
         │  │                  │ (every 4s)           │
         ▼  ▼                  ▼                      ▼
  ┌──────────────────────────────────────────────────────────────────────────┐
  │                        API Gateway (Kong)                                 │
  │              Rate Limit, Auth (JWT), Routing                             │
  └──────────────────────────────┬───────────────────────────────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────────┐
        │                        │                            │
        ▼                        ▼                            ▼
  ┌──────────────┐     ┌──────────────────┐     ┌──────────────────┐
  │ Auth Service │     │ Restaurant       │     │  Order Service   │
  │              │     │ Search Service   │     │                  │
  │ • OTP send   │     │                  │     │ • Place order    │
  │   (Redis +   │     │ • Geo search     │     │ • Cancel order   │
  │    Kafka)    │     │   (Elasticsearch)│     │ • State machine  │
  │ • OTP verify │     │ • Menu fetch     │     │ • Rider assign   │
  │ • JWT issue  │     │ • Filter/sort    │     │   (post-accept)  │
  │ • Refresh    │     │ • Cache (Redis)  │     │ • Delivery OTP   │
  └──────┬───────┘     └──────┬───────────┘     └──────┬───────────┘
         │                    │                         │
         ▼                    ▼                         ▼
  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
  │ Location Service │  │ Tracking Service │  │ Payment Service  │
  │                  │  │ (WebSocket)      │  │                  │
  │ • Rider location │  │                  │  │ • Hold funds     │
  │   ingestion     │  │ • WS connections │  │ • Charge on      │
  │   (300K/sec)    │  │ • Redis Pub/Sub  │  │   delivery       │
  │ • Redis GEOADD  │  │   → push to      │  │ • Refund on      │
  │ • Proximity     │  │   customer       │  │   cancel         │
  │   search        │  │ • ETA compute    │  │ • Razorpay/      │
  │                  │  │                  │  │   Stripe         │
  └──────────────────┘  └──────────────────┘  └──────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                           DATA STORES                                    │
  │                                                                          │
  │  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐           │
  │  │  PostgreSQL     │  │  Redis Cluster │  │ Elasticsearch  │           │
  │  │  (Source of     │  │                │  │                │           │
  │  │   Truth)        │  │ • OTP store    │  │ • Restaurant   │           │
  │  │                 │  │   (TTL 5min)   │  │   index        │           │
  │  │ • Users         │  │ • Rider locs   │  │ • geo_point    │           │
  │  │ • Orders        │  │   (geospatial) │  │ • Menu items   │           │
  │  │ • Restaurants   │  │ • Search cache │  │ • Fuzzy search │           │
  │  │ • Menu items    │  │   (TTL 5min)   │  │ • Autocomplete │           │
  │  │ • Riders        │  │ • Session/JWT  │  │                │           │
  │  │ • Ratings       │  │ • Pub/Sub      │  │                │           │
  │  │                 │  │   (tracking)   │  │                │           │
  │  └────────────────┘  └────────────────┘  └────────────────┘           │
  │                                                                          │
  └─────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                          EVENT BUS (Kafka)                               │
  │                                                                          │
  │  Topics:                                                                │
  │  • order-events      (placed, accepted, picked_up, delivered, cancelled)│
  │  • sms-outbound      (OTPs, delivery OTP, refund confirmations)        │
  │  • push-notifications (order status updates, ETA, offers)              │
  │  • rider-location-history (for analytics, batch to TimescaleDB)        │
  │  • payment-events    (hold, charge, refund)                            │
  └──────────────────────┬──────────────────────────────────────────────────┘
                         │
        ┌────────────────┼────────────────┬────────────────┐
        ▼                ▼                ▼                ▼
  ┌───────────┐  ┌──────────────┐  ┌───────────┐  ┌──────────────┐
  │ SMS       │  │ Push Notif   │  │ Rider     │  │  Analytics   │
  │ Worker    │  │ Worker       │  │ Assignment│  │  Pipeline    │
  │ (Twilio)  │  │ (FCM/APNS)  │  │ Worker    │  │              │
  │           │  │              │  │           │  │ • Delivery   │
  │ • OTP     │  │ • Order      │  │ • Nearest │  │   time stats │
  │ • Delivery│  │   status     │  │   rider   │  │ • Rider perf │
  │   OTP     │  │ • ETA        │  │   (Redis  │  │ • Revenue    │
  │ • Refund  │  │ • Delivered  │  │   GEO)    │  │ • Heatmaps   │
  │           │  │ • Rate       │  │ • Atomic  │  │              │
  │ Retry: 3x │  │   prompt    │  │   assign  │  │ → Dashboard  │
  └───────────┘  └──────────────┘  └───────────┘  └──────────────┘
```

---

## 2. Request Flows

### 2.1 Login with OTP

```
User opens app → enters phone number +919876543210

Step 1: POST /api/v1/auth/otp/send
        Auth Service:
        - Rate limit check: Redis INCR otp_rate:+919876543210 (< 3 per 5 min)
        - Generate 6-digit OTP: 482916
        - Store in Redis: SET otp:otk_xyz789 → {phone, otp, attempts:0} TTL 300s
        - Produce to Kafka: sms-outbound
        - Return immediately: {otp_token, expires_in: 300}
        Latency: ~100ms

Step 2: SMS Worker (async):
        - Consume from sms-outbound
        - Call Twilio: send SMS to +919876543210
        - SMS delivered in ~3-5 seconds

Step 3: POST /api/v1/auth/otp/verify {phone, otp: "482916", otp_token}
        Auth Service:
        - GET otp:otk_xyz789 from Redis
        - Verify: phone matches, OTP matches, attempts < 5
        - Delete OTP from Redis (one-time use)
        - Get or create user
        - Issue JWT (access_token, 24h) + refresh_token (30d, Redis)
        Latency: ~80ms

Step 4: Notification (async):
        - If new user: Push "Welcome to FoodApp! 🎉"
        Latency: ~3s (async)
```

### 2.2 Search & Order Flow

```
User searches "biryani" near Indiranagar, Bangalore

Step 1: GET /api/v1/restaurants?lat=12.97&lng=77.59&q=biryani&radius_km=5
        Search Service:
        - Check Redis cache: search:{geohash6}:{filters_hash}
        - Cache HIT (90%): Return in 50ms
        - Cache MISS: Elasticsearch geo_distance + text match → 150ms
        - Cache result in Redis (TTL 5 min)
        Latency: 50-200ms

Step 2: GET /api/v1/restaurants/rst_meghana_001/menu
        - Return categorized menu with availability + customizations
        Latency: ~100ms

Step 3: POST /api/v1/orders (place order)
        Order Service (SYNC — < 500ms):
        - Validate: restaurant open, items available, address in zone
        - Calculate pricing: subtotal + delivery fee - coupon
        - Insert order (status: PLACED)
        - Payment Service: HOLD ₹658 (not charge yet)
        - Produce Kafka: order.placed
        - Return order confirmation
        Latency: ~300ms

Step 4: ASYNC (Kafka consumers):
        - Push Worker → Customer: "Order Confirmed! 🎉 ETA: 35 min"
        - Restaurant Dashboard → New order alert with accept/reject
        Latency: ~3s

Step 5: Restaurant accepts (POST /restaurant/orders/ord_abc123/accept)
        - Status: PLACED → ACCEPTED
        - Kafka: order.accepted
        - Rider Assignment Worker triggered

Step 6: Rider Assignment Worker:
        - Redis GEOSEARCH: nearest riders within 5km of restaurant
        - Filter: online + not busy
        - Atomic assign (optimistic lock)
        - Status: update → rider assigned
        - Kafka: order.rider_assigned
        - SMS to rider + Push to customer: "Suresh M is on the way! 🏍️"

Step 7: Restaurant prepares → PREPARING → READY_FOR_PICKUP
Step 8: Rider picks up → PICKED_UP → OUT_FOR_DELIVERY
        - Generate 4-digit delivery OTP
        - SMS to customer: "Your delivery OTP: 4827"

Step 9: Customer tracks delivery (WebSocket):
        - WS connect: /ws/tracking/ord_abc123
        - Server subscribes to Redis Pub/Sub: rider:rdr_suresh_001
        - Rider location pushed to customer every 4 seconds
        - ETA recalculated on each update

Step 10: Rider arrives → verifies OTP (4827) → DELIVERED
        - Payment Service: CHARGE ₹658 (convert hold to charge)
        - Push: "Delivered! 🎊 Rate your experience"
        - Rider freed: is_busy = false, current_order_id = null
```

### 2.3 Order Cancellation

```
Customer cancels order (status: ACCEPTED)

Step 1: POST /api/v1/orders/ord_abc123/cancel {reason: "Changed my mind"}
        Order Service:
        - FOR UPDATE lock on order row
        - Check: status IN ('PLACED', 'ACCEPTED') → allowed
        - Status → CANCELLED
        - Refund: 80% (restaurant already notified)
        - If rider assigned → unassign (is_busy = false)
        - Kafka: order.cancelled
        Latency: ~300ms

Step 2: ASYNC:
        - Payment Service: release hold + refund 80%
        - Push: "Order cancelled. ₹526 refund in 3-5 days"
        - Restaurant notified: order cancelled
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final Architecture | Improvement |
|--------|-----------|-------------------|-------------|
| OTP send latency | 1-3 seconds | 100ms | 10-30x faster |
| OTP security | No rate limit | 5 attempts + 3 sends/5min | Brute-force proof |
| Restaurant search | 2-5 seconds | 50-200ms | 10-25x faster |
| Place order | 10+ seconds | 300ms | 30x faster |
| Location write throughput | ~5K/sec (DB) | 300K/sec (Redis) | 60x capacity |
| Tracking delivery | 1.25M QPS polling | 0 polls (WebSocket push) | Eliminated |
| Tracking freshness | Up to 4s stale | < 1s (real-time push) | 4x fresher |
| Notification delivery | 5s+ (sync, blocks) | 3s (async, multi-channel) | Non-blocking |
| Order state integrity | Race conditions | Enforced FSM + row locks | Zero invalid states |
| System resilience | Monolith (all-or-nothing) | Microservices (independent) | Fault isolated |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **API Gateway** | Kong | Rate limiting, JWT validation, routing, load balancing |
| **Auth** | Redis (OTP) + JWT (RS256) | Ephemeral OTP in Redis; stateless JWT for API auth |
| **Search** | Elasticsearch (3-node) | Geo-point, text search, fuzzy match, completion suggesters |
| **Primary DB** | PostgreSQL (RDS Multi-AZ) | ACID for orders, users, restaurants; strong consistency |
| **Hot Cache** | Redis Cluster (6 nodes) | OTP, rider locations (geospatial), search cache, Pub/Sub |
| **Event Bus** | Apache Kafka (5 brokers) | Order events, notifications, location history |
| **SMS** | Twilio | OTP delivery, delivery OTP, refund confirmations |
| **Push Notifications** | FCM (Android) + APNS (iOS) | Native mobile push for order status updates |
| **Payments** | Razorpay / Stripe | Hold → charge pattern; UPI, cards, wallets |
| **WebSocket** | Socket.IO on dedicated servers | Persistent connections for live tracking |
| **CDN** | CloudFront | Restaurant images, menu photos, static assets |
| **Monitoring** | Prometheus + Grafana | Order latency, search QPS, rider assignment time, SLA |
| **Orchestration** | Kubernetes (EKS) | Auto-scale during dinner rush, rolling deploys |

---

## 5. Key Design Decisions Summary

| Decision | Options Considered | Chosen | Why |
|----------|-------------------|--------|-----|
| Auth | Password, OTP, Social login | OTP (mobile) | Mobile-first market; India prefers OTP |
| OTP storage | PostgreSQL, Redis, DynamoDB | Redis with TTL | Ephemeral data; auto-expire; 10K+ OTP/sec |
| Search engine | PostGIS, Elasticsearch, Algolia | Elasticsearch | Geo + text + fuzzy + autocomplete in one |
| Rider locations | PostgreSQL, MongoDB, Redis | Redis (geospatial) | 300K writes/sec; GEOSEARCH for proximity |
| Real-time tracking | Polling, SSE, WebSocket | WebSocket | Bidirectional; persistent; < 1s updates |
| Order placement | Sync (all in one call), Async | Hybrid: sync validate+save, async rest | < 500ms response; rest via Kafka |
| Payment | Charge on order, Hold → charge | Hold → charge on delivery | Cleaner refund; no charge if cancelled |
| Rider assignment | Random, Round-robin, Nearest | Nearest available (Redis GEO) | Minimize delivery time |
| Notifications | Sync SMS, Async multi-channel | Async (Kafka → SMS + Push + In-App) | Non-blocking; independent failure |
| State management | Free-form UPDATE, FSM | Enforced FSM with row locks | Prevent invalid states; audit trail |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Why |
|--------|----------------|-----|
| Order placement P99 | > 500ms for 5 min | Core business flow; slow = lost orders |
| OTP delivery success rate | < 95% for 10 min | Users can't log in |
| Restaurant search P99 | > 300ms for 5 min | App feels broken |
| Rider assignment time | > 5 min for any order | Customer waiting with no rider |
| Rider location staleness | > 30 seconds any rider | Tracking shows stale position |
| WebSocket connection count | > 500K concurrent | Scale WebSocket servers |
| Kafka consumer lag | > 5K messages | Notifications or assignments delayed |
| Payment failure rate | > 2% | Revenue loss |
| Order cancellation rate | > 15% | UX or restaurant reliability issue |

### Capacity Planning

```
┌──────────────────────────────────────────────────────────────────┐
│                    CAPACITY PLANNING                               │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  PostgreSQL:                                                      │
│  • Orders: 200 GB/year (5M/day × 110 bytes × 365)               │
│  • Read replicas: 2 (for order history, analytics)               │
│  • QPS: ~1K (shielded by Redis + ES)                             │
│                                                                    │
│  Redis Cluster:                                                   │
│  • Rider locations: 50 MB (300K riders × 160 bytes)              │
│  • OTP store: < 10 MB                                             │
│  • Search cache: ~500 MB                                          │
│  • Total: ~1 GB active → 6-node cluster (3 masters + 3 replicas)│
│  • Write throughput: 300K/sec (location updates)                 │
│                                                                    │
│  Elasticsearch:                                                   │
│  • Index size: ~5 GB (500K restaurants + 25M menu items)         │
│  • 3 data nodes, 5 shards + 1 replica                            │
│  • QPS: 3K search queries/sec peak                               │
│                                                                    │
│  Kafka:                                                           │
│  • 5 topics, ~500K messages/sec peak (dominated by location)     │
│  • Retention: 7 days                                              │
│  • 5 brokers                                                      │
│                                                                    │
│  WebSocket Servers:                                               │
│  • ~500K concurrent connections at dinner peak                   │
│  • Each server: ~50K connections → 10 servers                    │
│  • Auto-scale based on connection count                           │
│                                                                    │
│  API Servers:                                                     │
│  • Normal: 10 pods per service                                   │
│  • Dinner rush: auto-scale to 30 pods                            │
│  • IPL/NYE spike: pre-scale to 100 pods                         │
│                                                                    │
└──────────────────────────────────────────────────────────────────┘
```

### Dinner Rush Scaling (7-9 PM)

```
Normal:    2M orders/day, 58 orders/sec avg
Peak:      70% of orders in 7-9 PM → 200 orders/sec
IPL Final: 5-10x spike → 1000 orders/sec

Strategy:
1. Pre-warm Redis cache for popular areas before 7 PM
2. Auto-scale API + Order Service pods based on QPS
3. Auto-scale WebSocket servers based on connection count
4. Kafka handles backpressure (buffer notifications)
5. Circuit breaker on payment provider (fallback to COD)
6. Degrade: hide autocomplete, simplify search if ES overloaded
7. Pre-scale for known events (IPL schedule, New Year's)
```

---

## 7. Data Flow Summary

```
┌────────────────────────────────────────────────────────────────────────────┐
│                         END-TO-END DATA FLOW                                │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  AUTH FLOW:                                                                │
│  Customer → Auth Service → Redis (OTP + TTL) → Kafka → SMS Worker          │
│  Customer → Auth Service → Redis (verify) → JWT issued                     │
│                                                                             │
│  SEARCH FLOW:                                                              │
│  Customer → Search Service → Redis Cache (90% hit)                         │
│                               │ MISS                                        │
│                               └→ Elasticsearch (geo + text + filter)       │
│                                                                             │
│  ORDER FLOW:                                                               │
│  Customer → Order Service → PostgreSQL (order saved)                       │
│                            → Payment Service (hold funds)                  │
│                            → Kafka: order.placed                           │
│                                │                                            │
│                                ├→ Push Worker → Customer "Order confirmed!" │
│                                ├→ Restaurant Dashboard → "New order!"       │
│                                │                                            │
│  Restaurant accepts → Kafka: order.accepted                                │
│                                │                                            │
│                                └→ Rider Assignment Worker                   │
│                                   → Redis GEOSEARCH (nearest rider)        │
│                                   → Atomic assign → Kafka: rider_assigned  │
│                                                                             │
│  TRACKING FLOW:                                                            │
│  Rider App → Location Service → Redis GEOADD + Pub/Sub                    │
│  Customer → WebSocket → Tracking Service → Redis Subscribe                 │
│                                           → Push location every 4s         │
│                                           → Compute ETA                    │
│                                                                             │
│  DELIVERY FLOW:                                                            │
│  Status: PICKED_UP → Generate delivery OTP → SMS to customer               │
│  Rider: verify OTP → Status: DELIVERED → Payment: charge                   │
│                                         → Push: "Delivered! Rate us"       │
│                                         → Free rider for next order        │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

**Back to** → [📖 README](../README.md)
