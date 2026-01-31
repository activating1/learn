# AWS Private API Integration - Hiring Manager Interview Prep

## Table of Contents
1. [Project Overview & Problem Statement](#project-overview--problem-statement)
2. [Production-Grade Architecture Proposal](#production-grade-architecture-proposal)
   - [Part 1: High-Level Architecture - Main Flow](#part-1-high-level-architecture---main-flow)
   - [Part 2: The Four Executor Strategies](#part-2-the-four-executor-strategies)
   - [Part 3: Private API Strategy - Deep Dive](#part-3-private-api-strategy---deep-dive)
     - [Security Design](#-security-design)
     - [Scalability Design](#-scalability-design)
     - [Reliability Design](#-reliability-design)
     - [Availability Design](#-availability-design)
     - [Observability Design](#-observability-design)
     - [Transactional Outbox Pattern](#-transactional-outbox-pattern-consistency-guarantee)
3. [Technical Architecture Questions & Answers](#technical-architecture-questions--answers)
4. [Behavioral Interview Questions & Answers](#behavioral-interview-questions--answers)
5. [Additional Hiring Manager Questions (Rippling-Style + Popular)](#additional-hiring-manager-questions-rippling-style--popular)
6. [Career Aspiration Questions](#career-aspiration-questions)

---

## Project Overview & Problem Statement

### The Challenge
AWS Marketplace did not provide public APIs for Private Offer creation, update, and management operations. This was a critical blocker for Clazar's core value proposition - enabling enterprise customers to manage their AWS Marketplace private offers programmatically through our SaaS platform.

### Business Impact
- **Revenue Blocker**: Without Private Offer automation, customers had to manually create offers in AWS Console
- **Time-to-Value**: Manual process could take 15-30 minutes per offer; automated solution reduces to seconds
- **Scale**: Customers managing 100+ private offers monthly needed automation
- **Competitive Advantage**: First-mover advantage in private offer automation

### Solution Approach
We reverse-engineered AWS Marketplace's internal APIs (used by their web console) and built a reliable integration layer that:
1. Authenticates using browser session simulation (Playwright)
2. Captures authentication tokens and CSRF headers
3. Makes API calls mimicking the console's behavior
4. Handles asynchronous ChangeSets with polling mechanisms

---

## Part 1: High-Level Architecture - Main Flow

This diagram shows the end-to-end flow with Celery as the orchestration layer and a **Strategy Pattern** for executor selection.

```mermaid
flowchart TB
    subgraph "API Layer"
        API[REST API]
        Validator[Input Validator]
        Idempotency[Idempotency Service]
    end

    subgraph "Domain Layer"
        Model[AWSPrivateOffer Model]
        InputBuilder[Input Builder]
        StateMachine[State Machine]
    end

    subgraph "Orchestration"
        Accessor[AWSMarketplaceAccessor]
        JobFactory[Job Factory]
    end

    subgraph "Celery Infrastructure"
        Broker[(Redis Broker)]
        
        subgraph "Worker Pool"
            W1[Worker: Offers]
            W2[Worker: Agreements]
            W3[Worker: Analytics]
        end
        
        subgraph "Job Engine"
            Job[Job Object]
            Config[JobConfig Registry]
            
            Strategy{Executor<br/>Strategy<br/>Pattern}
        end
        
        subgraph "Output Pipeline"
            Cleaner[Output Cleaner]
            Handler[Domain Handler]
        end
    end

    subgraph "Executor Strategies"
        E1[Strategy 1:<br/>UIPath]
        E2[Strategy 2:<br/>Playwright]
        E3[Strategy 3:<br/>Private API]
        E4[Strategy 4:<br/>Public API]
    end

    subgraph "AWS Marketplace"
        Console[AWS Console<br/>Private APIs]
        Official[AWS Public APIs<br/>Catalog + Agreement]
    end

    subgraph "Async Processing"
        Polling[ChangeSet<br/>Polling Task]
    end

    subgraph "Observability"
        Tracer[Datadog APM]
        Metrics[Prometheus]
        Alerts[PagerDuty]
    end

    %% Future Patterns (kept for reference)
    subgraph "Future: Consistency Patterns"
        direction LR
        Outbox[(Transactional<br/>Outbox)]
        Saga[Saga<br/>Orchestrator]
    end

    %% Main Flow
    API --> Validator --> Idempotency
    Idempotency --> Model --> InputBuilder --> Accessor
    Accessor --> JobFactory --> Broker
    
    Broker --> W1 & W2 & W3
    W1 --> Job --> Config --> Strategy
    
    Strategy -->|ExecutorType.UIPATH| E1
    Strategy -->|ExecutorType.PLAYWRIGHT| E2
    Strategy -->|ExecutorType.PRIVATE_API_V2| E3
    Strategy -->|ExecutorType.PUBLIC_API| E4
    
    E1 & E2 & E3 --> Console
    E4 --> Official
    
    E1 & E2 & E3 & E4 --> Cleaner --> Handler --> Model
    
    Handler -.->|Async ChangeSet| Polling
    Polling -.->|Poll every 20s| E3
    Polling -.->|Complete| Handler

    %% Observability
    Job --> Tracer --> Metrics --> Alerts
    
    %% Future patterns (no arrows, just visual reminder)
    Outbox ~~~ Saga
```

### Flow Explanation

| Step | Component | Responsibility |
|------|-----------|----------------|
| 1 | **API Layer** | Validate input, check idempotency, return early if duplicate |
| 2 | **Domain Layer** | Create/update AWSPrivateOffer entity, build typed input arguments |
| 3 | **Orchestration** | Create Job object with ExecutorType, dispatch to Celery |
| 4 | **Celery Broker** | Persist job, route to appropriate worker pool |
| 5 | **Job Engine** | Resolve JobConfig, select Executor Strategy based on ExecutorType |
| 6 | **Executor Strategy** | Execute operation via chosen integration path |
| 7 | **Output Pipeline** | Clean/transform response, invoke domain handler |
| 8 | **Async Polling** | For changeset-based operations, poll until completion |
| 9 | **Observability** | Trace, measure, alert throughout the flow |

---

## Part 2: The Four Executor Strategies

The system uses the **Strategy Pattern** to support multiple execution paths. Each strategy handles authentication and API calls differently.

```mermaid
flowchart LR
    subgraph "Job Engine"
        Config[JobConfig<br/>Registry]
        Router{ExecutorType<br/>Router}
    end

    subgraph "Strategy 1: UIPath"
        UIPath[UIPathExecutor]
        UIOrch[UIPath<br/>Orchestrator]
        UIBot[RPA Bot]
        UINote[/"Legacy path<br/>Screen scraping<br/>Complex multi-page flows"/]
    end

    subgraph "Strategy 2: Playwright"
        PW[PlaywrightExecutor]
        Browser[Headless<br/>Chrome]
        PWNote[/"Browser automation<br/>Auth header capture<br/>Analytics downloads"/]
    end

    subgraph "Strategy 3: Private API"
        PrivAPI[PrivateAPIV2Executor]
        AuthClient[Auth Client<br/>+ Cache]
        APIClient[Private API<br/>Client]
        PrivNote[/"Reverse-engineered APIs<br/>Offer CRUD operations<br/>Primary path for offers"/]
    end

    subgraph "Strategy 4: Public API"
        PubAPI[PublicAPIExecutor]
        CatalogClient[AWS Catalog<br/>Client]
        AgreementClient[AWS Agreement<br/>Client]
        PubNote[/"Official AWS APIs<br/>Agreements, ChangeSets<br/>Most reliable"/]
    end

    subgraph "AWS"
        Console[AWS Console<br/>Backend]
        CatalogAPI[Catalog API]
        AgreementAPI[Agreement API]
    end

    Config --> Router
    
    Router -->|UIPATH| UIPath --> UIOrch --> UIBot --> Console
    Router -->|PLAYWRIGHT| PW --> Browser --> Console
    Router -->|PRIVATE_API_V2| PrivAPI --> AuthClient --> APIClient --> Console
    Router -->|PUBLIC_API| PubAPI --> CatalogClient --> CatalogAPI
    PubAPI --> AgreementClient --> AgreementAPI
```

### Strategy Comparison Matrix

| Strategy | ExecutorType | When Used | How It Works | Pros | Cons |
|----------|-------------|-----------|--------------|------|------|
| **UIPath** | `UIPATH` | Legacy complex flows requiring multi-page navigation | RPA bot on UIPath Orchestrator performs screen scraping | Handles complex UI flows | Slow (30-60s), brittle, expensive |
| **Playwright** | `PLAYWRIGHT` | Auth capture, Analytics sync, file downloads | Headless Chrome automation with request interception | Flexible, can download files | Requires browser, resource heavy |
| **Private API V2** | `PRIVATE_API_V2` | **Primary path** for Offer CRUD, Product sync | Reverse-engineered REST APIs with session auth | Fast (2-5s), reliable | Undocumented, may break |
| **Public API** | `PUBLIC_API` | Agreements, ChangeSets, Resale Auth | Official AWS SDK (boto3) with IAM auth | Stable, documented | Limited operations available |

### Job Type → Strategy Mapping

```python
DEFAULT_EXECUTOR_MAPPING = {
    # Private API V2 Strategy (Primary for offers)
    MarketplaceJobType.AWS_PRIVATE_OFFERS_SYNC: ExecutorType.PRIVATE_APIS_V2,
    MarketplaceJobType.AWS_PRIVATE_OFFER_CREATE: ExecutorType.PRIVATE_APIS_V2,  
    MarketplaceJobType.AWS_PRIVATE_OFFER_UPDATE: ExecutorType.PRIVATE_APIS_V2,
    MarketplaceJobType.AWS_FREE_TRIAL_OFFERS_SYNC: ExecutorType.PRIVATE_APIS_V2,
    MarketplaceJobType.AWS_PRODUCT_DETAILS_SYNC: ExecutorType.PRIVATE_APIS_V2,
    
    # Public API Strategy (Agreements & ChangeSets)
    MarketplaceJobType.AWS_AGREEMENTS_SYNC: ExecutorType.PUBLIC_APIS,
    MarketplaceJobType.GET_AWS_CHANGE_SET_DETAILS: ExecutorType.PUBLIC_APIS,
    MarketplaceJobType.AWS_RESALE_AUTHORIZATION_OPPORTUNITY_CREATE: ExecutorType.PUBLIC_APIS,
    
    # Playwright Strategy (Analytics)
    MarketplaceJobType.AWS_INSIGHTS_SYNC: ExecutorType.PLAYWRIGHT,
    MarketplaceJobType.AWS_FINANCE_BILLED_REVENUE_SYNC: ExecutorType.PLAYWRIGHT,
}
```

---

## Part 3: Private API Strategy - Deep Dive

The Private API strategy is our **primary execution path** for private offer operations. This section covers how we make it **scalable, reliable, available, and secure**.

### Private API Architecture

```mermaid
flowchart TB
    subgraph "Entry Point"
        Executor[PrivateAPIV2Executor]
    end

    subgraph "Authentication Layer"
        AuthClient[AWSMarketplacePrivateAPIAuthClient]
        
        subgraph "Credential Caching"
            Cache[(Redis Cache)]
            CacheKey["Key: seller_id + tab_name"]
            TTL["TTL: 59 minutes"]
        end
        
        subgraph "Session Capture"
            Playwright[Playwright Browser]
            STS[AWS STS<br/>AssumeRole]
            Federation[Federation URL]
            HeaderCapture[XHR Header<br/>Interception]
        end
    end

    subgraph "API Client Layer"
        APIClient[AWSMarketplacePrivateAPIClient]
        
        subgraph "Resilience"
            CircuitBreaker[Circuit Breaker]
            RateLimiter[Rate Limiter<br/>4/s per seller]
            RetryPolicy[Retry Policy<br/>Exponential Backoff]
        end
        
        subgraph "Request Building"
            HeaderGen[Header Generator]
            CSRFToken[CSRF Token]
            ChangeSetBuilder[ChangeSet Builder]
        end
    end

    subgraph "Operations"
        CreateOffer[Create Offer]
        UpdateOffer[Update Offer]
        SyncOffer[Sync Offers]
        UploadEULA[Upload EULA]
        MergeEULA[Merge EULA]
    end

    subgraph "AWS Marketplace Console Backend"
        OffersAPI["Offers API"]
        RequestsAPI["Requests API"]
        EulaAPI["EULA API"]
    end

    subgraph "Async Processing"
        PollingTask[poll_aws_change_set_status]
        PollingConfig["Retry: 20s delay<br/>Max: 135 attempts<br/>≈ 45 minutes"]
    end

    subgraph "Output Processing"
        ResponseValidator[Response Validator]
        OutputTransformer[Output Transformer]
        DomainHandler[Domain Handler]
    end

    subgraph "Observability"
        Tracer[Distributed Tracer]
        Metrics[Metrics Collector]
        ErrorClassifier[Error Classifier]
    end

    %% Flow
    Executor --> AuthClient
    
    AuthClient --> Cache
    Cache -->|Miss| STS --> Federation --> Playwright
    Playwright --> HeaderCapture --> Cache
    Cache -->|Hit| AuthClient
    
    AuthClient --> APIClient
    APIClient --> CircuitBreaker --> RateLimiter --> RetryPolicy
    
    RetryPolicy --> HeaderGen --> CSRFToken
    CSRFToken --> ChangeSetBuilder
    
    ChangeSetBuilder --> CreateOffer & UpdateOffer & SyncOffer & UploadEULA
    
    CreateOffer --> OffersAPI
    UpdateOffer --> OffersAPI
    SyncOffer --> OffersAPI
    UploadEULA --> EulaAPI
    MergeEULA --> EulaAPI
    
    OffersAPI --> ResponseValidator --> OutputTransformer --> DomainHandler
    
    DomainHandler -.->|Async| PollingTask
    PollingTask --> RequestsAPI
    PollingTask -->|Complete| DomainHandler
    
    APIClient --> Tracer --> Metrics
    ResponseValidator --> ErrorClassifier
```

---

### 🔐 Security Design

| Concern | Current Implementation | Production Enhancement |
|---------|----------------------|----------------------|
| **Credential Storage** | In-memory Redis cache | Encrypted at rest (AES-256), envelope encryption with KMS |
| **Session Lifetime** | 59 min TTL (AWS max is 60) | Dynamic TTL based on activity, force-refresh on anomaly |
| **Access Control** | Per-seller IAM roles | Least-privilege roles, audit logging for all role assumptions |
| **CSRF Tokens** | Captured per request | Token rotation, validation before use |
| **Network Security** | HTTPS only | Certificate pinning, no proxy support |

---

### 🚀 Scalability Design

| Dimension | Current Implementation | Production Enhancement |
|-----------|----------------------|----------------------|
| **Concurrency** | Single worker per queue | Horizontal pod autoscaling based on queue depth |
| **Per-Seller Throughput** | 4 req/s rate limit | Adaptive rate limiting based on 429 responses |
| **Session Reuse** | Single session per seller | Session pool with 3 pre-warmed sessions |
| **Batching** | Sequential offer sync | Batch APIs where available, parallel execution |

---

### 🛡️ Reliability Design

| Concern | Current Implementation | Production Enhancement |
|---------|----------------------|----------------------|
| **Retry Strategy** | Fixed delay, 3 retries | Exponential backoff with jitter, error-specific policies |
| **Circuit Breaker** | None | Trip after 5 failures, half-open after 60s |
| **Timeout Handling** | Request-level only | End-to-end timeout with graceful degradation |
| **Idempotency** | None | Client token in changeset, deduplication layer |

---

### ⚡ Availability Design

| Concern | Current Implementation | Production Enhancement |
|---------|----------------------|----------------------|
| **Auth Failure Handling** | Request fails, user waits | Pre-warmed session pool, background refresh |
| **Degraded Mode** | Full failure | Fallback to Public API where possible |
| **Health Checks** | None | Proactive session validation, AWS API health probe |
| **Multi-Region** | Single region | Playwright workers in multiple regions |

---

### 📊 Observability Design

**Key Metrics to Track:**

| Metric | Type | Alert Threshold |
|--------|------|-----------------|
| `aws.private_api.request.success` | Counter | - |
| `aws.private_api.request.error` | Counter | > 5% of requests |
| `aws.private_api.request.throttled` | Counter | > 10 in 5 min |
| `aws.private_api.request.latency` | Histogram | P99 > 10s |
| `aws.private_api.auth.refresh` | Counter | > 2 per hour per seller |
| `aws.private_api.circuit.open` | Gauge | > 0 for > 5 min |
| `aws.private_api.session_pool.size` | Gauge | < 2 |
| `aws.private_api.changeset.poll_count` | Histogram | P99 > 50 polls |

---

### 🎯 Component Summary: Private API Strategy

```
┌────────────────────────────────────────────────────────────────────────────────┐
│                      PRIVATE API STRATEGY - COMPONENT STACK                     │
├─────────────────┬──────────────────────────────────────────────────────────────┤
│ Layer           │ Components                                                    │
├─────────────────┼──────────────────────────────────────────────────────────────┤
│ SECURITY        │ • Encrypted credential cache (AES-256 + KMS)                 │
│                 │ • Per-seller IAM role assumption                             │
│                 │ • CSRF token management                                       │
│                 │ • Audit logging                                               │
├─────────────────┼──────────────────────────────────────────────────────────────┤
│ SCALABILITY     │ • Session pool with pre-warming                              │
│                 │ • Adaptive rate limiting                                      │
│                 │ • Horizontal pod autoscaling                                  │
│                 │ • Batch execution support                                     │
├─────────────────┼──────────────────────────────────────────────────────────────┤
│ RELIABILITY     │                │
│                 │ • Exponential backoff with jitter                            │
│                 │ • Idempotency via client tokens                              │
│                 │ • Error classification & smart retry                          │
├─────────────────┼──────────────────────────────────────────────────────────────┤
│ AVAILABILITY    │ • Pre-warmed auth sessions (3 per seller)                    │
│                 │ • Background session refresh (15 min before expiry)          │
│                 │ • Fallback to Public API where supported                     │
│                 │ • Health probes for degraded mode                            │
├─────────────────┼──────────────────────────────────────────────────────────────┤
│ OBSERVABILITY   │ • Distributed tracing (Datadog APM)                          │
│                 │ • Request/error/latency metrics                              │
│                 │ • Alerting on SLO breaches                                   │
│                 │ • Error classification for debugging                          │
└─────────────────┴──────────────────────────────────────────────────────────────┘
```

---

### 📦 Transactional Outbox Pattern (Consistency Guarantee)

The Transactional Outbox pattern solves the **dual-write problem** - ensuring that when we save an entity to the database AND need to publish a job to Celery, both happen atomically.

**The Problem:**
```
Current Flow (Unsafe):
1. Save AWSPrivateOffer to DB           ✓ Committed
2. Publish job to Celery                ✗ App crashes here!
   → Job is LOST, offer stuck in "SUBMITTING" forever
```

**The Solution:**

```python
class PrivateOfferCreationService:
    """
    Uses transactional outbox to guarantee job creation.
    Both the offer and the outbox event are saved in the SAME database transaction.
    """
    
    @transaction.atomic
    def create_and_submit(self, offer_data: dict) -> AWSPrivateOffer:
        # Step 1: Create offer in same transaction as outbox entry
        offer = AWSPrivateOffer.objects.create(**offer_data)
        
        # Step 2: Write to outbox table (same transaction!)
        OutboxEvent.objects.create(
            aggregate_type='AWSPrivateOffer',
            aggregate_id=str(offer.id),
            event_type='CREATION_REQUESTED',
            payload=offer.to_job_payload(),
            created_at=timezone.now()
        )
        
        # Transaction commits BOTH or NEITHER
        return offer


# Separate background process (Outbox Publisher)
class OutboxPublisher:
    """
    Polls outbox table and publishes events to Celery.
    Runs as a separate process/cron job.
    """
    
    def publish_pending_events(self):
        # Get unpublished events
        events = OutboxEvent.objects.filter(
            published_at__isnull=True
        ).order_by('created_at')[:100]
        
        for event in events:
            try:
                # Publish to Celery
                self._dispatch_to_celery(event)
                
                # Mark as published
                event.published_at = timezone.now()
                event.save()
                
            except Exception as e:
                log.error("Failed to publish event", event_id=event.id)
                # Will retry on next poll
```

**Why This Works:**
- **Atomicity**: Offer + Outbox event are in same DB transaction
- **Guaranteed Delivery**: If offer exists, outbox event exists
- **Idempotent Publishing**: Outbox publisher can safely retry
- **Crash Recovery**: After restart, publisher picks up where it left off

**Pitch:**
> "The Transactional Outbox solves the dual-write problem. Currently, we save to DB then publish to Celery - but what if we crash between those two operations? With the outbox pattern, we save entity + outbox event in the same transaction. A separate publisher process reads the outbox and publishes to Celery. This gives us exactly-once semantics without distributed transactions."

---
