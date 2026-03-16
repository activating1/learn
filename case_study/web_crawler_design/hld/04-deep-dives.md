# 🔍 Deep Dives

[← Previous: Basic HLD](03-basic-hld.md) | [Next: Final HLD →](05-final-hld.md)

---

## Deep Dive 1: URL Frontier & Priority Scheduling

### The Problem

- V1 uses in-memory Python set for dedup → 400 GB for 5B URLs
- FIFO queue → no prioritization of important pages
- Queue lost on process crash → no persistence

### Naive Approach: In-Memory Set + List

```python
seen = set()          # 5B URLs × 80 bytes = 400 GB RAM (impossible!)
queue = list()        # Unbounded growth, no priority
queue.append(url)     # O(1) append but O(n) pop(0) from front
```

### Optimized: Bloom Filter + Disk-Based Priority Queue

```
┌────────────────────────────────────────────────────────────────────────────┐
│                       URL FRONTIER ARCHITECTURE                             │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  New URL Discovered                                                        │
│          │                                                                  │
│          ▼                                                                  │
│  ┌──────────────────┐                                                      │
│  │  URL Normalizer  │  Normalize: lowercase, remove fragments,            │
│  │                  │  sort query params, resolve relative URLs            │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│           ▼                                                                 │
│  ┌──────────────────┐                                                      │
│  │  Bloom Filter    │  Fast probabilistic "seen" check                    │
│  │  (In-Memory)     │  10B capacity, 1% false positive                    │
│  │                  │  Memory: ~1.2 GB                                    │
│  │  If MAYBE_SEEN → │  check RocksDB for confirmation                    │
│  │  If NOT_SEEN ───►│  proceed to priority scorer                        │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│           ▼                                                                 │
│  ┌──────────────────┐                                                      │
│  │  Priority Scorer │                                                      │
│  │                  │                                                      │
│  │  Score = w1 × PageRank estimate                                        │
│  │        + w2 × domain authority                                         │
│  │        + w3 × (1 / depth)        ◄── closer to seed = higher          │
│  │        + w4 × freshness_need                                           │
│  │                                                                        │
│  └────────┬─────────┘                                                      │
│           │                                                                 │
│           ▼                                                                 │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │              FRONT QUEUES (Priority)                   │                  │
│  │                                                        │                  │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐ │                  │
│  │  │ P0:HIGH │  │ P1:MED+ │  │ P2:MED  │  │ P3:LOW  │ │                  │
│  │  │ (seed,  │  │ (auth   │  │(regular)│  │(deep,   │ │                  │
│  │  │  home)  │  │  sites) │  │         │  │  low PR)│ │                  │
│  │  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘ │                  │
│  │       │            │            │            │       │                  │
│  └───────┼────────────┼────────────┼────────────┼───────┘                  │
│          │            │            │            │                           │
│          ▼            ▼            ▼            ▼                           │
│  ┌──────────────────────────────────────────────────────┐                  │
│  │              BACK QUEUES (Per-Domain Politeness)       │                  │
│  │                                                        │                  │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐      │                  │
│  │  │ cnn.com    │  │ bbc.com    │  │example.com │  ... │                  │
│  │  │ [url1,url2]│  │ [url3,url4]│  │ [url5,url6]│      │                  │
│  │  │ delay: 2s  │  │ delay: 1s  │  │ delay: 5s  │      │                  │
│  │  └────────────┘  └────────────┘  └────────────┘      │                  │
│  │                                                        │                  │
│  │  Each back queue enforces politeness delay per domain  │                  │
│  └────────────────────────────────────────────────────────┘                  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Bloom Filter for URL Dedup

```python
import mmh3
from bitarray import bitarray

class BloomFilter:
    """
    Probabilistic set membership test.
    10 billion capacity, 1% false positive rate.
    Memory: ~1.2 GB (vs 400 GB for Python set!)
    """
    def __init__(self, capacity=10_000_000_000, fp_rate=0.01):
        self.size = int(-capacity * math.log(fp_rate) / (math.log(2) ** 2))
        self.num_hashes = int(self.size / capacity * math.log(2))
        self.bits = bitarray(self.size)
        self.bits.setall(0)

    def add(self, url: str):
        for seed in range(self.num_hashes):
            idx = mmh3.hash(url, seed) % self.size
            self.bits[idx] = 1

    def might_contain(self, url: str) -> bool:
        for seed in range(self.num_hashes):
            idx = mmh3.hash(url, seed) % self.size
            if not self.bits[idx]:
                return False
        return True  # Might be false positive
