# 🏛️ Final HLD

[← Previous: Deep Dives](04-deep-dives.md) | [Back to README →](../README.md)

---

## 1. Complete Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    FINAL ARCHITECTURE                                         │
└──────────────────────────────────────────────────────────────────────────────────────────────┘

  ┌──────────────────────────┐            ┌──────────────────────────┐
  │   Customer Portal        │            │   Reviewer Dashboard     │
  │   (Web / Mobile / API)   │            │   (Internal Web App)     │
  └──────────┬───────────────┘            └──────────┬───────────────┘
             │                                        │
             │    WebSocket (real-time status)        │
             │◄──────────────────────────────────────►│
             │                                        │
             ▼                                        ▼
  ┌──────────────────────────────────────────────────────────────────────────┐
  │                            API Gateway                                    │
  │                    (Auth, Rate Limit, Routing)                            │
  └──────────────────────────────┬───────────────────────────────────────────┘
                                 │
            ┌────────────────────┼─────────────────────┐
            ▼                    ▼                     ▼
  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐
  │  Upload Service  │ │  Review Service  │ │  Status Service  │
  │                  │ │                  │ │                  │
  │ • Generate       │ │ • Get queue      │ │ • Get status     │
  │   presigned URL  │ │   (Redis ZRANGE) │ │   (Redis cache)  │
  │ • Confirm upload │ │ • Start review   │ │ • List documents │
  │ • New version    │ │ • Submit decision│ │ • Audit trail    │
  │ • Batch upload   │ │   (State Machine)│ │ • Download URL   │
  └────────┬─────────┘ │ • Reassign       │ └────────┬─────────┘
           │           │ • Comment        │          │
           │           └────────┬─────────┘          │
           │                    │                     │
           ▼                    ▼                     ▼
  ┌─────────────────────────────────────────────────────────────┐
  │                        DATA STORES                            │
  │                                                               │
  │  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐ │
  │  │  PostgreSQL     │  │  Redis         │  │  Amazon S3     │ │
  │  │  (Source of     │  │  (Hot Layer)   │  │  (File Store)  │ │
  │  │   Truth)        │  │                │  │                │ │
  │  │                 │  │ • Priority     │  │ • Documents    │ │
  │  │ • Documents     │  │   queues       │  │   (presigned   │ │
  │  │ • Assignments   │  │   (Sorted Set) │  │    upload)     │ │
  │  │ • Audit events  │  │ • SLA timers   │  │ • Encrypted    │ │
  │  │   (append-only) │  │   (Sorted Set) │  │   (AES-256)   │ │
  │  │ • Reviewers     │  │ • Status cache │  │ • Lifecycle:   │ │
  │  │ • Companies     │  │ • Doc metadata │  │   S3 → IA →   │ │
  │  │ • Comments      │  │   cache        │  │   Glacier      │ │
  │  │                 │  │ • Pub/Sub      │  │                │ │
  │  │                 │  │   (WebSocket)  │  │                │ │
  │  └────────────────┘  └────────────────┘  └────────────────┘ │
  │                                                               │
  └───────────────────────────────┬───────────────────────────────┘
                                  │
                                  ▼
  ┌─────────────────────────────────────────────────────────────────────────┐
  │                          EVENT BUS (Kafka)                               │
  │                                                                          │
  │  Topics:                                                                │
  │  • document-events    (status changes, all state transitions)           │
  │  • upload-confirmations (S3 upload confirmed → trigger pipeline)       │
  │  • sla-events         (warnings, escalations, breaches)                │
  │  • notification-events (email, webhook, push, slack delivery)          │
  │  • webhook-dlq        (failed webhook deliveries for retry)            │
  │  • analytics-events   (reviewer perf, queue depth, SLA metrics)        │
  └──────────────────────┬──────────────────────────────────────────────────┘
                         │
        ┌────────────────┼────────────────┬────────────────┐
        ▼                ▼                ▼                ▼
  ┌───────────┐  ┌──────────────┐  ┌───────────┐  ┌──────────────┐
  │ Assignment│  │  SLA         │  │Notification│  │  Analytics   │
  │ Worker    │  │  Enforcer    │  │ Workers    │  │  Pipeline    │
  │           │  │              │  │            │  │              │
  │ • Skill   │  │ • Schedule   │  │ • Email    │  │ • Reviewer   │
  │   match   │  │   timers     │  │   (SES)    │  │   performance│
  │ • Load    │  │ • Poll every │  │ • WebSocket│  │ • SLA metrics│
  │   balance │  │   10 seconds │  │   (Pub/Sub)│  │ • Queue depth│
  │ • Shift   │  │ • Escalate   │  │ • Webhook  │  │ • Trends     │
  │   aware   │  │ • Reassign   │  │   (retry)  │  │              │
  │ • Rebal-  │  │ • Page       │  │ • Slack    │  │ → Dashboard  │
  │   ance    │  │   on-call    │  │ • In-App   │  │   (Grafana)  │
  └───────────┘  └──────────────┘  └───────────┘  └──────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                     POST-UPLOAD PIPELINE                                 │
  │                                                                          │
  │  S3 Event (ObjectCreated)                                               │
  │      │                                                                   │
  │      ▼                                                                   │
  │  ┌─────────┐  ┌─────────────┐  ┌──────────────┐  ┌───────────────┐    │
  │  │ Checksum│→│ Virus Scan  │→│ Thumbnail    │→│ Upload        │     │
  │  │ Verify  │  │ (ClamAV)    │  │ (if image)   │  │ Confirm Worker│     │
  │  │         │  │             │  │              │  │               │     │
  │  │ SHA-256 │  │ Clean? →    │  │ Generate     │  │ Status →      │     │
  │  │ match   │  │ quarantine  │  │ preview      │  │ QUEUED        │     │
  │  │         │  │ if infected │  │              │  │ Calc SLA      │     │
  │  └─────────┘  └─────────────┘  └──────────────┘  │ Emit event    │     │
  │                                                    └───────────────┘     │
  └─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Request Flows

