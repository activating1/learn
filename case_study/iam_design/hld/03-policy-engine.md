# HLD-03: Policy Engine

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│   [✓] HLD-01: Identity Management                                   │
│   [✓] HLD-02: Access Control Models (RBAC, ABAC, ReBAC)            │
│   [→] YOU ARE HERE: Policy Engine                                   │
│   [ ] HLD-04: Resource Hierarchy                                    │
│   [ ] HLD-05: Final Architecture                                    │
├─────────────────────────────────────────────────────────────────────┤
│   PROBLEM: "How do we evaluate policies in under 1ms?"             │
│   SOLUTION: Smart indexing, caching, and compilation               │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 The Core Challenge

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE SCALE PROBLEM                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   INPUT:                                                             │
│   • 500,000 policies                                                │
│   • 1,000,000 authorization requests per second                     │
│   • Target: < 1ms per decision                                      │
│                                                                      │
│   NAIVE APPROACH:                                                    │
│   For each request, check all 500K policies...                      │
│   Time: O(500,000) per request = IMPOSSIBLE                         │
│                                                                      │
│   SMART APPROACH:                                                    │
│   Index → Filter → Evaluate only relevant policies                  │
│   Time: O(10-50) policies per request = ACHIEVABLE                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Policy Engine Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                   POLICY DECISION POINT (PDP)                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Request: "Can alice do documents:write on doc:123?"               │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 1: Identity Resolution                                 │   │
│   │  ─────────────────────────                                   │   │
│   │  alice → groups: [eng, proj-x] → roles: [developer]         │   │
│   │  attributes: {dept: "engineering", level: "senior"}          │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 2: Policy Lookup (from index)                          │   │
│   │  ────────────────────────────────                            │   │
│   │  Find policies matching:                                     │   │
│   │  • principal: alice, groups, roles                          │   │
│   │  • action: documents:write                                   │   │
│   │  • resource: doc:123 or parents                             │   │
│   │  Result: 5 candidate policies                               │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 3: Policy Evaluation                                   │   │
│   │  ─────────────────────────                                   │   │
│   │  For each candidate policy:                                  │   │
│   │  • Evaluate conditions                                       │   │
│   │  • Check attribute matches                                   │   │
│   │  Results: [ALLOW, ALLOW, DENY, NOT_APPLICABLE, ALLOW]       │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                        ↓                                             │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 4: Decision Combining                                  │   │
│   │  ──────────────────────────                                  │   │
│   │  Apply combining algorithm:                                  │   │
│   │  DENY takes precedence → FINAL: DENY                        │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📇 Policy Indexing

The key to fast evaluation is **indexing policies** for quick lookup:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     POLICY INDEX STRUCTURE                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   INDEX BY PRINCIPAL:                                                │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  user:alice → [policy-1, policy-5, policy-23]               │   │
│   │  group:engineering → [policy-10, policy-11, policy-12]      │   │
│   │  role:developer → [policy-100, policy-101]                  │   │
│   │  * (any principal) → [policy-500, policy-501]               │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   INDEX BY ACTION:                                                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  documents:read → [policy-1, policy-10, policy-100]         │   │
│   │  documents:write → [policy-5, policy-11, policy-101]        │   │
│   │  documents:* → [policy-23, policy-500]                      │   │
│   │  * (any action) → [policy-501]                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   INDEX BY RESOURCE (prefix tree):                                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  org:acme                                                    │   │
│   │  ├── project:alpha                                          │   │
│   │  │   ├── folder:docs → [policy-200]                         │   │
│   │  │   └── folder:src → [policy-201]                          │   │
│   │  └── project:beta → [policy-300]                            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   COMPOSITE INDEX (fastest):                                         │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  (principal, action, resource_prefix) → [policies]          │   │
│   │                                                              │   │
│   │  (role:developer, documents:write, project:alpha)           │   │
│   │      → [policy-101]                                         │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ⚖️ Decision Combining Algorithms

When multiple policies match, how do we combine their results?

```
┌─────────────────────────────────────────────────────────────────────┐
│                 DECISION COMBINING ALGORITHMS                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. DENY OVERRIDES (Most Common - AWS uses this)                   │
│   ─────────────────────────────────────────────────                  │
│   If ANY policy says DENY → DENY (regardless of ALLOWs)             │
│   If NO DENY and at least one ALLOW → ALLOW                         │
│   If NO DENY and NO ALLOW → DENY (implicit deny)                    │
│                                                                      │
│   2. ALLOW OVERRIDES                                                 │
│   ──────────────────                                                 │
│   If ANY policy says ALLOW → ALLOW                                  │
│   Rarely used (security risk)                                       │
│                                                                      │
│   3. FIRST APPLICABLE                                                │
│   ────────────────────                                               │
│   Evaluate in order, return first ALLOW or DENY                     │
│   Order matters! Used in firewall rules                             │
│                                                                      │
│   AWS IAM PRECEDENCE:                                                │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  1. Explicit DENY    → DENY (highest priority)              │   │
│   │  2. Explicit ALLOW   → ALLOW                                │   │
│   │  3. Implicit DENY    → DENY (default, no matching policy)   │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Performance Optimizations

### 1. Policy Compilation

```
┌─────────────────────────────────────────────────────────────────────┐
│                    POLICY COMPILATION                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   BEFORE (interpreted):                                              │
│   Every request parses policy JSON → evaluates conditions           │
│                                                                      │
│   AFTER (compiled):                                                  │
│   Policies pre-compiled to optimized decision trees/functions       │
│                                                                      │
│   EXAMPLE:                                                           │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Policy JSON:                                                │   │
│   │  {                                                          │   │
│   │    "condition": "subject.dept == resource.dept AND          │   │
│   │                  subject.level >= 3"                        │   │
│   │  }                                                          │   │
│   │                                                              │   │
│   │  Compiled to:                                                │   │
│   │  func(s, r) => s.dept === r.dept && s.level >= 3            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   Speedup: 10-100x faster evaluation                                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 2. Multi-Level Caching