```

### Performance Comparison

| Metric | V1 (In-Memory Set) | Bloom Filter + RocksDB |
|--------|-------------------|----------------------|
| Memory for 5B URLs | ~400 GB (impossible) | ~1.2 GB (Bloom) + disk |
| Lookup time | O(1) avg | O(1) Bloom + O(1) RocksDB |
| False positive rate | 0% | ~1% (acceptable) |
| Crash recovery | All lost | Persistent on disk |
| Priority support | None (FIFO) | Multi-level priority queues |

---

## Deep Dive 2: Politeness & Rate Limiting

### The Problem

- No delay between requests → websites ban our crawler's IP
- No robots.txt checking → crawling disallowed pages
- No crawl-delay respect → overloading small servers

### Optimized: Per-Domain Politeness Controller

```
┌────────────────────────────────────────────────────────────────────────────┐
│                     POLITENESS ARCHITECTURE                                 │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Before fetching URL from domain X:                                        │
│                                                                             │
│  1. Check robots.txt cache                                                 │
│     ┌──────────────────────────────────────────┐                           │
│     │  Robots.txt Cache (Redis)                 │                           │
│     │  Key: robots:{domain}                    │                           │
│     │  TTL: 24 hours                           │                           │
│     │                                           │                           │
│     │  If missing → fetch robots.txt first     │                           │
│     │  Parse: Disallow rules, Crawl-delay      │                           │
│     │  If URL disallowed → skip                │                           │
│     └──────────────────────────────────────────┘                           │
│                                                                             │
│  2. Check domain rate limiter                                              │
│     ┌──────────────────────────────────────────┐                           │
│     │  Rate Limiter (per domain)                │                           │
│     │                                           │                           │
│     │  delay = max(                             │                           │
│     │    robots_crawl_delay,                    │                           │
│     │    default_delay (1s),                    │                           │
│     │    adaptive_delay (based on response time)│                           │
│     │  )                                        │                           │
│     │                                           │                           │
│     │  If time_since_last_request < delay:      │                           │
│     │    → Wait or re-queue                     │                           │
│     └──────────────────────────────────────────┘                           │
│                                                                             │
│  3. Adaptive delay based on server response                                │
│     ┌──────────────────────────────────────────┐                           │
│     │  If response_time > 2s → increase delay  │                           │
│     │  If response_time < 200ms → decrease delay│                          │
│     │  If 429/503 → exponential backoff         │                           │
│     │  If timeout → double delay, retry later   │                           │
│     └──────────────────────────────────────────┘                           │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

```python
class PolitenessController:
    def __init__(self):
        self.domain_state = {}  # domain -> {last_access, delay, robots}

    def can_fetch(self, url: str) -> tuple[bool, float]:
        domain = extract_domain(url)
        state = self.domain_state.get(domain)

        if state is None:
            # First time seeing this domain
            self._fetch_robots_txt(domain)
            state = self.domain_state[domain]

        # Check robots.txt
        if not state['robots'].can_fetch(url):
            return False, 0

        # Check timing
        elapsed = time.time() - state['last_access']
        if elapsed < state['delay']:
            wait_time = state['delay'] - elapsed
            return False, wait_time  # Caller should wait

        return True, 0

    def record_fetch(self, domain: str, response_time_ms: int, status_code: int):
        state = self.domain_state[domain]
        state['last_access'] = time.time()

        # Adaptive delay
        if status_code == 429 or status_code == 503:
            state['delay'] = min(state['delay'] * 2, 60)  # Backoff, max 60s
        elif response_time_ms > 2000:
            state['delay'] = min(state['delay'] * 1.5, 30)
        elif response_time_ms < 200:
            state['delay'] = max(state['delay'] * 0.9, 1)  # Min 1s
```