### 2.1 Document Upload (Complete Flow)

```
Customer uploads W-9 form for employee John Smith

Step 1: Client → POST /api/v1/documents/upload-url
        API Server:
        - Validate request (file type, size, permissions)
        - Create document record in PostgreSQL (status: PENDING_UPLOAD)
        - Generate presigned S3 PUT URL
        - Return URL to client
        Latency: ~80ms

Step 2: Client → PUT directly to S3 (presigned URL)
        - File goes client → S3 (bypasses API server)
        - Encrypted at rest (AES-256-SSE)
        Latency: ~3s for 2 MB file

Step 3: Client → POST /api/v1/documents/{id}/confirm-upload
        API Server:
        - Verify file exists in S3
        - Verify checksum matches
        Latency: ~100ms

Step 4: S3 Event → SQS → Post-Upload Pipeline
        - Checksum verification ✓
        - Virus scan (ClamAV) ✓
        - Thumbnail generation (if image) ✓
        Latency: ~5s (async, customer doesn't wait)

Step 5: Upload Confirm Worker:
        - Status → QUEUED
        - Calculate SLA deadline (submitted_at + 48h for STANDARD)
        - Schedule SLA timers in Redis (50%, 80%, 95%, 100%)
        - Write audit event: QUEUED
        - Emit Kafka event: document.queued

Step 6: Assignment Worker (Kafka consumer):
        - Find eligible reviewers (skill: TAX_FORM, on-shift, under capacity)
        - Pick best-fit (lowest load ratio)
        - Atomic assignment (optimistic locking)
        - Status → ASSIGNED
        - Write audit event: ASSIGNED
        - Emit Kafka event: document.assigned

Step 7: Notification Workers (Kafka consumers, parallel):
        - Email Worker → Send "Doc received" to customer
        - WebSocket Pusher → Push real-time status to customer portal
        - Webhook Delivery → POST to customer's webhook URL
        - In-App → Store notification for reviewer dashboard

Total visible latency: ~3.2s (URL gen + S3 upload + confirm)
Pipeline latency: ~10s (async: scan + assign + notify)
```

