# HLD-05: Final Architecture

---

## 📍 THE COMPLETE JOURNEY

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE COMPLETE JOURNEY                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] HLD-01: Identity Management                                   │
│       → Users, Groups, Service Accounts, Federation                 │
│                                                                      │
│   [✓] HLD-02: Access Control Models                                 │
│       → RBAC for roles, ABAC for conditions, ReBAC for sharing     │
│                                                                      │
│   [✓] HLD-03: Policy Engine                                         │
│       → Indexing, caching, compilation for sub-ms evaluation       │
│                                                                      │
│   [✓] HLD-04: Resource Hierarchy                                    │
│       → Inheritance, materialized permissions                       │
│                                                                      │
│   [→] HLD-05: Final Architecture (YOU ARE HERE)                     │
│       → Putting it ALL together at scale!                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 REQUIREMENTS CHECK

| Requirement | Target | How We Achieve It |
|-------------|--------|-------------------|
| **Latency** | < 1ms | Policy indexing, caching, compilation |
| **Throughput** | 1M req/sec | Horizontal scaling, read replicas |
| **Availability** | 99.99% | Multi-region, no single point of failure |
| **Consistency** | Immediate revocation | Deny list, cache invalidation |
| **Models** | RBAC + ABAC + ReBAC | Hybrid policy engine |

---

## 🏗️ THE COMPLETE ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    IAM SYSTEM ARCHITECTURE                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   [Client Applications]                                                  │
│         │                                                                │
│         ▼                                                                │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      API GATEWAY                                 │   │
│   │   • Authentication (JWT validation)                              │   │
│   │   • Rate limiting                                                │   │
│   │   • Request routing                                              │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│         │                                                                │
│         ├──────────────────────┬───────────────────────┐                │
│         ▼                      ▼                       ▼                │
│   ┌───────────┐         ┌───────────┐          ┌───────────┐           │
│   │ Identity  │         │Authorization         │   Admin   │           │
│   │  Service  │         │  Service  │          │  Service  │           │
│   │           │         │   (PDP)   │          │           │           │
│   │ • Users   │         │ • Check   │          │ • Manage  │           │
│   │ • Groups  │         │ • Evaluate│          │ • Policies│           │
│   │ • Roles   │         │ • Audit   │          │ • Roles   │           │
│   └─────┬─────┘         └─────┬─────┘          └─────┬─────┘           │
│         │                     │                      │                  │
│         └──────────┬──────────┴──────────┬───────────┘                  │
│                    ▼                     ▼                              │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      DATA LAYER                                  │   │
│   │                                                                  │   │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │   │
│   │  │   Redis     │  │  PostgreSQL │  │    Relationship DB      │  │   │
│   │  │  (Caches)   │  │  (Primary)  │  │   (Graph/SpiceDB)      │  │   │
│   │  │             │  │             │  │                         │  │   │
│   │  │ • Decision  │  │ • Users     │  │ • Tuples (ReBAC)        │  │   │
│   │  │ • Identity  │  │ • Policies  │  │ • Hierarchy             │  │   │
│   │  │ • Deny List │  │ • Roles     │  │ • Transitive closure    │  │   │
│   │  └─────────────┘  └─────────────┘  └─────────────────────────┘  │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                    │                                                     │
│                    ▼                                                     │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      AUDIT SERVICE                               │   │
│   │   • All authorization decisions logged                          │   │
│   │   • Policy changes tracked                                       │   │
│   │   • Compliance reporting                                         │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 AUTHORIZATION FLOW

