# Stripe Hiring Manager Interview Prep Guide
## AWS Private API Project - Complete Interview Preparation

---

## Executive Summary

| Aspect | Details |
|--------|---------|
| **Role** | Tech Lead |
| **Company** | Clazar (AWS Marketplace SaaS Platform) |
| **Problem** | AWS had no public API for Private Offer automation |
| **Solution** | Reverse-engineered AWS Console's internal APIs using Federation URL + Playwright |
| **Scale** | 50+ private offers processed daily, 100+ customers onboarded |
| **Customers** | 100+ total customers including 20+ enterprise accounts |
| **Speed** | 15 min → 5 min (3x improvement including async processing) |
| **Business Impact** | 18 months first-to-market, became framework for all cloud integrations |

---

## What Made This Complex (Lead With This)

When explaining this project, highlight these 5 complexity dimensions upfront:

| # | Complexity Area | What I Did |
|---|-----------------|------------|
| 1 | **Solution Discovery** | Spent a week reverse-engineering AWS Console APIs, mapping payloads, understanding auth flow |
| 2 | **Connection Layer** | Designed Federation URL + Playwright approach to capture session tokens programmatically |
| 3 | **Extensible Architecture** | Built Strategy Pattern so new integrations (Azure, GCP) plug in without touching domain logic |
| 4 | **Reliability Engineering** | Implemented proactive monitoring, synthetic tests, UIPath fallback, graceful degradation |
| 5 | **Consistency Patterns** | Added Transactional Outbox for crash recovery, Idempotency to prevent duplicate offers |

---

## Part 1: The Project Walkthrough (3-4 Minutes)

### The Ideal Structure

```
1. Context (30 sec)     → What is Clazar, what are Private Offers
2. Problem (30 sec)     → AWS had no public API, blocking our core product
3. Complexity (45 sec)  → Why this was hard (5 dimensions above)
4. Solution (60 sec)    → What I specifically built (layered architecture)
5. Impact (30 sec)      → Numbers: speed, scale, reusability
```

**Total: 3-4 minutes. Then STOP and let interviewer ask questions.**

---

### The Scripted Answer

> "Let me tell you about the most impactful project I led at Clazar.
>
> **Context**: Clazar is a SaaS platform that helps software companies sell through cloud marketplaces like AWS, Azure, and GCP. One of our most critical features is Private Offers - custom pricing deals for enterprise buyers. It's how million-dollar transactions happen on AWS Marketplace.
>
> **Problem**: AWS did not provide any public API for Private Offer operations. Our customers had to manually log into AWS Console and spend 15+ minutes creating each offer. For customers managing dozens of offers monthly, this was hours of tedious, error-prone work. This was a critical blocker for our product.
>
> **What made this complex**:
> 1. **Solution discovery** itself was hard - I had to reverse-engineer undocumented APIs with no AWS alignment
> 2. **Authentication** was tricky - capturing browser session tokens programmatically for hundreds of customer accounts
> 3. **Extensibility** - I needed to design so future integrations (Azure, GCP) wouldn't require rewriting domain logic
> 4. **Reliability** - operating on undocumented APIs meant building proactive monitoring and fallbacks
> 5. **Consistency** - preventing duplicate offers and handling crashes mid-operation
>
> **What I built**: A layered architecture with clear separation of concerns:
> - **Domain Layer**: Business logic, idempotency, transactional outbox for crash recovery
> - **Orchestration Layer**: Job queuing, strategy pattern for executor selection
> - **Connection Layer**: Federation URL + Playwright for session capture
> - **Adapter Layer**: API clients with rate limiting, retry logic, error classification
>
> **Impact**: We reduced offer creation from 15 minutes to under 5 minutes. We processed 50+ private offers daily, onboarded 100+ customers including 20+ enterprises. Most importantly, this architecture became the framework for all our cloud marketplace integrations - Azure and GCP plugged into the same patterns."

---

## Part 2: System Architecture (Layered Explanation)

### Why Layered Diagrams?

When explaining to a hiring manager, don't start with the full system diagram. Build up layer by layer:

1. First show the **4-layer mental model**
2. Then explain each layer's responsibility
3. Finally show how they connect

---

