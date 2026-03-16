# 🏨 MakeMyTrip Hotel Booking - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable hotel booking platform similar to MakeMyTrip, Booking.com, or OYO. Unlike aggregator platforms (Trivago/Kayak) that redirect users, this is a **full OTA (Online Travel Agency)** where users search, select, pay, and complete the entire booking on the platform. The system manages real-time room inventory, handles concurrent bookings, processes payments, and delivers booking confirmations.

## What Makes This Different from an Aggregator?

| Aspect | Aggregator (Trivago) | OTA / Booking Platform (MakeMyTrip) |
|--------|---------------------|--------------------------------------|
| Booking | Redirects to provider | **Books directly on the platform** |
| Inventory | Not managed | **Owns/manages room availability** |
| Payment | Not handled | **Processes payments end-to-end** |
| Concurrency | Not a concern | **Must prevent double bookings** |
| Cancellation | Not handled | **Manages cancellations & refunds** |
| Revenue model | Affiliate commission on redirect | **Commission per booking + markup** |

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 5 million | India-first, expanding globally |
| Monthly Active Users (MAU) | 30 million | |
| Listed hotels | 200,000+ | Includes hotels, homestays, villas |
| Total room types | ~2 million | Avg 10 room types per hotel |
| Search queries/day | 50 million | ~10 searches/active user |
| Bookings/day | 500,000 | ~1% conversion from search |
| Concurrent booking attempts | 5,000/sec peak | Holiday season, flash sales |
| Avg booking value | ₹3,500 (~$42) | Mix of budget and premium |
| Cancellation rate | ~20% | Industry average for OTAs |
| Payment success rate target | > 95% | Across UPI, cards, wallets |
| Peak traffic multiplier | 5x | Diwali, New Year, long weekends |

## Document Structure

```
makemytrip_hotel_booking_design/
├── README.md                           # This file
└── hld/
    ├── 01-requirements-and-entities.md # Functional & Non-Functional Requirements
    ├── 02-api-design.md                # RESTful API Specifications
    ├── 03-basic-hld.md                 # Naive V1 Architecture
    ├── 04-deep-dives.md                # All Deep Dives
    └── 05-final-hld.md                 # Complete Optimized Architecture
```

## Reading Order

1. **Start Here** → [Requirements & Entities](hld/01-requirements-and-entities.md)
2. **APIs** → [API Design](hld/02-api-design.md)
3. **Naive Design** → [Basic HLD V1](hld/03-basic-hld.md)
4. **Deep Dives** → [All Optimizations](hld/04-deep-dives.md)
   - Inventory & Availability Management
   - Concurrency Control & Double Booking Prevention
   - Search & Geo-Filtering Architecture
   - Booking Flow & Payment Processing
   - Dynamic Pricing, Coupons & Caching
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Inventory Store | PostgreSQL with row-level locking | Strong consistency needed for room counts |
| Booking Concurrency | Pessimistic locking + temporary hold | Prevent double booking; hold room during payment |
| Search | Elasticsearch with geo_point + filters | Complex geo + date + filter queries at scale |
| Caching | Redis (availability/pricing) + CDN (static) | Sub-300ms search, reduce DB pressure |
| Payment | Async with idempotency keys | Handle retries, gateway failures gracefully |
| Booking State Machine | Event-driven (Kafka) | Decouple booking stages, enable audit trail |
| Pricing | Rule engine + per-hotel rate plans | Dynamic pricing with seasonal/demand adjustments |

## Quick Reference: Latency Targets

| Operation | Target Latency | Notes |
|-----------|----------------|-------|
| Hotel Search | < 500ms P99 | Including availability check |
| Autocomplete | < 100ms P99 | City/hotel name suggestions |
| Hotel Detail + Rooms | < 300ms P99 | Room list with live availability |
| Initiate Booking (hold) | < 1s P99 | Lock inventory + create hold |
| Payment Processing | < 5s P99 | Depends on payment gateway |
| Booking Confirmation | < 2s P99 | After payment success |
| Cancellation | < 3s P99 | Release inventory + initiate refund |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
