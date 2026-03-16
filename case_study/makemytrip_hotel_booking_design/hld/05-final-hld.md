# 📊 Final HLD

[← Deep Dives](04-deep-dives.md) | [Back to README](../README.md)

---

## Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                    CLIENTS                                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────────────┐                     │
│  │  Web App │  │  iOS App │  │ Android  │  │ Hotel Partner   │                     │
│  │ (React)  │  │          │  │  App     │  │ Portal          │                     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └───────┬─────────┘                     │
└───────┼──────────────┼──────────────┼───────────────┼───────────────────────────────┘
        └──────────────┴──────────────┴───────────────┘
                                │
                     ┌──────────┴──────────┐
                     │       CDN           │  Static: photos, hotel descriptions
                     │   (CloudFront)      │  TTL: 24h, ~95% hit rate
                     └──────────┬──────────┘
                                │
                     ┌──────────┴──────────┐
                     │   API Gateway /     │  Rate limiting, auth, routing
                     │   Load Balancer     │  SSL termination
                     └──────────┬──────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                  │
              ▼                 ▼                  ▼
   ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐
   │  Search Service  │ │   Booking    │ │  Partner Service │
   │  (Stateless)     │ │   Service    │ │  (B2B APIs)      │
   │                  │ │  (Stateless) │ │                  │
   │  - Hotel search  │ │  - Initiate  │ │  - Inventory     │
   │  - Filters       │ │  - Confirm   │ │    updates       │
   │  - Autocomplete  │ │  - Cancel    │ │  - Rate plans    │
   │  - Hotel detail  │ │  - Modify    │ │  - Hotel mgmt   │
   └────────┬─────────┘ └──────┬───────┘ └────────┬─────────┘
            │                  │                   │
            │                  │                   │
   ┌────────┴──────┐   ┌──────┴───────┐   ┌───────┴────────┐
   │               │   │              │   │                │
   ▼               ▼   ▼              ▼   ▼                ▼
┌───────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│Elastic│   │  Inventory   │   │  PostgreSQL  │   │  PostgreSQL  │
│search │   │  Service     │   │  (Primary)   │   │  (Replicas)  │
│Cluster│   │              │   │              │   │              │
│       │   │  - Hold      │   │  bookings    │   │  read-only   │
│hotels │   │  - Release   │   │  payments    │   │  queries     │
│index  │   │  - Check     │   │  inventory   │   │              │
│       │   │  - Update    │   │  (partitioned│   │  user data   │
└───────┘   └──────┬───────┘   │   by date)   │   │  reviews     │
                   │           └──────────────┘   └──────────────┘
                   │
                   ▼
            ┌──────────────┐
            │    Redis     │
            │   Cluster    │
            │              │
            │  - Avail     │  avail:{hotel}:{room}:{date} → count
            │    cache     │
            │  - Price     │  price:{hotel}:{room}:{date} → amount
            │    cache     │
            │  - Coupon    │  coupon:{code} → definition
            │    cache     │
            │  - Session   │  coupon_usage:{code}:total → count
            │              │
            └──────────────┘

                              EVENT BUS
         ┌─────────────────────────────────────────────────┐
         │                   Kafka Cluster                  │
         │                                                  │
         │  Topics:                                         │
         │   booking-events    (BookingCreated, Confirmed,  │
         │                      Cancelled, Expired)         │
         │   payment-events    (PaymentRequested, Success,  │
         │                      Failed)                     │
         │   inventory-events  (AvailabilityChanged,        │
         │                      PriceUpdated)               │
         │   hold-expiry       (delayed messages)           │
         │   notification-req  (email, SMS, push)           │
         └──────────┬──────────────────────┬───────────────┘
                    │                      │
         ┌──────────┴──────┐     ┌─────────┴────────┐
         │                 │     │                  │
         ▼                 ▼     ▼                  ▼
  ┌──────────────┐ ┌───────────────┐ ┌──────────────┐ ┌──────────────┐
  │  Payment     │ │ Notification  │ │  ES Sync     │ │  Hold Expiry │
  │  Worker      │ │ Worker        │ │  Worker      │ │  Worker      │
  │              │ │               │ │              │ │              │
  │  Razorpay    │ │  Email (SES)  │ │  PG → ES    │ │  Expire      │
  │  PayU        │ │  SMS (Twilio) │ │  sync on     │ │  stale holds │
  │  Stripe      │ │  Push (FCM)   │ │  change      │ │  release     │
  │              │ │               │ │              │ │  rooms       │
  │  Idempotent  │ │  Retry with   │ │  < 30s lag   │ │              │
  │  processing  │ │  backoff      │ │              │ │  Durable     │
  └──────────────┘ └───────────────┘ └──────────────┘ └──────────────┘

                    ┌───────────────────────────────┐
                    │    MONITORING & OBSERVABILITY  │
                    │                               │
                    │  Prometheus + Grafana          │
                    │  ELK Stack (logs)              │
                    │  Jaeger (distributed tracing)  │
                    │  PagerDuty (alerting)          │
                    └───────────────────────────────┘