### Layer 1: The Mental Model

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        PRIVATE API SYSTEM - 4 LAYERS                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌─────────────────┐                                                   │
│   │  1. API LAYER   │  ← Request comes in                               │
│   │  (Entry Point)  │  ← Validation, Idempotency check                  │
│   └────────┬────────┘                                                   │
│            │                                                             │
│            ▼                                                             │
│   ┌─────────────────┐                                                   │
│   │  2. DOMAIN      │  ← Business logic, State machine                  │
│   │     LAYER       │  ← Transactional Outbox (crash recovery)          │
│   └────────┬────────┘                                                   │
│            │                                                             │
│            ▼                                                             │
│   ┌─────────────────┐                                                   │
│   │ 3. ORCHESTRATION│  ← Job queue (Celery)                             │
│   │     LAYER       │  ← Strategy Pattern (select executor)             │
│   └────────┬────────┘                                                   │
│            │                                                             │
│            ▼                                                             │
│   ┌─────────────────┐                                                   │
│   │  4. EXECUTION   │  ← Connection (get credentials)                   │
│   │     LAYER       │  ← Adapter (call AWS APIs)                        │
│   └─────────────────┘                                                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Pitch**: "I designed the system with 4 distinct layers. Each layer has a single responsibility, and layers only communicate through well-defined interfaces. This made it possible to add Azure and GCP integrations without touching domain logic."

---

### Layer 2: Domain Layer (Idempotency + Transactional Outbox)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           DOMAIN LAYER                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌──────────────────────────────────────────────────────────────────┐  │
│   │                     IDEMPOTENCY SERVICE                           │  │
│   │                                                                    │  │
│   │  Client sends: X-Idempotency-Key: <UUID> in request header        │  │
│   │                                                                    │  │
│   │  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────┐   │  │
│   │  │   Request   │───▶│  Extract    │───▶│ Check Redis Cache   │   │  │
│   │  │   Comes In  │    │  Idempotency│    │ Key: idempotency_key│   │  │
│   │  │             │    │  Key Header │    │ TTL: 24 hours       │   │  │
│   │  └─────────────┘    └─────────────┘    └──────────┬──────────┘   │  │
│   │                                                    │              │  │
│   │                              ┌─────────────────────┴───────────┐ │  │
│   │                              ▼                                 ▼ │  │
│   │                      ┌─────────────┐                 ┌──────────┐│  │
│   │                      │ Cache HIT   │                 │Cache MISS││  │
│   │                      │ Return      │                 │ Store key││  │
│   │                      │ existing ID │                 │ Continue ││  │
│   │                      └─────────────┘                 └──────────┘│  │
│   └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│   ┌──────────────────────────────────────────────────────────────────┐  │
│   │                   TRANSACTIONAL OUTBOX                            │  │
│   │                                                                    │  │
│   │   Problem: What if app crashes between DB save and queue publish? │  │
│   │                                                                    │  │
│   │   ┌─────────────────────────────────────────────────────────────┐ │  │
│   │   │              SINGLE DATABASE TRANSACTION                     │ │  │
│   │   │  ┌───────────────────┐    ┌───────────────────────────┐    │ │  │
│   │   │  │ 1. Save Offer     │    │ 2. Save OutboxEvent       │    │ │  │
│   │   │  │    to DB          │    │    (same transaction)     │    │ │  │
│   │   │  └───────────────────┘    └───────────────────────────┘    │ │  │
│   │   └─────────────────────────────────────────────────────────────┘ │  │
│   │                                                                    │  │
│   │   ┌─────────────────────────────────────────────────────────────┐ │  │
│   │   │              OUTBOX PUBLISHER (separate process)             │ │  │
│   │   │  • Polls OutboxEvent table                                   │ │  │
│   │   │  • Publishes to Celery queue                                 │ │  │
│   │   │  • Marks event as published                                  │ │  │
│   │   │  • If crash → picks up on restart (guaranteed delivery)      │ │  │
│   │   └─────────────────────────────────────────────────────────────┘ │  │
│   └──────────────────────────────────────────────────────────────────┘  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Pitch**: "The Domain Layer handles two critical consistency problems. First, **Idempotency** - clients send an `X-Idempotency-Key` header (a UUID they generate). We check this key against Redis cache - if it exists, we return the previous response. This prevents duplicate offers from network retries or double-clicks. Second, **Transactional Outbox** - we save the offer and an outbox event in the same database transaction. A separate publisher reads the outbox and publishes to Celery. If we crash between saving and publishing, the outbox entry survives and gets picked up on restart."

---

