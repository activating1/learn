# 🔌 API Design

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)

---

## Overview

This document defines the REST APIs for the Ad Click Aggregator system. APIs are grouped by domain and include authentication, rate limiting, and versioning considerations.

## API Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Versioning** | URL path versioning (`/v1/`, `/v2/`) |
| **Authentication** | API keys for server-to-server, OAuth 2.0 for user-facing |
| **Rate Limiting** | Token bucket per API key (configurable per tier) |
| **Idempotency** | Idempotency keys for POST/PUT operations |
| **Pagination** | Cursor-based pagination for list endpoints |
| **Response Format** | JSON with consistent envelope |

---

## Base URL Structure

```
Production:  https://api.adclick.io/v1
Staging:     https://api.staging.adclick.io/v1
Click Track: https://track.adclick.io  (separate domain for tracking pixels)
```

---

## Authentication

All API requests require authentication via API key:

```http
Authorization: Bearer <api_key>
X-API-Key: <api_key>  # Alternative header
```

---

## Standard Response Envelope

### Success Response

```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "req_abc123xyz",
    "timestamp": "2024-07-15T14:32:45.123Z"
  }
}
```

### Error Response

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid campaign_id format",
    "details": [
      {
        "field": "campaign_id",
        "message": "Must be a valid UUID"
      }
    ]
  },
  "meta": {
    "request_id": "req_def456uvw",
    "timestamp": "2024-07-15T14:32:45.123Z"
  }
}
```

---

## Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 400 | `VALIDATION_ERROR` | Invalid request parameters |
| 401 | `UNAUTHORIZED` | Missing or invalid API key |
| 403 | `FORBIDDEN` | Insufficient permissions |
| 404 | `NOT_FOUND` | Resource not found |
| 409 | `CONFLICT` | Resource conflict (e.g., duplicate) |
| 429 | `RATE_LIMITED` | Too many requests |
| 500 | `INTERNAL_ERROR` | Server error |
| 503 | `SERVICE_UNAVAILABLE` | Temporary unavailability |

---

## API Overview: Who Calls What?

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              WHO CALLS WHICH API?                                            │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│  CALLER                    │  APIs USED                       │  PURPOSE                    │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  USER'S BROWSER            │  GET /track/click                │  When user clicks an ad     │
│  (on publisher site)       │  GET /track/impression           │  When ad loads on page      │
│                                                                                              │
│  ADVERTISER'S WEBSITE      │  POST /v1/conversions            │  When user completes        │
│  (Nike.com, etc.)          │                                  │  purchase/signup            │
│                                                                                              │
│  MOBILE APP SDK            │  POST /v1/clicks                 │  Server-side click          │
│  (Publisher's app)         │                                  │  tracking for apps          │
│                                                                                              │
│  ADVERTISER DASHBOARD      │  GET /v1/aggregations/*          │  View campaign performance  │
│  (React/Vue frontend)      │  GET /v1/metrics/realtime        │  Real-time widgets          │
│                            │  GET /v1/analytics/top           │  Leaderboards               │
│                            │  GET /v1/campaigns/*             │  Manage campaigns           │
│                                                                                              │
│  PUBLISHER DASHBOARD       │  GET /v1/aggregations/*          │  View earnings              │
│                            │  GET /v1/reports/*               │  Download revenue reports   │
│                                                                                              │
│  BILLING SYSTEM            │  POST /v1/reports/billing        │  Generate invoices          │
│  (Internal cron job)       │  GET /v1/reports/:id             │  Check report status        │
│                                                                                              │
│  FRAUD TEAM                │  GET /v1/reports/fraud           │  Monitor fraud patterns     │
│  (Internal dashboard)      │                                  │                             │
│                                                                                              │
│  OPS/SRE TEAM              │  GET /health                     │  Monitor system health      │
│  (Prometheus/Grafana)      │  GET /v1/admin/metrics           │  System performance         │
│                                                                                              │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Click Tracking APIs

These APIs are the **core revenue-generating endpoints**. Every click = advertiser pays money.

### 1.1 Track Click (Primary Endpoint)

```http
GET /track/click
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     User's browser (automatically when user clicks on ad)                       │
│                                                                                              │
│  WHEN CALLED:   User clicks the "Shop Now" button on an ad displayed on CNN.com            │
│                                                                                              │
│  WHAT IT DOES:                                                                               │
│   1. Generates unique click_id                                                               │
│   2. Extracts user info (IP, user-agent, geo)                                               │
│   3. Pushes event to Kafka (async, non-blocking)                                            │
│   4. Returns 302 redirect to advertiser's landing page                                      │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Click counting (how many people clicked)                                                │
│   • Billing (advertiser pays per click)                                                     │
│   • Attribution (links future conversion to this click)                                     │
│   • Fraud detection pipeline (is this click legitimate?)                                    │
│                                                                                              │
│  WHY GET (not POST):                                                                         │
│   • Browser navigates via href link - must be GET                                           │
│   • Can't control how publishers implement ad links                                         │
│   • Simpler, works everywhere                                                               │
│                                                                                              │
│  LATENCY TARGET: < 20ms (user shouldn't notice delay before redirect)                       │
│                                                                                              │
│  TRAFFIC: 50,000 requests/sec (highest traffic endpoint!)                                   │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

This is the highest-traffic endpoint. Optimized for minimal latency.

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `ad_id` | UUID | Yes | Advertisement identifier |
| `imp_id` | UUID | Yes | Impression identifier |
| `pub_id` | UUID | Yes | Publisher identifier |
| `sig` | string | Yes | HMAC signature for validation |
| `ts` | integer | Yes | Timestamp (epoch ms) |
| `uid` | string | No | Hashed user identifier |
| `ref` | string | No | Referrer URL (base64 encoded) |

**Request Example:**
```http
GET /track/click?ad_id=ad_8a3c1f2e&imp_id=imp_f0e9d8c7&pub_id=pub_9f8e7d6c&sig=abc123&ts=1721053965123
Host: track.adclick.io
User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_0)
X-Forwarded-For: 203.0.113.42
```

**Response (302 Redirect):**
```http
HTTP/1.1 302 Found
Location: https://advertiser.com/landing-page?click_id=clk_a1b2c3d4
X-Click-ID: clk_a1b2c3d4-e5f6-7890-abcd-ef1234567890
Set-Cookie: _adc=clk_a1b2c3d4; Domain=.adclick.io; Max-Age=2592000; Secure; HttpOnly
Cache-Control: no-cache, no-store, must-revalidate
```

**Performance Requirements:**
- Latency: < 20ms P99
- No blocking operations
- Fire-and-forget to message queue

---

### 1.2 Track Click (POST - Server-to-Server)

```http
POST /v1/clicks
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Mobile app's backend server (not the user's device directly)               │
│                                                                                              │
│  WHEN CALLED:   User taps an ad in a mobile app (Candy Crush, news app, etc.)              │
│                                                                                              │
│  WHY NEEDED (instead of GET /track/click):                                                  │
│   • Mobile apps don't navigate via browser - they handle clicks in code                    │
│   • App can collect richer data (device ID, app version, etc.)                             │
│   • Server-to-server is more reliable than client-to-server                                │
│   • Can include idempotency key for retry safety                                           │
│                                                                                              │
│  WHAT IT DOES:                                                                               │
│   1. Validates API key (authenticates the publisher's app)                                  │
│   2. Accepts rich click data from app's server                                             │
│   3. Returns click_id and redirect URL                                                     │
│   4. App then opens advertiser's URL in browser/webview                                    │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Mobile app monetization (publishers earn from in-app ads)                              │
│   • Better fraud detection (more data available from app)                                  │
│   • Cross-device tracking (can link app user to web user)                                  │
│                                                                                              │
│  TRAFFIC: ~5,000 requests/sec (subset of total clicks)                                     │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

For server-side click tracking (mobile apps, server integrations).

**Request:**
```json
{
  "ad_id": "ad_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "impression_id": "imp_f0e9d8c7-b6a5-4321-fedc-ba0987654321",
  "publisher_id": "pub_9f8e7d6c-5b4a-3c2d-1e0f-a9b8c7d6e5f4",
  "user_id": "usr_sha256_a94a8fe5ccb19ba61c4c0873d391e987",
  "session_id": "sess_1234567890abcdef",
  "timestamp": "2024-07-15T14:32:45.123Z",
  "ip_address": "203.0.113.42",
  "user_agent": "MyApp/2.1.0 (iOS 17.0; iPhone 15)",
  "geo": {
    "country": "US",
    "region": "CA",
    "city": "San Francisco"
  },
  "device": {
    "type": "mobile",
    "os": "iOS",
    "os_version": "17.0",
    "model": "iPhone 15"
  },
  "context": {
    "placement_id": "banner_top",
    "app_version": "2.1.0"
  }
}
```

**Response (202 Accepted):**
```json
{
  "success": true,
  "data": {
    "click_id": "clk_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "accepted",
    "redirect_url": "https://advertiser.com/landing-page?click_id=clk_a1b2c3d4"
  },
  "meta": {
    "request_id": "req_abc123xyz",
    "timestamp": "2024-07-15T14:32:45.150Z",
    "processing_time_ms": 12
  }
}
```

**Headers:**
```http
X-Idempotency-Key: <unique_request_id>
```

---

### 1.3 Track Impression

```http
GET /track/impression
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     User's browser (automatically when page loads with ad)                      │
│                                                                                              │
│  HOW IT WORKS:                                                                               │
│   Publisher's page contains: <img src="track.adclick.io/track/impression?...">             │
│   When page loads, browser fetches this "image"                                             │
│   We return a 1x1 transparent pixel (43 bytes) and count the impression                    │
│                                                                                              │
│  WHEN CALLED:   Every time an ad is DISPLAYED (whether or not user clicks)                 │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Impression counting (ad was shown X times)                                              │
│   • CTR calculation (clicks / impressions = click-through rate)                            │
│   • CPM billing (some advertisers pay per 1000 impressions)                                │
│   • Viewability tracking (was the ad actually visible?)                                    │
│   • Frequency capping (don't show same ad to user 100 times)                               │
│                                                                                              │
│  WHY A PIXEL (not JavaScript):                                                              │
│   • Works even if JavaScript is disabled                                                    │
│   • Simpler for publishers to implement                                                     │
│   • Lower overhead (no JS execution)                                                        │
│   • Can be cached by CDN (but we prevent with Cache-Control headers)                       │
│                                                                                              │
│  TRAFFIC: 5,000,000 requests/sec (100x more than clicks! Most people see ads, few click)  │
│                                                                                              │
│  NOTE: This is separate from click tracking - impression happens BEFORE any click         │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `ad_id` | UUID | Yes | Advertisement identifier |
| `pub_id` | UUID | Yes | Publisher identifier |
| `sig` | string | Yes | HMAC signature |
| `ts` | integer | Yes | Timestamp (epoch ms) |

**Response (1x1 Transparent GIF):**
```http
HTTP/1.1 200 OK
Content-Type: image/gif
Content-Length: 43
Cache-Control: no-cache, no-store
X-Impression-ID: imp_f0e9d8c7-b6a5-4321-fedc-ba0987654321

[binary GIF data]
```

---

### 1.4 Track Conversion

```http
POST /v1/conversions
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Advertiser's website/app (Nike.com, Amazon.com, etc.)                      │
│                                                                                              │
│  WHEN CALLED:   User completes a desired action on advertiser's site                       │
│                 • Makes a purchase                                                          │
│                 • Signs up for newsletter                                                   │
│                 • Downloads app                                                             │
│                 • Fills out lead form                                                       │
│                                                                                              │
│  HOW IT WORKS:                                                                               │
│   1. User clicked ad, landed on Nike.com with ?click_id=abc123 in URL                      │
│   2. User browses, adds to cart, checks out                                                │
│   3. On "Thank You" page, Nike's code calls this API with click_id                         │
│   4. We attribute this conversion to the original click                                    │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Conversion tracking ("This campaign generated $1M in sales")                           │
│   • ROI calculation (spent $10K on ads → got $50K in sales = 5x ROI)                       │
│   • ROAS (Return on Ad Spend) metrics                                                      │
│   • Campaign optimization ("Which ads drive most sales?")                                  │
│   • Attribution models (last-click, first-click, multi-touch)                              │
│                                                                                              │
│  WHY THIS IS CRITICAL:                                                                       │
│   • Without conversion tracking, advertiser has no idea if ads work                        │
│   • This closes the loop: impression → click → CONVERSION                                  │
│   • Enables smart bidding (pay more for clicks that convert)                               │
│                                                                                              │
│  TRAFFIC: ~1,000 requests/sec (small % of clicks result in conversion)                    │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Request:**
```json
{
  "click_id": "clk_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "conversion_type": "purchase",
  "value": 99.99,
  "currency": "USD",
  "order_id": "order_12345",
  "timestamp": "2024-07-15T15:45:00.000Z",
  "metadata": {
    "product_id": "prod_abc123",
    "category": "electronics"
  }
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "conversion_id": "conv_1a2b3c4d-5e6f-7890-abcd-ef1234567890",
    "status": "recorded",
    "attributed_to": {
      "click_id": "clk_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7"
    }
  },
  "meta": {
    "request_id": "req_conv456",
    "timestamp": "2024-07-15T15:45:00.150Z"
  }
}
```

---

## 2. Aggregation Query APIs

These APIs power **dashboards and reporting**. They query pre-computed data from Redis/ClickHouse.

### 2.1 Get Click Aggregations

```http
GET /v1/aggregations/clicks
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Advertiser dashboard, Publisher dashboard, Internal analytics tools        │
│                                                                                              │
│  WHEN CALLED:                                                                                │
│   • Advertiser opens dashboard to see campaign performance                                  │
│   • Publisher checks how much revenue their site generated                                  │
│   • Marketing team builds weekly performance report                                         │
│                                                                                              │
│  WHAT IT RETURNS:                                                                            │
│   Aggregated metrics grouped by dimensions:                                                 │
│   • Time buckets (minute/hour/day)                                                          │
│   • Campaign, Ad, Publisher                                                                 │
│   • Country, Device type                                                                    │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Dashboard charts (clicks over time, by country, by device)                             │
│   • Performance tables (campaign comparison)                                               │
│   • Trend analysis (is CTR improving?)                                                     │
│   • Geographic insights (which countries perform best?)                                    │
│   • Device breakdown (mobile vs desktop performance)                                       │
│                                                                                              │
│  DATA SOURCE:                                                                                │
│   • Last 24h: Redis (fast, <5ms)                                                           │
│   • Older data: ClickHouse (pre-aggregated, <50ms)                                         │
│   • Query router automatically picks the right source                                      │
│                                                                                              │
│  TRAFFIC: ~5,000 requests/sec (dashboard refreshes, API integrations)                     │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `start_time` | ISO8601 | Yes | - | Start of time range |
| `end_time` | ISO8601 | Yes | - | End of time range |
| `granularity` | enum | No | `hour` | `minute`, `hour`, `day` |
| `campaign_id` | UUID | No | - | Filter by campaign |
| `ad_id` | UUID | No | - | Filter by ad |
| `publisher_id` | UUID | No | - | Filter by publisher |
| `country` | string | No | - | Filter by country (ISO 3166-1) |
| `device_type` | enum | No | - | `mobile`, `desktop`, `tablet` |
| `group_by` | string[] | No | - | Dimensions to group by |
| `order_by` | string | No | `time_bucket` | Sort field |
| `limit` | integer | No | 100 | Max results (max: 10000) |
| `cursor` | string | No | - | Pagination cursor |

**Request Example:**
```http
GET /v1/aggregations/clicks?start_time=2024-07-15T00:00:00Z&end_time=2024-07-16T00:00:00Z&campaign_id=cmp_7c9e6679&granularity=hour&group_by=country,device_type
Authorization: Bearer api_key_xxx
```

**Response:**
```json
{
  "success": true,
  "data": {
    "aggregations": [
      {
        "time_bucket": "2024-07-15T14:00:00Z",
        "dimensions": {
          "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
          "country": "US",
          "device_type": "mobile"
        },
        "metrics": {
          "impressions": 125430,
          "clicks": 1523,
          "valid_clicks": 1489,
          "fraud_clicks": 34,
          "ctr": 0.0121,
          "cost": 743.65,
          "unique_users": 98234,
          "conversions": 47,
          "conversion_value": 2350.00,
          "conversion_rate": 0.0316
        }
      },
      {
        "time_bucket": "2024-07-15T14:00:00Z",
        "dimensions": {
          "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
          "country": "US",
          "device_type": "desktop"
        },
        "metrics": {
          "impressions": 89231,
          "clicks": 892,
          "valid_clicks": 876,
          "fraud_clicks": 16,
          "ctr": 0.0100,
          "cost": 438.00,
          "unique_users": 67123,
          "conversions": 32,
          "conversion_value": 1600.00,
          "conversion_rate": 0.0365
        }
      }
    ],
    "summary": {
      "total_impressions": 214661,
      "total_clicks": 2415,
      "total_cost": 1181.65,
      "avg_ctr": 0.0112
    },
    "pagination": {
      "next_cursor": "eyJ0IjoiMjAyNC0wNy0xNVQxNTowMDowMFoifQ==",
      "has_more": true
    }
  },
  "meta": {
    "request_id": "req_agg789",
    "timestamp": "2024-07-15T16:00:00.123Z",
    "query_time_ms": 45
  }
}
```

---

### 2.2 Get Real-time Metrics

```http
GET /v1/metrics/realtime
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Dashboard widgets that auto-refresh every few seconds                       │
│                                                                                              │
│  WHEN CALLED:   Continuously (every 5-10 seconds) by live dashboard                        │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • "Live" counter widgets showing current clicks/sec                                       │
│   • Real-time fraud rate monitor                                                            │
│   • System health indicators                                                                │
│   • "Trending now" metrics                                                                  │
│                                                                                              │
│  WHY SEPARATE FROM /aggregations:                                                           │
│   • Optimized for small time windows (last 5 min)                                          │
│   • Always reads from Redis (never ClickHouse)                                              │
│   • Guaranteed <5ms latency                                                                 │
│   • Pre-computed trends (% change from previous period)                                    │
│                                                                                              │
│  EXAMPLE USE CASE:                                                                           │
│   Dashboard shows: "↑ 5.2% clicks vs last 5 min" with live updating number                 │
│                                                                                              │
│  DATA SOURCE: Redis only (hot cache, last 24 hours)                                        │
│                                                                                              │
│  TRAFFIC: ~10,000 requests/sec (many dashboards, frequent polling)                        │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

Low-latency endpoint for dashboard widgets. Returns last N minutes of data.

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `campaign_id` | UUID | No | - | Filter by campaign |
| `window_minutes` | integer | No | 5 | Time window (max: 60) |

**Response:**
```json
{
  "success": true,
  "data": {
    "window": {
      "start": "2024-07-15T15:55:00Z",
      "end": "2024-07-15T16:00:00Z",
      "duration_seconds": 300
    },
    "metrics": {
      "impressions_per_second": 11574,
      "clicks_per_second": 116,
      "current_ctr": 0.0100,
      "cost_per_second": 58.00,
      "fraud_rate": 0.022,
      "active_campaigns": 8234,
      "active_publishers": 45123
    },
    "trends": {
      "impressions_change_pct": 5.2,
      "clicks_change_pct": 3.8,
      "ctr_change_pct": -1.3
    }
  },
  "meta": {
    "request_id": "req_rt001",
    "timestamp": "2024-07-15T16:00:00.050Z",
    "freshness_ms": 50
  }
}
```

---

### 2.3 Get Top Performers

```http
GET /v1/analytics/top
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Dashboard leaderboard widgets, Executive summary reports                   │
│                                                                                              │
│  WHEN CALLED:   When user wants to see "best performing" entities                          │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • "Top 10 Campaigns by Conversions" leaderboard                                          │
│   • "Best Performing Countries" chart                                                       │
│   • "Top Publishers by Revenue" table                                                       │
│   • "Worst Performing Ads" (for optimization)                                              │
│                                                                                              │
│  WHY SEPARATE ENDPOINT:                                                                      │
│   • Optimized for ranking queries (ORDER BY + LIMIT)                                       │
│   • Can include computed metrics (ROAS, conversion rate)                                   │
│   • Cached results for common queries                                                       │
│                                                                                              │
│  EXAMPLE USE CASES:                                                                          │
│   • "Show me which campaigns generated most revenue this week"                             │
│   • "Which ad creative has the best CTR?"                                                  │
│   • "What country has highest conversion rate?"                                            │
│                                                                                              │
│  DATA SOURCE: ClickHouse (complex aggregation with sorting)                                │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `dimension` | enum | Yes | - | `campaign`, `ad`, `publisher`, `country` |
| `metric` | enum | Yes | - | `clicks`, `impressions`, `ctr`, `cost`, `conversions` |
| `start_time` | ISO8601 | Yes | - | Start time |
| `end_time` | ISO8601 | Yes | - | End time |
| `limit` | integer | No | 10 | Number of results (max: 100) |
| `order` | enum | No | `desc` | `asc` or `desc` |

**Request:**
```http
GET /v1/analytics/top?dimension=campaign&metric=conversions&start_time=2024-07-01T00:00:00Z&end_time=2024-07-15T23:59:59Z&limit=5
```

**Response:**
```json
{
  "success": true,
  "data": {
    "dimension": "campaign",
    "metric": "conversions",
    "time_range": {
      "start": "2024-07-01T00:00:00Z",
      "end": "2024-07-15T23:59:59Z"
    },
    "results": [
      {
        "rank": 1,
        "entity": {
          "id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
          "name": "Summer Sale 2024"
        },
        "metrics": {
          "conversions": 4523,
          "conversion_value": 226150.00,
          "clicks": 145230,
          "cost": 72615.00,
          "roas": 3.11
        }
      },
      {
        "rank": 2,
        "entity": {
          "id": "cmp_8d4f7890-1234-5678-abcd-ef0987654321",
          "name": "New Product Launch"
        },
        "metrics": {
          "conversions": 3891,
          "conversion_value": 194550.00,
          "clicks": 128900,
          "cost": 64450.00,
          "roas": 3.02
        }
      }
    ]
  },
  "meta": {
    "request_id": "req_top123",
    "timestamp": "2024-07-15T16:00:00.123Z"
  }
}
```

---

## 3. Campaign Management APIs

These are **CRUD APIs** for advertisers to manage their campaigns. Stored in PostgreSQL (OLTP).

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  CAMPAIGN MANAGEMENT OVERVIEW                                                                │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO USES:      Advertisers (Nike, Amazon, etc.) via dashboard or API                      │
│                                                                                              │
│  LIFECYCLE:                                                                                  │
│   1. Create campaign (POST /campaigns) → status: "draft"                                   │
│   2. Add targeting, budget, creatives                                                       │
│   3. Submit for review → status: "pending_review"                                          │
│   4. Approved → status: "active" (ads start showing)                                       │
│   5. Monitor performance (GET /aggregations)                                               │
│   6. Adjust bids/budget (PATCH /campaigns/:id)                                             │
│   7. Campaign ends → status: "completed"                                                   │
│                                                                                              │
│  DATA STORE: PostgreSQL (ACID transactions, relational data)                              │
│                                                                                              │
│  TRAFFIC: Low (~100 requests/sec) - management operations are infrequent                  │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Create Campaign

```http
POST /v1/campaigns
```

**Request:**
```json
{
  "name": "Holiday Campaign 2024",
  "budget_total": 25000.00,
  "budget_daily": 1000.00,
  "bid_type": "CPC",
  "bid_amount": 0.75,
  "targeting": {
    "geo": {
      "countries": ["US", "CA", "UK", "AU"],
      "exclude_regions": []
    },
    "demographics": {
      "age_range": {"min": 18, "max": 65}
    },
    "interests": ["shopping", "deals", "holiday"],
    "devices": ["mobile", "desktop", "tablet"],
    "schedule": {
      "timezone": "America/New_York",
      "days": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
      "hours": {"start": 0, "end": 24}
    }
  },
  "start_date": "2024-11-15",
  "end_date": "2024-12-31"
}
```

**Response (201 Created):**
```json
{
  "success": true,
  "data": {
    "id": "cmp_new12345-6789-abcd-ef01-234567890abc",
    "name": "Holiday Campaign 2024",
    "status": "draft",
    "budget_total": 25000.00,
    "budget_daily": 1000.00,
    "budget_spent": 0.00,
    "bid_type": "CPC",
    "bid_amount": 0.75,
    "targeting": { ... },
    "start_date": "2024-11-15",
    "end_date": "2024-12-31",
    "created_at": "2024-07-15T16:00:00Z",
    "updated_at": "2024-07-15T16:00:00Z"
  },
  "meta": {
    "request_id": "req_cmp001",
    "timestamp": "2024-07-15T16:00:00.200Z"
  }
}
```

---

### 3.2 Update Campaign

```http
PATCH /v1/campaigns/{campaign_id}
```

**Request:**
```json
{
  "status": "active",
  "budget_daily": 1500.00,
  "bid_amount": 0.80
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "id": "cmp_new12345-6789-abcd-ef01-234567890abc",
    "status": "active",
    "budget_daily": 1500.00,
    "bid_amount": 0.80,
    "updated_at": "2024-07-15T16:30:00Z"
  },
  "meta": {
    "request_id": "req_cmp002",
    "timestamp": "2024-07-15T16:30:00.150Z"
  }
}
```

---

### 3.3 Get Campaign

```http
GET /v1/campaigns/{campaign_id}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "name": "Summer Sale 2024",
    "status": "active",
    "budget_total": 10000.00,
    "budget_daily": 500.00,
    "budget_spent": 3245.75,
    "budget_remaining": 6754.25,
    "bid_type": "CPC",
    "bid_amount": 0.50,
    "targeting": {
      "geo": {
        "countries": ["US", "CA", "UK"]
      },
      "devices": ["mobile", "desktop"]
    },
    "start_date": "2024-06-01",
    "end_date": "2024-08-31",
    "stats": {
      "impressions": 2145670,
      "clicks": 21456,
      "ctr": 0.0100,
      "conversions": 645,
      "conversion_rate": 0.0301,
      "cost_per_conversion": 5.03
    },
    "ads": [
      {
        "id": "ad_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
        "name": "Summer Sale Banner - 300x250",
        "status": "approved"
      }
    ],
    "created_at": "2024-05-15T10:00:00Z",
    "updated_at": "2024-07-15T12:00:00Z"
  },
  "meta": {
    "request_id": "req_cmp003",
    "timestamp": "2024-07-15T16:00:00.100Z"
  }
}
```

---

### 3.4 List Campaigns

```http
GET /v1/campaigns
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `status` | enum | No | - | Filter by status |
| `search` | string | No | - | Search by name |
| `sort_by` | string | No | `created_at` | Sort field |
| `sort_order` | enum | No | `desc` | `asc` or `desc` |
| `limit` | integer | No | 20 | Results per page |
| `cursor` | string | No | - | Pagination cursor |

**Response:**
```json
{
  "success": true,
  "data": {
    "campaigns": [
      {
        "id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
        "name": "Summer Sale 2024",
        "status": "active",
        "budget_total": 10000.00,
        "budget_spent": 3245.75,
        "impressions": 2145670,
        "clicks": 21456,
        "ctr": 0.0100
      }
    ],
    "pagination": {
      "total": 45,
      "next_cursor": "eyJpZCI6ImNtcF8xMjM0In0=",
      "has_more": true
    }
  },
  "meta": {
    "request_id": "req_cmp004",
    "timestamp": "2024-07-15T16:00:00.100Z"
  }
}
```

---

## 4. Reporting APIs

These APIs generate **downloadable reports** for billing, compliance, and analysis.

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  REPORTING OVERVIEW                                                                          │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHY SEPARATE FROM QUERY APIs:                                                              │
│   • Reports can be HUGE (millions of rows)                                                  │
│   • Generation takes minutes, not milliseconds                                              │
│   • Output is file (CSV, Excel) not JSON                                                   │
│   • Need audit trail (who generated what report when)                                      │
│                                                                                              │
│  ASYNC PATTERN:                                                                              │
│   1. POST /reports/billing → returns report_id, status: "processing"                       │
│   2. Background job generates report (Spark/batch)                                         │
│   3. GET /reports/:id → poll for status                                                    │
│   4. When complete: download_url available                                                 │
│   5. File expires after 24 hours                                                           │
│                                                                                              │
│  DATA SOURCE: ClickHouse (historical aggregations) + Raw events (for detailed reports)    │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Generate Billing Report

```http
POST /v1/reports/billing
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Finance team, Billing system (automated cron), Advertiser for invoices    │
│                                                                                              │
│  WHEN CALLED:   End of billing period (monthly), or on-demand                              │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Monthly invoices to advertisers ("You owe $50,000 for July")                           │
│   • Publisher payout reports ("We owe you $35,000 for July")                               │
│   • Tax/compliance documentation                                                            │
│   • Reconciliation with payment systems                                                     │
│                                                                                              │
│  WHY ASYNC:                                                                                  │
│   • Billing report for 1 month = millions of rows                                          │
│   • Takes 2-5 minutes to generate                                                           │
│   • Can't block HTTP request for that long                                                  │
│                                                                                              │
│  DELIVERY OPTIONS:                                                                           │
│   • Email (send CSV to billing@company.com)                                                │
│   • S3 (upload to customer's bucket)                                                       │
│   • Download URL (generate link)                                                           │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Request:**
```json
{
  "report_type": "billing_summary",
  "start_date": "2024-07-01",
  "end_date": "2024-07-31",
  "group_by": ["campaign", "day"],
  "format": "csv",
  "delivery": {
    "method": "email",
    "email": "billing@techcorp.com"
  }
}
```

**Response (202 Accepted):**
```json
{
  "success": true,
  "data": {
    "report_id": "rpt_billing_2024_07_abc123",
    "status": "processing",
    "estimated_completion": "2024-07-15T16:05:00Z",
    "callback_url": "/v1/reports/rpt_billing_2024_07_abc123"
  },
  "meta": {
    "request_id": "req_rpt001",
    "timestamp": "2024-07-15T16:00:00.100Z"
  }
}
```

---

### 4.2 Get Report Status

```http
GET /v1/reports/{report_id}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "report_id": "rpt_billing_2024_07_abc123",
    "status": "completed",
    "created_at": "2024-07-15T16:00:00Z",
    "completed_at": "2024-07-15T16:03:45Z",
    "download_url": "https://reports.adclick.io/downloads/rpt_billing_2024_07_abc123.csv",
    "download_expires_at": "2024-07-16T16:03:45Z",
    "metadata": {
      "rows": 1250,
      "file_size_bytes": 245678
    }
  },
  "meta": {
    "request_id": "req_rpt002",
    "timestamp": "2024-07-15T16:10:00.100Z"
  }
}
```

---

### 4.3 Get Fraud Report

```http
GET /v1/reports/fraud
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Fraud/Trust & Safety team, Advertiser (transparency)                       │
│                                                                                              │
│  WHEN CALLED:                                                                                │
│   • Daily by fraud team to monitor patterns                                                 │
│   • When advertiser questions click quality                                                 │
│   • After suspicious activity detected                                                      │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Fraud dashboard ("22% of clicks blocked today")                                        │
│   • Money saved metrics ("$17K saved by blocking fraud")                                   │
│   • Fraud type breakdown (bots vs click farms vs duplicates)                               │
│   • IP/Publisher blocklist updates                                                          │
│   • Advertiser trust ("We blocked X fraudulent clicks for you")                            │
│                                                                                              │
│  WHY IMPORTANT:                                                                              │
│   • Advertisers need proof their money isn't wasted on fraud                               │
│   • Regulatory compliance (show fraud prevention efforts)                                  │
│   • Identify and block bad publishers                                                       │
│                                                                                              │
│  DATA SOURCE: ClickHouse (fraud-flagged events), ML model outputs                         │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `start_time` | ISO8601 | Yes | - | Start time |
| `end_time` | ISO8601 | Yes | - | End time |
| `campaign_id` | UUID | No | - | Filter by campaign |
| `min_fraud_score` | float | No | 0.5 | Minimum fraud score |

**Response:**
```json
{
  "success": true,
  "data": {
    "summary": {
      "total_clicks": 1523456,
      "fraud_clicks": 34521,
      "fraud_rate": 0.0227,
      "cost_saved": 17260.50
    },
    "fraud_by_type": [
      {
        "type": "bot_detected",
        "count": 15234,
        "percentage": 0.441
      },
      {
        "type": "duplicate_click",
        "count": 8923,
        "percentage": 0.259
      },
      {
        "type": "suspicious_ip",
        "count": 6234,
        "percentage": 0.181
      },
      {
        "type": "click_farm",
        "count": 4130,
        "percentage": 0.120
      }
    ],
    "top_fraud_sources": [
      {
        "ip_range": "192.0.2.0/24",
        "country": "XX",
        "fraud_clicks": 2341,
        "fraud_score_avg": 0.92
      }
    ]
  },
  "meta": {
    "request_id": "req_fraud001",
    "timestamp": "2024-07-15T16:00:00.100Z"
  }
}
```

---

## 5. Health & Admin APIs

These APIs are for **internal operations** - monitoring, debugging, and system health.

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ADMIN APIs OVERVIEW                                                                         │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO USES:                                                                                   │
│   • Load balancers (health checks to route traffic)                                        │
│   • Kubernetes (liveness/readiness probes)                                                 │
│   • Prometheus (scrape metrics)                                                            │
│   • Grafana dashboards (visualize system health)                                           │
│   • On-call engineers (debugging issues)                                                   │
│                                                                                              │
│  NOT EXPOSED TO:                                                                             │
│   • External advertisers/publishers                                                         │
│   • Public internet (internal network only)                                                │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 5.1 Health Check

```http
GET /health
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Load balancer, Kubernetes, Monitoring systems                              │
│                                                                                              │
│  WHEN CALLED:   Every 5-10 seconds (continuous health probing)                             │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Load balancer routing (don't send traffic to unhealthy instances)                      │
│   • Kubernetes pod restarts (restart if unhealthy)                                         │
│   • Alerting (page on-call if components fail)                                             │
│   • Status page (api.adclick.io/status)                                                    │
│                                                                                              │
│  CHECKS PERFORMED:                                                                           │
│   • Can connect to Kafka? ✓                                                                 │
│   • Can connect to Redis? ✓                                                                 │
│   • Can connect to ClickHouse? ✓                                                            │
│   • Can connect to PostgreSQL? ✓                                                            │
│   • Is disk space OK? ✓                                                                     │
│                                                                                              │
│  MUST BE:                                                                                    │
│   • Fast (<10ms) - called constantly                                                        │
│   • No auth required (load balancer can't authenticate)                                    │
│   • Return 200 if healthy, 503 if not                                                       │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Response:**
```json
{
  "status": "healthy",
  "version": "1.4.2",
  "components": {
    "api": "healthy",
    "kafka": "healthy",
    "clickhouse": "healthy",
    "redis": "healthy",
    "postgres": "healthy"
  },
  "timestamp": "2024-07-15T16:00:00.100Z"
}
```

---

### 5.2 Get System Metrics

```http
GET /v1/admin/metrics
```

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│  ENDPOINT DETAILS                                                                            │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                              │
│  WHO CALLS:     Prometheus (scraping), Internal ops dashboard, On-call engineers          │
│                                                                                              │
│  WHEN CALLED:   Every 15-60 seconds (metrics scraping interval)                            │
│                                                                                              │
│  WHAT IT POWERS:                                                                             │
│   • Grafana dashboards for operations team                                                 │
│   • Capacity planning ("Are we running out of disk?")                                      │
│   • Performance monitoring ("Is Kafka lag increasing?")                                    │
│   • Alerting rules ("Alert if clicks/sec drops below 10K")                                 │
│   • SLA tracking ("What's our P99 latency?")                                               │
│                                                                                              │
│  METRICS EXPOSED:                                                                            │
│   • Ingestion: clicks/sec, impressions/sec, Kafka lag                                      │
│   • Query: QPS, latency percentiles, cache hit rate                                        │
│   • Storage: disk usage, memory usage, connection counts                                   │
│   • Business: fraud rate, conversion rate, revenue/hour                                    │
│                                                                                              │
│  FORMAT: JSON (can also expose Prometheus /metrics endpoint in text format)               │
│                                                                                              │
│  ACCESS: Internal only (not exposed to public internet)                                    │
│                                                                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

**Response:**
```json
{
  "success": true,
  "data": {
    "ingestion": {
      "clicks_per_second": 48523,
      "impressions_per_second": 4852300,
      "kafka_lag": 1234,
      "processing_latency_p99_ms": 45
    },
    "query": {
      "qps": 2345,
      "latency_p50_ms": 12,
      "latency_p99_ms": 89,
      "cache_hit_rate": 0.85
    },
    "storage": {
      "clickhouse_disk_used_tb": 45.6,
      "redis_memory_used_gb": 128.5,
      "kafka_disk_used_tb": 12.3
    }
  },
  "meta": {
    "request_id": "req_admin001",
    "timestamp": "2024-07-15T16:00:00.100Z"
  }
}
```

---

## API Rate Limits

| Tier | Tracking APIs | Query APIs | Management APIs |
|------|---------------|------------|-----------------|
| Free | 1,000/min | 100/min | 10/min |
| Basic | 10,000/min | 1,000/min | 100/min |
| Pro | 100,000/min | 10,000/min | 1,000/min |
| Enterprise | Unlimited | 100,000/min | 10,000/min |

**Rate Limit Headers:**
```http
X-RateLimit-Limit: 10000
X-RateLimit-Remaining: 9876
X-RateLimit-Reset: 1721054460
```

---

## API Endpoints Summary

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                          API ENDPOINTS COMPLETE MAP                                                  │
├─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                                      │
│  TRACKING (track.adclick.io) - Core Revenue APIs                                                                    │
│  ─────────────────────────────────────────────────                                                                  │
│  ├── GET  /track/click           │ User clicks ad        │ Browser     │ 50K/sec  │ Redirect + track              │
│  ├── GET  /track/impression      │ Ad displayed          │ Browser     │ 5M/sec   │ 1x1 pixel                     │
│  └── POST /v1/clicks             │ Mobile app click      │ App Server  │ 5K/sec   │ S2S tracking                  │
│                                                                                                                      │
│  CONVERSIONS - Attribution                                                                                          │
│  ─────────────────────────────                                                                                      │
│  └── POST /v1/conversions        │ Purchase/signup       │ Advertiser  │ 1K/sec   │ Close the loop                │
│                                                                                                                      │
│  AGGREGATIONS - Dashboard Queries                                                                                   │
│  ─────────────────────────────────                                                                                  │
│  ├── GET  /v1/aggregations/clicks│ Performance data      │ Dashboard   │ 5K/sec   │ Charts, tables                │
│  ├── GET  /v1/metrics/realtime   │ Live metrics          │ Dashboard   │ 10K/sec  │ Live counters                 │
│  └── GET  /v1/analytics/top      │ Leaderboards          │ Dashboard   │ 1K/sec   │ Top performers                │
│                                                                                                                      │
│  CAMPAIGNS - Advertiser Management                                                                                  │
│  ──────────────────────────────────                                                                                 │
│  ├── POST   /v1/campaigns        │ Create campaign       │ Advertiser  │ 10/sec   │ Start advertising             │
│  ├── GET    /v1/campaigns        │ List campaigns        │ Advertiser  │ 50/sec   │ Dashboard list                │
│  ├── GET    /v1/campaigns/:id    │ Campaign details      │ Advertiser  │ 100/sec  │ View performance              │
│  ├── PATCH  /v1/campaigns/:id    │ Update settings       │ Advertiser  │ 20/sec   │ Adjust budget/bids            │
│  └── DELETE /v1/campaigns/:id    │ Remove campaign       │ Advertiser  │ 1/sec    │ Cleanup                       │
│                                                                                                                      │
│  REPORTS - Billing & Compliance                                                                                     │
│  ───────────────────────────────                                                                                    │
│  ├── POST /v1/reports/billing    │ Generate invoice      │ Finance     │ 10/min   │ Monthly billing               │
│  ├── GET  /v1/reports/:id        │ Check status          │ Finance     │ 100/min  │ Poll for completion           │
│  └── GET  /v1/reports/fraud      │ Fraud analysis        │ Trust/Safety│ 100/min  │ Fraud monitoring              │
│                                                                                                                      │
│  ADMIN - Internal Operations                                                                                        │
│  ────────────────────────────                                                                                       │
│  ├── GET  /health                │ System health         │ K8s/LB      │ 1K/sec   │ Routing decisions             │
│  └── GET  /v1/admin/metrics      │ Performance metrics   │ Prometheus  │ 10/sec   │ Monitoring/Alerting           │
│                                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Traffic Distribution

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              TRAFFIC BY ENDPOINT CATEGORY                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────┘

    Impressions (5M/sec)   ████████████████████████████████████████████████████████  96%
    Clicks (50K/sec)       █                                                          1%
    Queries (20K/sec)      ░                                                          0.4%
    Conversions (1K/sec)   ░                                                          0.02%
    Management (100/sec)   ░                                                          0.002%
    
    
    Key Insight:
    ────────────
    • 97% of traffic is tracking (impressions + clicks)
    • These must be FAST (<20ms) and DURABLE (no data loss)
    • Query/management traffic is small but user-facing (must be responsive)
```

---

## What's Next

The next document covers the **Basic HLD (V1 - Naive Approach)** where we:
- Design the initial simple architecture
- Identify all the problems with the naive approach
- Set up the narrative for why we need deep dives

[Next: Basic HLD →](./03-basic-hld.md)

---

[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)

