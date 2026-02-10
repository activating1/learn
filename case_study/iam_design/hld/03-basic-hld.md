# Basic High-Level Design

## 📋 Overview

This document presents the **initial high-level design** for our IAM system. We'll start with a straightforward architecture and progressively improve it through deep dives.

---

## 🏗️ Initial Architecture (V1)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                  IAM SYSTEM - V1                                         │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│                              ┌─────────────────────┐                                     │
│                              │    Load Balancer    │                                     │
│                              │   (API Gateway)     │                                     │
│                              └──────────┬──────────┘                                     │
│                                         │                                                │
│                    ┌────────────────────┼────────────────────┐                          │
│                    │                    │                    │                          │
│                    ▼                    ▼                    ▼                          │
│           ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                    │
│           │  IAM Server  │     │  IAM Server  │     │  IAM Server  │                    │
│           │   (Node 1)   │     │   (Node 2)   │     │   (Node 3)   │                    │
│           └──────┬───────┘     └──────┬───────┘     └──────┬───────┘                    │
│                  │                    │                    │                            │
│                  └────────────────────┼────────────────────┘                            │
│                                       │                                                 │
│                    ┌──────────────────┼──────────────────┐                              │
│                    │                  │                  │                              │
│                    ▼                  ▼                  ▼                              │
│           ┌──────────────┐   ┌──────────────┐   ┌──────────────┐                        │
│           │   Identity   │   │    Policy    │   │   Resource   │                        │
│           │   Database   │   │   Database   │   │   Database   │                        │
│           │  (PostgreSQL)│   │  (PostgreSQL)│   │  (PostgreSQL)│                        │
│           └──────────────┘   └──────────────┘   └──────────────┘                        │
│                                                                                          │
│                                       │                                                 │
│                                       ▼                                                 │
│                              ┌──────────────┐                                           │
│                              │  Audit Logs  │                                           │
│                              │  (Append-only)│                                          │
│                              └──────────────┘                                           │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Component | Responsibility |
|-----------|----------------|
| **Load Balancer** | Route requests, TLS termination, rate limiting |
| **IAM Server** | Stateless application servers handling all APIs |
| **Identity DB** | Users, Groups, Roles, Memberships |
| **Policy DB** | RBAC assignments, ABAC policies, ReBAC tuples |
| **Resource DB** | Resource hierarchy, resource attributes |
| **Audit Logs** | Immutable access and change logs |

---

## 🔄 Authorization Flow (V1)