```
┌────────┐  ┌─────────┐  ┌────┐  ┌─────────┐  ┌──────────┐  ┌────────┐  ┌──────┐
│ Client │→│API (80ms)│→│ S3 │→│API(100ms)│→│Pipeline  │→│Assigner│→│Notify│
│        │  │presigned│  │3sec│  │confirm  │  │scan 5s   │  │        │  │async │
└────────┘  └─────────┘  └────┘  └─────────┘  └──────────┘  └────────┘  └──────┘
            Customer waits: ~3.2s              Async: ~10s total
```

### 2.2 Reviewer Reviews a Document

```
Reviewer Alice opens her queue and reviews the W-9

Step 1: GET /api/v1/review/queue
        - Redis ZRANGE on review_queue:TAX_FORM (sorted by priority)
        - SLA urgency color for each doc (green/yellow/red)
        - Latency: ~150ms

Step 2: POST /api/v1/review/{doc_id}/start
        - StateMachine: ASSIGNED → IN_REVIEW (validated)
        - Audit event: REVIEW_STARTED
        - Generate presigned S3 GET URL for document download
        - Latency: ~250ms

Step 3: (Alice reviews the document in her browser)

Step 4: POST /api/v1/review/{doc_id}/decision
        Body: {"decision": "APPROVED", "notes": "W-9 verified."}
        - StateMachine: IN_REVIEW → APPROVED (validated)
        - Audit event: APPROVED
        - Cancel all SLA timers
        - Decrement reviewer load (current_load - 1)
        - Kafka event: document.approved
        - Latency: ~250ms

Step 5: Notification Workers (async):
        - Email → Customer: "Your W-9 has been approved"
        - WebSocket → Customer portal: real-time status update
        - Webhook → Customer system: document.approved event
```

### 2.3 SLA Escalation Flow

```
Document submitted 19.2 hours ago. SLA = 24 hours. 80% consumed.

Step 1: SLA Poller (runs every 10 seconds):
        - ZRANGEBYSCORE sla_timers 0 {now}
        - Finds: "doc_001:SLA_WARNING_80" has fired
        - ZREM sla_timers "doc_001:SLA_WARNING_80"

Step 2: SLA Enforcer:
        - Check document status: ASSIGNED (reviewer hasn't started)
        - Action: Reassign to senior reviewer
        - Find senior reviewer with TAX_FORM skill, on-shift, under capacity
        - Atomic reassignment
        - Notify original reviewer: "Document reassigned due to SLA"
        - Notify manager: "SLA at 80% for doc_001"
        - Audit event: SLA_WARNING + REASSIGNED

Step 3: 95% SLA (22.8 hours):
        - Escalate to team lead
        - Page on-call if after hours

Step 4: 100% SLA (24 hours):
        - Mark sla_breached = true
        - Notify customer: "Review delayed"
        - Alert management dashboard
```

---

## 3. Final Performance Metrics

| Metric | V1 (Naive) | Final Architecture | Improvement |
|--------|-----------|-------------------|-------------|
| Upload latency (2 MB) | 5-15s (API + DB BLOB) | 3.2s (presigned + S3) | 2-5x faster |
| API server memory per upload | 50 MB | ~1 KB | 50,000x |
| DB size (1 year) | 37 TB (BLOBs) | 37 GB (metadata) | 1,000x smaller |
| Storage cost (1 year) | $9,250 (RDS) | $1,251 (S3 tiered) | 7.4x cheaper |
| SLA breach rate | 15% | < 2% | 7.5x improvement |
| SLA detection lag | 14 minutes | 10 seconds | 84x faster |
| Skill-matched assignments | ~20% | > 95% | 4.75x |
| Invalid state transitions | Possible | Zero (enforced FSM) | Eliminated |
| Audit completeness | None | 100% (immutable trail) | Compliance ready |
| Status update delivery | Manual refresh | < 1 second (WebSocket) | Real-time |
| Notification channels | Email only (sync) | 5 channels (async) | 5x + decoupled |
| Queue ordering | FIFO | SLA-aware priority | Dynamic priority |

