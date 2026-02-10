# 📋 Requirements & Entities

[← Back to README](../README.md) | [Next: API Design →](02-api-design.md)

---

## 1. Functional Requirements

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | Crawl Web Pages | Fetch HTML content from web pages starting from seed URLs |
| FR-02 | Extract Links | Parse HTML to discover new URLs (outgoing links) |
| FR-03 | Store Content | Persist raw HTML and extracted text for downstream processing |
| FR-04 | URL Deduplication | Avoid crawling the same URL twice within a crawl cycle |
| FR-05 | Content Dedup | Detect pages with identical/near-identical content (mirrors, syndication) |
| FR-06 | Robots.txt | Respect robots.txt rules and crawl-delay directives |
| FR-07 | Politeness | Limit request rate per domain to avoid overloading servers |
| FR-08 | Re-crawling | Periodically re-crawl pages to detect content changes |
| FR-09 | URL Prioritization | Prioritize important/frequently-changing pages |
| FR-10 | Handle Failures | Gracefully handle HTTP errors, timeouts, and malformed content |
| FR-11 | DNS Resolution | Efficiently resolve domain names |
| FR-12 | Content Type Filtering | Only crawl HTML pages (skip PDFs, images unless configured) |

---

## 2. Non-Functional Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Throughput** | 100M pages/day (~1,200 pages/sec) | Must cover 5B pages within reasonable time |
| **Politeness** | 1-10s delay between requests to same domain | Ethical crawling, avoid IP bans |
| **Scalability** | Horizontal to 1000+ crawler nodes | Must scale linearly with more machines |
| **Fault Tolerance** | No URL lost on node failure | Crashed nodes shouldn't lose crawl state |
| **URL State** | < 1ms lookup for "already seen" | Billions of URLs must be checked fast |
| **Freshness** | Re-crawl important pages every 24-48 hours | Search index must reflect recent content |
| **Storage** | Petabyte-scale content storage | 5B pages × 100 KB = 500 TB minimum |
| **Bandwidth** | ~10 TB/day egress from the internet | Network capacity planning critical |
| **Robots.txt Compliance** | 100% | Legal and ethical requirement |

---

## 3. Scale Estimation

### Crawl Metrics

| Metric | Value | Calculation |
|--------|-------|-------------|
| Total pages to crawl | 5 billion | Target web coverage |
| Pages/day | 100 million | 5B ÷ 50 days cycle |
| Pages/second | ~1,200 | 100M ÷ 86,400 |
| Avg page size | 100 KB | HTML content |
| Links discovered/day | 5 billion | 100M pages × 50 links |
| Unique new URLs/day | ~50 million | 1% of discovered links are new |

### Storage Estimation

| Data Type | Size | Notes |
|-----------|------|-------|
| Raw HTML (5B pages) | 500 TB | 5B × 100 KB |
| URL state (seen/frontier) | ~500 GB | 5B URLs × 100 bytes each |
| Content fingerprints | ~40 GB | 5B × 8 bytes (SimHash) |
| Robots.txt cache | ~5 GB | ~50M domains × 100 bytes |
| DNS cache | ~5 GB | ~50M domains × 100 bytes |
| **Total** | **~501 TB** | Dominated by raw content |

### Bandwidth Estimation

| Direction | Calculation | Bandwidth |
|-----------|-------------|-----------|
| Pages fetched | 1,200 pages/sec × 100 KB | ~120 MB/s = ~1 Gbps |
| With overhead (headers, retries) | 1.5× raw | ~1.5 Gbps |
| Peak (burst) | 3× average | ~4.5 Gbps |

---

## 4. Core Entities

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ENTITY RELATIONSHIP DIAGRAM                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
    │              │ 1     N │              │ 1     1 │              │
    │    Domain    │────────►│     URL      │────────►│  Page Content│
    │              │ hosts   │              │ fetches │              │
    └──────┬───────┘         └──────┬───────┘         └──────────────┘
           │                        │
           │ 1                      │ N
           │     ┌──────────────┐   │
           │  1  │              │   │  N    ┌──────────────┐
           └────►│  Robots.txt  │   └──────►│  Outgoing    │
                 │  Rules       │           │  Link        │
                 └──────────────┘           └──────────────┘
