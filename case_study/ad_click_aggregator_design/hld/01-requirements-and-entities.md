# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description | Priority |
|----|-------------|-------------|----------|
| FR-01 | **Click Tracking** | Capture every ad click with timestamp, user info, ad metadata, and context | P0 |
| FR-02 | **Impression Tracking** | Track ad impressions (views) for CTR calculation | P0 |
| FR-03 | **Real-time Aggregation** | Aggregate clicks by campaign, advertiser, publisher, geo, time windows | P0 |
| FR-04 | **Fraud Detection** | Identify and filter fraudulent clicks (bots, click farms, duplicates) | P0 |
| FR-05 | **Deduplication** | Prevent counting duplicate clicks from same user/session | P0 |
| FR-06 | **Query Analytics** | Query aggregated data with filters (time range, dimensions) | P1 |
| FR-07 | **Billing Reports** | Generate accurate billing data for advertisers | P0 |
| FR-08 | **Publisher Payouts** | Calculate publisher revenue share | P1 |
| FR-09 | **Attribution Tracking** | Track conversion attribution (last-click, multi-touch) | P1 |
| FR-10 | **Real-time Dashboard** | Show live metrics to advertisers/publishers | P1 |
| FR-11 | **Historical Analysis** | Support queries over 90 days of historical data | P2 |
| FR-12 | **Campaign Management** | Create/update campaigns with targeting rules | P1 |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Throughput** | 50,000+ clicks/sec (peak: 150K/sec) | Handle traffic spikes during major events |
| **Latency (Ingestion)** | < 50ms P99 | Click tracking must not block user experience |
| **Latency (Query)** | < 100ms P99 for real-time queries | Dashboard responsiveness |
| **Availability** | 99.99% (52 min downtime/year) | Every missed click = lost revenue |
| **Data Accuracy** | 99.999% (no lost clicks) | Billing accuracy is legally required |
| **Exactly-once Processing** | Guaranteed | Prevent double-charging advertisers |
| **Fraud Detection Rate** | > 95% of fraudulent clicks | Protect advertiser spend |
| **False Positive Rate** | < 0.1% | Don't reject legitimate clicks |
| **Data Freshness** | < 1 minute for aggregations | Near real-time dashboards |
| **Horizontal Scalability** | Linear scale to 10x current load | Handle business growth |
| **Durability** | Zero data loss | Audit and compliance requirements |
| **Geographic Distribution** | Global edge presence | Minimize latency for worldwide users |

---

## 3. Scale Estimation

### Traffic Estimation

```
Daily Active Users (DAU): 500M users
Average Ad Impressions per User: 200/day
Total Daily Impressions: 500M × 200 = 100B impressions/day

Average CTR (Click-Through Rate): 1%
Total Daily Clicks: 100B × 0.01 = 1B clicks/day

Peak Traffic Multiplier: 3x average
Average Clicks/Second: 1B / 86,400 ≈ 11,574 clicks/sec
Peak Clicks/Second: 11,574 × 3 ≈ 35,000 clicks/sec
Design Target: 50,000 clicks/sec (with headroom)
```

### Storage Estimation

```
Click Event Size:
┌─────────────────────────────────────┐
│ Field            │ Size (bytes)    │
├─────────────────────────────────────┤
│ click_id (UUID)  │ 16              │
│ timestamp        │ 8               │
│ user_id          │ 16              │
│ ad_id            │ 16              │
│ campaign_id      │ 16              │
│ publisher_id     │ 16              │
│ ip_address       │ 16              │
│ user_agent       │ 200             │
│ geo_data         │ 50              │
│ device_info      │ 100             │
│ referrer         │ 200             │
│ session_id       │ 16              │
│ metadata (JSON)  │ 200             │
├─────────────────────────────────────┤
│ TOTAL            │ ~870 bytes      │
│ With overhead    │ ~1 KB           │
└─────────────────────────────────────┘

Daily Raw Storage: 1B clicks × 1 KB = 1 TB/day
Monthly Raw Storage: 30 TB/month
Yearly Raw Storage: 365 TB/year

With Compression (10:1): 36.5 TB/year compressed
With Replication (3x): 110 TB/year total
```

### Aggregation Storage

```
Pre-computed Aggregations:
- Per minute: 1440 × 100K campaigns × 50 bytes = 7.2 GB/day
- Per hour: 24 × 100K campaigns × 50 bytes = 120 MB/day
- Per day: 100K campaigns × 50 bytes = 5 MB/day

Dimensions (for drill-down):
- Campaigns: 100K
- Publishers: 500K
- Geo (countries): 200
- Devices: 10 types
- Time granularity: minute/hour/day

Total dimension combinations: ~10M aggregation keys
Storage per key per day: ~500 bytes
Daily aggregation storage: 5 GB/day
Monthly: 150 GB
```

