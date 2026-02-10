# Final High-Level Design

## 📋 Overview

This document presents the **complete IAM system architecture** after incorporating all optimizations from our deep dives:
- RBAC with pre-computed permissions
- ABAC with indexed policy evaluation
- ReBAC with optimized graph traversal
- Unified policy engine with short-circuit evaluation
- Multi-layer caching with immediate revocation

---

## 🏗️ Complete System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                    COMPLETE IAM SYSTEM ARCHITECTURE                                  │
├─────────────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                                      │
│   EXTERNAL CLIENTS                                                                                  │
│   ────────────────                                                                                   │
│                                                                                                      │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐                            │
│   │  Web Apps   │   │ Mobile Apps │   │ Microservices│   │  CLI Tools  │                            │
│   └──────┬──────┘   └──────┬──────┘   └──────┬──────┘   └──────┬──────┘                            │
│          │                 │                 │                 │                                    │
│          └─────────────────┴─────────────────┴─────────────────┘                                    │
│                                      │                                                              │
│                                      ▼                                                              │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                 API GATEWAY / LOAD BALANCER                                  │  │
│   │                                                                                              │  │
│   │   • TLS termination          • Rate limiting           • Request routing                    │  │
│   │   • JWT validation           • DDoS protection         • Health checks                      │  │
│   └──────────────────────────────────┬────────────────────────────────────────────────────────────┘  │
│                                      │                                                              │
│              ┌───────────────────────┴───────────────────────┐                                      │
│              │                                               │                                      │
│              ▼                                               ▼                                      │
│   ┌─────────────────────────────┐              ┌─────────────────────────────┐                     │
│   │      MANAGEMENT API         │              │      AUTHORIZATION API       │                     │
│   │      (Write Path)           │              │      (Read Path)             │                     │
│   │                             │              │                              │                     │
│   │ • User/Group CRUD           │              │ • Check authorization        │                     │
│   │ • Role management           │              │ • Batch checks               │                     │
│   │ • Policy management         │              │ • List accessible resources  │                     │
│   │ • Relationship tuples       │              │ • List permissions           │                     │
│   │                             │              │                              │                     │
│   │ Volume: ~1K writes/sec      │              │ Volume: ~1M reads/sec        │                     │
│   └──────────────┬──────────────┘              └──────────────┬───────────────┘                     │
│                  │                                            │                                     │
│                  │                                            │                                     │
│                  ▼                                            ▼                                     │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                    IAM NODES (Stateless)                                     │  │
│   │                                    ────────────────────                                      │  │
│   │                                                                                              │  │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────┐   │  │
│   │   │                              L1 IN-MEMORY CACHE                                      │   │  │
│   │   │                                                                                      │   │  │
│   │   │   • Hot user permissions (top 10K users)    • Role definitions                      │   │  │
│   │   │   • Compiled ABAC policies                  • Resource hierarchies                  │   │  │
│   │   │   • TTL: 30 seconds + push invalidation                                             │   │  │
│   │   └─────────────────────────────────────────────────────────────────────────────────────┘   │  │
│   │                                            │                                                 │  │
│   │                                            ▼                                                 │  │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────┐   │  │
│   │   │                           POLICY DECISION POINT (PDP)                                │   │  │
│   │   │                                                                                      │   │  │
│   │   │   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────────────────┐   │   │  │
│   │   │   │    DENY      │ │    RBAC      │ │    ReBAC     │ │    ABAC                  │   │   │  │
│   │   │   │   CHECKER    │ │   ENGINE     │ │   ENGINE     │ │   ENGINE                 │   │   │  │
│   │   │   │              │ │              │ │              │ │                          │   │   │  │
│   │   │   │ • Explicit   │ │ • O(1) perm  │ │ • Tuple      │ │ • Policy index           │   │   │  │
│   │   │   │   deny idx   │ │   lookup     │ │   traversal  │ │ • Compiled conditions    │   │   │  │
│   │   │   │ • User status│ │ • Scoped     │ │ • Group      │ │ • Condition evaluation   │   │   │  │
│   │   │   │              │ │   roles      │ │   expansion  │ │                          │   │   │  │
│   │   │   └──────────────┘ └──────────────┘ └──────────────┘ └──────────────────────────┘   │   │  │
│   │   │                                            │                                         │   │  │
│   │   │                                            ▼                                         │   │  │
│   │   │   ┌─────────────────────────────────────────────────────────────────────────────┐   │   │  │
│   │   │   │                        DECISION COMBINER                                     │   │   │  │
│   │   │   │                                                                              │   │   │  │
│   │   │   │   Algorithm: Deny Override                                                  │   │   │  │
│   │   │   │   1. Any DENY → DENY                                                        │   │   │  │
│   │   │   │   2. Any ALLOW (RBAC/ReBAC/ABAC) → ALLOW                                   │   │   │  │
│   │   │   │   3. Otherwise → DENY (default)                                             │   │   │  │
│   │   │   │                                                                              │   │   │  │
│   │   │   └─────────────────────────────────────────────────────────────────────────────┘   │   │  │
│   │   └─────────────────────────────────────────────────────────────────────────────────────┘   │  │
│   │                                            │                                                 │  │
│   │   ┌─────────────────────────────────────────────────────────────────────────────────────┐   │  │
│   │   │                           INVALIDATION SUBSCRIBER                                    │   │  │
│   │   │                                                                                      │   │  │
│   │   │   Subscribed to: iam.invalidate.{tenant_id}                                         │   │  │
│   │   │   On message → Evict affected L1 cache entries                                      │   │  │
│   │   └─────────────────────────────────────────────────────────────────────────────────────┘   │  │
│   │                                                                                              │  │
│   └──────────────────────────────────────────────┬──────────────────────────────────────────────┘  │
│                                                  │                                                  │
│              ┌───────────────────────────────────┼───────────────────────────────────┐             │
│              │                                   │                                   │             │
│              ▼                                   ▼                                   ▼             │
│   ┌─────────────────────────┐     ┌─────────────────────────┐     ┌─────────────────────────┐     │
│   │    REDIS CLUSTER        │     │    MESSAGE QUEUE        │     │    POSTGRESQL           │     │
│   │    (L2 Cache)           │     │    (Kafka)              │     │                         │     │
│   │                         │     │                         │     │    ┌───────────────┐    │     │
│   │  • User permissions     │     │  ┌─────────────────┐   │     │    │   PRIMARY     │    │     │
│   │  • Group memberships    │     │  │ iam.changes     │   │     │    │               │    │     │
│   │  • ReBAC results        │     │  │ (CDC changelog) │   │     │    │  Management   │    │     │
│   │  • Resource hierarchies │     │  └─────────────────┘   │     │    │  writes       │    │     │
│   │                         │     │                         │     │    └───────┬───────┘    │     │
│   │  TTL: 5 min + active    │     │  ┌─────────────────┐   │     │            │            │     │
│   │  invalidation           │     │  │ iam.invalidate  │   │     │    ┌───────▼───────┐    │     │
│   │                         │     │  │ (push to nodes) │   │     │    │   REPLICAS    │    │     │
│   │  Size: 50-200 GB        │     │  └─────────────────┘   │     │    │               │    │     │
│   │  Latency: 0.5-1ms       │     │                         │     │    │  Auth reads   │    │     │
│   │                         │     │  ┌─────────────────┐   │     │    │               │    │     │
│   └─────────────────────────┘     │  │ iam.audit       │   │     │    └───────────────┘    │     │
│              │                     │  │ (audit events)  │   │     │                         │     │
│              │ (L2 miss)           │  └─────────────────┘   │     │  Latency: 5-10ms        │     │
│              │                     └─────────────────────────┘     └─────────────────────────┘     │
│              │                                   │                            │                    │
│              └───────────────────────────────────┼────────────────────────────┘                    │
│                                                  │                                                  │
│                                                  ▼                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                 BACKGROUND WORKERS                                           │  │
│   │                                                                                              │  │
│   │   ┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐    │  │
│   │   │   PRE-COMPUTATION       │  │   INVALIDATION          │  │   AUDIT                  │    │  │
│   │   │   WORKER                │  │   CONSUMER              │  │   CONSUMER               │    │  │
│   │   │                         │  │                         │  │                          │    │  │
│   │   │ • Watches iam.changes   │  │ • Watches iam.changes   │  │ • Watches iam.audit      │    │  │
│   │   │ • Computes effective    │  │ • Identifies affected   │  │ • Writes to audit        │    │  │
│   │   │   permissions           │  │   cache keys            │  │   storage                │    │  │
│   │   │ • Updates Redis cache   │  │ • Publishes to          │  │ • Indexes for query      │    │  │
│   │   │                         │  │   iam.invalidate        │  │                          │    │  │
│   │   │                         │  │ • Deletes from Redis    │  │                          │    │  │
│   │   └─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘    │  │
│   │                                                                            │                 │  │
│   └────────────────────────────────────────────────────────────────────────────┼─────────────────┘  │
│                                                                                │                    │
│                                                                                ▼                    │
│   ┌─────────────────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                    AUDIT STORAGE                                             │  │
│   │                                                                                              │  │
│   │   ┌──────────────────────────────┐        ┌──────────────────────────────┐                  │  │
│   │   │  HOT STORAGE (7 days)        │        │  COLD STORAGE (1+ years)     │                  │  │
│   │   │  • Elasticsearch/OpenSearch  │───────►│  • S3 / GCS                  │                  │  │
│   │   │  • Fast queries              │        │  • Parquet format            │                  │  │
│   │   │  • Real-time dashboards      │        │  • BigQuery / Athena         │                  │  │
│   │   └──────────────────────────────┘        └──────────────────────────────┘                  │  │
│   │                                                                                              │  │
│   └─────────────────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Request Flow: Authorization Check

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          AUTHORIZATION REQUEST FLOW                                      │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Client Request:                                                                       │
│   POST /api/v1/authorize/check                                                         │
│   {"principal": "user:alice", "action": "document:write", "resource": "doc:readme"}   │
│                                                                                          │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │  STEP 1: API Gateway (0.01ms)                                                     │ │
│   │  ─────────────────────────────                                                    │ │
│   │  • Validate JWT → Extract tenant_id, user_id                                     │ │
│   │  • Rate limit check                                                               │ │
│   │  • Route to IAM node                                                              │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │  STEP 2: L1 Cache Check (0.01ms)                                                  │ │
│   │  ───────────────────────────────                                                  │ │
│   │  • Check if user permissions in local memory                                     │ │
│   │  • Check if resource hierarchy cached                                            │ │
│   │  • 70% hit rate expected                                                         │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                        ┌────────────────┴────────────────┐                             │
│                        │ (L1 miss)                       │ (L1 hit)                    │
│                        ▼                                 │                             │
│   ┌──────────────────────────────────────────────────────│───────────────────────────┐ │
│   │  STEP 3: L2 Cache Check (0.5ms)                      │                            │ │
│   │  ───────────────────────────────                     │                            │ │
│   │  • Query Redis for user permissions                  │                            │ │
│   │  • Query Redis for resource data                     │                            │ │
│   │  • 29% of requests handled here                      │                            │ │
│   └──────────────────────────────────────────────────────│───────────────────────────┘ │
│                                         │                │                             │
│                        ┌────────────────┴────────────────┴────────────────┐            │
│                        │                                                   │            │
│                        ▼                                                   │            │
│   ┌──────────────────────────────────────────────────────────────────────┐│            │
│   │  STEP 4: Policy Evaluation (0.2-0.5ms)                               ││            │
│   │  ─────────────────────────────────────                               ││            │
│   │                                                                      ││            │
│   │  4a. DENY CHECK (0.05ms)                                            ││            │
│   │      └── Check explicit deny policies, user status                  ││            │
│   │      └── If DENY found → RETURN DENY                                ││            │
│   │                                                                      ││            │
│   │  4b. RBAC CHECK (0.1ms)                                             ││            │
│   │      └── Hash lookup: user_perms[alice][global]                     ││            │
│   │      └── Check scoped permissions for resource hierarchy           ││            │
│   │      └── If ALLOW found → RETURN ALLOW                              ││            │
│   │                                                                      ││            │
│   │  4c. ReBAC CHECK (0.2ms) - only if RBAC didn't allow               ││            │
│   │      └── Check direct tuples on resource                            ││            │
│   │      └── Check group-based tuples                                   ││            │
│   │      └── Check inherited permissions from parents                   ││            │
│   │      └── If ALLOW found → RETURN ALLOW                              ││            │
│   │                                                                      ││            │
│   │  4d. ABAC CHECK (0.2ms) - only if ReBAC didn't allow               ││            │
│   │      └── Find applicable policies via index                         ││            │
│   │      └── Evaluate compiled conditions                               ││            │
│   │      └── If ALLOW found → RETURN ALLOW                              ││            │
│   │                                                                      ││            │
│   │  4e. DEFAULT DENY                                                   ││            │
│   │      └── No ALLOW found → RETURN DENY                               ││            │
│   │                                                                      ││            │
│   └──────────────────────────────────────────────────────────────────────┘│            │
│                                         │                                 │            │
│                                         ▼                                 │            │
│   ┌──────────────────────────────────────────────────────────────────────┐│            │
│   │  STEP 5: Audit Log (Async, 0ms blocking)                            ││            │
│   │  ───────────────────────────────────────                            ││            │
│   │  • Emit event to Kafka topic: iam.audit                             ││            │
│   │  • Non-blocking, fire-and-forget                                    ││            │
│   └──────────────────────────────────────────────────────────────────────┘│            │
│                                         │                                 │            │
│                                         ▼                                 │            │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │  STEP 6: Response (0.01ms)                                                        │ │
│   │  ─────────────────────────                                                        │ │
│   │  {"allowed": true, "reason": "RBAC: role 'editor' grants permission"}            │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                          │
│   TOTAL LATENCY: 0.3ms (L1 hit) / 0.8ms (L2 hit) / 5-10ms (cache miss)               │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Final Performance Metrics

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          PERFORMANCE SUMMARY                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   LATENCY:                                                                              │
│   ─────────                                                                              │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Percentile     Naive V1        Final V2        Target        Status          │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  p50            25ms            0.30ms          < 1ms         ✅ PASS          │    │
│   │  p99            100ms           0.80ms          < 5ms         ✅ PASS          │    │
│   │  p99.9          500ms           2.00ms          < 10ms        ✅ PASS          │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   THROUGHPUT:                                                                           │
│   ───────────                                                                            │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Metric              Value                                                     │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  Auth requests/sec   1,000,000+                                                │    │
│   │  Management writes   10,000/sec                                                │    │
│   │  Audit events/sec    1,000,000+                                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CACHE METRICS:                                                                        │
│   ──────────────                                                                         │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Layer        Hit Rate        Size            TTL                              │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  L1 (Memory)  70%             2-4 GB/node     30 sec                           │    │
│   │  L2 (Redis)   29%             50-200 GB       5 min                            │    │
│   │  DB (Miss)    1%              N/A             N/A                              │    │
│   │  Combined     99%             —               —                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CONSISTENCY:                                                                          │
│   ────────────                                                                           │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Operation                  Consistency     Latency                            │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  Permission revocation      Immediate       < 100ms                            │    │
│   │  Permission grant           Eventual        < 5 min (TTL)                      │    │
│   │  Read-your-writes           Guaranteed      Via consistency tokens             │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   AVAILABILITY:                                                                         │
│   ─────────────                                                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Component                  Target          Strategy                           │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  Overall SLA                99.99%          Multi-AZ, read replicas           │    │
│   │  Auth API                   99.999%         Stateless, multiple nodes         │    │
│   │  Management API             99.9%           Primary with failover             │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔧 Technology Stack Summary

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **API Layer** | Go / Rust | Low latency, high concurrency |
| **L1 Cache** | In-memory (e.g., Ristretto) | Sub-millisecond local lookups |
| **L2 Cache** | Redis Cluster | Distributed, sub-ms latency |
| **Primary DB** | PostgreSQL | ACID, complex queries |
| **Tuple Store** | PostgreSQL / SpiceDB | ReBAC graph storage |
| **Message Queue** | Kafka | CDC, event streaming |
| **Audit Storage** | Elasticsearch + S3 | Hot + cold storage |
| **API Gateway** | Kong / Envoy | Rate limiting, routing |

