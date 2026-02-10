# AWS Private API Project - Technical Deep Dive

---

## Executive Summary

| Aspect | Details |
|--------|---------|
| **Role** | Tech Lead |
| **Company** | Clazar (AWS Marketplace SaaS Platform) |
| **Problem** | AWS had no public API for Private Offer automation |
| **Solution** | Reverse-engineered AWS Console's internal APIs using Federation URL + Playwright |
| **Scale** | 50+ private offers processed daily |
| **Customers** | 100+ total customers including 20+ enterprise accounts |
| **Speed** | 15 min → 5 min (3x improvement including async processing) |
| **Business Impact** | 18 months first-to-market, became framework for all cloud integrations |

---



## Project Overview & Problem Statement

### The Challenge
AWS Marketplace did not provide public APIs for Private Offer creation, update, and management operations. This was a critical blocker for Clazar's core value proposition - enabling enterprise customers to manage their AWS Marketplace private offers programmatically through our SaaS platform.

### Business Impact
- **Revenue Blocker**: Without Private Offer automation, customers had to manually create offers in AWS Console
- **Time-to-Value**: Manual process took 15+ minutes per offer; automated solution reduced to ~5 minutes (including async processing)
- **Scale**: Customers managing 50+ private offers daily needed automation
- **Competitive Advantage**: 18 months first-mover advantage before AWS released public APIs
- **Framework Reuse**: Architecture became foundation for Azure and GCP integrations

### Solution Approach
I reverse-engineered AWS Marketplace's internal APIs (used by their web console) and built a reliable integration layer that:
1. Authenticates using browser session simulation (Playwright + Federation URLs)
2. Captures authentication tokens and CSRF headers
3. Makes API calls mimicking the console's behavior
4. Handles asynchronous ChangeSets with polling mechanisms
5. Ensures consistency with Transactional Outbox and Idempotency patterns

---

## System Architecture: Layer by Layer

Before diving into the full architecture, let me explain each layer separately. This makes it easier to understand how the pieces fit together.

### Layer Overview: The 4-Layer Mental Model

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

**Key Insight**: Each layer has a single responsibility, and layers only communicate through well-defined interfaces. This made it possible to add Azure and GCP integrations without touching domain logic.

---

### Layer 1: Domain Layer (Idempotency + Transactional Outbox)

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

**Why Transactional Outbox?** We had a dual-write problem: saving to DB then publishing to Celery. If we crashed between those operations, jobs were lost. The outbox pattern solves this by saving both in one transaction.

---

### Layer 2: Orchestration Layer (Strategy Pattern)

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

**Why Strategy Pattern?** When AWS changed their APIs, I switched from Private API to UIPath fallback by changing a config flag - no code changes. This pattern also meant Azure and GCP integrations just needed new executors implementing the same interface.

---

### Layer 3: Execution Layer (Connection + Adapter)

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

**Why separate Connection and Adapter?** Connection Layer only knows how to get credentials. Adapter Layer only knows how to use them. If AWS changes their auth mechanism, I only touch Connection Layer.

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

## Detailed Architecture (Mermaid Diagrams)

The following sections provide more detailed views using Mermaid diagrams for those who want to dive deeper.

---

## Private API Flow at a Glance

```mermaid
flowchart LR
    subgraph "1️⃣ Authentication"
        A[Seller Credentials] --> B[Playwright Browser]
        B --> C[AWS Console Login]
        C --> D[Capture Session Tokens]
    end
    
    subgraph "2️⃣ Request Execution"
        D --> E[Build API Request]
        E --> F[Add Auth Headers<br/>x-amz-security-token<br/>x-csrf-token]
        F --> G[Call Private API]
    end
    
    subgraph "3️⃣ Async Processing"
        G --> H{ChangeSet Created?}
        H -->|Yes| I[Poll for Completion]
        I --> J{Status?}
        J -->|SUCCEEDED| K[✅ Extract Result]
        J -->|FAILED| L[❌ Parse Error]
        J -->|IN_PROGRESS| I
        H -->|No| L
    end
    
    subgraph "4️⃣ Reliability Layer"
        M[Rate Limiter<br/>4 req/s per seller]
        O[Retry with Backoff<br/>Transient errors only]
    end
    
    G -.-> M
    L -.-> O
```

**Key Insight:** AWS Console uses internal APIs that aren't documented. We intercept the browser session to capture authentication tokens, then replay API calls with proper headers. The async ChangeSet pattern requires polling until completion.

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
        Metrics[Datadog Metrics]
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
## What Made This Complex

| # | Complexity Area | What I Did |
|---|-----------------|------------|
| 1 | **Solution Discovery** | Spent a week reverse-engineering AWS Console APIs, mapping payloads, understanding auth flow |
| 2 | **Connection Layer** | Designed Federation URL + Playwright approach to capture session tokens programmatically |
| 3 | **Extensible Architecture** | Built Strategy Pattern so new integrations (Azure, GCP) plug in without touching domain logic |
| 4 | **Reliability Engineering** | Implemented proactive monitoring, synthetic tests, UIPath fallback, graceful degradation |
| 5 | **Consistency Patterns** | Added Transactional Outbox for crash recovery, Idempotency to prevent duplicate offers |

---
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
    APIClient --> RateLimiter --> RetryPolicy
    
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

| Concern | What We Built | Why Not Simpler Approach |
|---------|---------------|--------------------------|
| **Credential Storage** | Encrypted at rest (AES-256), envelope encryption with KMS | In-memory Redis cache alone exposes credentials if Redis is compromised |
| **Session Lifetime** | Dynamic TTL based on activity, force-refresh on anomaly | Fixed 59 min TTL causes unnecessary auth failures during active sessions |

---

### 🚀 Scalability Design

| Dimension | What We Built | Why Not Simpler Approach |
|-----------|---------------|--------------------------|
| **Concurrency** | Horizontal pod autoscaling based on queue depth | Single worker per queue creates bottleneck during peak hours |
| **Per-Seller Throughput** | Adaptive rate limiting based on 429 responses | Fixed 4 req/s rate limit wastes capacity for sellers with higher limits |
| **Session Reuse** | Session pool with 3 pre-warmed sessions | Single session per seller causes cold-start delays on first request |
| **Batching** | Batch APIs where available, parallel execution | Sequential offer sync is too slow for bulk operations (15+ min for 100 offers) |

---

### 🛡️ Reliability Design

| Concern | What We Built | Why Not Simpler Approach |
|---------|---------------|--------------------------|
| **Retry Strategy** | Exponential backoff with jitter, error-specific policies | Fixed delay causes thundering herd; same retry for all errors wastes retries on permanent failures |
| **Timeout Handling** | End-to-end timeout with graceful degradation | Request-level only misses cascading timeout issues in async workflows |
| **Idempotency** | Client token in changeset, transactional outbox pattern | Without idempotency, network retries create duplicate offers (we learned this the hard way) |

---

### ⚡ Availability Design

| Concern | What We Built | Why Not Simpler Approach |
|---------|---------------|--------------------------|
| **Auth Failure Handling** | Pre-warmed session pool, background refresh | "Request fails, user waits" approach causes 30-60s delays during auth refresh |
| **Degraded Mode** | Fallback to Public API where possible | Full failure on Private API issues blocks all operations unnecessarily |
| **Health Checks** | Proactive session validation, AWS API health probe | No health checks means we only discover issues when customer requests fail |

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