---

## 4. Core Entities

### 4.1 Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ENTITY RELATIONSHIP DIAGRAM                                 │
└─────────────────────────────────────────────────────────────────────────────────────────┘

     ┌──────────────┐          ┌──────────────┐          ┌──────────────┐
     │  ADVERTISER  │          │   CAMPAIGN   │          │      AD      │
     │              │ 1      N │              │ 1      N │              │
     │  id          │─────────▶│  id          │─────────▶│  id          │
     │  name        │          │  name        │          │  type        │
     │  balance     │          │  budget      │          │  creative_url│
     │  status      │          │  bid_amount  │          │  status      │
     └──────────────┘          │  targeting   │          └───────┬──────┘
                               │  start_date  │                  │
                               │  end_date    │                  │
                               └──────────────┘                  │
                                                                 │ 1
     ┌──────────────┐                                            │
     │  PUBLISHER   │                                            │
     │              │                                            │
     │  id          │                ┌───────────────────────────┘
     │  name        │                │
     │  domain      │                │
     │  revenue_share│               ▼ N
     └───────┬──────┘          ┌──────────────┐
             │ 1               │  IMPRESSION  │
             │                 │              │
             │                 │  id          │
             │                 │  ad_id       │
             │                 │  timestamp   │
             └─────────────────│  user_id     │
                          N    │  publisher_id│
                               │  context     │
                               └───────┬──────┘
                                       │ 1
                                       │
                                       ▼ 0..1
                               ┌──────────────┐
                               │    CLICK     │
                               │              │
                               │  id          │
                               │  impression_id│
                               │  timestamp   │
                               │  ip_address  │
                               │  user_agent  │
                               │  geo_data    │
                               │  device_info │
                               │  is_valid    │
                               │  fraud_score │
                               └───────┬──────┘
                                       │ 1
                                       │
                                       ▼ 0..1
                               ┌──────────────┐
                               │  CONVERSION  │
                               │              │
                               │  id          │
                               │  click_id    │
                               │  type        │
                               │  value       │
                               │  timestamp   │
                               └──────────────┘


┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              AGGREGATION ENTITIES                                        │
└─────────────────────────────────────────────────────────────────────────────────────────┘

     ┌────────────────────────────────────────────────────────────────────┐
     │                      CLICK_AGGREGATION                             │
     │                                                                    │
     │  ┌────────────────────────────┐    ┌────────────────────────────┐ │
     │  │   DIMENSIONS               │    │   METRICS                  │ │
     │  ├────────────────────────────┤    ├────────────────────────────┤ │
     │  │  time_bucket (minute/hour) │    │  impression_count          │ │
     │  │  campaign_id               │    │  click_count               │ │
     │  │  ad_id                     │    │  valid_click_count         │ │
     │  │  publisher_id              │    │  fraud_click_count         │ │
     │  │  country                   │    │  total_cost                │ │
     │  │  device_type               │    │  ctr (click-through-rate)  │ │
     │  │  platform                  │    │  unique_users              │ │
     │  └────────────────────────────┘    │  conversion_count          │ │
     │                                    │  conversion_value          │ │
     │                                    └────────────────────────────┘ │
     └────────────────────────────────────────────────────────────────────┘