When a request comes in asking "Can Alice write to document X?", here's what happens:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         AUTHORIZATION FLOW - V1 (NAIVE)                                  │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌──────────┐                                                                          │
│   │  Client  │                                                                          │
│   │  Request │                                                                          │
│   └────┬─────┘                                                                          │
│        │                                                                                │
│        │ POST /authorize/check                                                          │
│        │ {principal: "user:alice", action: "write", resource: "doc:readme"}            │
│        ▼                                                                                │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                           IAM SERVER                                             │  │
│   ├─────────────────────────────────────────────────────────────────────────────────┤  │
│   │                                                                                  │  │
│   │  STEP 1: Resolve Principal Identity                                             │  │
│   │  ────────────────────────────────────                                           │  │
│   │  Query: SELECT * FROM users WHERE user_id = 'alice'                             │  │
│   │  Query: SELECT * FROM group_memberships WHERE user_id = 'alice'                 │  │
│   │  Query: SELECT * FROM role_assignments WHERE principal_id = 'alice'             │  │
│   │                                                                                  │  │
│   │  Result:                                                                         │  │
│   │  ┌─────────────────────────────────────────────────────────────────────────┐    │  │
│   │  │  User: alice                                                            │    │  │
│   │  │  Attributes: {department: "engineering", level: 3}                     │    │  │
│   │  │  Groups: [engineering, project-x-team]                                 │    │  │
│   │  │  Roles: [developer] (global)                                           │    │  │
│   │  │  Roles: [admin] (scoped to project:project-x)                          │    │  │
│   │  └─────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                                                                  │  │
│   │  STEP 2: Resolve Resource Hierarchy                                             │  │
│   │  ──────────────────────────────────                                             │  │
│   │  Query: WITH RECURSIVE hierarchy AS (...)                                       │  │
│   │         SELECT * FROM resources WHERE resource_id = 'doc:readme'               │  │
│   │                                                                                  │  │
│   │  Result:                                                                         │  │
│   │  ┌─────────────────────────────────────────────────────────────────────────┐    │  │
│   │  │  Resource: doc:readme                                                   │    │  │
│   │  │  Attributes: {department: "engineering", classification: "internal"}   │    │  │
│   │  │  Hierarchy: [org:acme → project:project-x → folder:docs → doc:readme] │    │  │
│   │  └─────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                                                                  │  │
│   │  STEP 3: Gather All Applicable Policies                                         │  │
│   │  ───────────────────────────────────                                            │  │
│   │  Query: SELECT * FROM policies WHERE ...                                        │  │
│   │         (matches principal OR principal's groups OR roles)                      │  │
│   │         AND (matches resource OR resource's ancestors)                          │  │
│   │         AND (matches action)                                                    │  │
│   │                                                                                  │  │
│   │  STEP 4: Check ReBAC Relationships                                              │  │
│   │  ──────────────────────────────────                                             │  │
│   │  Query: SELECT * FROM relation_tuples WHERE                                     │  │
│   │         resource = 'doc:readme' AND subject = 'user:alice'                     │  │
│   │  Query: ... also check inherited relationships from parent resources           │  │
│   │                                                                                  │  │
│   │  STEP 5: Evaluate Policies & Combine Results                                    │  │
│   │  ───────────────────────────────────────────                                    │  │
│   │  For each policy:                                                               │  │
│   │    - Check if conditions match (ABAC)                                           │  │
│   │    - Apply effect (ALLOW/DENY)                                                  │  │
│   │                                                                                  │  │
│   │  Combination Logic:                                                             │  │
│   │    - Explicit DENY → final decision is DENY                                    │  │
│   │    - Any ALLOW and no DENY → final decision is ALLOW                           │  │
│   │    - No matching policy → final decision is DENY (default deny)                │  │
│   │                                                                                  │  │
│   │  STEP 6: Log Decision (Async)                                                   │  │
│   │  ───────────────────────────                                                    │  │
│   │  Write to audit log (non-blocking)                                              │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│        │                                                                                │
│        ▼                                                                                │
│   ┌──────────┐                                                                          │
│   │ Response │  {"allowed": true, "reason": "Role 'admin' on project:project-x"}       │
│   └──────────┘                                                                          │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚠️ Problems with V1 Architecture

This naive design has several critical issues:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              PROBLEMS WITH V1                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  🔴 PROBLEM 1: TOO MANY DATABASE QUERIES                                                │
│  ────────────────────────────────────────                                               │
│                                                                                          │
│  Each authorization check requires:                                                     │
│  ├── 1 query for user                                                                   │
│  ├── 1 query for group memberships (+ nested groups = N queries)                       │
│  ├── 1 query for role assignments                                                       │
│  ├── 1 query for resource                                                               │
│  ├── 1 recursive query for resource hierarchy                                          │
│  ├── N queries for policies at each hierarchy level                                    │
│  └── N queries for ReBAC relationships                                                 │
│                                                                                          │
│  Total: 10-50 database queries per authorization request!                              │
│  At 1M requests/sec = 10-50M queries/sec = IMPOSSIBLE                                  │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  🔴 PROBLEM 2: LATENCY IS TOO HIGH                                                      │
│  ─────────────────────────────────                                                      │
│                                                                                          │
│  Database round trip: ~5ms per query                                                    │
│  10 queries × 5ms = 50ms per authorization                                             │
│  Required: < 1ms                                                                        │
│  We're 50x slower than required!                                                        │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  🔴 PROBLEM 3: DATABASE IS THE BOTTLENECK                                               │
│  ────────────────────────────────────────                                               │
│                                                                                          │
│  PostgreSQL can handle ~50K queries/sec per instance                                   │
│  We need: 10-50M queries/sec                                                           │
│  We'd need 200-1000 PostgreSQL instances!                                              │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  🔴 PROBLEM 4: NO CACHE INVALIDATION STRATEGY                                           │
│  ────────────────────────────────────────────                                           │
│                                                                                          │
│  If we add caching:                                                                     │
│  ├── When a role is modified, what caches do we invalidate?                            │
│  ├── When a user is added to a group, what permissions change?                         │
│  └── When a policy is updated, who is affected?                                        │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  🔴 PROBLEM 5: REVOCATION ISN'T IMMEDIATE                                               │
│  ────────────────────────────────────────                                               │
│                                                                                          │
│  If we cache permissions:                                                               │
│  ├── Alice is removed from a role at T0                                                │
│  ├── Cache TTL is 5 minutes                                                            │
│  └── Alice can still access resources for 5 minutes!                                   │
│                                                                                          │
│  This is a SECURITY VULNERABILITY                                                       │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  🔴 PROBLEM 6: SINGLE POINT OF FAILURE                                                  │
│  ─────────────────────────────────────                                                  │
│                                                                                          │
│  If the database goes down:                                                             │
│  └── No authorization decisions can be made                                            │
│  └── Entire system is effectively DOWN                                                 │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Key Design Decisions for V2

Before diving into deep dives, here are the key decisions we'll make:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                           KEY DESIGN DECISIONS                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  1. CACHING STRATEGY                                                                    │
│  ────────────────────                                                                   │
│  Decision: Multi-layer caching with smart invalidation                                 │
│                                                                                          │
│  ┌───────────────────────────────────────────────────────────────────────────────────┐ │
│  │  Layer 1: Local In-Memory Cache (per server)                                      │ │
│  │  └── Hot data: user attributes, role definitions                                  │ │
│  │  └── TTL: 30 seconds (short for freshness)                                        │ │
│  │                                                                                    │ │
│  │  Layer 2: Distributed Cache (Redis Cluster)                                       │ │
│  │  └── Computed permissions, group memberships                                      │ │
│  │  └── TTL: 5 minutes with active invalidation                                      │ │
│  │                                                                                    │ │
│  │  Layer 3: Database (Source of Truth)                                              │ │
│  │  └── All data, used for cache misses                                              │ │
│  └───────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  2. IMMEDIATE REVOCATION                                                                │
│  ────────────────────────                                                               │
│  Decision: Push-based invalidation for denies                                          │
│                                                                                          │
│  When permission is revoked:                                                            │
│  ├── Write to database (source of truth)                                               │
│  ├── Publish to invalidation channel (Pub/Sub)                                        │
│  ├── All servers receive notification                                                  │
│  └── Servers invalidate local + distributed cache immediately                          │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  3. PRE-COMPUTATION                                                                     │
│  ──────────────────                                                                     │
│  Decision: Pre-compute effective permissions                                           │
│                                                                                          │
│  Instead of computing at query time:                                                   │
│  ├── Flatten group memberships transitively                                            │
│  ├── Compute effective permissions per user                                            │
│  ├── Materialize resource hierarchy paths                                              │
│  └── Update asynchronously when data changes                                           │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  4. READ/WRITE SEPARATION                                                               │
│  ────────────────────────                                                               │
│  Decision: Separate paths for management vs authorization                              │
│                                                                                          │
│  ┌────────────────────────────┐    ┌────────────────────────────┐                       │
│  │  MANAGEMENT PATH           │    │  AUTHORIZATION PATH        │                       │
│  │  (Policy/Role changes)     │    │  (Access checks)           │                       │
│  │                            │    │                            │                       │
│  │  • Low volume (~1K/sec)    │    │  • High volume (~1M/sec)   │                       │
│  │  • Strong consistency      │    │  • Eventual consistency OK │                       │
│  │  • Goes to primary DB      │    │  • Reads from cache/replica│                       │
│  └────────────────────────────┘    └────────────────────────────┘                       │
│                                                                                          │
│  ────────────────────────────────────────────────────────────────────────────────────   │
│                                                                                          │
│  5. SPECIALIZED ENGINES                                                                 │
│  ──────────────────────                                                                 │
│  Decision: Different engines for different access control models                       │
│                                                                                          │
│  ┌────────────────────────────────────────────────────────────────────────────────┐    │
│  │                                                                                 │    │
│  │  RBAC Engine          ABAC Engine           ReBAC Engine                       │    │
│  │  ─────────────        ───────────           ────────────                       │    │
│  │  • Hash lookups       • Policy evaluation   • Graph traversal                  │    │
│  │  • O(1) complexity    • Rule matching       • BFS/DFS on tuples                │    │
│  │  • Pre-computed       • JIT evaluation      • Zanzibar-style                   │    │
│  │    role→permissions   • Condition checks    • Transitive closure              │    │
│  │                                                                                 │    │
│  └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Improved Architecture (V2 Preview)

Here's a preview of where we're heading:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              IAM SYSTEM - V2 (PREVIEW)                                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│                                ┌─────────────────────┐                                  │
│                                │    Load Balancer    │                                  │
│                                └──────────┬──────────┘                                  │
│                                           │                                             │
│                    ┌──────────────────────┴──────────────────────┐                      │
│                    │                                             │                      │
│                    ▼                                             ▼                      │
│           ┌──────────────────┐                        ┌──────────────────┐              │
│           │  MANAGEMENT API  │                        │ AUTHORIZATION API │              │
│           │  (Write Path)    │                        │  (Read Path)      │              │
│           └────────┬─────────┘                        └────────┬─────────┘              │
│                    │                                           │                        │
│                    │                              ┌────────────┴────────────┐           │
│                    │                              │                         │           │
│                    │                    ┌─────────▼─────────┐    ┌─────────▼─────────┐  │
│                    │                    │  LOCAL CACHE      │    │  DISTRIBUTED      │  │
│                    │                    │  (In-Memory)      │    │  CACHE (Redis)    │  │
│                    │                    │  • Hot data       │    │  • User perms     │  │
│                    │                    │  • 30s TTL        │    │  • Group members  │  │
│                    │                    └─────────┬─────────┘    └─────────┬─────────┘  │
│                    │                              │                        │            │
│                    │                              └───────────┬────────────┘            │
│                    │                                          │                         │
│                    │                                          ▼                         │
│                    │                           ┌──────────────────────────┐             │
│                    │                           │    POLICY DECISION      │             │
│                    │                           │    POINT (PDP)          │             │
│                    │                           │  ┌────────┬────────┐    │             │
│                    │                           │  │ RBAC   │ ABAC   │    │             │
│                    │                           │  │ Engine │ Engine │    │             │
│                    │                           │  └────────┴────────┘    │             │
│                    │                           │  ┌────────────────────┐ │             │
│                    │                           │  │   ReBAC Engine     │ │             │
│                    │                           │  │  (Graph Store)     │ │             │
│                    │                           │  └────────────────────┘ │             │
│                    │                           └──────────────────────────┘             │
│                    │                                          │                         │
│                    ▼                                          │ (Cache Miss)            │
│           ┌──────────────────┐                               │                         │
│           │   PRIMARY DB     │◄──────────────────────────────┘                         │
│           │   (PostgreSQL)   │                                                         │
│           └────────┬─────────┘                                                         │
│                    │                                                                    │
│                    │ Async Replication                                                 │
│                    ▼                                                                    │
│           ┌──────────────────┐                                                         │
│           │   READ REPLICAS  │◄──── Used for bulk queries                              │
│           └──────────────────┘                                                         │
│                    │                                                                    │
│                    │                                                                    │
│                    ▼                                                                    │
│           ┌──────────────────┐         ┌──────────────────┐                            │
│           │  CHANGE STREAM   │────────►│   INVALIDATION   │                            │
│           │  (CDC/Pub-Sub)   │         │   SERVICE        │                            │
│           └──────────────────┘         └────────┬─────────┘                            │
│                                                 │                                       │
│                                                 │ Broadcast to all nodes               │
│                                                 ▼                                       │
│                                        ┌──────────────────┐                            │
│                                        │  ALL IAM NODES   │                            │
│                                        │  (Cache Eviction)│                            │
│                                        └──────────────────┘                            │
│                                                                                          │
│                    ┌──────────────────┐                                                 │
│                    │   AUDIT LOG      │◄──── Async write (Kafka → S3/BigQuery)         │
│                    │   PIPELINE       │                                                 │
│                    └──────────────────┘                                                 │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Performance Comparison

| Metric | V1 (Naive) | V2 (Optimized) | Target |
|--------|------------|----------------|--------|
| **Latency (p50)** | 50ms | 0.3ms | < 1ms ✅ |
| **Latency (p99)** | 200ms | 0.8ms | < 1ms ✅ |
| **Throughput** | 10K/sec | 1M/sec | 1M/sec ✅ |
| **DB Queries/req** | 10-50 | 0 (cache hit) | 0 ✅ |
| **Cache Hit Rate** | N/A | 99.9% | > 99% ✅ |
| **Revocation Delay** | N/A (no cache) | < 100ms | Immediate ✅ |

---

## 📚 Deep Dive Roadmap

Each deep dive will address specific aspects and improve the architecture:

| Deep Dive | Focus Area | Key Improvements |
|-----------|------------|------------------|
| **[04-deep-dive-rbac.md](./04-deep-dive-rbac.md)** | Role-Based Access Control | Role hierarchy, permission pre-computation, O(1) lookups |
| **[05-deep-dive-abac.md](./05-deep-dive-abac.md)** | Attribute-Based Access Control | Policy engine, condition evaluation, rule optimization |
| **[06-deep-dive-rebac.md](./06-deep-dive-rebac.md)** | Relationship-Based Access Control | Graph storage, Zanzibar model, transitive closures |
| **[07-deep-dive-policy-engine.md](./07-deep-dive-policy-engine.md)** | Policy Evaluation | Combining models, conflict resolution, decision flow |
| **[08-deep-dive-caching-consistency.md](./08-deep-dive-caching-consistency.md)** | Caching & Consistency | Cache architecture, invalidation, immediate revocation |
| **[09-final-hld.md](./09-final-hld.md)** | Final Architecture | Complete system with all optimizations |

---

## ⏭️ What's Next?

Let's start with the first deep dive:
- **[04-deep-dive-rbac.md](./04-deep-dive-rbac.md)** - How to implement efficient RBAC with role hierarchies and permission pre-computation.