```
┌─────────────────────────────────────────────────────────────────────┐
│                    CACHING STRATEGY                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   L1: Decision Cache (exact match)                                  │
│   ────────────────────────────────                                   │
│   Key: hash(principal, action, resource)                            │
│   Value: ALLOW/DENY                                                 │
│   TTL: 5 minutes                                                    │
│   Hit rate: 60-80% (many repeated accesses)                        │
│                                                                      │
│   L2: Policy Lookup Cache                                            │
│   ───────────────────────                                            │
│   Key: (principal_hash, action)                                     │
│   Value: [applicable_policy_ids]                                    │
│   TTL: 1 hour                                                       │
│                                                                      │
│   L3: Identity Cache                                                 │
│   ──────────────────                                                 │
│   Key: principal_id                                                  │
│   Value: {groups, roles, attributes}                                │
│   TTL: 5 minutes                                                    │
│                                                                      │
│   CACHE INVALIDATION:                                                │
│   • Policy change → Invalidate L1, L2 for affected resources       │
│   • Role change → Invalidate L1, L3 for role members               │
│   • Group change → Invalidate L1, L3 for group members             │
│                                                                      │
│   ⚠️ CRITICAL: Revocations must invalidate IMMEDIATELY             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 3. Pre-computation

```
┌─────────────────────────────────────────────────────────────────────┐
│                    PRE-COMPUTATION                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Instead of computing on every request, pre-compute:               │
│                                                                      │
│   1. Transitive Group Membership                                    │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  alice → [frontend, engineering, all-employees]             │   │
│   │  (Pre-computed, not traversed on each request)              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   2. Effective Roles                                                 │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  alice → [developer, code-reader, employee]                 │   │
│   │  (Union of direct roles + group roles)                      │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   3. Effective Permissions (for common resources)                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  (alice, project:alpha) → [read, write, comment]            │   │
│   │  (Pre-computed for hot resources)                           │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   Trade-off: Storage ↔ Computation                                  │
│   More pre-computation = faster reads, slower writes                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔒 Handling DENY (Security Critical)

```
┌─────────────────────────────────────────────────────────────────────┐
│                  DENY HANDLING STRATEGY                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   REQUIREMENT: Deny policies must take effect IMMEDIATELY           │
│                                                                      │
│   PROBLEM:                                                           │
│   • Cache has old "ALLOW" decision                                  │
│   • Admin adds "DENY" policy                                        │
│   • User STILL has access until cache expires!                      │
│                                                                      │
│   SOLUTION: Deny List + Cache Bust                                  │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  1. Maintain a DENY LIST (in fast storage like Redis)       │   │
│   │                                                              │   │
│   │  2. On every request, FIRST check deny list:                │   │
│   │     if (deny_list.has(principal, action, resource))         │   │
│   │       return DENY;  // Short circuit, don't check cache     │   │
│   │                                                              │   │
│   │  3. When deny policy added:                                  │   │
│   │     - Add to deny list immediately                          │   │
│   │     - Async: invalidate relevant caches                     │   │
│   │                                                              │   │
│   │  4. Deny list check is O(1) and adds < 0.1ms                │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Policy Engine Data Flow

```mermaid
flowchart TD
    A[Auth Request] --> B{Deny List?}
    B -->|Yes| C[DENY]
    B -->|No| D{Decision Cache?}
    D -->|Hit| E[Return Cached]
    D -->|Miss| F[Resolve Identity]
    F --> G[Lookup Policies]
    G --> H[Evaluate Policies]
    H --> I[Combine Decisions]
    I --> J[Cache Decision]
    J --> K[Return Decision]
```

---

## 🎯 Latency Breakdown

```
┌─────────────────────────────────────────────────────────────────────┐
│                    TARGET LATENCY: < 1ms                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   CACHE HIT PATH (60-80% of requests):                              │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Deny list check:     0.05ms                                │   │
│   │  Decision cache:      0.05ms                                │   │
│   │  ─────────────────────────────                              │   │
│   │  Total:               0.1ms  ✓                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   CACHE MISS PATH:                                                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Deny list check:     0.05ms                                │   │
│   │  Identity resolution: 0.1ms (from identity cache)           │   │
│   │  Policy lookup:       0.1ms (from index)                    │   │
│   │  Policy evaluation:   0.3ms (5-10 compiled policies)        │   │
│   │  Decision combine:    0.02ms                                │   │
│   │  Cache write:         0.03ms                                │   │
│   │  ─────────────────────────────                              │   │
│   │  Total:               0.6ms  ✓                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   Buffer for p99: 0.4ms                                             │
│   MEETS TARGET: < 1ms ✓                                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│                   POLICY ENGINE SUMMARY                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. INDEX policies for fast lookup (not full scan)                 │
│   2. COMPILE policies for fast evaluation                           │
│   3. CACHE decisions at multiple levels                             │
│   4. PRE-COMPUTE common evaluations                                 │
│   5. DENY LIST for immediate revocation                             │
│   6. DENY OVERRIDES for security (AWS model)                        │
│                                                                      │
│   Result: Sub-millisecond authorization at scale!                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**Now that we understand policy evaluation...**

We need to understand resource hierarchy and permission inheritance:

→ **[HLD-04: Resource Hierarchy](./04-resource-hierarchy.md)**












