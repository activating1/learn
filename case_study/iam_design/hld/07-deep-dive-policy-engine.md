# Deep Dive: Unified Policy Evaluation Engine

## 📋 Overview

This document explains how we combine RBAC, ABAC, and ReBAC into a **unified policy evaluation engine** that:
- Evaluates all three models in an optimized order
- Resolves conflicts between different authorization sources
- Provides explainable decisions for debugging and audit
- Maintains sub-millisecond latency

---

## 🔄 Unified Evaluation Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          UNIFIED EVALUATION FLOW                                         │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   INPUT:                                                                                │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  {                                                                              │    │
│   │    "principal": {"type": "user", "id": "alice"},                               │    │
│   │    "action": "document:write",                                                 │    │
│   │    "resource": {"type": "document", "id": "project-x/readme.md"},             │    │
│   │    "context": {"ip": "10.0.0.50", "mfa": true, "time": "10:30:00"}            │    │
│   │  }                                                                              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 1: IDENTITY RESOLUTION                                                    │  │
│   │  ────────────────────────────                                                    │  │
│   │                                                                                  │  │
│   │  Resolve all identity information for the principal:                            │  │
│   │  ├── User attributes (department, clearance, location)                         │  │
│   │  ├── Group memberships (direct + transitive)                                   │  │
│   │  ├── Role assignments (global + scoped)                                        │  │
│   │  └── Effective permissions from roles                                          │  │
│   │                                                                                  │  │
│   │  Cache: Check identity cache first (99% hit rate expected)                     │  │
│   │  Latency: 0.1ms (cached) / 5ms (miss)                                          │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 2: RESOURCE RESOLUTION                                                    │  │
│   │  ───────────────────────────                                                     │  │
│   │                                                                                  │  │
│   │  Resolve resource information:                                                  │  │
│   │  ├── Resource attributes (department, classification, owner)                   │  │
│   │  ├── Resource hierarchy (ancestors up to org root)                             │  │
│   │  └── Direct relationships on resource (ReBAC tuples)                           │  │
│   │                                                                                  │  │
│   │  Cache: Check resource cache first                                              │  │
│   │  Latency: 0.1ms (cached) / 3ms (miss)                                          │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 3: DENY CHECK (Fail Fast)                                                │  │
│   │  ────────────────────────────────                                                │  │
│   │                                                                                  │  │
│   │  Check high-priority DENY policies first:                                       │  │
│   │  ├── Explicit deny policies (ABAC)                                             │  │
│   │  ├── User/resource disabled status                                             │  │
│   │  ├── IP blocklists                                                             │  │
│   │  └── MFA requirements                                                          │  │
│   │                                                                                  │  │
│   │  If ANY deny matches → DENY immediately (short-circuit)                        │  │
│   │  Latency: 0.1ms                                                                 │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 4: RBAC CHECK (Fast Path)                                                │  │
│   │  ────────────────────────────────                                                │  │
│   │                                                                                  │  │
│   │  Check pre-computed role permissions:                                           │  │
│   │  ├── Does user have global permission for action?                              │  │
│   │  ├── Does user have scoped permission for this resource?                       │  │
│   │  └── Check any conditions attached to role assignments                         │  │
│   │                                                                                  │  │
│   │  If ALLOW found with satisfied conditions → continue to Phase 6                │  │
│   │  If no RBAC permission → continue to Phase 5                                   │  │
│   │  Latency: 0.1ms (O(1) hash lookups)                                            │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 5: ReBAC CHECK (Relationship Path)                                       │  │
│   │  ──────────────────────────────────────                                          │  │
│   │                                                                                  │  │
│   │  Check relationship-based permissions:                                          │  │
│   │  ├── Is user the owner of resource?                                            │  │
│   │  ├── Is user directly granted access (viewer, editor)?                         │  │
│   │  ├── Does user's group have access?                                            │  │
│   │  └── Is access inherited from parent resources?                                │  │
│   │                                                                                  │  │
│   │  If ALLOW found → continue to Phase 6                                          │  │
│   │  If no ReBAC permission → continue to Phase 6                                  │  │
│   │  Latency: 0.2ms (cached) / 2ms (graph traversal)                               │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 6: ABAC POLICY EVALUATION                                                │  │
│   │  ────────────────────────────────                                                │  │
│   │                                                                                  │  │
│   │  Evaluate ABAC policies with conditions:                                        │  │
│   │  ├── Find applicable policies (via index)                                      │  │
│   │  ├── Evaluate conditions against context                                       │  │
│   │  └── Apply combining algorithm                                                 │  │
│   │                                                                                  │  │
│   │  Latency: 0.2ms                                                                 │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 7: DECISION COMBINING                                                    │  │
│   │  ────────────────────────────                                                    │  │
│   │                                                                                  │  │
│   │  Combine results from all phases:                                               │  │
│   │                                                                                  │  │
│   │  ALGORITHM: Deny Override with Allow Fallback                                  │  │
│   │  ─────────────────────────────────────────────                                  │  │
│   │  1. If ANY phase returned explicit DENY → DENY                                 │  │
│   │  2. If RBAC returned ALLOW → ALLOW                                             │  │
│   │  3. If ReBAC returned ALLOW → ALLOW                                            │  │
│   │  4. If ABAC returned ALLOW → ALLOW                                             │  │
│   │  5. Otherwise → DENY (default deny)                                            │  │
│   │                                                                                  │  │
│   │  Latency: 0.01ms                                                                │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  PHASE 8: AUDIT LOGGING (Async)                                                 │  │
│   │  ───────────────────────────────                                                 │  │
│   │                                                                                  │  │
│   │  Log decision asynchronously (non-blocking):                                    │  │
│   │  ├── Decision result                                                            │  │
│   │  ├── Which policies/rules matched                                              │  │
│   │  ├── Full context for replay                                                   │  │
│   │  └── Latency metrics                                                           │  │
│   │                                                                                  │  │
│   │  Latency: 0ms (fire-and-forget to queue)                                       │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                         │                                               │
│                                         ▼                                               │
│   OUTPUT:                                                                               │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  {                                                                              │    │
│   │    "allowed": true,                                                            │    │
│   │    "decision_id": "dec_abc123",                                                │    │
│   │    "reason": "RBAC: Role 'editor' grants document:write",                      │    │
│   │    "sources": ["rbac"],                                                        │    │
│   │    "policies_evaluated": 5,                                                    │    │
│   │    "latency_ms": 0.45                                                          │    │
│   │  }                                                                              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   TOTAL LATENCY: 0.3-0.8ms (target: <1ms ✅)                                           │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔀 Decision Combining Algorithm

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          COMBINING ALGORITHMS                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   We use "DENY OVERRIDE" combining (same as AWS IAM):                                  │
│                                                                                          │
│   PRIORITY ORDER:                                                                       │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │   1. EXPLICIT DENY     (highest priority - blocks everything)                  │    │
│   │            │                                                                    │    │
│   │            ▼                                                                    │    │
│   │   2. EXPLICIT ALLOW    (from RBAC, ReBAC, or ABAC)                            │    │
│   │            │                                                                    │    │
│   │            ▼                                                                    │    │
│   │   3. IMPLICIT DENY     (no allow found - default behavior)                    │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   COMBINING PSEUDOCODE:                                                                 │
│                                                                                          │
│   def combine_decisions(rbac_result, rebac_result, abac_results):                      │
│       # Step 1: Check for any explicit DENY                                            │
│       for result in abac_results:                                                       │
│           if result.effect == DENY and result.matched:                                 │
│               return Decision(                                                          │
│                   allowed=False,                                                        │
│                   reason=f"Explicit DENY: {result.policy_id}",                         │
│                   source="abac_deny"                                                   │
│               )                                                                         │
│                                                                                          │
│       # Step 2: Check RBAC (fastest, most common)                                      │
│       if rbac_result.allowed:                                                          │
│           # Check if RBAC has conditions that must be satisfied                        │
│           if rbac_result.conditions_satisfied:                                         │
│               return Decision(                                                          │
│                   allowed=True,                                                        │
│                   reason=f"RBAC: {rbac_result.role} grants permission",               │
│                   source="rbac"                                                        │
│               )                                                                         │
│                                                                                          │
│       # Step 3: Check ReBAC (relationship-based)                                       │
│       if rebac_result.allowed:                                                         │
│           return Decision(                                                              │
│               allowed=True,                                                            │
│               reason=f"ReBAC: {rebac_result.relation} on {rebac_result.path}",        │
│               source="rebac"                                                           │
│           )                                                                             │
│                                                                                          │
│       # Step 4: Check ABAC ALLOW policies                                              │
│       for result in abac_results:                                                       │
│           if result.effect == ALLOW and result.matched:                                │
│               return Decision(                                                          │
│                   allowed=True,                                                        │
│                   reason=f"ABAC: {result.policy_id}",                                  │
│                   source="abac"                                                        │
│               )                                                                         │
│                                                                                          │
│       # Step 5: Default deny                                                           │
│       return Decision(                                                                  │
│           allowed=False,                                                               │
│           reason="No matching ALLOW policy found",                                     │
│           source="default_deny"                                                        │
│       )                                                                                 │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Decision Explanation (For Debugging & Audit)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          EXPLAINABLE DECISIONS                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Every decision includes full explanation:                                             │
│                                                                                          │
│   ALLOW EXAMPLE:                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  {                                                                              │    │
│   │    "decision_id": "dec_abc123",                                                │    │
│   │    "allowed": true,                                                            │    │
│   │    "principal": "user:alice",                                                  │    │
│   │    "action": "document:write",                                                 │    │
│   │    "resource": "document:project-x/readme.md",                                │    │
│   │                                                                                 │    │
│   │    "decision_source": "rbac",                                                  │    │
│   │    "reason": "Role 'editor' grants document:write permission",                │    │
│   │                                                                                 │    │
│   │    "evaluation_trace": {                                                       │    │
│   │      "identity_resolution": {                                                  │    │
│   │        "user_id": "alice",                                                     │    │
│   │        "groups": ["engineering", "project-x"],                                │    │
│   │        "roles": [                                                              │    │
│   │          {"role": "developer", "scope": "global"},                            │    │
│   │          {"role": "editor", "scope": "project:project-x"}                     │    │
│   │        ]                                                                        │    │
│   │      },                                                                         │    │
│   │      "deny_check": {                                                           │    │
│   │        "policies_checked": 3,                                                  │    │
│   │        "denies_found": 0                                                       │    │
│   │      },                                                                         │    │
│   │      "rbac_check": {                                                           │    │
│   │        "matching_role": "editor",                                             │    │
│   │        "scope": "project:project-x",                                          │    │
│   │        "permission": "document:write",                                         │    │
│   │        "result": "ALLOW"                                                       │    │
│   │      },                                                                         │    │
│   │      "rebac_check": "SKIPPED (RBAC already allowed)",                         │    │
│   │      "abac_check": "SKIPPED (RBAC already allowed)"                           │    │
│   │    },                                                                           │    │
│   │                                                                                 │    │
│   │    "latency": {                                                                │    │
│   │      "identity_resolution_ms": 0.12,                                          │    │
│   │      "resource_resolution_ms": 0.08,                                          │    │
│   │      "deny_check_ms": 0.05,                                                   │    │
│   │      "rbac_check_ms": 0.10,                                                   │    │
│   │      "total_ms": 0.35                                                         │    │
│   │    }                                                                            │    │
│   │  }                                                                              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   DENY EXAMPLE:                                                                         │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  {                                                                              │    │
│   │    "decision_id": "dec_def456",                                                │    │
│   │    "allowed": false,                                                           │    │
│   │    "principal": "user:bob",                                                    │    │
│   │    "action": "document:delete",                                                │    │
│   │    "resource": "document:secret/passwords.txt",                               │    │
│   │                                                                                 │    │
│   │    "decision_source": "abac_deny",                                             │    │
│   │    "reason": "Explicit DENY: External IP blocked for sensitive resources",    │    │
│   │                                                                                 │    │
│   │    "evaluation_trace": {                                                       │    │
│   │      "deny_check": {                                                           │    │
│   │        "policies_checked": 3,                                                  │    │
│   │        "matching_policy": {                                                    │    │
│   │          "policy_id": "policy_block_external",                                │    │
│   │          "name": "Block External Access",                                     │    │
│   │          "condition": "context.ip NOT_IN_CIDR 10.0.0.0/8",                   │    │
│   │          "context_value": "203.0.113.50",                                    │    │
│   │          "result": "DENY"                                                      │    │
│   │        }                                                                        │    │
│   │      },                                                                         │    │
│   │      "rbac_check": "SKIPPED (explicit deny)",                                 │    │
│   │      "rebac_check": "SKIPPED (explicit deny)",                                │    │
│   │      "abac_check": "SKIPPED (explicit deny)"                                  │    │
│   │    },                                                                           │    │
│   │                                                                                 │    │
│   │    "recommendation": "Access from corporate network (10.x.x.x) required"      │    │
│   │  }                                                                              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚡ Optimization: Short-Circuit Evaluation

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          SHORT-CIRCUIT OPTIMIZATIONS                                     │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   KEY INSIGHT: Stop evaluating as soon as we know the answer                           │
│                                                                                          │
│   OPTIMIZATION 1: Early DENY Exit                                                       │
│   ───────────────────────────────                                                       │
│   If high-priority DENY policy matches → return immediately                            │
│   Don't bother checking RBAC, ReBAC, or ABAC ALLOW policies                           │
│                                                                                          │
│   Example:                                                                              │
│   - User status = SUSPENDED                                                             │
│   - Return DENY in Phase 3 (0.1ms total)                                               │
│   - Skip Phases 4, 5, 6                                                                │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   OPTIMIZATION 2: RBAC Fast Path                                                        │
│   ──────────────────────────────                                                        │
│   If RBAC grants permission with no conditions → return immediately                    │
│   Don't check ReBAC or ABAC (unless they might DENY)                                   │
│                                                                                          │
│   Example:                                                                              │
│   - User has global "admin" role                                                        │
│   - Return ALLOW in Phase 4 (0.3ms total)                                              │
│   - Skip ReBAC graph traversal (saves 0.2-2ms)                                         │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   OPTIMIZATION 3: Permission Bloom Filter                                               │
│   ────────────────────────────────────────                                              │
│   Before RBAC lookup, check bloom filter:                                              │
│   - If permission definitely NOT in user's permissions → skip RBAC                    │
│   - Proceed to ReBAC/ABAC                                                              │
│                                                                                          │
│   Reduces unnecessary cache lookups for users without the permission                   │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   EVALUATION ORDER RATIONALE:                                                           │
│   ───────────────────────────                                                           │
│                                                                                          │
│   1. DENY first    - Security (DENY must always be checked)                            │
│   2. RBAC second   - Fastest (O(1) hash lookup, 80% of decisions)                     │
│   3. ReBAC third   - Medium (cached graph, 15% of decisions)                          │
│   4. ABAC last     - Slowest (policy evaluation, 5% of decisions)                     │
│                                                                                          │
│   This ordering ensures:                                                                │
│   - 80% of requests: 0.3ms (RBAC hit)                                                  │
│   - 15% of requests: 0.5ms (ReBAC hit)                                                 │
│   - 5% of requests: 0.8ms (full evaluation)                                            │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Policy Engine Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          POLICY ENGINE COMPONENTS                                        │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                              POLICY DECISION POINT (PDP)                         │  │
│   ├─────────────────────────────────────────────────────────────────────────────────┤  │
│   │                                                                                  │  │
│   │   ┌────────────────────────────────────────────────────────────────────────┐    │  │
│   │   │                         REQUEST HANDLER                                 │    │  │
│   │   │                                                                         │    │  │
│   │   │  • Parse authorization request                                          │    │  │
│   │   │  • Validate input                                                       │    │  │
│   │   │  • Create evaluation context                                            │    │  │
│   │   └────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                    │                                             │  │
│   │                                    ▼                                             │  │
│   │   ┌────────────────────────────────────────────────────────────────────────┐    │  │
│   │   │                       IDENTITY RESOLVER                                 │    │  │
│   │   │                                                                         │    │  │
│   │   │  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────┐     │    │  │
│   │   │  │ User Cache  │    │Group Cache  │    │ Role Permissions Cache  │     │    │  │
│   │   │  │             │    │ (flattened) │    │ (pre-computed)          │     │    │  │
│   │   │  └─────────────┘    └─────────────┘    └─────────────────────────┘     │    │  │
│   │   └────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                    │                                             │  │
│   │                                    ▼                                             │  │
│   │   ┌────────────────────────────────────────────────────────────────────────┐    │  │
│   │   │                       RESOURCE RESOLVER                                 │    │  │
│   │   │                                                                         │    │  │
│   │   │  ┌─────────────────────┐    ┌──────────────────────────────────────┐   │    │  │
│   │   │  │ Resource Attributes │    │ Hierarchy Cache (ancestors)          │   │    │  │
│   │   │  │ Cache               │    │                                      │   │    │  │
│   │   │  └─────────────────────┘    └──────────────────────────────────────┘   │    │  │
│   │   └────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                    │                                             │  │
│   │                                    ▼                                             │  │
│   │   ┌────────────────────────────────────────────────────────────────────────┐    │  │
│   │   │                       EVALUATION ENGINES                                │    │  │
│   │   │                                                                         │    │  │
│   │   │  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐              │    │  │
│   │   │  │ Deny Checker  │  │  RBAC Engine  │  │ ReBAC Engine  │              │    │  │
│   │   │  │               │  │               │  │               │              │    │  │
│   │   │  │ • Deny index  │  │ • Perm lookup │  │ • Tuple check │              │    │  │
│   │   │  │ • Status chk  │  │ • Scope check │  │ • Graph walk  │              │    │  │
│   │   │  └───────────────┘  └───────────────┘  └───────────────┘              │    │  │
│   │   │                                                                         │    │  │
│   │   │                     ┌───────────────┐                                  │    │  │
│   │   │                     │  ABAC Engine  │                                  │    │  │
│   │   │                     │               │                                  │    │  │
│   │   │                     │ • Policy idx  │                                  │    │  │
│   │   │                     │ • Compiled    │                                  │    │  │
│   │   │                     │   evaluation  │                                  │    │  │
│   │   │                     └───────────────┘                                  │    │  │
│   │   └────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                    │                                             │  │
│   │                                    ▼                                             │  │
│   │   ┌────────────────────────────────────────────────────────────────────────┐    │  │
│   │   │                       DECISION COMBINER                                 │    │  │
│   │   │                                                                         │    │  │
│   │   │  • Deny override algorithm                                              │    │  │
│   │   │  • Generate explanation                                                 │    │  │
│   │   │  • Emit audit event                                                     │    │  │
│   │   └────────────────────────────────────────────────────────────────────────┘    │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Performance Breakdown

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          LATENCY BREAKDOWN                                               │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   TYPICAL REQUEST (80% - RBAC hit):                                                     │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Phase                          Time        Cumulative                         │    │
│   │  ──────────────────────────────────────────────────────────                    │    │
│   │  Request parsing               0.01ms       0.01ms                             │    │
│   │  Identity resolution (cached)  0.10ms       0.11ms                             │    │
│   │  Resource resolution (cached)  0.05ms       0.16ms                             │    │
│   │  Deny check                    0.05ms       0.21ms                             │    │
│   │  RBAC lookup                   0.08ms       0.29ms  ← ALLOW found             │    │
│   │  Audit log (async)             0.00ms       0.29ms                             │    │
│   │  Response                      0.01ms       0.30ms                             │    │
│   │  ───────────────────────────────────────────────────                           │    │
│   │  TOTAL                                      0.30ms ✅                          │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   REBAC REQUEST (15% - Relationship check):                                             │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Phase                          Time        Cumulative                         │    │
│   │  ──────────────────────────────────────────────────────────                    │    │
│   │  Request parsing               0.01ms       0.01ms                             │    │
│   │  Identity resolution (cached)  0.10ms       0.11ms                             │    │
│   │  Resource resolution (cached)  0.05ms       0.16ms                             │    │
│   │  Deny check                    0.05ms       0.21ms                             │    │
│   │  RBAC lookup (no match)        0.05ms       0.26ms                             │    │
│   │  ReBAC traversal (cached)      0.20ms       0.46ms  ← ALLOW found             │    │
│   │  Audit log (async)             0.00ms       0.46ms                             │    │
│   │  Response                      0.01ms       0.47ms                             │    │
│   │  ───────────────────────────────────────────────────                           │    │
│   │  TOTAL                                      0.47ms ✅                          │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   FULL EVALUATION (5% - ABAC needed):                                                   │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Phase                          Time        Cumulative                         │    │
│   │  ──────────────────────────────────────────────────────────                    │    │
│   │  Request parsing               0.01ms       0.01ms                             │    │
│   │  Identity resolution (cached)  0.10ms       0.11ms                             │    │
│   │  Resource resolution (cached)  0.10ms       0.21ms                             │    │
│   │  Deny check                    0.10ms       0.31ms                             │    │
│   │  RBAC lookup (no match)        0.05ms       0.36ms                             │    │
│   │  ReBAC traversal (no match)    0.20ms       0.56ms                             │    │
│   │  ABAC evaluation               0.20ms       0.76ms  ← ALLOW found             │    │
│   │  Audit log (async)             0.00ms       0.76ms                             │    │
│   │  Response                      0.01ms       0.77ms                             │    │
│   │  ───────────────────────────────────────────────────                           │    │
│   │  TOTAL                                      0.77ms ✅                          │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   WEIGHTED AVERAGE: 0.80 × 0.30 + 0.15 × 0.47 + 0.05 × 0.77 = 0.35ms                  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⏭️ What's Next?

The policy engine is designed. Now we need to ensure:
- **Caching works correctly** across all layers
- **Consistency is maintained** when policies change
- **Revocation is immediate** for security

**[08-deep-dive-caching-consistency.md](./08-deep-dive-caching-consistency.md)** - Caching architecture and consistency guarantees.