---

## 🔑 Key Design Decisions Summary

| Decision | Choice | Why |
|----------|--------|-----|
| **Caching Strategy** | Multi-layer with push invalidation | Performance + immediate revocation |
| **Consistency Model** | Asymmetric (revoke = immediate, grant = eventual) | Security + performance balance |
| **Evaluation Order** | Deny → RBAC → ReBAC → ABAC | Fail fast + optimize for common case |
| **Policy Storage** | Compiled + indexed | O(1) instead of O(n) evaluation |
| **ReBAC Storage** | Indexed tuples (not graph DB) | Simpler ops, sufficient performance |
| **Audit** | Async to Kafka | Non-blocking auth path |

---

## 📚 Document Summary

| Document | Key Content |
|----------|-------------|
| **01-requirements-and-entities.md** | FR/NFR, core entities (User, Group, Role, Policy, Tuple) |
| **02-api-design.md** | RESTful APIs for all operations |
| **03-basic-hld.md** | Initial naive architecture and its problems |
| **04-deep-dive-rbac.md** | Role hierarchy, pre-computed permissions, O(1) lookups |
| **05-deep-dive-abac.md** | Policy language, indexing, compiled evaluation |
| **06-deep-dive-rebac.md** | Zanzibar-style tuples, graph traversal, consistency tokens |
| **07-deep-dive-policy-engine.md** | Unified evaluation, short-circuit, decision combining |
| **08-deep-dive-caching-consistency.md** | Multi-layer cache, invalidation, asymmetric consistency |
| **09-final-hld.md** | Complete architecture (this document) |