```

---

### 4.2 Entity Schemas

#### Advertiser

```json
{
  "entity": "Advertiser",
  "description": "Company or individual buying ad space",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique advertiser identifier"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Company/business name"
    },
    "email": {
      "type": "VARCHAR(255)",
      "description": "Primary contact email"
    },
    "balance": {
      "type": "DECIMAL(15,4)",
      "description": "Current account balance in USD"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "paused", "suspended", "pending_verification"],
      "description": "Account status"
    },
    "billing_info": {
      "type": "JSONB",
      "description": "Payment methods and billing address"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Account creation timestamp"
    },
    "updated_at": {
      "type": "TIMESTAMP",
      "description": "Last modification timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "adv_550e8400-e29b-41d4-a716-446655440000",
  "name": "TechCorp Inc.",
  "email": "ads@techcorp.com",
  "balance": 50000.0000,
  "status": "active",
  "billing_info": {
    "payment_method": "credit_card",
    "card_last_four": "4242",
    "billing_address": {
      "street": "123 Tech Street",
      "city": "San Francisco",
      "state": "CA",
      "country": "US",
      "zip": "94105"
    }
  },
  "created_at": "2024-01-15T08:30:00Z",
  "updated_at": "2024-06-20T14:22:00Z"
}
```

---

#### Campaign

```json
{
  "entity": "Campaign",
  "description": "Advertising campaign with budget and targeting",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique campaign identifier"
    },
    "advertiser_id": {
      "type": "UUID",
      "description": "FK to Advertiser"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Campaign name"
    },
    "status": {
      "type": "ENUM",
      "values": ["draft", "active", "paused", "completed", "archived"],
      "description": "Campaign status"
    },
    "budget_total": {
      "type": "DECIMAL(15,4)",
      "description": "Total campaign budget in USD"
    },
    "budget_daily": {
      "type": "DECIMAL(15,4)",
      "description": "Daily spending limit"
    },
    "budget_spent": {
      "type": "DECIMAL(15,4)",
      "description": "Amount spent so far"
    },
    "bid_type": {
      "type": "ENUM",
      "values": ["CPC", "CPM", "CPA"],
      "description": "Cost-per-click, Cost-per-mille, Cost-per-action"
    },
    "bid_amount": {
      "type": "DECIMAL(10,4)",
      "description": "Bid amount in USD"
    },
    "targeting": {
      "type": "JSONB",
      "description": "Targeting criteria"
    },
    "start_date": {
      "type": "DATE",
      "description": "Campaign start date"
    },
    "end_date": {
      "type": "DATE",
      "description": "Campaign end date"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "advertiser_id": "adv_550e8400-e29b-41d4-a716-446655440000",
  "name": "Summer Sale 2024",
  "status": "active",
  "budget_total": 10000.0000,
  "budget_daily": 500.0000,
  "budget_spent": 3245.7500,
  "bid_type": "CPC",
  "bid_amount": 0.5000,
  "targeting": {
    "geo": {
      "countries": ["US", "CA", "UK"],
      "exclude_regions": ["CA-QC"]
    },
    "demographics": {
      "age_range": {"min": 25, "max": 54},
      "gender": ["male", "female"]
    },
    "interests": ["technology", "gadgets", "electronics"],
    "devices": ["mobile", "desktop"],
    "platforms": ["ios", "android", "web"],
    "schedule": {
      "days": ["monday", "tuesday", "wednesday", "thursday", "friday"],
      "hours": {"start": 9, "end": 21}
    }
  },
  "start_date": "2024-06-01",
  "end_date": "2024-08-31",
  "created_at": "2024-05-15T10:00:00Z"
}
```

---

#### Ad

```json
{
  "entity": "Ad",
  "description": "Individual advertisement creative",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique ad identifier"
    },
    "campaign_id": {
      "type": "UUID",
      "description": "FK to Campaign"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Ad name for internal reference"
    },
    "type": {
      "type": "ENUM",
      "values": ["banner", "video", "native", "interstitial", "rewarded"],
      "description": "Ad format type"
    },
    "creative_url": {
      "type": "VARCHAR(2048)",
      "description": "URL to ad creative asset"
    },
    "landing_url": {
      "type": "VARCHAR(2048)",
      "description": "Click destination URL"
    },
    "dimensions": {
      "type": "JSONB",
      "description": "Ad dimensions (width, height)"
    },
    "status": {
      "type": "ENUM",
      "values": ["pending_review", "approved", "rejected", "paused"],
      "description": "Ad approval status"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "ad_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "name": "Summer Sale Banner - 300x250",
  "type": "banner",
  "creative_url": "https://cdn.adnetwork.com/creatives/ad_8a3c1f2e.jpg",
  "landing_url": "https://techcorp.com/summer-sale?utm_source=ads",
  "dimensions": {
    "width": 300,
    "height": 250,
    "format": "image/jpeg"
  },
  "status": "approved",
  "created_at": "2024-05-20T11:30:00Z"
}
```

---

#### Publisher

```json
{
  "entity": "Publisher",
  "description": "Website/app owner displaying ads",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique publisher identifier"
    },
    "name": {
      "type": "VARCHAR(255)",
      "description": "Publisher name"
    },
    "domain": {
      "type": "VARCHAR(255)",
      "description": "Primary domain"
    },
    "type": {
      "type": "ENUM",
      "values": ["website", "mobile_app", "ctv"],
      "description": "Publisher platform type"
    },
    "revenue_share": {
      "type": "DECIMAL(5,4)",
      "description": "Publisher's revenue share (0.00 to 1.00)"
    },
    "status": {
      "type": "ENUM",
      "values": ["active", "paused", "suspended", "pending_verification"],
      "description": "Publisher status"
    },
    "categories": {
      "type": "VARCHAR[]",
      "description": "Content categories"
    },
    "monthly_impressions": {
      "type": "BIGINT",
      "description": "Average monthly impressions"
    },
    "created_at": {
      "type": "TIMESTAMP",
      "description": "Account creation timestamp"
    }
  }
}
```

**Example:**
```json
{
  "id": "pub_9f8e7d6c-5b4a-3c2d-1e0f-a9b8c7d6e5f4",
  "name": "TechNews Daily",
  "domain": "technewsdaily.com",
  "type": "website",
  "revenue_share": 0.7000,
  "status": "active",
  "categories": ["technology", "news", "gadgets"],
  "monthly_impressions": 50000000,
  "created_at": "2023-03-10T09:00:00Z"
}
```

---

#### Click Event (Core Entity)

```json
{
  "entity": "ClickEvent",
  "description": "Raw click event with full context",
  "fields": {
    "id": {
      "type": "UUID",
      "description": "Unique click identifier"
    },
    "impression_id": {
      "type": "UUID",
      "description": "FK to Impression that was clicked"
    },
    "ad_id": {
      "type": "UUID",
      "description": "FK to Ad"
    },
    "campaign_id": {
      "type": "UUID",
      "description": "FK to Campaign (denormalized for query efficiency)"
    },
    "advertiser_id": {
      "type": "UUID",
      "description": "FK to Advertiser (denormalized)"
    },
    "publisher_id": {
      "type": "UUID",
      "description": "FK to Publisher"
    },
    "user_id": {
      "type": "VARCHAR(64)",
      "description": "Hashed user identifier"
    },
    "session_id": {
      "type": "VARCHAR(64)",
      "description": "Browser/app session ID"
    },
    "timestamp": {
      "type": "TIMESTAMP",
      "description": "Click timestamp (millisecond precision)"
    },
    "ip_address": {
      "type": "VARCHAR(45)",
      "description": "User IP (IPv4 or IPv6)"
    },
    "user_agent": {
      "type": "VARCHAR(512)",
      "description": "Browser/device user agent"
    },
    "geo": {
      "type": "JSONB",
      "description": "Geographic information"
    },
    "device": {
      "type": "JSONB",
      "description": "Device information"
    },
    "referrer": {
      "type": "VARCHAR(2048)",
      "description": "Referrer URL"
    },
    "cost": {
      "type": "DECIMAL(10,6)",
      "description": "Cost charged for this click"
    },
    "is_valid": {
      "type": "BOOLEAN",
      "description": "Whether click passed fraud detection"
    },
    "fraud_score": {
      "type": "DECIMAL(5,4)",
      "description": "Fraud probability (0.0 to 1.0)"
    },
    "fraud_reasons": {
      "type": "VARCHAR[]",
      "description": "Reasons if flagged as fraud"
    }
  }
}
```

**Example:**
```json
{
  "id": "clk_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "impression_id": "imp_f0e9d8c7-b6a5-4321-fedc-ba0987654321",
  "ad_id": "ad_8a3c1f2e-5d6b-4c7a-9e0f-1a2b3c4d5e6f",
  "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "advertiser_id": "adv_550e8400-e29b-41d4-a716-446655440000",
  "publisher_id": "pub_9f8e7d6c-5b4a-3c2d-1e0f-a9b8c7d6e5f4",
  "user_id": "usr_sha256_a94a8fe5ccb19ba61c4c0873d391e987",
  "session_id": "sess_1234567890abcdef",
  "timestamp": "2024-07-15T14:32:45.123Z",
  "ip_address": "203.0.113.42",
  "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15",
  "geo": {
    "country": "US",
    "region": "CA",
    "city": "San Francisco",
    "zip": "94105",
    "latitude": 37.7749,
    "longitude": -122.4194,
    "timezone": "America/Los_Angeles"
  },
  "device": {
    "type": "mobile",
    "os": "iOS",
    "os_version": "17.0",
    "browser": "Safari",
    "browser_version": "17.0",
    "model": "iPhone 15",
    "manufacturer": "Apple",
    "screen_resolution": "1179x2556"
  },
  "referrer": "https://technewsdaily.com/articles/best-gadgets-2024",
  "cost": 0.4825,
  "is_valid": true,
  "fraud_score": 0.0234,
  "fraud_reasons": []
}
```

---

#### Click Aggregation (Materialized View)

```json
{
  "entity": "ClickAggregation",
  "description": "Pre-computed aggregations for fast queries",
  "fields": {
    "time_bucket": {
      "type": "TIMESTAMP",
      "description": "Start of time window (minute/hour/day)"
    },
    "granularity": {
      "type": "ENUM",
      "values": ["minute", "hour", "day"],
      "description": "Aggregation granularity"
    },
    "campaign_id": {
      "type": "UUID",
      "description": "Campaign dimension"
    },
    "ad_id": {
      "type": "UUID",
      "description": "Ad dimension (nullable for campaign-level)"
    },
    "publisher_id": {
      "type": "UUID",
      "description": "Publisher dimension"
    },
    "country": {
      "type": "VARCHAR(2)",
      "description": "Country code (ISO 3166-1)"
    },
    "device_type": {
      "type": "ENUM",
      "values": ["mobile", "desktop", "tablet", "ctv"],
      "description": "Device type dimension"
    },
    "impression_count": {
      "type": "BIGINT",
      "description": "Number of impressions"
    },
    "click_count": {
      "type": "BIGINT",
      "description": "Total clicks"
    },
    "valid_click_count": {
      "type": "BIGINT",
      "description": "Clicks that passed fraud detection"
    },
    "fraud_click_count": {
      "type": "BIGINT",
      "description": "Clicks flagged as fraud"
    },
    "total_cost": {
      "type": "DECIMAL(15,4)",
      "description": "Total cost in USD"
    },
    "unique_users": {
      "type": "BIGINT",
      "description": "Unique user count (HyperLogLog estimate)"
    },
    "conversion_count": {
      "type": "BIGINT",
      "description": "Number of conversions"
    },
    "conversion_value": {
      "type": "DECIMAL(15,4)",
      "description": "Total conversion value"
    }
  }
}
```

**Example:**
```json
{
  "time_bucket": "2024-07-15T14:00:00Z",
  "granularity": "hour",
  "campaign_id": "cmp_7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "ad_id": null,
  "publisher_id": "pub_9f8e7d6c-5b4a-3c2d-1e0f-a9b8c7d6e5f4",
  "country": "US",
  "device_type": "mobile",
  "impression_count": 125430,
  "click_count": 1523,
  "valid_click_count": 1489,
  "fraud_click_count": 34,
  "total_cost": 743.6500,
  "unique_users": 98234,
  "conversion_count": 47,
  "conversion_value": 2350.0000
}
```

---

## 5. Relationships Summary

| Relationship | Type | Description |
|--------------|------|-------------|
| Advertiser → Campaign | 1:N | An advertiser can have multiple campaigns |
| Campaign → Ad | 1:N | A campaign contains multiple ad creatives |
| Ad → Impression | 1:N | An ad generates many impressions |
| Impression → Click | 1:0..1 | An impression may result in zero or one click |
| Publisher → Impression | 1:N | A publisher serves many impressions |
| Click → Conversion | 1:0..1 | A click may lead to a conversion |
| Click → ClickAggregation | N:1 | Many clicks roll up into aggregations |

---

## 6. Data Flow Overview

### 6.1 User Journey: Impression → Click → Conversion

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         USER JOURNEY (Advertiser Perspective)                            │
└─────────────────────────────────────────────────────────────────────────────────────────┘

STEP 1: IMPRESSION (Ad is DISPLAYED on Publisher's site)
─────────────────────────────────────────────────────────

    Publisher's Website (e.g., CNN.com)
    ┌────────────────────────────────────────────────────────────────────┐
    │                                                                     │
    │   News Article Content...                                          │
    │                                                                     │
    │   ┌──────────────────────────────────┐                             │
    │   │  🏃 NIKE SUMMER SALE!            │ ◀── Ad loaded & displayed   │
    │   │     [Shop Now →]                 │                             │
    │   │                                  │     At this moment:         │
    │   │   <img src="track.adclick.io/    │     • Impression pixel fires│
    │   │    impression?ad_id=X&pub_id=Y"/>│     • Impression counted    │
    │   └──────────────────────────────────┘     • Nike charged (if CPM) │
    │                                                                     │
    └────────────────────────────────────────────────────────────────────┘
                                │
                                │ User sees the ad, gets interested
                                │
                                ▼
STEP 2: CLICK (User clicks on the ad)
──────────────────────────────────────

    User clicks "Shop Now" button
    
    TWO THINGS HAPPEN IN PARALLEL:
    ┌──────────────────────────────────────────────────────────────────────┐
    │                                                                       │
    │   1. REDIRECT (User-facing)              2. TRACK (Background)       │
    │   ─────────────────────────              ────────────────────        │
    │                                                                       │
    │   Browser redirects to:                  API call to:                │
    │   track.adclick.io/click?               POST /v1/clicks              │
    │     ad_id=X&imp_id=Y                    {click event data}           │
    │         │                                     │                      │
    │         ▼                                     ▼                      │
    │   302 Redirect to                       Click Collector              │
    │   nike.com/summer-sale                  pushes to Kafka              │
    │     ?click_id=abc123                          │                      │
    │         │                                     ▼                      │
    │         ▼                               Processing Pipeline          │
    │   User lands on Nike.com                      │                      │
    │                                               ▼                      │
    │                                         Click counted,               │
    │                                         Nike charged $0.50           │
    │                                                                       │
    └──────────────────────────────────────────────────────────────────────┘
                                │
                                │ User browses Nike.com
                                │
                                ▼
STEP 3: CONVERSION (User completes purchase)
────────────────────────────────────────────

    User adds to cart, checks out, pays
    
    ┌──────────────────────────────────────────────────────────────────────┐
    │                                                                       │
    │   Nike.com (Thank you for your purchase!)                            │
    │   ┌─────────────────────────────────────────────────────────────┐   │
    │   │                                                              │   │
    │   │   Order Confirmed! Order #12345                             │   │
    │   │   Total: $99.00                                             │   │
    │   │                                                              │   │
    │   │   <script>                                                   │   │
    │   │     // Nike's conversion tracking code                       │   │
    │   │     fetch('api.adclick.io/v1/conversions', {                │   │
    │   │       method: 'POST',                                        │   │
    │   │       body: JSON.stringify({                                 │   │
    │   │         click_id: 'abc123',  // From URL param               │   │
    │   │         type: 'purchase',                                    │   │
    │   │         value: 99.00,                                        │   │
    │   │         order_id: '12345'                                    │   │
    │   │       })                                                     │   │
    │   │     });                                                      │   │
    │   │   </script>                                                  │   │
    │   │                                                              │   │
    │   └─────────────────────────────────────────────────────────────┘   │
    │                                                                       │
    │   Conversion tracked! Nike knows this $0.50 click → $99 sale        │
    │                                                                       │
    └──────────────────────────────────────────────────────────────────────┘
```