### Layer 3: Orchestration Layer (Strategy Pattern)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        ORCHESTRATION LAYER                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌───────────────────────────────────────────────────────────────────┐ │
│   │                         CELERY JOB QUEUE                           │ │
│   │                                                                     │ │
│   │  OutboxEvent ───▶ Redis Broker ───▶ Worker Pool                    │ │
│   │                                      │                              │ │
│   │                                      ▼                              │ │
│   │                              ┌──────────────┐                       │ │
│   │                              │  Job Engine  │                       │ │
│   │                              └──────┬───────┘                       │ │
│   └─────────────────────────────────────┼───────────────────────────────┘ │
│                                         │                                │
│   ┌─────────────────────────────────────┼───────────────────────────────┐ │
│   │                    STRATEGY PATTERN │(Executor Selection)           │ │
│   │                                     ▼                                │ │
│   │                           ┌─────────────────┐                        │ │
│   │                           │  JobConfig      │                        │ │
│   │                           │  Registry       │                        │ │
│   │                           └────────┬────────┘                        │ │
│   │                                    │                                 │ │
│   │          ┌────────────────┬────────┼────────┬────────────────┐       │ │
│   │          ▼                ▼        ▼        ▼                ▼       │ │
│   │   ┌──────────┐    ┌──────────┐  ┌──────────┐  ┌──────────┐          │ │
│   │   │ UIPath   │    │Playwright│  │Private   │  │ Public   │          │ │
│   │   │ Executor │    │ Executor │  │API v2    │  │ API      │          │ │
│   │   │          │    │          │  │Executor  │  │ Executor │          │ │
│   │   │ (Backup) │    │ (Auth)   │  │(Primary) │  │ (When    │          │ │
│   │   │          │    │          │  │          │  │available)│          │ │
│   │   └──────────┘    └──────────┘  └──────────┘  └──────────┘          │ │
│   │                                                                      │ │
│   └──────────────────────────────────────────────────────────────────────┘ │
│                                                                          │
│   Why Strategy Pattern?                                                  │
│   • Swap executors without changing domain logic                         │
│   • Easy fallback: just change ExecutorType in config                    │
│   • New integrations (Azure, GCP) = new executor, same interface         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Pitch**: "The Orchestration Layer uses the Strategy Pattern for executor selection. Jobs come from the outbox, and the JobConfig Registry decides which executor to use. When AWS changed their APIs, I switched from Private API to UIPath fallback by changing a config flag - no code changes. This pattern also meant Azure and GCP integrations just needed new executors implementing the same interface."

---

### Layer 4: Execution Layer (Connection + Adapter)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          EXECUTION LAYER                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌───────────────────────────────────────────────────────────────────┐ │
│   │                      CONNECTION LAYER                              │ │
│   │              (How we get authenticated session)                    │ │
│   │                                                                     │ │
│   │   ┌───────────┐    ┌───────────────┐    ┌──────────────────────┐  │ │
│   │   │ Customer  │───▶│ AWS STS       │───▶│ Federation URL       │  │ │
│   │   │ IAM Role  │    │ AssumeRole    │    │ (Console login link) │  │ │
│   │   └───────────┘    └───────────────┘    └──────────┬───────────┘  │ │
│   │                                                     │              │ │
│   │                                                     ▼              │ │
│   │                                         ┌──────────────────────┐  │ │
│   │                                         │ Playwright Browser   │  │ │
│   │                                         │ (Headless Chrome)    │  │ │
│   │                                         └──────────┬───────────┘  │ │
│   │                                                     │              │ │
│   │                                                     ▼              │ │
│   │                                         ┌──────────────────────┐  │ │
│   │                                         │ Intercept XHR        │  │ │
│   │                                         │ Intercept XHR &      │  │ │
│   │                                         │ Capture ALL Headers  │  │ │
│   │                                         │ (not cherry-picked)  │  │ │
│   │                                         │                      │  │ │
│   │                                         └──────────┬───────────┘  │ │
│   │                                                     │              │ │
│   │                                                     ▼              │ │
│   │                                         ┌──────────────────────┐  │ │
│   │                                         │ Cache in Redis       │  │ │
│   │                                         │ (Encrypted via KMS)  │  │ │
│   │                                         │ TTL: 59 minutes      │  │ │
│   │                                         └──────────────────────┘  │ │
│   └───────────────────────────────────────────────────────────────────┘ │
│                                                                          │
│   ┌───────────────────────────────────────────────────────────────────┐ │
│   │                        ADAPTER LAYER                               │ │
│   │               (How we call AWS private APIs)                       │ │
│   │                                                                     │ │
│   │   ┌──────────────┐    ┌──────────────┐    ┌──────────────────┐    │ │
│   │   │ Get Headers  │───▶│ Build Request│───▶│ Rate Limiter     │    │ │
│   │   │ from Cache   │    │ + CSRF Token │    │ (4 req/s/seller) │    │ │
│   │   └──────────────┘    └──────────────┘    └────────┬─────────┘    │ │
│   │                                                     │              │ │
│   │                                                     ▼              │ │
│   │                                           ┌──────────────────┐    │ │
│   │                                           │ Call Private API │    │ │
│   │                                           └────────┬─────────┘    │ │
│   │                                                     │              │ │
│   │              ┌──────────────────────────────────────┼────────────┐│ │
│   │              ▼                                      ▼            ││ │
│   │   ┌──────────────────┐                    ┌──────────────────┐  ││ │
│   │   │ Sync Response    │                    │ Async ChangeSet  │  ││ │
│   │   │ (Direct result)  │                    │ (Poll every 20s) │  ││ │
│   │   └──────────────────┘                    └──────────────────┘  ││ │
│   │                                                                  ││ │
│   │   Retry Policy: Exponential backoff with jitter                  ││ │
│   │   Error Classification: Retryable (429, 5xx) vs Terminal (400)   ││ │
│   └───────────────────────────────────────────────────────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