---

## 4. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| **File Storage** | Amazon S3 (with lifecycle policies) | Presigned URL upload, 11 nines durability, tiered storage (S3 → IA → Glacier) |
| **Primary DB** | PostgreSQL (RDS Multi-AZ) | ACID for document metadata, audit trail, reviewer assignments; append-only table for audit |
| **Cache + Queues** | Redis Cluster | Priority queues (Sorted Set), SLA timers (Sorted Set), status cache, Pub/Sub for WebSocket |
| **Event Bus** | Apache Kafka | Decouple state changes from notifications, SLA, analytics; replay capability for audit |
| **API Gateway** | Kong / AWS API Gateway | Rate limiting, auth, routing to microservices |
| **Virus Scanning** | ClamAV (Lambda or ECS) | Scan every upload before it enters the review pipeline |
| **Email** | Amazon SES / SendGrid | Transactional email for customer + reviewer notifications |
| **WebSocket** | Socket.IO / AWS API Gateway WebSocket | Real-time status push to customer portal |
| **Monitoring** | Prometheus + Grafana | SLA dashboards, queue depth, reviewer utilization, system health |
| **Orchestration** | Kubernetes (EKS) | Auto-scale upload/review services, rolling deploys |
| **Secrets** | AWS KMS + Secrets Manager | Encryption keys, webhook secrets, API keys |

---

## 5. Key Design Decisions Summary

| Decision | Options Considered | Chosen | Why |
|----------|-------------------|--------|-----|
| File upload | Multipart through API, Presigned URL, tus protocol | Presigned URL | API server never touches file; S3 handles scale |
| File storage | PostgreSQL BLOB, S3, GCS | S3 | 11 nines durability, lifecycle policies, presigned URLs |
| Review queue | PostgreSQL polling, Redis list, Redis Sorted Set, SQS | Redis Sorted Set | O(log N) insert, O(1) pop; score = dynamic priority |
| SLA tracking | Cron, Delayed SQS, Redis Sorted Set timers | Redis Sorted Set timers + poller | 10-second granularity, cancel on completion, multi-stage escalation |
| Assignment | Round-robin, Random, Skill-based weighted | Skill-based + load-balanced + shift-aware | Matches expertise, prevents overload, respects working hours |
| State management | Free-form UPDATE, State machine in app layer | Explicit FSM with row-level locking | Prevents invalid transitions, enables audit trail |
| Audit trail | Mutable table, Event sourcing, Append-only table | Append-only table + Kafka events | Immutable for compliance, queryable for UI, replayable via Kafka |
| Notifications | Sync in request, Async queue, Event-driven | Event-driven (Kafka → multi-channel workers) | Decoupled, independent failure, multi-channel |
| Real-time status | Polling, SSE, WebSocket | WebSocket + polling fallback | Instant updates for connected clients; polling for reliability |

---

## 6. Production Considerations

### Monitoring & Alerting

| Metric | Alert Threshold | Why |
|--------|----------------|-----|
| SLA compliance rate | < 95% for 1 hour | Core business metric; breaches = customer churn |
| Queue depth | > 500 unassigned for 30 min | Staffing issue; need more reviewers or rebalancing |
| Upload success rate | < 99% for 5 min | S3 or presigned URL issue |
| Virus scan failure rate | > 1% | ClamAV or scan pipeline issue |
| Reviewer avg review time | > 2x historical average | Training needed or document complexity spike |
| Kafka consumer lag | > 1000 messages for 5 min | Notification or assignment workers falling behind |
| Redis memory | > 80% | Risk of evicting SLA timers or queue data |
| WebSocket connection count | > 10K concurrent | Scale WebSocket servers |
| Webhook delivery failure rate | > 5% per customer | Customer endpoint issue; alert customer |

