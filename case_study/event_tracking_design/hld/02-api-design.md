# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API DOMAINS                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   📥 INGESTION  │    │   📊 QUERY      │    │   ⚙️ MANAGEMENT │         │
│  │                 │    │                 │    │                 │         │
│  │ • Batch Events  │    │ • Metrics Query │    │ • Get SDK Config│         │
│  │ • Single Event  │    │ • Hourly Counts │    │ • Health Check  │         │
│  │                 │    │ • Time Series   │    │ • Flush Status  │         │
│  │                 │    │ • Funnel Query  │    │                 │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Ingestion APIs

### POST /api/v1/events/batch — Batch Event Ingestion

```
┌─────────────────────────────────────────────────────────────────┐
│  POST /api/v1/events/batch                                       │
│  Auth: API Key (X-API-Key header)                                │
│  Content-Type: application/json                                  │
│  Content-Encoding: gzip (optional, recommended for mobile)       │
└─────────────────────────────────────────────────────────────────┘
```

**Request:**

```json
{
  "batch_id": "batch_abc123",
  "sent_at": 1718913900000,
  "events": [
    {
      "event_id": "evt_a1b2c3d4",
      "event_type": "click",
      "device_id": "dev_ios_x1y2z3",
      "user_id": "usr_john123",
      "timestamp": 1718913890000,
      "session_id": "sess_abc123",
      "properties": {
        "button_id": "checkout_btn",
        "page": "/product/shoes"
      },
      "context": {
        "os": "iOS",
        "app_version": "3.2.1"
      }
    },
    {
      "event_id": "evt_e5f6g7h8",
      "event_type": "page_view",
      "device_id": "dev_ios_x1y2z3",
      "user_id": "usr_john123",
      "timestamp": 1718913895000,
      "session_id": "sess_abc123",
      "properties": {
        "page": "/checkout",
        "referrer": "/product/shoes"
      },
      "context": {
        "os": "iOS",
        "app_version": "3.2.1"
      }
    }
  ]
}
```

**Response (202 Accepted):**

```json
{
  "success": true,
  "data": {
    "batch_id": "batch_abc123",
    "events_accepted": 2,
    "events_rejected": 0
  }
}
```

**Response (207 Partial):**

```json
{
  "success": true,
  "data": {
    "batch_id": "batch_abc123",
    "events_accepted": 1,
    "events_rejected": 1,
    "errors": [
      {
        "event_id": "evt_e5f6g7h8",
        "error": "INVALID_TIMESTAMP",
        "message": "Timestamp is more than 7 days in the past"
      }
    ]
  }
}
```

### POST /api/v1/events — Single Event (convenience)

```json
{
  "event_id": "evt_a1b2c3d4",
  "event_type": "click",
  "device_id": "dev_ios_x1y2z3",
  "timestamp": 1718913890000,
  "properties": { "button_id": "checkout_btn" }
}
```

### Error Codes

| HTTP Status | Code | Description |
|-------------|------|-------------|
| 202 | ACCEPTED | Events accepted for processing |
| 207 | PARTIAL | Some events rejected |
| 400 | INVALID_REQUEST | Malformed request body |
| 401 | UNAUTHORIZED | Invalid API key |
| 413 | PAYLOAD_TOO_LARGE | Batch exceeds 1 MB or 500 events |
| 429 | RATE_LIMITED | Too many requests |
| 503 | SERVICE_UNAVAILABLE | System overloaded (client should retry) |

---

## 3. Query APIs

### GET /api/v1/metrics/timeseries — Time Series Query

```
GET /api/v1/metrics/timeseries?event_type=click&granularity=hour&from=2024-06-19T16:00:00Z&to=2024-06-20T16:00:00Z
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "event_type": "click",
    "granularity": "hour",
    "from": "2024-06-19T16:00:00Z",
    "to": "2024-06-20T16:00:00Z",
    "buckets": [
      { "timestamp": "2024-06-19T16:00:00Z", "count": 45230, "unique_users": 12450 },
      { "timestamp": "2024-06-19T17:00:00Z", "count": 52100, "unique_users": 14200 },
      { "timestamp": "2024-06-19T18:00:00Z", "count": 61500, "unique_users": 16800 },
      { "timestamp": "2024-06-19T19:00:00Z", "count": 58900, "unique_users": 15900 }
    ],
    "total_count": 1245678,
    "total_unique_users": 342100
  }
}
```

### GET /api/v1/metrics/count — Simple Count Query

```
GET /api/v1/metrics/count?event_type=click&from=2024-06-20T00:00:00Z&to=2024-06-20T16:00:00Z&filter=properties.button_id:checkout_btn
```

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "count": 234567,
    "unique_users": 89012,
    "period": {
      "from": "2024-06-20T00:00:00Z",
      "to": "2024-06-20T16:00:00Z"
    }
  }
}
```

### GET /api/v1/metrics/breakdown — Breakdown by Property

```
GET /api/v1/metrics/breakdown?event_type=click&group_by=properties.page&granularity=hour&from=2024-06-20T00:00:00Z&to=2024-06-20T16:00:00Z&limit=10
```

**Response:**

```json
{
  "success": true,
  "data": {
    "groups": [
      {
        "key": "/product/shoes",
        "total_count": 45230,
        "buckets": [
          { "timestamp": "2024-06-20T14:00:00Z", "count": 3200 },
          { "timestamp": "2024-06-20T15:00:00Z", "count": 2800 }
        ]
      },
      {
        "key": "/checkout",
        "total_count": 32100,
        "buckets": [
          { "timestamp": "2024-06-20T14:00:00Z", "count": 2100 },
          { "timestamp": "2024-06-20T15:00:00Z", "count": 1900 }
        ]
      }
    ]
  }
}
```

---

## 4. Rate Limiting

| API Category | Rate Limit | Window | Notes |
|-------------|------------|--------|-------|
| Event ingestion (batch) | 1,000 req | 1 second | Per API key |
| Event ingestion (single) | 100 req | 1 second | Per API key |
| Metric queries | 100 req | 1 minute | Per API key |
| Historical queries | 10 req | 1 minute | Expensive queries |

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