---

## Deep Dive 3: Distributed Architecture & Coordination

### The Problem

Single machine can crawl ~1 page/sec (sequential) or ~100 pages/sec (async).
We need 1,200 pages/sec → need 12+ machines minimum (with headroom: 500 workers).

### Optimized: Domain-Based Consistent Hashing

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    DISTRIBUTED CRAWL ARCHITECTURE                           │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────┐                      │
│  │            Crawl Coordinator (ZooKeeper)           │                      │
│  │                                                    │                      │
│  │  • Maintains consistent hash ring                 │                      │
│  │  • Assigns domain ranges to workers               │                      │
│  │  • Detects worker failures (heartbeats)           │                      │
│  │  • Reassigns domains on worker failure            │                      │
│  └──────────────────────┬───────────────────────────┘                      │
│                          │                                                  │
│              ┌───────────┼───────────┬───────────┐                         │
│              ▼           ▼           ▼           ▼                         │
│  ┌────────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐               │
│  │  Worker 1      │ │ Worker 2 │ │ Worker 3 │ │ ... W500 │               │
│  │                │ │          │ │          │ │          │               │
│  │  Domains:      │ │ Domains: │ │ Domains: │ │          │               │
│  │  hash 0-199    │ │ hash     │ │ hash     │ │          │               │
│  │                │ │ 200-399  │ │ 400-599  │ │          │               │
│  │  Components:   │ │          │ │          │ │          │               │
│  │  ┌───────────┐ │ │          │ │          │ │          │               │
│  │  │Local      │ │ │          │ │          │ │          │               │
│  │  │Frontier   │ │ │          │ │          │ │          │               │
│  │  │(RocksDB)  │ │ │          │ │          │ │          │               │
│  │  ├───────────┤ │ │          │ │          │ │          │               │
│  │  │DNS Cache  │ │ │          │ │          │ │          │               │
│  │  ├───────────┤ │ │          │ │          │ │          │               │
│  │  │Robots     │ │ │          │ │          │ │          │               │
│  │  │Cache      │ │ │          │ │          │ │          │               │
│  │  ├───────────┤ │ │          │ │          │ │          │               │
│  │  │Async HTTP │ │ │          │ │          │ │          │               │
│  │  │Client     │ │ │          │ │          │ │          │               │
│  │  │(100 conns)│ │ │          │ │          │ │          │               │
│  │  └───────────┘ │ │          │ │          │ │          │               │
│  └────────┬───────┘ └────┬─────┘ └────┬─────┘ └────┬─────┘               │
│           │              │            │            │                       │
│           └──────────────┼────────────┼────────────┘                       │
│                          │                                                  │
│  Why domain-based assignment?                                              │
│  • Same worker handles all URLs from a domain                              │
│  • Politeness delay tracked locally (no distributed coordination)          │
│  • Robots.txt cached locally per worker                                    │
│  • DNS cache locality                                                      │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Cross-Worker URL Discovery

```
Worker 1 crawls page from cnn.com, finds link to bbc.com
→ bbc.com belongs to Worker 3 (different hash range)
→ Worker 1 sends URL to Kafka topic: "discovered-urls"
→ Worker 3 consumes URLs for its domain range
→ Worker 3 adds to its local frontier

┌────────┐     ┌──────────┐     ┌────────┐
│Worker 1│────►│  Kafka:  │────►│Worker 3│
│cnn.com │     │discovered│     │bbc.com │
│        │     │-urls     │     │        │
└────────┘     └──────────┘     └────────┘
```

### Performance Comparison

| Metric | V1 (Single Machine) | Distributed (500 Workers) |
|--------|--------------------|--------------------------|
| Throughput | 1-100 pages/sec | 1,500 pages/sec |
| Domains covered | ~1,000/day | 50M+ domains |
| Fault tolerance | Total loss | Graceful reassignment |
| Politeness | None / Global | Per-domain, per-worker |
| DNS caching | None | Local per worker |

---

## Deep Dive 4: Content Deduplication

### The Problem

