# SQS vs Kafka for Web Crawler Frontier Queue

## Table of Contents

1. [SQS vs Kafka Overview](#1-sqs-vs-kafka-overview)
2. [The Politeness Problem with SQS](#2-the-politeness-problem-with-sqs)
3. [Why Kafka Solves This with Partitioning](#3-why-kafka-solves-this-with-partitioning)
4. [Production Approaches](#4-production-approaches)
5. [Why No Pull is Wasted in Kafka](#5-why-no-pull-is-wasted-in-kafka)
6. [Consistent Hashing for Partition Stability](#6-consistent-hashing-for-partition-stability)
7. [Consumer vs Worker — Same Thing, Different Name](#7-consumer-vs-worker--same-thing-different-name)
8. [Who Handles Rate Limiting — Kafka or Consumer?](#8-who-handles-rate-limiting--kafka-or-consumer)
9. [Why Kafka Polling is Fundamentally Different from SQS Polling](#9-why-kafka-polling-is-fundamentally-different-from-sqs-polling)
10. [Direct Comparison Table](#10-direct-comparison-table)
11. [Bottom Line](#11-bottom-line)

---

## 1. SQS vs Kafka Overview

### Why SQS is often the default choice

SQS gives you a lot out of the box:

- **Automatic retries** with configurable visibility timeout
- **Exponential backoff** via redrive policies
- **Dead Letter Queue (DLQ)** for poison messages
- **Managed infrastructure** — no brokers to operate
- **At-least-once delivery** semantics

For simple crawlers or moderate scale, SQS works fine.

### Why Kafka enters the picture

- **Key-based partitioning** — route all URLs for a domain to the same partition
- **Ordering guarantees** within a partition
- **Replay capability** — re-read from any offset
- **Millions of messages/sec** throughput
- **Consumer group protocol** — exclusive partition ownership

---

## 2. The Politeness Problem with SQS

`robots.txt` specifies per-domain crawl limits (e.g., "1 request every 2 seconds for A.com"). SQS has no way to respect this because workers pull messages blindly.

```
SQS Queue: [A.com/page1, B.com/page5, A.com/page2, A.com/page3, C.com/page1]

Worker-1 pulls: A.com/page1  → processes it, hits A.com
Worker-2 pulls: B.com/page5  → processes it, hits B.com
Worker-3 pulls: A.com/page2  → Rate limit! A.com says 1 req/sec in robots.txt
                                Worker already pulled it. Now what?
```

Worker-3 has three bad options:

1. **Re-enqueue with a delay** — SQS supports delay up to 15 min, but the worker already pulled, parsed the domain, checked the rate limiter, decided "no", and pushed it back. Wasted compute.

2. **Change visibility timeout** — Make the message invisible for N seconds and let it reappear. Same problem — worker did work for nothing.

3. **Hold and wait** — Worker blocks until the rate limit window resets. Turns an async system into a synchronous one. Worker is idle.

All three are **bandwidth and compute waste**. At scale (billions of URLs, millions of domains), this is a serious problem.

---

## 3. Why Kafka Solves This with Partitioning

Kafka's killer feature for this use case is **key-based partitioning**:

```
Topic: url-frontier (partition key = domain)

Partition 0 (hash of "A.com"):  [A.com/page1, A.com/page2, A.com/page3]
Partition 1 (hash of "B.com"):  [B.com/page5, B.com/page8]
Partition 2 (hash of "C.com"):  [C.com/page1, C.com/page4]
```

Each consumer in the consumer group owns a set of partitions (and therefore a set of domains). The consumer for Partition 0:

- Knows it's responsible for `A.com`
- Reads `robots.txt` once, caches `crawl-delay: 2s`
- Processes `A.com/page1`, then **sleeps 2 seconds**, then processes `A.com/page2`, etc.
- Rate limiting is **local** — no distributed coordination needed
- **Zero wasted pulls** — every message it reads, it will process

---

## 4. Production Approaches

### Approach 1: Kafka with domain-based partitioning (most common at scale)

```
                    ┌──────────────────────────┐
                    │     URL Discovery         │
                    │  (from parsed pages)      │
                    └──────────┬───────────────┘
                               │
                               ▼
                    ┌──────────────────────────┐
                    │   Kafka Topic: frontier   │
                    │   Key = domain            │
                    │                           │
                    │  Part 0: [A.com/p1, ...]  │
                    │  Part 1: [B.com/p5, ...]  │
                    │  Part 2: [C.com/p1, ...]  │
                    └──────────┬───────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                 ▼
        ┌───────────┐   ┌───────────┐   ┌───────────┐
        │ Consumer 1│   │ Consumer 2│   │ Consumer 3│
        │ owns P0   │   │ owns P1   │   │ owns P2   │
        │           │   │           │   │           │
        │ local     │   │ local     │   │ local     │
        │ rate-limit│   │ rate-limit│   │ rate-limit│
        │ for A.com │   │ for B.com │   │ for C.com │
        └───────────┘   └───────────┘   └───────────┘
```

**Pros**: Efficient, no wasted pulls, local rate limiting, ordering per domain.

**Cons**: Hot partitions — if `A.com` has 10M URLs and `B.com` has 100, Partition 0's consumer is overloaded. Handle via more partitions than consumers + good hash function.

**Offset control advantage**: Kafka consumers control when they commit offsets. If a worker crashes mid-processing, it hasn't committed, so the next consumer picks up right where it left off. With SQS, you'd rely on visibility timeout expiry, which is coarser.

### Approach 2: SQS with a scheduling/throttling layer in front

If your org is AWS-heavy and you're committed to SQS, add a **scheduler service**:

```
                    ┌──────────────────────────┐
                    │     URL Discovery         │
                    └──────────┬───────────────┘
                               │
                               ▼
                    ┌──────────────────────────┐
                    │   Raw URL Store           │
                    │   (DynamoDB / Redis)      │
                    │   Bucketed by domain      │
                    └──────────┬───────────────┘
                               │
                               ▼
                    ┌──────────────────────────┐
                    │   Scheduler Service       │
                    │                           │
                    │   For each domain:        │
                    │   - Check rate limit      │
                    │   - If allowed, push URL  │
                    │     to "ready" SQS queue  │
                    │   - If not, skip/wait     │
                    └──────────┬───────────────┘
                               │
                               ▼
                    ┌──────────────────────────┐
                    │   SQS "Ready" Queue       │
                    │   (only rate-limit-safe   │
                    │    URLs land here)         │
                    └──────────┬───────────────┘
                               │
                               ▼
                    ┌──────────────────────────┐
                    │   Workers (just fetch)    │
                    └──────────────────────────┘
```

The scheduler is a **leaky bucket per domain**. It pulls from the raw store, checks "can I crawl this domain right now?", and only if yes, enqueues into SQS. Workers never see a URL they can't process.

**Pros**: Workers are dumb and efficient. You still get SQS retries/DLQ.

**Cons**: Extra moving part (scheduler). Raw store needs management. Scheduler itself needs scaling.

### Approach 3: Classic Mercator-style frontier (Google's original paper)

This is the textbook approach. Kafka partitioning is the modern equivalent.

```
Front Queues (priority-based):
  ┌─────────┐  ┌─────────┐  ┌─────────┐
  │ High    │  │ Medium  │  │ Low     │
  │ Priority│  │ Priority│  │ Priority│
  └────┬────┘  └────┬────┘  └────┬────┘
       └────────────┼────────────┘
                    ▼
            ┌───────────────┐
            │ Back Queue    │
            │ Router        │
            └───────┬───────┘
       ┌────────────┼────────────┐
       ▼            ▼            ▼
  ┌─────────┐  ┌─────────┐  ┌─────────┐
  │Back Q 0 │  │Back Q 1 │  │Back Q 2 │
  │(A.com)  │  │(B.com)  │  │(C.com)  │
  │heap by  │  │heap by  │  │heap by  │
  │next-fetch│ │next-fetch│ │next-fetch│
  │timestamp│  │timestamp│  │timestamp│
  └────┬────┘  └────┬────┘  └────┬────┘
       ▼            ▼            ▼
    Workers pick from back queues, respecting timestamps
```

Each back queue maps to one domain. A **min-heap** tracks when each back queue is next eligible (based on `crawl-delay`). Workers pick the back queue whose timestamp <= now.

---

## 5. Why No Pull is Wasted in Kafka

### SQS: Pulling is competitive and blind

- Multiple workers compete for messages from the same queue
- You call `ReceiveMessage` and get *whatever SQS decides to give you*
- You cannot say "give me only URLs for domain X"
- A worker might pull a URL it *cannot act on right now* due to rate limits

### Kafka: Pulling is assigned and self-paced

- Consumer group protocol assigns partitions to consumers. Consumer-1 *owns* Partition-0.
- That consumer calls `poll()` and gets messages **only from its assigned partitions**
- Since partition key = domain, all URLs for `A.com` are in the same partition
- After fetching `A.com/page1`, the consumer simply **waits 2 seconds before processing the next record**
- It **never pulls a message it can't process** because it controls the pace

### The workflow comparison

```
SQS workflow:
  1. Worker pulls message          ← network call, compute
  2. Worker checks: "Can I crawl this domain now?"
  3. If NO → re-enqueue or delay   ← wasted step 1 and 2
  4. If YES → fetch the URL

Kafka workflow:
  1. Consumer knows it owns A.com
  2. Consumer checks: "Has 2s passed since my last A.com fetch?"
  3. If NO → don't poll yet / process other partitions  ← no wasted network call
  4. If YES → poll and fetch        ← every poll is actionable
```

### Multi-partition subtlety

A single Kafka consumer might own *multiple* partitions (Partition 0 = `A.com`, Partition 3 = `D.com`). In a single `poll()`, it gets records from both. If `A.com` is rate-limited but `D.com` isn't, the consumer can:

- Process `D.com` records immediately
- Buffer `A.com` records and process them when the rate window opens
- This is **local in-memory scheduling** — no network waste

---

## 6. Consistent Hashing for Partition Stability

### The problem with naive hashing

`partition = hash(domain) % num_partitions`

If you go from 100 to 101 partitions, almost every domain remaps. URLs already in partition 5 for `A.com` are stranded. New URLs go to a different partition. Same domain is split — **rate limiting breaks**.

### How consistent hashing fixes it

```
        Consistent Hash Ring

           0 ─────── 90
          /             \
        10               80
        |   P0    P1     |
        20    ·    ·   70
        |   ·  ·  · ·   |
        30  ·    ·   · 60
          \    P2      /
           40 ───── 50

  hash("A.com") → position 15  → falls in P0's range
  hash("B.com") → position 55  → falls in P2's range
  hash("C.com") → position 82  → falls in P1's range
```

When you add P3, only domains in the *adjacent range* move:

```
  Before: P0 owns [0, 33), P1 owns [33, 66), P2 owns [66, 100)

  Add P3 at position 50:
  After:  P0 owns [0, 33), P1 owns [33, 50), P3 owns [50, 66), P2 owns [66, 100)

  Only domains in [50, 66) moved from P1 → P3. Everything else stays.
```

### Kafka doesn't natively do consistent hashing

Kafka's default partitioner uses `murmur2(key) % num_partitions`. Two practical solutions:

**Option A: Fix partition count upfront (most common)**

Create the topic with a large number (e.g., 1000) upfront. Never change it.

```
Day 1:   10 consumers × 100 partitions each
Day 100: 50 consumers × 20 partitions each
Day 200: 100 consumers × 10 partitions each

Domain-to-partition mapping NEVER changed.
```

**Option B: Custom partitioner with consistent hashing**

```java
public class ConsistentHashPartitioner implements Partitioner {
    private ConsistentHashRing ring;

    public int partition(String topic, Object key, byte[] keyBytes,
                         Object value, byte[] valueBytes, Cluster cluster) {
        int numPartitions = cluster.partitionCountForTopic(topic);
        return ring.getNode(key.toString(), numPartitions);
    }
}
```

### Why this matters for rate limiting

The guarantee: **all URLs for domain X go to the same partition, and that partition is consumed by exactly one consumer.**

- **Consistent hashing (or fixed partition count)** → domain-to-partition stability
- **Kafka's consumer group protocol** → one consumer per partition

```python
# Consumer code — simple local rate limiting, no Redis needed
rate_limiters = {}  # domain -> TokenBucket

def process(record):
    domain = extract_domain(record.url)
    if domain not in rate_limiters:
        crawl_delay = fetch_robots_txt(domain)
        rate_limiters[domain] = TokenBucket(rate=1/crawl_delay)

    rate_limiters[domain].wait()  # blocks until token available
    fetch(record.url)
```

No Redis. No distributed locking. No wasted pulls.

---

## 7. Consumer vs Worker — Same Thing, Different Name

| Messaging System | Term Used | What it does |
|---|---|---|
| SQS | **Worker** | A process that polls the queue, gets a message, processes it |
| Kafka | **Consumer** | A process that polls the topic, gets a record, processes it |

**A Kafka consumer IS your worker.** Same process, same application. Different ecosystem name.

Both do the same work:

1. Pull a URL from the messaging system
2. Check robots.txt / rate limits
3. Make an HTTP request to fetch the page
4. Parse the HTML
5. Extract new URLs, push them back
6. Store the content

### The only real difference: how work gets assigned

```
SQS + Workers:

┌─────────────────────────────┐
│        SQS Queue            │
│ [A.com/1, B.com/5, A.com/2]│
└──────────┬──────────────────┘
           │
           │  Any worker can get any message.
           │  SQS decides who gets what.
           │
     ┌─────┼─────┐
     ▼     ▼     ▼
   W-1   W-2   W-3        ← all workers are identical,
                              no "ownership" of any domain
```

```
Kafka + Consumers:

┌──────────────────────────────────────────┐
│          Kafka Topic                     │
│  Partition 0 (A.com): [A.com/1, A.com/2]│
│  Partition 1 (B.com): [B.com/5]         │
│  Partition 2 (C.com): [C.com/1]         │
└──────┬──────────┬──────────┬─────────────┘
       │ fixed    │ fixed    │ fixed
       ▼          ▼          ▼
     C-1        C-2        C-3            ← each consumer OWNS specific partitions
   (A.com)    (B.com)    (C.com)             and therefore specific domains
```

- **SQS worker**: "Give me whatever message is available" — no control over which domain
- **Kafka consumer**: "I own Partition 0, so I only get `A.com` URLs" — deterministic, controlled

This ownership is the whole reason rate limiting works cleanly with Kafka.

---

## 8. Who Handles Rate Limiting — Kafka or Consumer?

**Rate limiting logic lives entirely at the consumer (worker) level. Kafka does nothing for rate limiting.**

Kafka is a dumb log — it stores messages in partitions and lets consumers read them. It has zero awareness of robots.txt, crawl delays, or HTTP rate limits.

```
Kafka's job                    Consumer's job
──────────                     ──────────────

Store records                  Read records at its own pace
Partition by key               Maintain per-domain rate limiters
Assign partitions              Sleep/wait when rate limit says so
to consumers                   Fetch the page
                               Parse HTML, extract new URLs

Knows NOTHING                  Knows EVERYTHING
about rate limits              about rate limits
```

### What makes it work: two properties combined

```
Property 1 (Kafka provides):
  All URLs for A.com land in the same partition.
  That partition is owned by exactly one consumer.

Property 2 (You build in your consumer code):
  The consumer maintains a local rate limiter per domain.
  It controls how fast it reads/processes records.
```

### Why no distributed coordination is needed

Because consumer C-1 is the *only* process reading `A.com` URLs, its local `last_fetch_time["A.com"]` is the **single source of truth**. No other consumer will ever fetch `A.com`. So no Redis, no database, no distributed locking needed.

Compare with SQS: multiple workers might all pull `A.com` URLs simultaneously. Now *who* tracks the rate limit? You need a shared store (Redis) that all workers check: "Has anyone hit `A.com` in the last 2 seconds?" That's distributed coordination — more complex, more latency, more failure modes.

---

## 9. Why Kafka Polling is Fundamentally Different from SQS Polling

Both SQS workers and Kafka consumers "poll and check." So why is Kafka different?

**The difference is not about polling. It's about WHAT HAPPENS TO THE MESSAGE when you can't process it.**

### SQS: You check against a shared, external rate limiter

```
Worker-1 calls sqs.receive_message()
  → Gets A.com/1
  → Checks Redis: "Can I crawl A.com?" → YES
  → Fetches A.com/1
  → Updates Redis: "A.com last crawled at 10:00:00"

Worker-2 calls sqs.receive_message()     ← happens at same time
  → Gets A.com/2                          ← SQS gave it another A.com URL!
  → Checks Redis: "Can I crawl A.com?" → NO (Worker-1 just hit it)
  → ??? Message is already pulled.
       Option 1: Push back to queue      ← WASTED: 2 API calls for nothing
       Option 2: Sleep and retry locally  ← Worker is blocked
```

**Worker-2 already consumed the message from SQS.** The damage is done. The network call happened. The message is invisible to other workers. Whether Worker-2 processes it or pushes it back, compute was wasted.

### Kafka: You check against local, in-memory state

```
Consumer-1 owns Partition 0 (all A.com URLs).

Step 1: consumer.poll() → gets A.com/1 (offset 0)
        Fetches A.com/1. Records: last_fetch["A.com"] = 10:00:00
        Commits offset 0.

Step 2: consumer.poll() → gets A.com/2 (offset 1)
        Checks LOCAL memory: "Last fetch was 10:00:00, delay is 2s"
        Current time is 10:00:00.5 → need to wait 1.5s
        time.sleep(1.5)           ← consumer just idles locally
        Fetches A.com/2.
        Commits offset 1.
```

### What happens to the message — the critical difference

| | SQS | Kafka |
|---|---|---|
| Worker pulls a message it can't process yet | Message is **removed** from queue (visibility timeout). Must be **re-enqueued** or it's lost/delayed. | Message is **still in the partition**. Consumer just hasn't committed the offset. No re-enqueue needed. |
| Cost of "not ready" | 2 network calls wasted (receive + re-send), message goes to back of queue, another worker might pull it again | 0 network calls wasted. Consumer just waits locally. Message never moved. |
| Who else is affected? | Other workers might pull more A.com URLs simultaneously | No one. Only this consumer reads this partition. |

### It's about EXCLUSIVITY, not polling

```
SQS (no exclusivity):

  10 workers all polling the same queue.
  Any worker can get any domain's URL at any time.

  Worker-1 gets A.com/1  ─┐
  Worker-2 gets A.com/2  ─┤  3 workers all hit A.com simultaneously!
  Worker-3 gets A.com/3  ─┘  robots.txt says 1 req/2sec → 2 are violations

  You NEED shared rate limiter (Redis) to coordinate.
  Even with Redis, 2 workers already pulled messages they can't use.
```

```
Kafka (exclusivity via partition ownership):

  Consumer-1 owns Partition 0 (A.com URLs)
  Consumer-2 owns Partition 1 (B.com URLs)
  Consumer-3 owns Partition 2 (C.com URLs)

  Consumer-1 gets A.com/1 → processes it
  Consumer-1 gets A.com/2 → waits 2s, then processes it
  Consumer-1 gets A.com/3 → waits 2s, then processes it

  No coordination. Consumer-1 is the ONLY one touching A.com.
  It paces itself. No shared Redis. No wasted re-enqueues.
```

### The sleep in Kafka != wasted work in SQS

**When a Kafka consumer sleeps:**
- It chose to sleep **locally** — no network call was wasted
- The message is still at the same offset — no re-enqueue cost
- No other consumer is blocked — they're handling their own domains
- The consumer can process OTHER domains from other partitions while waiting

**When an SQS worker can't process a message:**
- It already made a `ReceiveMessage` API call — **network call wasted**
- It must call `ChangeMessageVisibility` or `SendMessage` to put it back — **another network call**
- The message goes back to the queue and might be pulled by ANOTHER worker who also can't process it — **cascading waste**
- Meanwhile, the original worker needs to pull again — **yet another network call**

---

## 10. Direct Comparison Table

| Concern | SQS | Kafka |
|---|---|---|
| **Per-domain rate limiting** | Hard — worker pulls blindly, may waste cycles | Natural — partition by domain, consumer paces itself |
| **Ordering** | FIFO queues exist but limited to 300 msg/sec per group | Ordering within partition guaranteed |
| **Retries / DLQ** | Built-in, zero config | Manual — you build retry topics or use error handling |
| **Throughput** | ~3K msgs/sec per queue (batched) | Millions/sec per topic |
| **Operational overhead** | Zero (managed) | Significant (unless using managed Kafka like MSK/Confluent) |
| **Replay** | No — once consumed, gone | Yes — can re-read from any offset |
| **Hot domain handling** | N/A (no partitioning) | Need enough partitions + good hash function |
| **Rate limit coordination** | Distributed (Redis) needed | Local in-memory — no external system |
| **Wasted pulls** | Common under rate limiting | None — consumer controls its own pace |

---

## 11. Bottom Line

**SQS's lack of selective consumption is a real problem for politeness-constrained crawling.**

- **Moderate scale** (thousands of domains): Scheduler-in-front-of-SQS works. The scheduler pre-filters URLs so workers only see actionable messages.

- **Large scale** (millions of domains, billions of URLs): **Kafka with domain-based partitioning is the standard** because:
  1. **Zero wasted work** — every message a consumer reads, it processes
  2. **Local rate limiting** — no distributed coordination (Redis) needed
  3. **Natural backpressure** — if a consumer slows down for a polite domain, it just falls behind on that partition; others aren't affected
  4. **Replay** — if your crawler had a bug, reset offsets and re-crawl

The tradeoff is operational complexity (running Kafka) and handling DLQ/retry logic yourself, which SQS gives you for free.
