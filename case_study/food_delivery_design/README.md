# 🍔 Food Delivery Platform (Zomato/Swiggy) - System Design Case Study

## Overview

This case study presents a comprehensive High-Level Design (HLD) for a scalable food delivery platform similar to Zomato or Swiggy. The system supports OTP-based mobile authentication, geo-based restaurant discovery, order placement with real-time tracking, delivery partner assignment, and multi-channel notifications throughout the order lifecycle.

## Scale Assumptions

| Metric | Value | Notes |
|--------|-------|-------|
| Daily Active Users (DAU) | 15 million | Customers ordering food |
| Monthly Active Users (MAU) | 50 million | |
| Restaurants on platform | 500,000 | Across 500+ cities |
| Delivery partners (active) | 300,000 | At peak hours |
| Orders/day | 5 million | ~0.33 orders per active user |
| Orders/sec (peak, dinner) | 200 | 7-9 PM peak window |
| Location updates/sec | 300,000 | Each active rider sends every 4s |
| Avg order value | $12 | |
| Avg delivery time | 35 minutes | From order placed to delivered |
| OTP sends/day | 10 million | Login + delivery OTPs |

## Document Structure

```
food_delivery_design/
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
   - OTP Authentication & Session Management
   - Restaurant Discovery & Geo-Search
   - Order Lifecycle State Machine
   - Real-Time Delivery Tracking
   - Notification Pipeline (SMS, Push, In-App)
5. **Final Design** → [Final HLD](hld/05-final-hld.md)

## Key Design Decisions Preview

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Authentication | Mobile + OTP (Redis-backed, 5-min TTL) | Mobile-first market; no passwords to manage |
| Geo Search | Geohash index in Redis + Elasticsearch | Fast nearby restaurant lookup, radius filtering |
| Order State | Explicit FSM with Kafka event sourcing | Every state change tracked; async downstream |
| Delivery Tracking | WebSocket + rider location in Redis (geospatial) | 300K updates/sec; sub-second push to customer |
| Rider Assignment | Proximity-based greedy + load-balanced | Closest available rider; minimize delivery time |
| Notifications | Kafka → SMS (Twilio), Push (FCM/APNS), In-App | Multi-channel, async, event-driven |

## Quick Reference: Latency Targets

| Operation | Target Latency | Actual (P99) |
|-----------|----------------|--------------|
| OTP Generation | < 200ms | 100ms |
| OTP SMS Delivery | < 10s | 5s |
| Restaurant Search | < 300ms | 200ms |
| Place Order | < 500ms | 300ms |
| Location Update (rider) | < 100ms | 50ms |
| Live Tracking (push to customer) | < 2s | 1s |
| Notification Delivery | < 5s | 3s |

---

**Start Reading** → [📋 Requirements & Entities](hld/01-requirements-and-entities.md)