- Mirror sites host identical content at different URLs
- News syndication → same article on 50 sites
- URL normalization catches some, but content-level dedup needed
- Wasted storage and processing for duplicate content

### Optimized: SimHash Content Fingerprinting

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    CONTENT DEDUPLICATION PIPELINE                            │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Step 1: URL Normalization (catches ~30% of dupes)                         │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  • Lowercase scheme and host                     │                       │
│  │  • Remove default port (80, 443)                │                       │
│  │  • Remove trailing slash                        │                       │
│  │  • Remove fragment (#section)                   │                       │
│  │  • Sort query parameters                        │                       │
│  │  • Decode percent-encoded characters            │                       │
│  │  • Remove tracking params (utm_*, fbclid)        │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  Step 2: SimHash Fingerprint (catches ~60% of remaining dupes)             │
│  ┌─────────────────────────────────────────────────┐                       │
│  │                                                  │                       │
│  │  1. Extract text content (strip HTML tags)       │                       │
│  │  2. Tokenize into 3-grams                       │                       │
│  │  3. Compute 64-bit SimHash fingerprint           │                       │
│  │  4. Compare with existing fingerprints           │                       │
│  │     Hamming distance ≤ 3 → DUPLICATE             │                       │
│  │                                                  │                       │
│  │  Storage: 64-bit hash per page = 40 GB for 5B   │                       │
│  │  Lookup: Bit-partition index → O(1)              │                       │
│  │                                                  │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  Step 3: Handle Detected Duplicates                                        │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  • Keep canonical URL (highest PageRank domain)  │                       │
│  │  • Store redirect mapping: dup_url → canonical   │                       │
│  │  • Don't re-crawl duplicate URLs                │                       │
│  │  • Update content hash on re-crawl              │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 5: Re-Crawl & Freshness Strategy

### The Problem

Once a page is fetched, V1 never re-visits it:
- News sites change hourly → stale content
- Product pages update daily → wrong prices
- Some pages never change → wasted re-crawl resources

### Optimized: Adaptive Re-Crawl Scheduling

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    ADAPTIVE RE-CRAWL STRATEGY                               │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Change Detection:                                                         │
│  On re-crawl, compare new content_hash with stored content_hash            │
│  • If different → page changed → decrease re-crawl interval                │
│  • If same → page stable → increase re-crawl interval                     │
│                                                                             │
│  Scheduling Formula:                                                       │
│  next_interval = current_interval × (changed ? 0.5 : 2.0)                 │
│  Bounded: min = 1 hour, max = 30 days                                     │
│                                                                             │
│  Examples:                                                                 │
│  ┌─────────────────────────┬──────────────────┬──────────────┐             │
│  │  Page Type              │  Change Frequency │  Re-crawl    │             │
│  ├─────────────────────────┼──────────────────┼──────────────┤             │
│  │  News homepage          │  Every 15 min    │  1 hour      │             │
│  │  News article           │  Rarely changes  │  7 days      │             │
│  │  E-commerce product     │  Daily           │  24 hours    │             │
│  │  Wikipedia article      │  Weekly          │  7 days      │             │
│  │  Government page        │  Monthly         │  30 days     │             │
│  │  Blog post              │  Never           │  30 days     │             │
│  └─────────────────────────┴──────────────────┴──────────────┘             │
│                                                                             │
│  Priority for re-crawl:                                                    │
│  score = (page_importance × change_probability) / time_since_last_crawl    │
│                                                                             │
│  Where:                                                                    │
│  • page_importance = PageRank estimate                                     │
│  • change_probability = based on historical change frequency               │
│  • time_since_last_crawl = staleness                                       │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Deep Dive 6: DNS Resolution & Performance

### The Problem

- Every URL fetch requires DNS resolution
- Standard DNS takes 50-100ms per lookup
- At 1,200 pages/sec, that's 60-120 seconds of DNS overhead per second (!!)
- Many pages on same domain → redundant lookups

### Optimized: Local DNS Cache + Pre-resolution

```
┌────────────────────────────────────────────────────────────────────────────┐
│                       DNS OPTIMIZATION                                      │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: Worker-Local DNS Cache                                           │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Data structure: HashMap<domain, (ip, ttl, ts)> │                       │
│  │  Memory: ~50M domains × 100 bytes = 5 GB        │                       │
│  │  Hit rate: ~95% (same domains accessed often)   │                       │
│  │  Lookup time: < 0.01ms                          │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  Layer 2: Shared DNS Cache (Redis)                                         │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Shared across all workers                      │                       │
│  │  TTL: min(DNS TTL, 24 hours)                    │                       │
│  │  Lookup time: < 1ms                             │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  Layer 3: Custom DNS Resolver                                              │
│  ┌─────────────────────────────────────────────────┐                       │
│  │  Local unbound/dnsmasq resolver                 │                       │
│  │  Avoids ISP DNS bottleneck                      │                       │
│  │  Lookup time: ~10ms                             │                       │
│  └─────────────────────────────────────────────────┘                       │
│                                                                             │
│  Pre-resolution:                                                           │
│  When URLs added to frontier, pre-resolve DNS in background                │
│  → By the time URL is ready to fetch, IP is cached                        │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

### Performance Comparison (All Deep Dives)

| Metric | V1 | Final |
|--------|----|----|
| Throughput | 1 page/sec | 1,500 pages/sec |
| URL dedup memory | 400 GB | 1.2 GB (Bloom filter) |
| DNS overhead | 50-100ms/page | < 0.01ms (95% cache hit) |
| Politeness | None | Per-domain adaptive |
| Content dedup | None | SimHash (~90% detection) |
| Re-crawl | Never | Adaptive (1hr - 30 days) |
| Storage | Local disk (10 TB max) | S3 (petabyte scale) |

---

## Deep Dive 7: SQS vs Kafka for the Frontier Queue

### The Problem

The frontier queue sits between the URL scheduler and crawl workers. The queue technology choice has a direct impact on how well we can enforce per-domain politeness (robots.txt `crawl-delay`) without wasting worker compute.

**SQS gives us for free:**
- Automatic retries with exponential backoff
- Dead Letter Queue (DLQ) for poison messages
- Visibility timeout (message hidden while processing)
- Zero operational overhead (fully managed)

**But SQS has a fundamental limitation:** you cannot selectively consume messages. Workers pull whatever is next — no filtering by domain.

### Why This Matters for Politeness

`robots.txt` often specifies `crawl-delay` per domain — e.g., "only 1 request per 2 seconds." With SQS, a worker pulls blindly:

```
SQS Queue: [A.com/p1, B.com/p5, A.com/p2, A.com/p3, C.com/p1]

Worker-1 pulls: A.com/p1  → processes, hits A.com
Worker-2 pulls: B.com/p5  → processes, hits B.com
Worker-3 pulls: A.com/p2  → Rate limit! A.com allows 1 req/2s
                             Worker already pulled it. Now what?
```

Worker-3 has only bad options:

1. **Re-enqueue with delay** — SQS supports up to 15 min delay. But the worker wasted a cycle: pull → parse domain → check rate limiter → decide "no" → push back.
2. **Change visibility timeout** — Message reappears later, but the worker did work for nothing.
3. **Hold and wait** — Worker blocks until the rate limit window resets. Async system becomes synchronous; worker sits idle instead of processing URLs from other domains.

At scale (billions of URLs, millions of domains), this wasted compute adds up significantly.

### Kafka with Domain-Based Partitioning

Kafka's partition-by-key model maps directly to the crawler's politeness requirement:

```
Topic: url-frontier (partition key = domain)

Partition 0 (hash of "A.com"):  [A.com/p1, A.com/p2, A.com/p3]
Partition 1 (hash of "B.com"):  [B.com/p5, B.com/p8]
Partition 2 (hash of "C.com"):  [C.com/p1, C.com/p4]
```

Each consumer in the consumer group owns a set of partitions, and therefore a set of domains:

```
┌──────────────────────────────────────────────────────────────┐
│              Kafka Consumer Group: crawl-workers              │
│                                                              │
│  Consumer 1 (owns Partitions 0-99)                          │
│  ┌────────────────────────────────────────────────────┐     │
│  │  For each partition (= domain group):              │     │
│  │  1. Read next URL                                  │     │
│  │  2. Check local rate limiter for this domain       │     │
│  │  3. Fetch page                                     │     │
│  │  4. Sleep(crawl-delay) before next URL from        │     │
│  │     same domain                                    │     │
│  │  5. Commit offset                                  │     │
│  │                                                    │     │
│  │  Rate limiting is LOCAL — no Redis, no distributed │     │
│  │  coordination. The partition guarantees all URLs    │     │
│  │  for a domain flow through the same consumer.      │     │
│  └────────────────────────────────────────────────────┘     │
│                                                              │
│  Consumer 2 (owns Partitions 100-199)                       │
│  Consumer 3 (owns Partitions 200-299)                       │
│  ...                                                         │
└──────────────────────────────────────────────────────────────┘
```

**Zero wasted pulls** — every message a worker reads, it processes. The worker paces itself naturally.

This is the modern equivalent of the classic Mercator-style back queues (Deep Dive 1) — Kafka partitions **are** the per-domain back queues.

### If You Must Use SQS: The Scheduler Pattern

When the org mandates SQS (AWS-heavy environment), the standard pattern adds a **scheduler layer** that pre-filters URLs by rate-limit eligibility:

```
┌──────────────────────┐
│  URL Discovery        │    New URLs found by crawlers
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Raw URL Store        │    Bucketed by domain
│  (DynamoDB / Redis)   │    Not a queue — a persistent store
│                       │    e.g., ZSET per domain in Redis,
│                       │    scored by priority
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Scheduler Service    │    Runs on a timer or event loop.
│                       │    For each domain:
│  (This is the key     │    1. Check crawl-delay from robots.txt cache
│   added component)    │    2. Check last-fetch timestamp
│                       │    3. If rate limit allows:
│                       │       → Pop next URL → push to "ready" queue
│                       │    4. If not: skip, revisit on next tick
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  SQS "Ready" Queue    │    ONLY rate-limit-safe URLs land here
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  Workers (just fetch) │    Every message is actionable.
│                       │    No rate-limit checking needed.
│                       │    Worker pulls → fetches → done.
└──────────────────────┘
```

The scheduler acts as a **leaky bucket per domain**. Workers are kept dumb and efficient — they never pull a URL they can't process.

**Tradeoff:** Extra service to build, scale, and maintain. The raw URL store adds complexity. But you keep SQS's built-in retries and DLQ.

### Comparison

| Concern | SQS (raw) | SQS + Scheduler | Kafka (partitioned) |
|---------|-----------|-----------------|---------------------|
| Per-domain rate limiting | Worker-side validation (wasteful) | Scheduler enforces (clean) | Consumer paces itself (natural) |
| Wasted worker cycles | High — pull, check, push back | None | None |
| Retries / DLQ | Built-in, zero config | Built-in | Manual (retry topics or error handling) |
| Throughput | ~3K msg/s per queue | ~3K msg/s per queue | Millions/s per topic |
| Operational overhead | Zero (managed) | Medium (scheduler + raw store) | Significant (Kafka cluster, unless MSK) |
| Message replay | No — consumed = gone | No | Yes — re-read from any offset |
| Ordering per domain | No guarantee | No guarantee | Guaranteed within partition |
| Hot domain handling | N/A | Scheduler paces it | Need enough partitions + good hash |

### When to Use Which

- **SQS (raw)**: Small-scale crawlers (< 10K domains), politeness not critical, want zero ops overhead.
- **SQS + Scheduler**: Medium scale, AWS-heavy org, need politeness but can't run Kafka.
- **Kafka (partitioned by domain)**: Large-scale crawlers (millions of domains, billions of URLs). The natural choice — partitions map 1:1 to the back-queue concept from Mercator. Local rate limiting, zero wasted work, replay for bug recovery.

For this web crawler design (5B pages, 50M+ domains), **Kafka with domain-based partitioning is the clear winner** — it eliminates the impedance mismatch between "pull any message" and "respect per-domain rate limits."

---

**Next** → [🏛️ Final HLD](05-final-hld.md)