```
┌─────────────────────────────────────────────────────────────────────┐
│                   AUTHORIZATION REQUEST FLOW                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   REQUEST:                                                           │
│   {                                                                  │
│     "principal": "user:alice@acme.com",                             │
│     "action": "documents:write",                                    │
│     "resource": "document:project-x/report.docx",                   │
│     "context": {"ip": "10.0.0.50", "mfa": true}                    │
│   }                                                                  │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 1: Check Deny List (< 0.05ms)                         │   │
│   │  ─────────────────────────────────                           │   │
│   │  Redis: Is (alice, *, *) or (*, documents:write, doc:...)   │   │
│   │         in deny list?                                        │   │
│   │  → NO → Continue                                            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 2: Check Decision Cache (< 0.05ms)                    │   │
│   │  ────────────────────────────────────                        │   │
│   │  Redis: Get decision for hash(alice, write, doc:report)     │   │
│   │  → MISS → Continue to evaluation                            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 3: Resolve Identity (< 0.1ms)                         │   │
│   │  ──────────────────────────────────                          │   │
│   │  From identity cache or DB:                                  │   │
│   │  alice → groups: [engineering, project-x]                   │   │
│   │       → roles: [developer, proj-x-contributor]              │   │
│   │       → attrs: {dept: "eng", level: "senior"}               │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 4: Resolve Resource Hierarchy (< 0.1ms)               │   │
│   │  ──────────────────────────────────────────                  │   │
│   │  document:report.docx                                        │   │
│   │    → parent: folder:project-x                               │   │
│   │    → grandparent: org:acme                                  │   │
│   │  Load policies from all levels                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 5: Check ReBAC Relationships (< 0.2ms)                │   │
│   │  ────────────────────────────────────────                    │   │
│   │  SpiceDB: Does alice have any relation to document:report?  │   │
│   │  → alice is editor of folder:project-x                      │   │
│   │  → folder:project-x is parent of document:report            │   │
│   │  → alice can write (inherited)                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 6: Evaluate ABAC Policies (< 0.2ms)                   │   │
│   │  ─────────────────────────────────────                       │   │
│   │  Compiled policy check:                                      │   │
│   │  • alice.dept == resource.dept? ✓                           │   │
│   │  • context.mfa == true? ✓                                   │   │
│   │  • time in business_hours? ✓                                │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 7: Combine & Cache (< 0.05ms)                         │   │
│   │  ──────────────────────────────────                          │   │
│   │  No DENY found, at least one ALLOW → ALLOW                  │   │
│   │  Cache decision for 5 minutes                               │   │
│   │  Log to audit service (async)                               │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   RESPONSE: { "decision": "ALLOW", "decision_id": "dec-abc123" }   │
│                                                                      │
│   TOTAL TIME: ~0.7ms ✓                                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 DATA STORAGE STRATEGY

```
┌─────────────────────────────────────────────────────────────────────┐
│                   DATA STORAGE BY TYPE                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   POSTGRESQL (Primary source of truth)                              │
│   ─────────────────────────────────────                              │
│   • users, groups, service_accounts                                 │
│   • roles, role_bindings                                            │
│   • policies (RBAC, ABAC)                                           │
│   • resources, resource_permissions                                 │
│   • audit_logs (hot, last 7 days)                                   │
│                                                                      │
│   SPICEDB / GRAPH DB (Relationships)                                │
│   ───────────────────────────────────                                │
│   • Relationship tuples (ReBAC)                                     │
│   • Group membership graph                                          │
│   • Resource hierarchy                                              │
│   • Optimized for graph traversal                                   │
│                                                                      │
│   REDIS (High-speed caching)                                        │
│   ──────────────────────────                                         │
│   • Decision cache                                                  │
│   • Identity cache                                                  │
│   • DENY LIST (critical for immediate revocation)                   │
│   • Session data                                                    │
│                                                                      │
│   OBJECT STORAGE (Cold audit logs)                                  │
│   ─────────────────────────────────                                  │
│   • Compressed audit logs (> 7 days)                                │
│   • Compliance archives                                             │
│   • Retained for 7 years                                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 SCALING STRATEGY

```
┌─────────────────────────────────────────────────────────────────────┐
│                   HORIZONTAL SCALING                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   AUTHORIZATION SERVICE (Stateless)                                 │
│   ──────────────────────────────────                                 │
│   • Auto-scale based on request rate                                │
│   • Each instance handles 10K req/sec                               │
│   • For 1M req/sec: ~100 instances                                  │
│   • Load balanced with round-robin                                  │
│                                                                      │
│   REDIS CLUSTER                                                      │
│   ─────────────                                                      │
│   • Sharded by key hash                                             │
│   • 6 nodes (3 primary + 3 replica)                                 │
│   • Each node: 100K ops/sec                                         │
│                                                                      │
│   POSTGRESQL                                                         │
│   ──────────                                                         │
│   • Primary for writes                                              │
│   • Multiple read replicas for queries                              │
│   • Most reads hit Redis cache first                                │
│                                                                      │
│   SPICEDB                                                            │
│   ────────                                                           │
│   • Clustered deployment                                            │
│   • Optimized for permission checks                                 │
│   • Handles 50K checks/sec per node                                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🛡️ HIGH AVAILABILITY

```
┌─────────────────────────────────────────────────────────────────────┐
│                   MULTI-REGION DEPLOYMENT                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   REGION A (Primary)              REGION B (Secondary)              │
│   ──────────────────              ────────────────────              │
│   ┌─────────────────┐             ┌─────────────────┐               │
│   │ Auth Services   │             │ Auth Services   │               │
│   │ (50 instances)  │             │ (50 instances)  │               │
│   └────────┬────────┘             └────────┬────────┘               │
│            │                               │                         │
│   ┌────────▼────────┐             ┌────────▼────────┐               │
│   │  Redis Cluster  │◄───────────►│  Redis Cluster  │               │
│   │   (Primary)     │  sync/async │   (Replica)     │               │
│   └────────┬────────┘             └─────────────────┘               │
│            │                                                         │
│   ┌────────▼────────┐             ┌─────────────────┐               │
│   │   PostgreSQL    │◄───────────►│   PostgreSQL    │               │
│   │    Primary      │  streaming  │    Replica      │               │
│   └─────────────────┘   repl      └─────────────────┘               │
│                                                                      │
│   FAILOVER:                                                          │
│   • Automatic health checks                                         │
│   • DNS failover (< 30 seconds)                                     │
│   • Region B becomes primary                                        │
│   • Zero data loss (synchronous replication for critical data)      │
│                                                                      │
│   DENY LIST REPLICATION:                                             │
│   • Synchronously replicated (security critical)                    │
│   • No stale allows during failover                                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📝 AUDIT & COMPLIANCE

