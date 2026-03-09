# Additional Topics from Research

Based on candidate experiences and common Rippling interview patterns.

---

## 1. Other Known Machine Coding Problems at Rippling

Beyond the Q&A system, candidates have reported these problem types:

| Problem | Core Concepts Tested |
|---------|---------------------|
| **Delivery/Driver Payment Dashboard** | CRUD, aggregation, filtering, OOP modeling |
| **Music Player / Spotify Analytics** | In-memory data structures, analytics queries |
| **Transactional Key-Value Store** | `begin`/`commit`/`rollback`, nested transactions, stack-based isolation |
| **Spreadsheet / Excel Engine** | DAG-based formula evaluation, circular dependency detection |
| **Article Like/Dislike Service** | Vote toggling, reaction history, concurrency |
| **Employee Access Management** | RBAC, grant/revoke, DENY precedence, provenance tracking |
| **Rate Limiter** | Token bucket / sliding window, per-user limits |
| **HashMap from Scratch** | Hashing, chaining, resizing, concurrent access |

The Q&A system is the most commonly reported one.

---

## 2. Common Mistakes Candidates Make

From Glassdoor/Blind feedback:

1. **Not asking clarifying questions** — jumping straight into code without understanding scope
2. **Over-engineering** — trying to add auth, pagination, caching during the 40-min coding phase
3. **Ignoring tests** — tests are explicitly evaluated; skipping them is a red flag
4. **Poor HTTP semantics** — returning 200 for everything, using GET for mutations
5. **No error handling** — not handling 404, not validating input
6. **Monolithic code** — putting everything in views.py without a store/service layer
7. **Forgetting thread safety** — when specifically prompted about concurrency
8. **Shallow verbal answers** — saying "use caching" without explaining what to cache, when to invalidate, and the trade-offs

---

## 3. Rippling-Specific Context

Rippling builds an "employee management super-app" that handles HR, IT, Finance for companies. Their engineering values:

- **Pragmatic engineering** — ship fast, iterate, don't over-engineer
- **Full-stack ownership** — engineers own features end-to-end
- **Python/Django stack** — primary backend language (hence the interview uses it)
- **Microservices architecture** — understand service boundaries
- **Data integrity matters** — they handle payroll, compliance — correctness is critical

This context explains why they care about:
- Thread safety and ACID (payroll can't have lost updates)
- Security (they handle PII, financial data)
- Performance at scale (serving thousands of companies)
- Clean API design (many internal and external integrations)

---

## 4. Advanced Follow-Ups That Sometimes Come Up

### Rate Limiting
**Q: How would you add rate limiting to this API?**

Algorithms:
- **Token Bucket**: Bucket fills at a fixed rate. Each request takes a token. If empty, request is rejected (429). Allows bursts.
- **Sliding Window**: Count requests in last N seconds. Reject if count exceeds limit. More precise but more memory.
- **Fixed Window**: Count requests per time window (e.g., per minute). Simple but has boundary burst problem.

Implementation:
- Per-user (authenticated) or per-IP (anonymous)
- In Django: `django-ratelimit` decorator or DRF's `throttle_classes`
- At scale: use Redis counters with TTL
- At infra level: Nginx `limit_req`, AWS WAF, CloudFlare

### Idempotency
**Q: How do you handle duplicate POST requests (e.g., user double-clicks)?**

- Include an `Idempotency-Key` header from the client
- Server stores the key → response mapping in Redis (with TTL)
- If the same key comes again, return the cached response
- Critical for payment/financial operations (Stripe uses this pattern)

### CQRS (Command Query Responsibility Segregation)
**Q: How would you handle a system where reads vastly outnumber writes?**

- Separate the read model (optimized for queries) from the write model (optimized for consistency)
- Writes go to the primary DB with normalized schema
- Reads go to denormalized views, read replicas, or Elasticsearch
- Event-driven sync between write and read models (eventual consistency)

### Database Connection Pooling
**Q: What happens when your Django app runs out of DB connections?**

- Each Django request needs a DB connection
- PostgreSQL default `max_connections` = 100
- With 4 Gunicorn workers × 10 threads = 40 connections per instance
- 3 instances = 120 connections — exceeds the limit
- Solution: **pgBouncer** — sits between app and DB, reuses connections
- Modes: session pooling (safest), transaction pooling (most efficient), statement pooling (most aggressive)

### N+1 Query Problem
**Q: What is the N+1 problem and how do you solve it?**

```python
# N+1 — 1 query for questions + N queries for answers
for question in Question.objects.all():          # 1 query
    answers = question.answers.all()             # N queries

# Fixed with prefetch_related
questions = Question.objects.prefetch_related('answers').all()  # 2 queries total
```

### Eventual Consistency vs Strong Consistency
**Q: Is it okay if the upvote count is slightly delayed?**

- For a Q&A app, **eventual consistency is fine** for vote counts
- Users won't notice if the count is 1-2 seconds behind
- This opens the door to Redis counters + async DB flush
- For financial data (payroll), **strong consistency is mandatory**

---

## 5. System Design Extension (If Discussion Goes There)

### High-Level Architecture at Scale

```
Client → CDN → Load Balancer → App Servers (Gunicorn/Uvicorn)
                                    ↓                ↓
                              Redis Cache      PostgreSQL (Primary)
                                                     ↓
                                              Read Replicas
                                                     ↓
                                              Elasticsearch (Search)
```

### Write Path (Create Question)
```
Client → LB → App Server → Validate → Write to PostgreSQL → Invalidate Cache → Return 201
```

### Read Path (List Questions)
```
Client → LB → App Server → Check Redis Cache
                               ↓ (miss)
                          Read Replica → Serialize → Cache in Redis → Return 200
                               ↓ (hit)
                          Return cached response → 200
```

### Upvote Path (High Traffic)
```
Client → LB → App Server → INCR in Redis → Return 200
                                ↓ (async, every 5s)
                          Celery Worker → Batch flush to PostgreSQL
```

---

## 6. Behavioral/Product Questions That May Come Up

| Question | What They're Testing |
|----------|---------------------|
| "How would you scope the MVP?" | Product thinking, prioritization |
| "What would you build next after MVP?" | Roadmap thinking |
| "How would you handle a feature request that conflicts with tech debt?" | Trade-off reasoning |
| "Tell me about a time you debugged a production issue" | Real-world experience |
| "How would you onboard a new engineer to this codebase?" | Documentation, mentoring |

---

## 7. Key Numbers to Know

| Metric | Typical Value |
|--------|--------------|
| PostgreSQL max connections (default) | 100 |
| Redis INCR operations/sec | ~100,000+ |
| bcrypt hash time (work factor 12) | ~250ms |
| SHA-256 hash time | ~1μs |
| HTTP response time (good) | < 200ms |
| P99 latency (acceptable) | < 1s |
| Gunicorn workers (rule of thumb) | 2 × CPU cores + 1 |
| Django ORM query overhead | ~1-2ms per query |
| Redis GET latency | ~0.1-0.5ms |
| Network round trip (same region) | ~1-5ms |
| Network round trip (cross-region) | ~50-150ms |