### Capacity Planning

```
┌──────────────────────────────────────────────────────────────────┐
│                    CAPACITY PLANNING                               │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  S3:                                                              │
│  • 100 GB/day (normal), 1 TB/day (tax season peak)              │
│  • Lifecycle: Standard (90d) → IA (1yr) → Glacier (7yr)         │
│  • Cost: ~$1,251/year for 37 TB                                  │
│                                                                    │
│  PostgreSQL:                                                      │
│  • 37 GB metadata/year (tiny without BLOBs)                     │
│  • Read replicas: 1 (for analytics queries)                      │
│  • QPS: < 100 (most reads served from Redis cache)              │
│                                                                    │
│  Redis:                                                           │
│  • Priority queues: ~50 MB (200K active docs × 250 bytes)       │
│  • SLA timers: ~50 MB (200K docs × 4 timers × 64 bytes)        │
│  • Status cache: ~200 MB                                         │
│  • Total: ~500 MB → 1 node with 4 GB RAM (comfortable)         │
│                                                                    │
│  Kafka:                                                           │
│  • Topics: 6 (document-events, upload, sla, notification, etc)  │
│  • Throughput: ~50 messages/sec (normal), 500/sec (peak)        │
│  • Retention: 7 days                                              │
│  • 3 brokers (minimal cluster)                                   │
│                                                                    │
│  API Servers:                                                     │
│  • Normal: 3 pods (each handles ~30 QPS)                        │
│  • Tax season: Auto-scale to 15 pods                             │
│                                                                    │
│  Workers:                                                         │
│  • Assignment: 2 pods                                            │
│  • SLA Enforcer: 2 pods (HA — leader election)                  │
│  • Notification: 3 pods (email, webhook, push)                  │
│  • Virus scan: 2 pods (scale with upload volume)                │
│                                                                    │
└──────────────────────────────────────────────────────────────────┘
```

### Disaster Recovery

| Component | Recovery Strategy | RPO | RTO |
|-----------|------------------|-----|-----|
| PostgreSQL | Multi-AZ RDS, daily snapshots | 0 (sync replication) | < 5 min |
| Redis | Redis with AOF, replica | < 1 min | < 2 min |
| S3 | Cross-region replication | 0 (11 nines durability) | 0 (always available) |
| Kafka | 3x replication, multi-AZ | 0 | < 5 min |

### Tax Season Scaling Strategy

```
Normal (May-December):   50K uploads/day,  200 reviewers
Tax Season (Jan-April):  500K uploads/day, staffing plan needed

Strategy:
1. Auto-scale API pods: 3 → 15 (CPU-based)
2. Auto-scale virus scan workers: 2 → 10 (queue depth-based)
3. Redis: Increase memory allocation for larger queues
4. Adjust SLA thresholds: Consider extending standard SLA from 48h to 72h
5. Hire temporary reviewers: 200 → 500 (seasonal staff)
6. Priority queue ensures highest-urgency docs processed first
7. SLA dashboard: daily capacity planning meetings during tax season
```

### Security Considerations