### 6.2 System Architecture Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              SYSTEM DATA FLOW                                            │
└─────────────────────────────────────────────────────────────────────────────────────────┘

                    ┌────────────────────────────────────────────────────────────┐
                    │                   PUBLISHER WEBSITE                         │
                    │                                                             │
                    │   Page loads → Ad displayed → Impression pixel fires       │
                    │                      │                                      │
                    │                      ▼                                      │
                    │              User sees ad, may click                       │
                    │                      │                                      │
                    └──────────────────────┼──────────────────────────────────────┘
                                           │
                    ┌──────────────────────┴──────────────────────┐
                    │                                             │
                    ▼                                             ▼
        ┌───────────────────────┐                    ┌───────────────────────┐
        │   IMPRESSION EVENT    │                    │     CLICK EVENT       │
        │   (1x1 pixel load)    │                    │   (User clicks ad)    │
        └───────────┬───────────┘                    └───────────┬───────────┘
                    │                                            │
                    │                                            │
                    ▼                                            ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              INGESTION LAYER                                             │
│                                                                                          │
│  What happens when user clicks:                                                         │
│  ───────────────────────────────                                                        │
│                                                                                          │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐│
│  │                                                                                     ││
│  │   Browser: GET track.adclick.io/click?ad_id=X&imp_id=Y&sig=Z                       ││
│  │                         │                                                           ││
│  │                         ▼                                                           ││
│  │   ┌─────────────┐    ┌─────────────────┐    ┌─────────────────────────────────────┐││
│  │   │   Global    │    │ Click Collector │    │            PARALLEL                 │││
│  │   │   CDN/LB    │───▶│   (Stateless)   │───▶│                                     │││
│  │   │             │    │                 │    │  1. Generate click_id               │││
│  │   │ Routes to   │    │  - Validate sig │    │  2. Enrich with geo/device         │││
│  │   │ nearest     │    │  - Parse params │    │  3. Push to Kafka (async, ~1ms)    │││
│  │   │ region      │    │  - Rate limit   │    │  4. Return 302 redirect (immediate)│││
│  │   │             │    │                 │    │                                     │││
│  │   │ (~10ms)     │    │  (~5ms)         │    │                                     │││
│  │   └─────────────┘    └─────────────────┘    └─────────────────────────────────────┘││
│  │                                                        │                           ││
│  │                            ┌───────────────────────────┘                           ││
│  │                            │                                                       ││
│  │                            ▼                                                       ││
│  │   ┌─────────────────────────────────────────────────────────────────────────────┐ ││
│  │   │                         KAFKA CLUSTER                                        │ ││
│  │   │                                                                              │ ││
│  │   │   Topic: clicks-raw (64 partitions, 3 replicas)                             │ ││
│  │   │                                                                              │ ││
│  │   │   Why Kafka here?                                                            │ ││
│  │   │   • Decouples ingestion from processing                                      │ ││
│  │   │   • Buffers traffic spikes (can handle 10x surge)                           │ ││
│  │   │   • Durable - no data loss if processing is slow                            │ ││
│  │   │   • Multiple consumers can read independently                                │ ││
│  │   │                                                                              │ ││
│  │   └────────────────────────────────────────────┬────────────────────────────────┘ ││
│  │                                                │                                   ││
│  └────────────────────────────────────────────────┼───────────────────────────────────┘│
│                                                   │                                    │
└───────────────────────────────────────────────────┼────────────────────────────────────┘
                                                    │
                                                    ▼
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              PROCESSING LAYER (Apache Flink)                             │
│                                                                                          │
│  Why Flink and not just write directly to DB?                                           │
│  ─────────────────────────────────────────────                                          │
│                                                                                          │
│  At 50,000 clicks/sec, you CANNOT:                                                      │
│  • Insert 50K rows/sec into a DB (DB will die)                                          │
│  • Run fraud ML model synchronously (too slow)                                          │
│  • Deduplicate by querying DB each time (too slow)                                      │
│                                                                                          │
│  Flink provides:                                                                         │
│  • Stateful stream processing (keeps dedup state in memory)                             │
│  • Exactly-once semantics (no double counting)                                          │
│  • Windowed aggregation (batch writes every minute)                                     │
│  • Async I/O (call ML model without blocking)                                           │
│                                                                                          │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐│
│  │                                                                                     ││
│  │   Kafka ──▶ [Dedup Filter] ──▶ [Fraud Scorer] ──▶ [Aggregator] ──▶ Sinks          ││
│  │              (Flink State)     (Async ML call)   (1-min windows)                   ││
│  │                   │                  │                  │                          ││
│  │                   │                  │                  │                          ││
│  │                   ▼                  ▼                  ▼                          ││
│  │                                                                                     ││
│  │   STAGE 1: DEDUPLICATION                                                           ││
│  │   ─────────────────────                                                            ││
│  │                                                                                     ││
│  │   Purpose: Prevent double-counting                                                 ││
│  │                                                                                     ││
│  │   Scenarios handled:                                                               ││
│  │   • User double-clicks (same impression_id within 30 sec) → DROP                  ││
│  │   • Network retry (same click_id) → DROP                                          ││
│  │   • Same user + same ad in 24h → FLAG (policy violation)                          ││
│  │                                                                                     ││
│  │   How it works:                                                                    ││
│  │   • Flink keeps state (RocksDB) with TTL                                          ││
│  │   • Key: impression_id or click_id                                                 ││
│  │   • If seen before → drop silently                                                 ││
│  │   • If new → mark as seen, pass through                                           ││
│  │                                                                                     ││
│  │   ┌─────────────────────────────────────────────────────────────────────────────┐ ││
│  │   │ KeyedProcessFunction:                                                        │ ││
│  │   │   state = ValueState<Boolean> with TTL=30 seconds                           │ ││
│  │   │   if state.value() == null:                                                 │ ││
│  │   │       state.update(true)                                                    │ ││
│  │   │       emit(click)  # First time seeing this                                 │ ││
│  │   │   else:                                                                      │ ││
│  │   │       # Duplicate! Already seen. Drop it.                                   │ ││
│  │   │       metrics.increment("duplicates_dropped")                               │ ││
│  │   └─────────────────────────────────────────────────────────────────────────────┘ ││
│  │                                                                                     ││
│  │   NOTE: This is NOT idempotency key from client!                                   ││
│  │   Client doesn't send idempotency key for click tracking.                          ││
│  │   We use impression_id as natural dedup key.                                       ││
│  │                                                                                     ││
│  │                                                                                     ││
│  │   STAGE 2: FRAUD DETECTION                                                         ││
│  │   ─────────────────────────                                                        ││
│  │                                                                                     ││
│  │   Purpose: Score each click for fraud probability                                  ││
│  │                                                                                     ││
│  │   • Extract 50+ features (IP velocity, device fingerprint, geo, etc.)             ││
│  │   • Call ML model async (Triton server with GPU)                                  ││
│  │   • Score 0.0 (legit) to 1.0 (fraud)                                              ││
│  │   • Route: score < 0.3 → valid, score > 0.7 → fraud, else → review               ││
│  │                                                                                     ││
│  │                                                                                     ││
│  │   STAGE 3: AGGREGATION                                                             ││
│  │   ─────────────────────                                                            ││
│  │                                                                                     ││
│  │   Purpose: Batch clicks into 1-minute summaries                                   ││
│  │                                                                                     ││
│  │   Instead of writing 50,000 rows/sec:                                             ││
│  │   ┌─────────────────────────────────────────────────────────────────────────────┐ ││
│  │   │                                                                              │ ││
│  │   │   50,000 clicks/sec × 60 sec = 3,000,000 raw events per minute              │ ││
│  │   │                           │                                                  │ ││
│  │   │                           ▼                                                  │ ││
│  │   │   Aggregate by (campaign_id, publisher_id, country, device, minute)         │ ││
│  │   │                           │                                                  │ ││
│  │   │                           ▼                                                  │ ││
│  │   │   ~50,000 aggregation buckets per minute (manageable!)                      │ ││
│  │   │                                                                              │ ││
│  │   └─────────────────────────────────────────────────────────────────────────────┘ ││
│  │                                                                                     ││
│  │   TumblingWindow(1 minute):                                                        ││
│  │     - Count clicks                                                                 ││
│  │     - Sum cost                                                                     ││
│  │     - HyperLogLog for unique users (saves 99.99% memory)                          ││
│  │     - Count conversions                                                            ││
│  │                                                                                     ││
│  └────────────────────────────────────────────────────────────────────────────────────┘│
│                                                                                          │
│                                         │                                                │
│                                         │ Every minute, flush aggregations              │
│                                         │                                                │
│              ┌──────────────────────────┼──────────────────────────┐                    │
│              │                          │                          │                    │
│              ▼                          ▼                          ▼                    │
│  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐             │
│  │   RAW EVENTS        │  │   AGGREGATIONS      │  │   REAL-TIME CACHE   │             │
│  │   (S3/HDFS)         │  │   (ClickHouse)      │  │   (Redis)           │             │
│  │                     │  │                     │  │                     │             │
│  │   Why?              │  │   Why?              │  │   Why?              │             │
│  │   • Audit trail     │  │   • Fast analytics  │  │   • Dashboard       │             │
│  │   • Replay if bug   │  │   • Pre-computed    │  │   • Sub-ms reads    │             │
│  │   • ML training     │  │   • 1000x faster    │  │   • Last 24 hours   │             │
│  │   • Compliance      │  │     than raw query  │  │   • Real-time       │             │
│  │                     │  │                     │  │                     │             │
│  │   NOT LOSING        │  │                     │  │                     │             │
│  │   HISTORY!          │  │                     │  │                     │             │
│  │   Raw events are    │  │                     │  │                     │             │
│  │   preserved here    │  │                     │  │                     │             │
│  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘             │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### 6.3 Why We Store BOTH Raw Events AND Aggregations

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                   WE ARE NOT LOSING HISTORY - WE STORE BOTH!                             │
└─────────────────────────────────────────────────────────────────────────────────────────┘

    Raw Events (S3/HDFS)                      Aggregations (ClickHouse)
    ─────────────────────                     ────────────────────────────
    
    Every single click stored:                Summarized by dimensions:
    
    {click_id: "abc", ts: 14:32:45.123,       {minute: "14:32", campaign: "cmp_123",
     campaign_id: "cmp_123", ...}              country: "US", clicks: 1523, ...}
    
    {click_id: "def", ts: 14:32:45.456,       {minute: "14:32", campaign: "cmp_123",
     campaign_id: "cmp_123", ...}              country: "UK", clicks: 892, ...}
    
    ... 3 million more rows ...               ... 50,000 aggregation rows ...
    
    
    Use Cases:                                Use Cases:
    ──────────                                ──────────
    • Audit: "Show me click abc123"           • Dashboard: "Clicks last hour"
    • Debug: "Why was this click fraud?"      • Reports: "Campaign performance"
    • Replay: "Reprocess yesterday's data"    • Analytics: "Trends over time"
    • ML Training: "Train on raw features"    • Billing: "How much to charge Nike"
    
    
    Storage Strategy:
    ─────────────────
    
    Hot (0-7 days):    S3 Standard          →  Fast access for debugging
    Warm (7-30 days):  S3 Standard-IA       →  Cheaper, still fast
    Cold (30-90 days): S3 Glacier           →  Very cheap, slow retrieval
    Archive (90+ days): S3 Glacier Deep     →  Cheapest, hours to retrieve
```

---

## 7. Key Clarifications Summary

| Concept | Explanation |
|---------|-------------|
| **Advertiser** | Company that PAYS to show ads (Nike, Amazon). Creates campaigns and ads. |
| **Publisher** | Website/app that EARNS money by showing ads (CNN, mobile games). Has traffic. |
| **Impression** | Ad was DISPLAYED to user. Happens FIRST (when page loads). |
| **Click** | User clicked the ad. Happens AFTER impression (if interested). |
| **Conversion** | User completed action (purchase, signup) AFTER clicking. Ultimate goal. |
| **Dedup in Flink** | Uses impression_id/click_id as natural dedup key (NOT client idempotency key). |
| **Raw Events** | ALL clicks stored in S3/HDFS for audit, replay, ML training. NOT lost! |
| **Aggregations** | Pre-computed summaries for fast queries. Stored separately. |

---

## 8. What's Next

The next document covers the **API Design** where we define all endpoints for:
- Click tracking (the 302 redirect pattern)
- Impression tracking (1x1 pixel)
- Aggregation queries
- Campaign management
- Reporting and analytics

[Next: API Design →](./02-api-design.md)

---

[← Back to README](../README.md) | [Next: API Design →](./02-api-design.md)