**Pitch**: "The Execution Layer has two parts. The **Connection Layer** solves authentication - we use AWS STS to get a Federation URL, navigate with Playwright, intercept XHR requests to capture session tokens, and cache them encrypted in Redis. The **Adapter Layer** uses those credentials to call AWS private APIs, with rate limiting and retry logic. This separation means if AWS changes their auth mechanism, I only touch the Connection Layer."

---

### Complete System: End-to-End Flow

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        END-TO-END FLOW: CREATE PRIVATE OFFER                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────┐        ┌─────────────────────────────────────────────────────────┐ │
│  │ Client  │───────▶│ 1. API LAYER                                            │ │
│  │ Request │        │    ├─ Validate input                                    │ │
│  │ + Key   │        │    ├─ Check Idempotency (X-Idempotency-Key → Redis)     │ │
│  └─────────┘        │    └─ Return early if duplicate                         │ │
│                     └──────────────────────────┬──────────────────────────────┘ │
│                                                │                                 │
│                                                ▼                                 │
│                     ┌─────────────────────────────────────────────────────────┐ │
│                     │ 2. DOMAIN LAYER                                          │ │
│                     │    ├─ Create AWSPrivateOffer entity                     │ │
│                     │    ├─ State: DRAFT → SUBMITTING                         │ │
│                     │    └─ Transactional Outbox: Save offer + event (atomic) │ │
│                     └──────────────────────────┬──────────────────────────────┘ │
│                                                │                                 │
│                     ┌──────────────────────────┴──────────────────────────────┐ │
│                     │ OUTBOX PUBLISHER (Background Process)                    │ │
│                     │    └─ Poll outbox → Publish to Celery → Mark published  │ │
│                     └──────────────────────────┬──────────────────────────────┘ │
│                                                │                                 │
│                                                ▼                                 │
│                     ┌─────────────────────────────────────────────────────────┐ │
│                     │ 3. ORCHESTRATION LAYER                                   │ │
│                     │    ├─ Celery Worker picks up job                        │ │
│                     │    ├─ JobConfig → Resolve ExecutorType                  │ │
│                     │    └─ Strategy Pattern → Select Private API Executor    │ │
│                     └──────────────────────────┬──────────────────────────────┘ │
│                                                │                                 │
│                                                ▼                                 │
│                     ┌─────────────────────────────────────────────────────────┐ │
│                     │ 4. EXECUTION LAYER                                       │ │
│                     │    ├─ Connection: Get/refresh session from cache        │ │
│                     │    ├─ Adapter: Build request, add CSRF token            │ │
│                     │    ├─ Rate limit → Call AWS Private API                 │ │
│                     │    └─ Handle response (sync or async changeset)         │ │
│                     └──────────────────────────┬──────────────────────────────┘ │
│                                                │                                 │
│            ┌───────────────────────────────────┴───────────────────────────────┐│
│            ▼                                                                    ▼│
│  ┌─────────────────────┐                                    ┌─────────────────┐ │
│  │ SYNC RESPONSE       │                                    │ ASYNC CHANGESET │ │
│  │ Update offer state  │                                    │ Poll every 20s  │ │
│  │ State: ACTIVE       │                                    │ Max 135 attempts│ │
│  └─────────────────────┘                                    │ (~45 min)       │ │
│                                                              └────────┬────────┘ │
│                                                                       │          │
│                                                                       ▼          │
│                                                    ┌──────────────────────────┐ │
│                                                    │ COMPLETE                  │ │
│                                                    │ Update offer → ACTIVE    │ │
│                                                    │ Notify domain handler    │ │
│                                                    └──────────────────────────┘ │
│                                                                                  │
├─────────────────────────────────────────────────────────────────────────────────┤
│ OBSERVABILITY: Datadog APM tracing → Metrics → PagerDuty alerts                │
│ FALLBACK: If Private API fails → Switch to UIPath executor (config change)      │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## Part 3: Deep Dive Questions & Answers