```
┌──────────────────────────────────────────────────────────────────┐
│                    SECURITY MEASURES                               │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  Data at Rest:                                                    │
│  • S3: AES-256-SSE (server-side encryption)                      │
│  • PostgreSQL: RDS encryption (AES-256)                          │
│  • Redis: Encrypted volumes                                      │
│                                                                    │
│  Data in Transit:                                                 │
│  • TLS 1.3 everywhere (client → API, API → S3, API → DB)       │
│  • Presigned URLs expire in 1 hour                               │
│                                                                    │
│  Access Control:                                                  │
│  • Customer can only access their own company's documents        │
│  • Reviewers can only access assigned documents                  │
│  • Presigned download URLs: per-document, time-limited           │
│  • API authentication: OAuth 2.0 + JWT                           │
│                                                                    │
│  Compliance:                                                      │
│  • SOC 2 Type II: immutable audit trail, access logging          │
│  • GDPR: data deletion capability (mark as deleted, S3 lifecycle)│
│  • PII handling: documents may contain SSNs, tax IDs             │
│  • Virus scanning: every upload scanned before entering system   │
│                                                                    │
└──────────────────────────────────────────────────────────────────┘
```

---

## 7. Data Flow Summary

```
┌────────────────────────────────────────────────────────────────────────────┐
│                         END-TO-END DATA FLOW                                │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  UPLOAD PATH:                                                              │
│                                                                             │
│  Customer → API (presigned URL) → S3 (direct upload)                       │
│  Customer → API (confirm) → S3 Event → SQS → Post-Upload Pipeline         │
│                                                   │                         │
│                                          ┌────────┼────────┐               │
│                                          ▼        ▼        ▼               │
│                                     Checksum  Virus Scan  Thumbnail        │
│                                          │        │        │               │
│                                          └────────┼────────┘               │
│                                                   ▼                         │
│                                          Upload Confirm Worker              │
│                                          Status → QUEUED                    │
│                                          SLA timers scheduled               │
│                                                   │                         │
│                                                   ▼                         │
│                                          Kafka: document.queued             │
│                                                                             │
│  ASSIGNMENT PATH:                                                          │
│                                                                             │
│  Kafka → Assignment Worker                                                 │
│           │                                                                 │
│           ├─→ Find eligible reviewers (skill + shift + load)               │
│           ├─→ Pick best-fit (lowest load ratio)                            │
│           ├─→ Atomic assign (optimistic lock)                              │
│           ├─→ Status → ASSIGNED (State Machine)                            │
│           ├─→ Audit event (immutable)                                      │
│           └─→ Kafka: document.assigned                                     │
│                                                                             │
│  REVIEW PATH:                                                              │
│                                                                             │
│  Reviewer → GET queue (Redis Sorted Set, SLA-ordered)                      │
│  Reviewer → Start review (State Machine: ASSIGNED → IN_REVIEW)             │
│  Reviewer → Download doc (presigned S3 GET URL)                            │
│  Reviewer → Submit decision (State Machine: IN_REVIEW → APPROVED/REJECTED) │
│           │                                                                 │
│           ├─→ Cancel SLA timers                                            │
│           ├─→ Audit event (immutable)                                      │
│           └─→ Kafka: document.approved                                     │
│                                                                             │
│  NOTIFICATION PATH:                                                        │
│                                                                             │
│  Kafka: document.* events                                                  │
│           │                                                                 │
│           ├─→ Email Worker → SES → Customer/Reviewer inbox                 │
│           ├─→ WebSocket Pusher → Redis Pub/Sub → Customer browser          │
│           ├─→ Webhook Delivery → Customer system (with HMAC signing)       │
│           ├─→ In-App Notifier → DB → Reviewer dashboard                   │
│           └─→ Slack Bot → Internal alert channel                           │
│                                                                             │
│  SLA ENFORCEMENT PATH:                                                     │
│                                                                             │
│  Redis Sorted Set (sla_timers) ← Poller every 10s                         │
│           │                                                                 │
│           ├─→ 50% consumed: bump priority in queue                         │
│           ├─→ 80% consumed: notify + reassign to senior if not started     │
│           ├─→ 95% consumed: escalate to team lead + page on-call           │
│           └─→ 100% (breach): mark breached + notify customer + alert mgmt  │
│                                                                             │
└────────────────────────────────────────────────────────────────────────────┘
```

---

**Back to** → [📖 README](../README.md)
