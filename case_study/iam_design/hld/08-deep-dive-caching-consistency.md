# Deep Dive: Caching & Consistency

## 📋 Overview

This deep dive covers the most critical aspect of IAM performance: **caching**. We need to:
- Achieve sub-millisecond latency (requires caching)
- Ensure immediate permission revocation (requires consistency)
- Handle millions of requests per second (requires distributed caching)

These requirements are inherently **conflicting**, and this document explains how we resolve them.

---

## 🔄 The Fundamental Tension

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          THE CACHING DILEMMA                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PERFORMANCE REQUIREMENT:                                                              │
│   ────────────────────────                                                               │
│   • < 1ms latency for authorization decisions                                          │
│   • 1M+ requests per second                                                            │
│   • Database can handle ~50K queries/sec                                               │
│                                                                                          │
│   → We MUST cache. No database can handle this load.                                   │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   SECURITY REQUIREMENT:                                                                 │
│   ─────────────────────                                                                  │
│   • When Alice's access is revoked at T0                                               │
│   • Any request at T1 (where T1 > T0) MUST be denied                                  │
│   • No grace period, no stale cache, IMMEDIATE                                         │
│                                                                                          │
│   → We CANNOT use simple TTL-based caching                                             │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   THE PROBLEM:                                                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   CACHE                           NO CACHE                                     │    │
│   │   ─────                           ────────                                     │    │
│   │   ✅ Fast (0.1ms)                 ❌ Slow (50ms)                               │    │
│   │   ✅ Scalable                     ❌ DB bottleneck                             │    │
│   │   ❌ Stale data risk              ✅ Always fresh                              │    │
│   │   ❌ Security risk                ✅ Secure                                    │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   SOLUTION: Smart caching with active invalidation                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Multi-Layer Cache Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          CACHE LAYERS                                                    │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                                  │  │
│   │   LAYER 1: L1 CACHE (In-Memory, Per-Node)                                       │  │
│   │   ─────────────────────────────────────────                                      │  │
│   │                                                                                  │  │
│   │   • Location: Each IAM server's memory                                          │  │
│   │   • Size: 1-4 GB per node                                                       │  │
│   │   • TTL: 30 seconds (short for freshness)                                       │  │
│   │   • Latency: 0.01ms                                                             │  │
│   │                                                                                  │  │
│   │   Contents:                                                                      │  │
│   │   ├── Hot user permissions (top 10K users by request frequency)                │  │
│   │   ├── Role definitions (rarely change)                                          │  │
│   │   ├── Compiled ABAC policies                                                    │  │
│   │   └── Resource hierarchy paths                                                  │  │
│   │                                                                                  │  │
│   │   Invalidation: Subscribe to pub/sub channel for push invalidation            │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         │ (L1 miss)                                     │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                                  │  │
│   │   LAYER 2: L2 CACHE (Distributed, Redis Cluster)                                │  │
│   │   ──────────────────────────────────────────────                                 │  │
│   │                                                                                  │  │
│   │   • Location: Redis Cluster (3-6 nodes)                                         │  │
│   │   • Size: 50-200 GB                                                             │  │
│   │   • TTL: 5 minutes with active invalidation                                     │  │
│   │   • Latency: 0.5-1ms                                                            │  │
│   │                                                                                  │  │
│   │   Contents:                                                                      │  │
│   │   ├── All user effective permissions                                           │  │
│   │   ├── All group memberships (flattened)                                        │  │
│   │   ├── ReBAC permission check results                                           │  │
│   │   ├── Resource attributes                                                       │  │
│   │   └── Changelog position for consistency                                       │  │
│   │                                                                                  │  │
│   │   Invalidation: Active invalidation via changelog consumer                     │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         │ (L2 miss)                                     │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                                  │  │
│   │   LAYER 3: DATABASE (Source of Truth)                                           │  │
│   │   ───────────────────────────────────                                            │  │
│   │                                                                                  │  │
│   │   • PostgreSQL primary + replicas                                               │  │
│   │   • Latency: 5-10ms                                                             │  │
│   │   • Consistency: Strong                                                         │  │
│   │                                                                                  │  │
│   │   Read Replicas:                                                                │  │
│   │   ├── Authorization queries go to replicas                                     │  │
│   │   ├── Management writes go to primary                                          │  │
│   │   └── Replication lag: < 100ms                                                 │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   CACHE HIT RATES (Target):                                                             │
│   ├── L1 Hit: 70% of requests                                                          │
│   ├── L2 Hit: 29% of requests                                                          │
│   └── DB Hit: 1% of requests (cache misses only)                                       │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔔 Active Invalidation System

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          ACTIVE INVALIDATION                                             │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Instead of waiting for TTL to expire, we PUSH invalidations:                         │
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                                  │  │
│   │                          CHANGE DATA CAPTURE (CDC)                              │  │
│   │                                                                                  │  │
│   │   ┌──────────────┐     ┌──────────────┐     ┌──────────────────────────────┐   │  │
│   │   │   Database   │────►│   CDC Log    │────►│   Invalidation Consumer      │   │  │
│   │   │   (writes)   │     │   (Kafka/    │     │                              │   │  │
│   │   │              │     │    Debezium) │     │   • Parse change events      │   │  │
│   │   └──────────────┘     └──────────────┘     │   • Identify affected cache  │   │  │
│   │                                             │     keys                      │   │  │
│   │                                             │   • Publish invalidations    │   │  │
│   │                                             └────────────────┬─────────────┘   │  │
│   │                                                              │                  │  │
│   │                                                              ▼                  │  │
│   │   ┌─────────────────────────────────────────────────────────────────────────┐  │  │
│   │   │                        INVALIDATION CHANNELS                             │  │  │
│   │   │                                                                          │  │  │
│   │   │   ┌──────────────────────────────────────────────────────────────────┐  │  │  │
│   │   │   │  Channel: iam.invalidate.{tenant_id}                             │  │  │  │
│   │   │   │                                                                   │  │  │  │
│   │   │   │  Message Types:                                                   │  │  │  │
│   │   │   │  ├── USER_PERMISSIONS_CHANGED: {user_id, changelog_pos}          │  │  │  │
│   │   │   │  ├── ROLE_CHANGED: {role_id, affected_users[], changelog_pos}    │  │  │  │
│   │   │   │  ├── GROUP_MEMBERSHIP_CHANGED: {group_id, user_id, changelog_pos}│  │  │  │
│   │   │   │  ├── POLICY_CHANGED: {policy_id, affected_scope, changelog_pos}  │  │  │  │
│   │   │   │  ├── TUPLE_CHANGED: {object, relation, subject, changelog_pos}   │  │  │  │
│   │   │   │  └── RESOURCE_CHANGED: {resource_id, changelog_pos}              │  │  │  │
│   │   │   │                                                                   │  │  │  │
│   │   │   └──────────────────────────────────────────────────────────────────┘  │  │  │
│   │   │                                                                          │  │  │
│   │   └─────────────────────────────────────────────────────────────────────────┘  │  │
│   │                                             │                                   │  │
│   │                                             ▼                                   │  │
│   │   ┌─────────────────────────────────────────────────────────────────────────┐  │  │
│   │   │                        CACHE INVALIDATION                                │  │  │
│   │   │                                                                          │  │  │
│   │   │   Each IAM node subscribes to the channel:                              │  │  │
│   │   │                                                                          │  │  │
│   │   │   on_invalidation_message(msg):                                         │  │  │
│   │   │       if msg.type == USER_PERMISSIONS_CHANGED:                          │  │  │
│   │   │           l1_cache.delete(f"user_perms:{msg.user_id}")                 │  │  │
│   │   │           redis.delete(f"iam:{tenant}:user_perms:{msg.user_id}")       │  │  │
│   │   │                                                                          │  │  │
│   │   │       if msg.type == ROLE_CHANGED:                                      │  │  │
│   │   │           for user_id in msg.affected_users:                            │  │  │
│   │   │               invalidate_user_permissions(user_id)                      │  │  │
│   │   │                                                                          │  │  │
│   │   └─────────────────────────────────────────────────────────────────────────┘  │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   INVALIDATION LATENCY:                                                                 │
│   ├── Database write → CDC log: 1-5ms                                                 │
│   ├── CDC → Invalidation consumer: 10-50ms                                            │
│   ├── Consumer → Pub/Sub: 1-5ms                                                       │
│   ├── Pub/Sub → All nodes: 10-50ms                                                    │
│   └── TOTAL: 50-100ms (still fast enough for security!)                              │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚡ Asymmetric Consistency Model

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          ASYMMETRIC CONSISTENCY                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   KEY INSIGHT: Not all changes have the same urgency                                   │
│                                                                                          │
│   IMMEDIATE CONSISTENCY (Push invalidation):                                           │
│   ────────────────────────────────────────────                                          │
│   • Permission REVOCATION (security critical)                                          │
│   • User DISABLE/DELETE                                                                │
│   • Explicit DENY policies                                                             │
│   • Session termination                                                                │
│                                                                                          │
│   EVENTUAL CONSISTENCY (TTL-based refresh):                                            │
│   ─────────────────────────────────────────                                             │
│   • New permission GRANTS                                                              │
│   • New user creation                                                                  │
│   • Role hierarchy changes                                                             │
│   • New ALLOW policies                                                                 │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   WHY THIS WORKS:                                                                       │
│                                                                                          │
│   SECURITY IMPACT ANALYSIS:                                                             │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   REVOCATION delayed by 5 min = SECURITY BREACH                               │    │
│   │   ├── Terminated employee still has access                                     │    │
│   │   ├── Attacker can exploit window                                             │    │
│   │   └── UNACCEPTABLE                                                            │    │
│   │                                                                                 │    │
│   │   GRANT delayed by 5 min = MINOR INCONVENIENCE                                │    │
│   │   ├── New employee waits a bit longer                                         │    │
│   │   ├── No security risk                                                         │    │
│   │   └── ACCEPTABLE                                                              │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   IMPLEMENTATION:                                                                       │
│                                                                                          │
│   on_permission_change(change):                                                        │
│       if is_revocation(change):                                                        │
│           # Immediate invalidation                                                     │
│           invalidate_immediately(change)                                               │
│           broadcast_invalidation(change)                                               │
│       else:                                                                             │
│           # Let TTL handle it                                                          │
│           # Or optionally invalidate for better UX                                     │
│           pass                                                                          │
│                                                                                          │
│   def is_revocation(change):                                                           │
│       return (                                                                          │
│           change.type == 'ROLE_UNASSIGNED' or                                         │
│           change.type == 'USER_DISABLED' or                                           │
│           change.type == 'USER_DELETED' or                                            │
│           change.type == 'GROUP_REMOVED' or                                           │
│           change.type == 'PERMISSION_REMOVED' or                                      │
│           change.type == 'DENY_POLICY_ADDED' or                                       │
│           change.type == 'TUPLE_DELETED'                                              │
│       )                                                                                 │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔒 Consistency Tokens (Read Your Writes)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          CONSISTENCY TOKENS                                              │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PROBLEM: Read-your-writes consistency                                                 │
│                                                                                          │
│   Scenario:                                                                             │
│   1. Admin grants Alice access at T0                                                   │
│   2. Alice immediately tries to access at T1                                           │
│   3. Alice's request goes to a different node                                          │
│   4. That node's cache doesn't have the new permission yet                            │
│   5. Alice is denied (false negative!)                                                 │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   SOLUTION: Consistency Tokens (Like Zanzibar's "Zookies")                             │
│                                                                                          │
│   ON WRITE:                                                                             │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   POST /api/v1/role-assignments                                                │    │
│   │   {                                                                             │    │
│   │     "user_id": "alice",                                                        │    │
│   │     "role_id": "editor"                                                        │    │
│   │   }                                                                             │    │
│   │                                                                                 │    │
│   │   Response:                                                                     │    │
│   │   {                                                                             │    │
│   │     "assignment_id": "assign_123",                                             │    │
│   │     "consistency_token": "ct_a1b2c3d4e5"  // ← Return this                    │    │
│   │   }                                                                             │    │
│   │                                                                                 │    │
│   │   The token encodes: changelog_position + timestamp + checksum                 │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   ON READ:                                                                              │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   POST /api/v1/authorize/check                                                 │    │
│   │   {                                                                             │    │
│   │     "principal": "user:alice",                                                 │    │
│   │     "action": "document:write",                                                │    │
│   │     "resource": "document:readme",                                             │    │
│   │     "consistency_token": "ct_a1b2c3d4e5"  // ← Pass this                      │    │
│   │   }                                                                             │    │
│   │                                                                                 │    │
│   │   Server behavior:                                                              │    │
│   │   ──────────────────                                                            │    │
│   │   1. Parse token → get changelog_position = 12345                             │    │
│   │   2. Check local changelog consumer position                                   │    │
│   │   3. If local_position >= 12345 → use cache                                   │    │
│   │   4. If local_position < 12345 → wait or fetch from primary                   │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   WAIT STRATEGY:                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   async def check_with_consistency(request, token):                            │    │
│   │       required_position = decode_token(token).changelog_position              │    │
│   │       current_position = get_local_changelog_position()                        │    │
│   │                                                                                 │    │
│   │       if current_position >= required_position:                                │    │
│   │           return evaluate_from_cache(request)                                  │    │
│   │                                                                                 │    │
│   │       # Wait up to 100ms for position to catch up                             │    │
│   │       waited = 0                                                               │    │
│   │       while waited < 100:                                                      │    │
│   │           await asyncio.sleep(10)  # 10ms                                     │    │
│   │           waited += 10                                                         │    │
│   │           if get_local_changelog_position() >= required_position:             │    │
│   │               return evaluate_from_cache(request)                              │    │
│   │                                                                                 │    │
│   │       # Fallback: query primary database directly                             │    │
│   │       return evaluate_from_primary(request)                                    │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Cache Key Design

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          CACHE KEY PATTERNS                                              │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PATTERN: iam:{tenant}:{entity_type}:{entity_id}:{data_type}                          │
│                                                                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   USER DATA:                                                                    │    │
│   │   ──────────                                                                    │    │
│   │   iam:acme:user:alice:attrs        → {dept: "eng", clearance: 3, ...}         │    │
│   │   iam:acme:user:alice:groups       → ["engineering", "project-x"]              │    │
│   │   iam:acme:user:alice:roles        → [{role: "dev", scope: "global"}, ...]    │    │
│   │   iam:acme:user:alice:perms        → {global: [...], scoped: {...}}           │    │
│   │                                                                                 │    │
│   │   GROUP DATA:                                                                   │    │
│   │   ───────────                                                                   │    │
│   │   iam:acme:group:engineering:members    → ["alice", "bob", "carol"]            │    │
│   │   iam:acme:group:engineering:ancestors  → ["all-employees"]                    │    │
│   │                                                                                 │    │
│   │   ROLE DATA:                                                                    │    │
│   │   ──────────                                                                    │    │
│   │   iam:acme:role:editor:perms       → ["doc:read", "doc:write", ...]           │    │
│   │   iam:acme:role:editor:hierarchy   → {ancestors: ["viewer"], descendants: []}│    │
│   │                                                                                 │    │
│   │   RESOURCE DATA:                                                                │    │
│   │   ──────────────                                                                │    │
│   │   iam:acme:resource:doc:readme:attrs     → {dept: "eng", class: "internal"}   │    │
│   │   iam:acme:resource:doc:readme:ancestors → ["folder:docs", "project:backend"]│    │
│   │   iam:acme:resource:doc:readme:tuples    → [(owner, user:alice), ...]         │    │
│   │                                                                                 │    │
│   │   REBAC RESULTS:                                                                │    │
│   │   ──────────────                                                                │    │
│   │   iam:acme:check:alice:read:doc:readme → {allowed: true, path: [...]}         │    │
│   │                                                                                 │    │
│   │   POLICY DATA:                                                                  │    │
│   │   ────────────                                                                  │    │
│   │   iam:acme:policy:idx:action:doc:write  → ["policy_1", "policy_2", ...]       │    │
│   │   iam:acme:policy:compiled:policy_1     → {compiled expression}               │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   VERSIONING:                                                                           │
│   ────────────                                                                           │
│   Each cache entry includes:                                                            │
│   {                                                                                     │
│     "data": {...},                                                                     │
│     "version": 42,              // For optimistic locking                             │
│     "changelog_pos": 12345,     // For consistency checks                             │
│     "computed_at": 1705312800   // For debugging                                      │
│   }                                                                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Cache Warming

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          CACHE WARMING STRATEGIES                                        │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PROBLEM: Cold cache = high latency for initial requests                              │
│                                                                                          │
│   SOLUTIONS:                                                                            │
│                                                                                          │
│   1. STARTUP WARMING                                                                    │
│   ──────────────────                                                                     │
│   When a new IAM node starts:                                                          │
│   ├── Load all role definitions (small, ~1000 roles)                                  │
│   ├── Load all compiled policies                                                       │
│   ├── Load top 1000 users by recent activity                                          │
│   └── Subscribe to changelog from last known position                                  │
│                                                                                          │
│   2. PREDICTIVE WARMING                                                                 │
│   ─────────────────────                                                                  │
│   Based on request patterns:                                                            │
│   ├── Pre-load users who accessed recently                                            │
│   ├── Pre-load resources that were accessed with the user                             │
│   └── Time-based: Pre-load users before work hours start                             │
│                                                                                          │
│   3. LAZY POPULATION                                                                    │
│   ──────────────────                                                                     │
│   On cache miss:                                                                        │
│   ├── Fetch from database                                                              │
│   ├── Populate cache                                                                   │
│   ├── Return result                                                                    │
│   └── Background: Pre-fetch related data                                              │
│                                                                                          │
│   4. WRITE-THROUGH CACHING                                                             │
│   ────────────────────────                                                              │
│   On permission change:                                                                 │
│   ├── Write to database                                                                │
│   ├── Immediately compute and cache new effective permissions                         │
│   └── No lazy loading needed for affected users                                       │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Updated Architecture with Caching

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          COMPLETE CACHING ARCHITECTURE                                   │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                              IAM NODE                                            │  │
│   │                                                                                  │  │
│   │   ┌───────────────────────────────────────────────────────────────────────────┐ │  │
│   │   │                        L1 IN-MEMORY CACHE                                  │ │  │
│   │   │   • Hot users, roles, policies                                            │ │  │
│   │   │   • 30 second TTL + push invalidation                                     │ │  │
│   │   └───────────────────────────────────────────────────────────────────────────┘ │  │
│   │                                    │                                            │  │
│   │                                    ▼                                            │  │
│   │   ┌───────────────────────────────────────────────────────────────────────────┐ │  │
│   │   │                     POLICY DECISION POINT                                  │ │  │
│   │   │                                                                            │ │  │
│   │   │   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐ │ │  │
│   │   │   │    RBAC     │ │    ABAC     │ │   ReBAC     │ │ Decision Combiner   │ │ │  │
│   │   │   │   Engine    │ │   Engine    │ │   Engine    │ │                     │ │ │  │
│   │   │   └─────────────┘ └─────────────┘ └─────────────┘ └─────────────────────┘ │ │  │
│   │   └───────────────────────────────────────────────────────────────────────────┘ │  │
│   │                                    │                                            │  │
│   │   ┌───────────────────────────────────────────────────────────────────────────┐ │  │
│   │   │                   INVALIDATION SUBSCRIBER                                  │ │  │
│   │   │   • Subscribed to iam.invalidate.{tenant}                                 │ │  │
│   │   │   • Evicts L1 cache entries on message                                    │ │  │
│   │   │   • Tracks changelog position                                              │ │  │
│   │   └───────────────────────────────────────────────────────────────────────────┘ │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                    ┌────────────────────┴─────────────────────┐                        │
│                    │                                          │                        │
│                    ▼                                          ▼                        │
│   ┌────────────────────────────────┐         ┌────────────────────────────────┐       │
│   │       REDIS CLUSTER            │         │          KAFKA                  │       │
│   │       (L2 Cache)               │         │                                 │       │
│   │                                │         │   ┌─────────────────────────┐  │       │
│   │  ┌────────────────────────┐   │         │   │  Topic: iam.changes     │  │       │
│   │  │  User Permissions      │   │         │   │                         │  │       │
│   │  │  Group Memberships     │   │         │   │  Changelog from CDC     │  │       │
│   │  │  ReBAC Results         │   │         │   └─────────────────────────┘  │       │
│   │  │  Resource Hierarchies  │   │         │                                 │       │
│   │  └────────────────────────┘   │         │   ┌─────────────────────────┐  │       │
│   │                                │         │   │  Topic: iam.invalidate  │  │       │
│   │  TTL: 5 min + active          │         │   │                         │  │       │
│   │  invalidation                  │         │   │  Push to all nodes      │  │       │
│   └────────────────────────────────┘         │   └─────────────────────────┘  │       │
│                    │                          └────────────────────────────────┘       │
│                    │ (L2 miss)                              ▲                          │
│                    ▼                                        │                          │
│   ┌────────────────────────────────┐         ┌──────────────────────────────────────┐ │
│   │       POSTGRESQL               │         │     INVALIDATION CONSUMER            │ │
│   │                                │         │                                       │ │
│   │  ┌───────────────────────┐    │────────►│  • Consumes iam.changes              │ │
│   │  │  Primary (writes)     │    │   CDC   │  • Identifies affected cache keys    │ │
│   │  └───────────────────────┘    │         │  • Publishes to iam.invalidate       │ │
│   │                                │         │  • Deletes from Redis                │ │
│   │  ┌───────────────────────┐    │         │                                       │ │
│   │  │  Replicas (reads)     │    │         └──────────────────────────────────────┘ │
│   │  └───────────────────────┘    │                                                   │
│   │                                │                                                   │
│   └────────────────────────────────┘                                                   │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Performance Summary

| Metric | Without Caching | With Caching | Target |
|--------|-----------------|--------------|--------|
| **p50 Latency** | 25ms | 0.3ms | < 1ms ✅ |
| **p99 Latency** | 100ms | 0.8ms | < 5ms ✅ |
| **Throughput** | 50K/sec | 1M+/sec | 1M/sec ✅ |
| **Cache Hit Rate** | N/A | 99% | > 95% ✅ |
| **Revocation Delay** | N/A | < 100ms | < 1s ✅ |
| **Read-your-writes** | N/A | Guaranteed | Required ✅ |

---

## ⏭️ What's Next?

All the pieces are in place. Let's put everything together:

**[09-final-hld.md](./09-final-hld.md)** - The complete, optimized IAM system architecture.