```

---

## Request Flows with All Optimizations

### Flow 1: Hotel Search (Optimized)

```
Client → CDN (static assets) → API Gateway → Search Service

  Search Service:
    1. Elasticsearch query:                          [50-100ms]
       - geo_distance filter (within 25km)
       - bool filter (star_rating, amenities, hotel_type)
       - nested filter (price range, meal_plan)
       - sort by price/rating/distance
       - Returns top 20 hotel IDs + metadata

    2. Redis MGET (batch availability check):         [5-10ms]
       - MGET avail:{hotel1}:{room1}:{date1}, ...
       - Filter out hotels with zero availability

    3. Redis MGET (cached prices):                    [2-5ms]
       - Fetch computed prices for each hotel × date
       - Apply price_token generation (signed JWT)

    4. Assemble response:                             [5ms]
       - Merge metadata + availability + prices
       - Include available_filters aggregation from ES

  Total: 70-130ms (vs 800ms-3s in V1)
```

### Flow 2: Book a Room (Optimized)

```
Client → API Gateway → Booking Service

  Phase 1: HOLD (synchronous, < 500ms)
  ─────────────────────────────────────
    1. Idempotency check (DB lookup)                  [5ms]
    2. Redis pre-check (fast rejection)               [1ms]
    3. Inventory Service:
       - Optimistic lock UPDATE on inventory          [20-50ms]
       - If rows_affected != num_dates → UNAVAILABLE
    4. DB: INSERT booking (status=HOLD)               [10ms]
    5. Kafka: publish BookingCreated event             [5ms]
    6. Kafka: publish delayed ExpireHold (10 min)     [5ms]
    7. Return booking_id + hold_expires_at
    Total: ~100ms

  Phase 2: PAYMENT (async, client polls)
  ────────────────────────────────────────
    1. Client: POST /bookings/{id}/pay                [< 200ms]
       - Validates hold, updates status to PENDING_PAYMENT
       - Publishes PaymentRequested event to Kafka
       - Returns payment_id + poll_url

    2. Payment Worker (async):                        [2-5s]
       - Consumes PaymentRequested
       - Calls Razorpay with idempotency_key
       - On SUCCESS: confirms booking, publishes BookingConfirmed
       - On FAILURE: fails booking, releases rooms
       - On TIMEOUT: polls gateway, retries

    3. Client polls GET /payments/{id}/status          [every 2s]
       - Returns current payment status

  Phase 3: NOTIFICATIONS (fully async)
  ──────────────────────────────────────
    Notification Worker consumes BookingConfirmed:
    - Email (via SES): confirmation + voucher PDF     [async]
    - SMS (via Twilio): booking code                  [async]
    - Push notification (via FCM/APNs)                [async]
    - If any fails → retry with exponential backoff
    - Zero impact on booking flow