```
┌─────────────────────────────────────────────────────────────────────┐
│                   AUDIT ARCHITECTURE                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Auth Service ──► Kafka ──► Audit Consumer ──► Storage             │
│                     │                                                │
│                     └──► Real-time Alerts                           │
│                                                                      │
│   AUDIT LOG ENTRY:                                                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  {                                                          │   │
│   │    "timestamp": "2024-01-15T10:30:00.123Z",                │   │
│   │    "decision_id": "dec-abc123",                            │   │
│   │    "principal": "user:alice@acme.com",                     │   │
│   │    "action": "documents:write",                            │   │
│   │    "resource": "document:project-x/report.docx",           │   │
│   │    "decision": "ALLOW",                                    │   │
│   │    "policies_evaluated": ["policy-1", "policy-5"],         │   │
│   │    "context": {                                            │   │
│   │      "ip": "10.0.0.50",                                   │   │
│   │      "user_agent": "...",                                  │   │
│   │      "mfa_verified": true                                  │   │
│   │    },                                                      │   │
│   │    "latency_ms": 0.7                                       │   │
│   │  }                                                         │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   RETENTION:                                                         │
│   • Hot (PostgreSQL): 7 days                                        │
│   • Warm (S3 Standard): 90 days                                     │
│   • Cold (S3 Glacier): 7 years                                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📈 CAPACITY PLANNING

```
┌─────────────────────────────────────────────────────────────────────┐
│                   CAPACITY ESTIMATES                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   COMPUTE:                                                           │
│   • Auth Service: 100 pods × 2 vCPU = 200 vCPU                      │
│   • Redis: 6 nodes × 8 vCPU = 48 vCPU                               │
│   • PostgreSQL: 1 primary + 3 replicas × 8 vCPU = 32 vCPU          │
│   • SpiceDB: 6 nodes × 4 vCPU = 24 vCPU                             │
│   • Total: ~300 vCPU                                                 │
│                                                                      │
│   STORAGE:                                                           │
│   • Identity data: ~500 MB                                          │
│   • Policy data: ~2 GB                                              │
│   • Relationship tuples: ~50 GB                                     │
│   • Decision cache: ~10 GB                                          │
│   • Audit logs (hot): ~500 GB                                       │
│   • Audit logs (cold): ~50 TB/year                                  │
│                                                                      │
│   COST (estimated monthly):                                          │
│   • Compute: $15,000                                                 │
│   • Storage: $5,000                                                  │
│   • Network: $2,000                                                  │
│   • Total: ~$22,000/month                                           │
│                                                                      │
│   For 1M req/sec, that's $0.0000007 per authorization!              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 FINAL SUMMARY

```
┌─────────────────────────────────────────────────────────────────────┐
│                   IAM SYSTEM SUMMARY                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   IDENTITY LAYER                                                     │
│   ├── Users, Groups, Service Accounts                               │
│   ├── Transitive group membership (pre-computed)                    │
│   ├── Federation (SAML, OIDC)                                       │
│   └── Cached for fast resolution                                    │
│                                                                      │
│   ACCESS CONTROL                                                     │
│   ├── RBAC: Roles and permissions                                   │
│   ├── ABAC: Attribute-based conditions                              │
│   ├── ReBAC: Relationship-based sharing                             │
│   └── Combined evaluation with DENY priority                        │
│                                                                      │
│   POLICY ENGINE                                                      │
│   ├── Indexed for fast lookup                                       │
│   ├── Compiled for fast evaluation                                  │
│   ├── Multi-level caching                                           │
│   └── Deny list for immediate revocation                            │
│                                                                      │
│   RESOURCE HIERARCHY                                                 │
│   ├── Hierarchical organization                                     │
│   ├── Permission inheritance                                        │
│   ├── Materialized permissions                                      │
│   └── Closure table for fast ancestry                               │
│                                                                      │
│   INFRASTRUCTURE                                                     │
│   ├── Stateless auth services (horizontal scale)                    │
│   ├── Redis for caching and deny list                               │
│   ├── PostgreSQL for primary storage                                │
│   ├── SpiceDB for relationship checks                               │
│   └── Multi-region for high availability                            │
│                                                                      │
│   RESULT: < 1ms latency, 1M req/sec, 99.99% availability           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📚 References

1. [AWS IAM Documentation](https://docs.aws.amazon.com/IAM/)
2. [Google Zanzibar Paper](https://research.google/pubs/pub48190/)
3. [SpiceDB](https://authzed.com/spicedb)
4. [Open Policy Agent](https://www.openpolicyagent.org/)
5. [NIST RBAC Model](https://csrc.nist.gov/projects/role-based-access-control)
6. [XACML Standard](https://docs.oasis-open.org/xacml/)

---

## ➡️ Next Steps

For implementation details:

→ **[LLD: Data Models](../lld/01-data-models.md)** - Database schemas
→ **[LLD: Implementation](../lld/02-implementation.md)** - Code examples