---

## 🎯 Final Checklist

| Requirement | Status | How |
|-------------|--------|-----|
| ✅ RBAC support | Done | Role hierarchy + pre-computed permissions |
| ✅ ABAC support | Done | Policy engine with conditions |
| ✅ ReBAC support | Done | Zanzibar-style tuples |
| ✅ < 1ms latency | Done | Multi-layer caching |
| ✅ 1M+ requests/sec | Done | Stateless nodes + caching |
| ✅ 99.99% availability | Done | Multi-AZ, read replicas |
| ✅ Immediate revocation | Done | Push invalidation |
| ✅ Complete audit | Done | Async audit pipeline |
| ✅ Multi-tenancy | Done | Tenant isolation at all layers |

---

## 🚀 Production Considerations

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          PRODUCTION READINESS                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   MONITORING:                                                                           │
│   ├── Latency percentiles (p50, p99, p99.9) per endpoint                              │
│   ├── Cache hit rates (L1, L2)                                                        │
│   ├── Invalidation lag (time from write to cache eviction)                            │
│   ├── Policy evaluation time breakdown                                                 │
│   └── Audit pipeline lag                                                               │
│                                                                                          │
│   ALERTING:                                                                             │
│   ├── p99 latency > 5ms                                                               │
│   ├── Cache hit rate < 95%                                                            │
│   ├── Invalidation lag > 500ms                                                        │
│   ├── Error rate > 0.1%                                                               │
│   └── Changelog consumer lag > 1000 messages                                          │
│                                                                                          │
│   CAPACITY PLANNING:                                                                    │
│   ├── IAM Nodes: ~100K auth requests/sec per node                                    │
│   ├── Redis: 1GB per 100K users                                                       │
│   ├── PostgreSQL: Handle 10K writes/sec                                               │
│   └── Kafka: 1M events/sec capacity                                                   │
│                                                                                          │
│   DISASTER RECOVERY:                                                                    │
│   ├── Database: Multi-region replication                                              │
│   ├── Redis: Cluster mode with replicas                                               │
│   ├── Fallback: Allow cached decisions during partial outage                          │
│   └── RTO: < 5 minutes, RPO: < 1 minute                                              │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

This completes the High-Level Design for the IAM system supporting RBAC, ABAC, and ReBAC with sub-millisecond authorization decisions at scale.