```

### Flow 3: Cancel Booking (Optimized)

```
Client → API Gateway → Booking Service

  1. Fetch booking details                            [5ms]
  2. Compute refund (cancellation policy engine)      [2ms]
  3. DB transaction:
     - Update booking status = CANCELLED              [10ms]
     - Release rooms in inventory                     [15ms]
  4. Kafka: publish BookingCancelled event             [5ms]
  5. Return cancellation confirmation
  Total: ~50ms

  Async workers (via Kafka):
  - Payment Worker: initiate refund via gateway
  - Notification Worker: send cancellation email/SMS
  - Inventory Worker: update Redis availability cache
  - ES Sync Worker: update availability in ES
```

---

## Final Performance Metrics

| Operation | V1 Latency | Optimized Latency | Improvement |
|-----------|------------|-------------------|-------------|
| Hotel Search | 800ms - 3s | 70-130ms | **10-20x faster** |
| Autocomplete | 200ms | < 20ms | **10x faster** |
| Hotel Detail | 500ms | 50-100ms | **5-10x faster** |
| Initiate Booking | 1-3s | < 500ms | **2-6x faster** |
| Payment (end-to-end) | 5-10s (sync) | 2-5s (async, non-blocking) | **Better UX** |
| Cancellation | 2-5s | < 100ms | **20-50x faster** |
| Availability Accuracy | Eventually stale | < 5s freshness | **Real-time** |

---

## Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **API Layer** | Node.js / Go | High concurrency, async I/O |
| **API Gateway** | Kong / AWS ALB | Rate limiting, auth, routing |
| **Primary DB** | PostgreSQL 16 | ACID for bookings/payments, partitioning, row-level locking |
| **Read Replicas** | PostgreSQL replicas | Scale reads (user data, reviews, reporting) |
| **Search** | Elasticsearch 8.x | Full-text, geo_point, nested queries, aggregations |
| **Cache** | Redis Cluster (7.x) | Availability/price cache, sessions, counters |
| **Message Bus** | Apache Kafka | Event sourcing, async processing, durable queues |
| **CDN** | CloudFront / Akamai | Static assets, photos, global edge caching |
| **Payment Gateways** | Razorpay, PayU | India-focused, UPI support, idempotency keys |
| **Email** | AWS SES | Transactional emails at scale |
| **SMS** | Twilio / MSG91 | India SMS delivery |
| **Push** | FCM + APNs | Mobile push notifications |
| **Monitoring** | Prometheus + Grafana | Metrics, dashboards, alerting |
| **Logging** | ELK Stack | Centralized logging, search, analysis |
| **Tracing** | Jaeger / OpenTelemetry | Distributed tracing across microservices |
| **Object Storage** | S3 | Hotel photos, voucher PDFs, backups |
| **Container Orchestration** | Kubernetes (EKS) | Auto-scaling, deployment, service mesh |

---

## Key Design Decisions Summary

| Decision | Choice | Alternatives Considered | Why This Choice |
|----------|--------|------------------------|-----------------|
| Inventory consistency | Strong (PostgreSQL + optimistic lock) | Eventual (Redis only) | Double booking is unacceptable; CP over AP for inventory |
| Search engine | Elasticsearch | PostgreSQL full-text, Solr | Geo queries, nested objects, aggregations — ES is purpose-built |
| Booking architecture | Event-driven (Kafka) | Sync REST calls | Decouple payment, notifications, analytics; crash-safe hold expiry |
| Payment processing | Async with idempotency | Sync (block thread) | Gateway calls take 2-5s; sync = thread starvation at scale |
| Concurrency control | 3-layer (Redis + optimistic lock + DB constraint) | Pessimistic lock only | Fast rejection for 99% of conflicts; zero lock contention |
| Price caching | Redis with 5-min TTL | No cache / longer TTL | Balance freshness vs DB load; price token for consistency |
| Hold mechanism | Durable delayed queue | In-memory timer | Server crashes must not orphan held rooms |
| Database partitioning | By date (monthly) | By hotel_id | Queries always filter by date range; old partitions archivable |

---

## Production Considerations

### Monitoring & Alerting

| Alert | Threshold | Action |
|-------|-----------|--------|
| Search P99 latency | > 500ms | Scale ES cluster, check query patterns |
| Booking failure rate | > 5% | Check inventory service, DB health |
| Payment success rate | < 95% | Check gateway health, switch to backup gateway |
| Double booking detected | > 0 | **P0 incident** — investigate constraint violations |
| Hold expiry backlog | > 1000 | Scale hold expiry workers |
| Redis cache hit rate | < 70% | Check TTL settings, warm cache |
| Kafka consumer lag | > 10,000 | Scale consumer group, check processing speed |
| DB replication lag | > 5s | Check replica health, network |
| Inventory drift (booked + held > total) | > 0 | Reconciliation job, manual review |

### Capacity Planning

```
Peak Load (Holiday Season = 5x normal):

  Search QPS:          5,000
  ES cluster:          3 data nodes (8 vCPU, 32GB RAM, 500GB SSD each)

  Booking QPS:         500
  Booking service:     10 pods (2 vCPU, 4GB RAM each)

  PostgreSQL:          Primary: 16 vCPU, 64GB RAM, 2TB NVMe
                       2 read replicas: same spec

  Redis cluster:       3 primaries + 3 replicas (8GB RAM each)
                       Total: ~48GB for avail + price cache

  Kafka cluster:       3 brokers (8 vCPU, 32GB RAM, 1TB SSD each)

  Payment workers:     5 pods
  Notification workers: 3 pods
  ES sync workers:      2 pods
  Hold expiry workers:  2 pods
