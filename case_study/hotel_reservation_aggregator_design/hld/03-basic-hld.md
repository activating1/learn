# 🏗️ Basic HLD (V1 - Naive Approach)

[← Previous: API Design](02-api-design.md) | [Next: Deep Dives →](04-deep-dives.md)

---

## 1. Overview

This document presents the initial, naive architecture for our hotel reservation aggregator. We start simple to expose the bottlenecks that will guide our deep-dive optimizations.

**Philosophy**: Start simple, identify problems, then optimize with clear justification.

---

## 2. V1 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              V1 NAIVE ARCHITECTURE                                       │
└─────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────┐
  │  Hotel Providers          │
  │  (Booking, Expedia, ...)  │
  │  200+ APIs                │
  └────────────┬──────────────┘
               │  Polled by cron job
               ▼
  ┌──────────────────────────┐
  │  Single Crawler Process   │
  │  (Cron — every 30 min)   │
  │                          │
  │  For each provider:      │
  │  1. Fetch all hotels     │
  │  2. Fetch all prices     │
  │  3. URL-based dedup      │
  │  4. Insert/update DB     │
  └────────────┬──────────────┘
               │
               ▼
  ┌──────────────────────────────┐
  │     Primary PostgreSQL DB    │
  │                              │
  │  ┌──────────┐ ┌───────────┐ │
  │  │  hotels   │ │ providers │ │
  │  └──────────┘ └───────────┘ │
  │  ┌──────────┐ ┌───────────┐ │
  │  │  prices   │ │  alerts   │ │
  │  └──────────┘ └───────────┘ │
  └──────────────┬───────────────┘
                 │
                 │ All reads go to DB
                 ▼
  ┌──────────────────────────────┐
  │        API Servers           │
  │                              │
  │  • Search: SQL with          │
  │    WHERE city LIKE '%..%'    │
  │    AND price BETWEEN X AND Y │
  │    ORDER BY price            │
  │                              │
  │  • Dedup: Match by exact     │
  │    name + city (naive)       │
  │                              │
  │  • Prices: JOIN hotels ×     │
  │    prices × providers        │
  │    for every search result   │
  └──────────────┬───────────────┘
                 │
                 ▼
  ┌──────────────────────────────┐
  │         Clients              │
  └──────────────────────────────┘
```

---

## 3. Component Responsibilities

| Component | Responsibility | Technology |
|-----------|---------------|------------|
| **Crawler (Cron)** | Poll provider APIs, fetch hotels and prices, basic dedup | Single Python process |
| **Primary DB** | Store all hotel data, prices, serve all queries | PostgreSQL |
| **API Servers** | Handle HTTP requests, query DB directly | Node.js |

---

## 4. Request Flows

### 4.1 Crawl & Ingest (Naive)

```python
# Single process, sequential across providers
while True:
    for provider in get_all_providers():
        hotels = provider.fetch_all_hotels()              # Takes minutes per provider
        for hotel in hotels:
            existing = db.query(
                "SELECT * FROM hotels WHERE name = %s AND city = %s",  # Exact match only
                hotel.name, hotel.city
            )
            if existing:
                db.update_hotel(existing.id, hotel)
            else:
                db.insert_hotel(hotel)

            prices = provider.fetch_prices(hotel.provider_hotel_id)
            for price in prices:
                db.upsert_price(hotel.id, provider.id, price)

    sleep(1800)  # Wait 30 minutes

# Total time: 200 providers × ~5 min/provider = ~17 hours per cycle!
```

### 4.2 Search Hotels (Naive)

```sql
-- Step 1: Find hotels in the destination
SELECT h.*, MIN(p.price_per_night) as lowest_price
FROM hotels h
JOIN prices p ON h.hotel_id = p.hotel_id
WHERE h.city LIKE '%New York%'
  AND p.check_in = '2024-07-15'
  AND p.check_out = '2024-07-18'
  AND p.price_per_night BETWEEN 100 AND 500
  AND h.star_rating >= 4
GROUP BY h.hotel_id
ORDER BY lowest_price ASC
LIMIT 20;

-- Step 2: For each hotel, fetch all provider prices
SELECT p.*, pr.name as provider_name
FROM prices p
JOIN providers pr ON p.provider_id = pr.provider_id
WHERE p.hotel_id IN (:hotel_ids)
  AND p.check_in = '2024-07-15'
  AND p.check_out = '2024-07-18'
ORDER BY p.price_per_night;