```

### Entity: URL

| Field | Type | Description |
|-------|------|-------------|
| url_hash | BIGINT (PK) | MD5/SHA hash of normalized URL |
| url | VARCHAR(2000) | Full normalized URL |
| domain | VARCHAR(255) | Extracted domain |
| state | ENUM | 'FRONTIER', 'FETCHING', 'FETCHED', 'ERROR' |
| priority | FLOAT | Crawl priority score (0.0-1.0) |
| depth | INT | Hops from seed URL |
| last_fetched_at | TIMESTAMP | Last successful fetch |
| next_fetch_at | TIMESTAMP | Scheduled re-crawl time |
| retry_count | INT | Number of failed attempts |
| http_status | INT | Last HTTP response code |
| content_hash | BIGINT | SimHash of page content |

```json
{
  "url_hash": 8742539182746391,
  "url": "https://example.com/article/2024/ai-breakthrough",
  "domain": "example.com",
  "state": "FETCHED",
  "priority": 0.85,
  "depth": 3,
  "last_fetched_at": "2024-06-20T14:30:00Z",
  "next_fetch_at": "2024-06-21T14:30:00Z",
  "retry_count": 0,
  "http_status": 200,
  "content_hash": 1234567890123456
}
```

### Entity: Domain

| Field | Type | Description |
|-------|------|-------------|
| domain | VARCHAR(255) (PK) | Domain name |
| robots_txt | TEXT | Cached robots.txt content |
| robots_fetched_at | TIMESTAMP | When robots.txt was last fetched |
| crawl_delay_sec | INT | Crawl-delay from robots.txt |
| last_access_at | TIMESTAMP | Last request to this domain |
| avg_response_time_ms | INT | Average response time |
| total_pages_crawled | BIGINT | Total pages fetched from domain |
| ip_address | VARCHAR(45) | Resolved IP address |
| dns_resolved_at | TIMESTAMP | When DNS was last resolved |

```json
{
  "domain": "example.com",
  "robots_txt": "User-agent: *\nDisallow: /private/\nCrawl-delay: 2",
  "robots_fetched_at": "2024-06-20T00:00:00Z",
  "crawl_delay_sec": 2,
  "last_access_at": "2024-06-20T16:45:30Z",
  "avg_response_time_ms": 450,
  "total_pages_crawled": 125000,
  "ip_address": "93.184.216.34",
  "dns_resolved_at": "2024-06-20T12:00:00Z"
}
```

### Entity: PageContent

| Field | Type | Description |
|-------|------|-------------|
| url_hash | BIGINT (PK/FK) | Reference to URL |
| raw_html | BLOB | Compressed raw HTML |
| extracted_text | TEXT | Cleaned text content |
| title | VARCHAR(500) | Page title |
| outgoing_links | TEXT[] | Array of discovered URLs |
| content_hash | BIGINT | SimHash fingerprint |
| fetched_at | TIMESTAMP | When content was fetched |
| content_length | INT | Size in bytes |

### Entity: CrawlTask

| Field | Type | Description |
|-------|------|-------------|
| task_id | UUID (PK) | Unique task identifier |
| url_hash | BIGINT (FK) | URL to crawl |
| assigned_worker | VARCHAR(100) | Worker ID |
| priority | FLOAT | Task priority |
| created_at | TIMESTAMP | When task was queued |
| started_at | TIMESTAMP | When worker picked it up |
| completed_at | TIMESTAMP | When fetch completed |
| status | ENUM | 'QUEUED', 'IN_PROGRESS', 'COMPLETED', 'FAILED' |

---

## 5. Relationships Summary

| Relationship | Type | Description |
|-------------|------|-------------|
| Domain → URL | One-to-Many | A domain hosts many URLs |
| URL → PageContent | One-to-One | Each URL has one latest content snapshot |
| URL → URL | Many-to-Many | Pages link to other pages (web graph) |
| Domain → Robots.txt | One-to-One | Each domain has one robots.txt |
| URL → CrawlTask | One-to-Many | A URL may be crawled multiple times |

---

**Next** → [🔄 API Design](02-api-design.md)