### Question 1: Authentication Architecture

**Interviewer**: "Walk me through the authentication architecture."

**Ideal Answer**:

> "When customers onboard to Clazar, we install a CloudFormation stack in their AWS account that creates an IAM role we can assume.
>
> For private API authentication, **I** designed a layered approach:
>
> **Connection Layer Flow**:
> 1. Use AWS STS AssumeRole to get temporary credentials
> 2. Generate Federation URL - a programmatic URL that logs into AWS Console
> 3. Playwright navigates to Federation URL, then to Private Offers page
> 4. Intercept XHR requests and capture ALL headers (not cherry-picked - we learned the hard way when AWS added new required headers)
> 5. Encrypt headers using AWS KMS, cache in Redis with 59-minute TTL
>
> **Why this separation matters**: Connection Layer only knows how to get credentials. Adapter Layer only knows how to use them. If AWS changes their auth mechanism, I only touch Connection Layer."

---

### Question 2: Why Transactional Outbox?

**Interviewer**: "You mentioned transactional outbox. Why was that necessary?"

**Ideal Answer**:

> "Three months in, I discovered a dual-write problem. Our flow was:
> 1. Save offer to database
> 2. Publish job to Celery
>
> If we crashed between steps 1 and 2, the offer was stuck in 'SUBMITTING' forever. The job was lost.
>
> **Solution**: Transactional Outbox. In a single database transaction, I save both the offer AND an OutboxEvent. A separate publisher process polls the outbox table and publishes to Celery.
>
> **If we crash**: 
> - Before commit → nothing saved, clean state
> - After commit → outbox event survives, publisher picks it up on restart
>
> This gives exactly-once semantics without distributed transactions."

---

### Question 3: Why Idempotency?

**Interviewer**: "Tell me about the idempotency issue."

**Ideal Answer**:

> "A customer clicked 'Create' twice quickly. We created two identical private offers - which shouldn't be possible.
>
> **Root cause**: No deduplication at the API layer.
>
> **Fix**: Require clients to send an `X-Idempotency-Key` header with each request - typically a UUID they generate. We check this key against Redis (24-hour TTL). If the key exists, we return the previous response instead of creating a new offer.
>
> **Why client-provided keys?** The client knows their intent. If they're retrying a failed request, they reuse the same key. If they genuinely want to create two offers, they use different keys. This is the pattern Stripe uses for their APIs.
>
> **Extended pattern**: The idempotency key propagates through the entire system. Orchestration layer uses it to correlate jobs. Adapter layer includes it in the changeset for AWS-side deduplication.
>
> **Lesson**: Idempotency should be designed upfront, not added after an incident."

---

### Question 4: API Changes & Incident Response

**Interviewer**: "You're operating on undocumented APIs. Did AWS ever change them?"

**Ideal Answer**:

> "Yes. Saturday night, AWS changed their private APIs.
>
> **Detection** (proactive, not reactive):
> - Synthetic tests running every 6 hours across multiple customer accounts
> - Why multiple? AWS does A/B testing - our account might not see changes that affect customers
>
> **Timeline**:
> - T+0: Synthetic tests fail, PagerDuty alert
> - T+30: Diagnosed as API structure change
> - T+60: UIPath fallback deployed (just needed UI element remapping)
> - T+12h: Private API v2 support implemented
>
> **Why fallback worked**: Strategy Pattern. Switching from Private API executor to UIPath executor was a config change, not a code rewrite."

---

### Question 5: Disagreement with Team Member