-- Problem: Full table scan on millions of price rows, no geo-search, N+1 queries
```

### 4.3 Hotel Deduplication (Naive)

```python
def deduplicate(hotel_name, city):
    """Exact name + city match — catches almost nothing."""
    existing = db.query(
        "SELECT * FROM hotels WHERE LOWER(name) = LOWER(%s) AND LOWER(city) = LOWER(%s)",
        hotel_name, city
    )
    return existing[0] if existing else None

# "Marriott Marquis" from Booking.com
# "New York Marriott Marquis Hotel" from Expedia
# "Marriott Marquis Times Square" from Hotels.com
# → All treated as 3 DIFFERENT hotels!
```

---

## 5. Problems with V1 Architecture

```
┌──────────────────────┬──────────────────────┬───────────────────────────────┐
│      Problem         │      Impact          │      Evidence                 │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P1: Sequential      │  200 providers ×     │  Single process polling       │
│  Provider Crawling   │  5 min = 17 hours    │  providers one at a time.     │
│                      │  to complete cycle   │  Prices stale by hours.       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P2: Exact-Match     │  Same hotel shown    │  "Marriott Marquis" ≠        │
│  Deduplication       │  3-5 times from      │  "Marriott Marquis Times Sq" │
│                      │  different providers │  Name variations, typos,      │
│                      │                      │  different formatting         │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P3: SQL LIKE        │  Full table scan on  │  1M hotels × LIKE query      │
│  Search              │  every search query  │  = 2-10 seconds per search   │
│                      │  No geo-spatial,     │  No fuzzy matching, no       │
│                      │  no relevance rank   │  distance-based search       │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P4: Stale Prices    │  30-min refresh at   │  User sees $200, clicks to   │
│                      │  best; actual cycle  │  Booking.com, sees $350.     │
│                      │  takes 17 hours      │  Destroys user trust.        │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P5: No Caching      │  Every search hits   │  10K QPS at peak all go to   │
│                      │  PostgreSQL directly │  DB. Same "New York" search  │
│                      │                      │  repeated 1000x/min.         │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P6: N+1 Price       │  Search returns 20   │  1 search query + 20 price   │
│  Queries             │  hotels, then fetches│  queries = 21 DB round trips │
│                      │  prices per hotel    │  per search request          │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P7: No Ranking      │  Results sorted by   │  Cheap but terrible hotels   │
│                      │  price only, no      │  rank first. No relevance,   │
│                      │  quality signals     │  no personalization.         │
│                      │                      │                               │
├──────────────────────┼──────────────────────┼───────────────────────────────┤
│                      │                      │                               │
│  P8: Single DB       │  Read + write        │  Crawling writes compete     │
│                      │  contention on one   │  with search reads on same   │
│                      │  PostgreSQL instance │  tables. Lock contention.    │
│                      │                      │                               │
└──────────────────────┴──────────────────────┴───────────────────────────────┘
```

### Problem Impact Summary

| Problem | Current State | Target State | Gap |
|---------|-------------|-------------|-----|
| P1: Crawl cycle | 17 hours | < 30 min per provider | 34x too slow |
| P2: Dedup accuracy | ~20% (exact match) | > 95% precision | 4.75x improvement needed |
| P3: Search latency | 2-10 seconds | < 500ms | 4-20x too slow |
| P4: Price freshness | 17+ hours | < 30 minutes | 34x too stale |
| P5: DB load | 10K QPS direct to DB | < 1K (90% cached) | 10x reduction needed |
| P6: Query count | 21 per search | 1-2 per search | 10x reduction |
| P7: Ranking quality | Price-only | Multi-signal scoring | New capability |

---

## 6. Optimization Roadmap

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          OPTIMIZATION ROADMAP                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  Deep Dive 1: Provider Integration & Scraping Pipeline                      │
│  Solve: P1 (Sequential crawling), P4 (Stale prices), P8 (Single DB)       │
│                                                                              │
│  Deep Dive 2: Hotel Deduplication & Identity Resolution                     │
│  Solve: P2 (Exact-match dedup)                                             │
│                                                                              │
│  Deep Dive 3: Search & Geo-Filtering Architecture                          │
│  Solve: P3 (SQL LIKE search), P6 (N+1 queries)                            │
│                                                                              │
│  Deep Dive 4: Real-Time Price Freshness & Caching                          │
│  Solve: P4 (Stale prices), P5 (No caching)                                │
│                                                                              │
│  Deep Dive 5: Ranking & Results Assembly                                    │
│  Solve: P7 (No ranking), P6 (N+1 queries)                                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

**Next** → [🔍 Deep Dives](04-deep-dives.md)
