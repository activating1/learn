# 🔄 API Design

[← Previous: Requirements & Entities](01-requirements-and-entities.md) | [Next: Basic HLD →](03-basic-hld.md)

---

## 1. API Overview

A web crawler is primarily an internal system, so APIs are internal service-to-service interfaces rather than public REST APIs. However, we expose management and monitoring APIs for operators.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         INTERNAL API DOMAINS                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │   🕷️ CRAWL MGT  │    │   📊 MONITORING │    │   🗂️ URL MGMT  │         │
│  │                 │    │                 │    │                 │         │
│  │ • Start Crawl   │    │ • Crawl Stats   │    │ • Add Seed URLs │         │
│  │ • Pause/Resume  │    │ • Worker Health  │    │ • Get URL State │         │
│  │ • Set Priority  │    │ • Domain Stats   │    │ • Blacklist URL │         │
│  │ • Get Status    │    │ • Queue Depth    │    │ • Get Domain    │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│                                                                              │
│  ┌─────────────────┐    ┌─────────────────┐                                │
│  │   📄 CONTENT    │    │   ⚙️ CONFIG     │                                │
│  │                 │    │                 │                                │
│  │ • Get Page      │    │ • Set Crawl Rate│                                │
│  │ • Search Pages  │    │ • Set Domains   │                                │
│  │ • Get Links     │    │ • Robots Rules  │                                │
│  └─────────────────┘    └─────────────────┘                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Crawl Management APIs

### POST /api/v1/crawl/seeds — Add Seed URLs

**Request:**

```json
{
  "urls": [
    "https://www.cnn.com",
    "https://www.bbc.com",
    "https://news.ycombinator.com"
  ],
  "priority": 0.9,
  "max_depth": 5
}
```

**Response (202 Accepted):**

```json
{
  "success": true,
  "data": {
    "urls_added": 3,
    "urls_already_known": 0,
    "urls_blacklisted": 0
  }
}
```

### GET /api/v1/crawl/status — Get Crawl Status

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "total_urls_known": 5283947123,
    "urls_in_frontier": 234567890,
    "urls_fetched": 4821349233,
    "urls_errored": 228030000,
    "pages_per_second": 1247,
    "active_workers": 500,
    "domains_active": 12345678,
    "uptime_hours": 720
  }
}
```

### POST /api/v1/crawl/pause — Pause Crawling

### POST /api/v1/crawl/resume — Resume Crawling

---

## 3. URL Management APIs

### GET /api/v1/urls/{url_hash} — Get URL State

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "url_hash": 8742539182746391,
    "url": "https://example.com/article/2024/ai-breakthrough",
    "domain": "example.com",
    "state": "FETCHED",
    "priority": 0.85,
    "depth": 3,
    "last_fetched_at": "2024-06-20T14:30:00Z",
    "next_fetch_at": "2024-06-21T14:30:00Z",
    "http_status": 200,
    "content_hash": 1234567890123456,
    "retry_count": 0
  }
}
```

### POST /api/v1/urls/blacklist — Blacklist URLs/Domains

**Request:**

```json
{
  "patterns": [
    "*.spam-domain.com/*",
    "https://example.com/private/*"
  ],
  "reason": "Spam content detected"
}
```

### GET /api/v1/domains/{domain} — Get Domain Info

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "domain": "example.com",
    "total_urls_known": 125000,
    "urls_fetched": 98000,
    "urls_in_frontier": 27000,
    "avg_response_time_ms": 450,
    "crawl_delay_sec": 2,
    "last_robots_fetch": "2024-06-20T00:00:00Z",
    "ip_address": "93.184.216.34",
    "pages_per_day": 4320
  }
}
```

---

## 4. Content APIs

### GET /api/v1/content/{url_hash} — Get Page Content

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "url": "https://example.com/article/2024/ai-breakthrough",
    "title": "AI Breakthrough Article Title",
    "extracted_text": "Full text content of the page...",
    "outgoing_links_count": 47,
    "content_length": 45230,
    "fetched_at": "2024-06-20T14:30:00Z",
    "content_hash": 1234567890123456
  }
}
```

---

## 5. Monitoring APIs

### GET /api/v1/stats — Get Crawl Statistics

**Response (200 OK):**

```json
{
  "success": true,
  "data": {
    "throughput": {
      "pages_per_second": 1247,
      "bytes_per_second": 124700000,
      "new_urls_per_second": 62350
    },
    "frontier": {
      "total_queued": 234567890,
      "high_priority": 5678901,
      "medium_priority": 89012345,
      "low_priority": 139876644
    },
    "errors": {
      "timeout_rate": 0.02,
      "http_4xx_rate": 0.05,
      "http_5xx_rate": 0.01,
      "dns_failure_rate": 0.005
    },
    "workers": {
      "total": 500,
      "active": 487,
      "idle": 13,
      "avg_cpu_pct": 65
    },
    "storage": {
      "content_store_tb": 487.3,
      "url_state_gb": 423.1,
      "frontier_gb": 45.2
    }
  }
}
```

### GET /api/v1/workers — Get Worker Health

**Response (200 OK):**

```json
{
  "success": true,
  "data": [
    {
      "worker_id": "crawler-worker-001",
      "status": "ACTIVE",
      "domains_assigned": 25000,
      "pages_fetched_last_hour": 8942,
      "cpu_pct": 62,
      "memory_pct": 71,
      "last_heartbeat": "2024-06-20T16:45:58Z"
    }
  ]
}
```

---

## 6. Internal Worker Protocol (gRPC)

Workers communicate via gRPC for low-latency internal calls:

```protobuf
service CrawlCoordinator {
  // Worker requests batch of URLs to crawl
  rpc GetCrawlBatch(BatchRequest) returns (BatchResponse);

  // Worker reports fetch results
  rpc ReportResults(FetchResults) returns (Acknowledgement);

  // Worker heartbeat
  rpc Heartbeat(HeartbeatRequest) returns (HeartbeatResponse);
}

message BatchRequest {
  string worker_id = 1;
  int32 batch_size = 2;  // typically 100
}

message BatchResponse {
  repeated CrawlTask tasks = 1;
}

message CrawlTask {
  int64 url_hash = 1;
  string url = 2;
  string domain = 3;
  float priority = 4;
}

message FetchResults {
  string worker_id = 1;
  repeated FetchResult results = 2;
}

message FetchResult {
  int64 url_hash = 1;
  int32 http_status = 2;
  bytes content = 3;
  repeated string discovered_urls = 4;
  int64 content_hash = 5;
  int32 fetch_time_ms = 6;
}
```

---

**Next** → [🏗️ Basic HLD](03-basic-hld.md)