**Interviewer**: "Tell me about a disagreement on this project."

**Ideal Answer**:

> "During design review, a team member raised a security concern: 'Don't cache credentials in Redis. If Redis is compromised, all customer credentials are exposed.'
>
> **My position**: Caching is necessary for performance. The Connection Layer uses Playwright which takes 1-2 seconds.
>
> **Resolution**: I proposed encrypting credentials with AWS KMS before caching. Redis stores encrypted blobs meaningless without KMS access.
>
> **Outcome**: Both concerns addressed. The compromise made the system more secure than either original proposal."

---

### Question 6: What You Got Wrong

**Interviewer**: "What did you learn the hard way?"

**Ideal Answer**:

> "Two things:
>
> **1. Idempotency should be designed upfront** - I learned from a customer creating duplicate offers. Should have been day-one requirement.
>
> **2. Test where your customers are** - Our synthetic tests ran in our account. AWS changed APIs via A/B testing. Our tests passed, customer jobs failed. Fix: randomized testing across customer accounts.
>
> **Broader lesson**: Both were predictable failure modes. I now include idempotency and representative testing in initial design, not as fixes."

---

## Part 4: Key Numbers to Memorize

| Metric | Value |
|--------|-------|
| Daily volume | 50+ private offers |
| Total customers | 100+ (including 20+ enterprise) |
| Latency improvement | 15 min → 5 min (3x faster) |
| First-to-market advantage | 18 months before AWS public APIs |
| Session TTL | 59 minutes (refresh before 60 min expiry) |
| Rate limit | 4 requests/second per seller |
| Polling interval | 20 seconds |
| Max polling attempts | 135 (~45 minutes) |
| Incident response | 1 hour (fallback), 12 hours (full fix) |
| Framework reuse | Became foundation for Azure + GCP integrations |

---

## Part 5: Common Mistakes to Avoid

| Mistake | Bad | Good |
|---------|-----|------|
| Using "We" | "We designed the authentication layer..." | "I designed the authentication layer. My team implemented adapters based on patterns I established." |
| Burying complexity | "We somehow intercepted headers..." | "The hardest part was authentication. I designed Federation URL + Playwright approach to capture session tokens..." |
| Rambling | 8 minutes of stream-of-consciousness | 3-4 minute structured overview, then pause for questions |
| Defensive risk framing | "We weren't doing anything illegal..." | "This was a calculated business decision. We assessed ToS, built fallbacks, got executive buy-in." |
| Missing architecture story | Jumping to implementation details | "Let me first explain the 4-layer architecture, then dive into any layer you're curious about." |

---

## Part 6: Technical Terms Cheat Sheet

| Term | What It Means | When to Use |
|------|---------------|-------------|
| **Federation URL** | Programmatic URL that logs into AWS Console without username/password | Explaining authentication |
| **AssumeRole** | AWS API to get temporary credentials for another account | Explaining customer onboarding |
| **ChangeSet** | AWS's async operation pattern - returns ticket ID, poll for completion | Explaining async processing |
| **Strategy Pattern** | Design pattern for swappable executors | Explaining fallback architecture |
| **Transactional Outbox** | Pattern ensuring DB write and job queue happen atomically | Explaining crash recovery |
| **Idempotency Key** | Client-provided UUID sent in header to detect and dedupe retries | Explaining duplicate prevention |
| **Connection Layer** | Component responsible for getting credentials | Explaining separation of concerns |
| **Adapter Layer** | Component responsible for using credentials to make API calls | Explaining separation of concerns |

---

## Part 7: Questions to Ask the Interviewer

### Strong Questions

1. "What's the most complex technical challenge your team has tackled recently?"
2. "How does Stripe think about backwards compatibility when evolving APIs?"
3. "What does success look like for this role in the first 6 months?"
4. "How do you balance shipping quickly with Stripe's high reliability bar?"

---

## Part 8: Final Checklist

- [ ] Practice 3-4 minute project walkthrough (record yourself)
- [ ] Lead with the 5 complexity dimensions
- [ ] Explain layers before showing full diagram
- [ ] Memorize key numbers (50+ daily, 100+ customers, 18 months)
- [ ] Prepare Transactional Outbox and Idempotency explanations
- [ ] Have incident timeline ready (T+0 → T+30 → T+60 → T+12h)
- [ ] Read 2-3 Stripe engineering blog posts

---

*Document prepared based on mock interview session. Practice the layered explanation until it feels natural.*