```

### Disaster Recovery

| Scenario | Strategy |
|----------|----------|
| Primary DB failure | Auto-failover to standby replica (< 30s) |
| Redis cluster failure | Fallback to DB for availability checks (degraded but functional) |
| Elasticsearch down | Return cached results from Redis; search degraded, bookings unaffected |
| Kafka down | Bookings work (sync fallback); notifications delayed |
| Payment gateway down | Switch to backup gateway (Razorpay ↔ PayU) |
| Full region failure | DNS failover to secondary region (RPO < 1 min, RTO < 5 min) |

### Data Reconciliation

A daily reconciliation job verifies consistency:

```
1. Inventory reconciliation:
   - For each room_type × date:
     - Count bookings in CONFIRMED/CHECKED_IN status
     - Compare with booked_rooms in inventory table
     - Flag mismatches for manual review

2. Payment reconciliation:
   - Download settlement report from gateway
   - Compare with payments table
   - Flag discrepancies (charged but not confirmed, confirmed but not charged)

3. Hold leak detection:
   - Find bookings with status=HOLD and hold_expires_at < now() - 1 hour
   - These are orphaned holds — release rooms, log incident
```

---

## What This Design Achieves

```
┌──────────────────────────────────────────────────────────────┐
│                   BEFORE vs AFTER                             │
├──────────────────┬──────────────────┬────────────────────────┤
│ Metric           │ V1 (Naive)       │ Final (Optimized)      │
├──────────────────┼──────────────────┼────────────────────────┤
│ Search latency   │ 800ms - 3s       │ 70-130ms P99           │
│ Booking latency  │ 5-10s (sync)     │ < 500ms (hold)         │
│ Availability     │ Single DB = SPOF │ 99.99%                 │
│ Double booking   │ Possible         │ Zero (3-layer defense) │
│ Search QPS       │ ~100             │ 5,000+                 │
│ Booking QPS      │ ~50              │ 500+                   │
│ Payment handling │ Sync, fragile    │ Async, idempotent      │
│ Notification     │ Inline, blocking │ Async, decoupled       │
│ Hold reliability │ In-memory timer  │ Durable queue          │
│ Price freshness  │ Static only      │ Dynamic, < 5s cache    │
│ Scalability      │ Vertical only    │ Horizontal (K8s)       │
│ Failure blast    │ One failure =    │ Isolated services,     │
│ radius           │ everything down  │ graceful degradation   │
└──────────────────┴──────────────────┴────────────────────────┘
```

---

**Back to** → [📖 README](../README.md)
