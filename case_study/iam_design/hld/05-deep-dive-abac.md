# Deep Dive: Attribute-Based Access Control (ABAC)

## 📋 Overview

ABAC extends RBAC by adding **conditions** based on attributes. It's used when:
- Access depends on context (time, location, device)
- Access depends on resource attributes (classification, department)
- Access depends on relationship between user and resource attributes
- You need fine-grained control without role explosion

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ABAC CORE CONCEPT                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   RBAC:  "Editors can write documents"                                                  │
│                                                                                          │
│   ABAC:  "Editors can write documents                                                   │
│           WHERE user.department == document.department                                   │
│           AND   user.clearance >= document.classification                               │
│           AND   context.time BETWEEN 09:00 AND 18:00                                    │
│           AND   context.mfa_verified == true"                                           │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   ABAC COMPONENTS:                                                                      │
│                                                                                          │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐        │
│   │    SUBJECT    │   │    ACTION     │   │   RESOURCE    │   │   CONTEXT     │        │
│   │  (Principal)  │   │               │   │   (Object)    │   │ (Environment) │        │
│   │               │   │               │   │               │   │               │        │
│   │ • user_id     │   │ • operation   │   │ • resource_id │   │ • timestamp   │        │
│   │ • department  │   │   (read,      │   │ • type        │   │ • ip_address  │        │
│   │ • clearance   │   │    write,     │   │ • department  │   │ • device_type │        │
│   │ • location    │   │    delete)    │   │ • class-      │   │ • mfa_status  │        │
│   │ • role        │   │               │   │   ification   │   │ • session_age │        │
│   │ • groups      │   │               │   │ • owner       │   │ • location    │        │
│   └───────────────┘   └───────────────┘   └───────────────┘   └───────────────┘        │
│          │                   │                   │                   │                 │
│          └───────────────────┴───────────────────┴───────────────────┘                 │
│                                      │                                                  │
│                                      ▼                                                  │
│                         ┌─────────────────────────┐                                     │
│                         │    POLICY EVALUATION    │                                     │
│                         │    (Rule Matching)      │                                     │
│                         └─────────────────────────┘                                     │
│                                      │                                                  │
│                                      ▼                                                  │
│                         ┌─────────────────────────┐                                     │
│                         │    ALLOW or DENY        │                                     │
│                         └─────────────────────────┘                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📝 Policy Language Design

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              POLICY STRUCTURE                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   {                                                                                     │
│     "policy_id": "policy_dept_access",                                                 │
│     "name": "Department Document Access",                                              │
│     "description": "Users can access documents in their department",                   │
│     "effect": "ALLOW",                    // ALLOW or DENY                             │
│     "priority": 100,                      // Higher = evaluated first                  │
│                                                                                          │
│     "principal_spec": {                   // WHO does this apply to?                   │
│       "type": ["user", "service_account"],                                             │
│       "attributes": {                                                                   │
│         "status": {"equals": "ACTIVE"},                                                │
│         "department": {"exists": true}                                                 │
│       }                                                                                 │
│     },                                                                                  │
│                                                                                          │
│     "action_spec": {                      // WHAT actions are covered?                 │
│       "actions": ["document:read", "document:write"]                                   │
│     },                                                                                  │
│                                                                                          │
│     "resource_spec": {                    // ON WHAT resources?                        │
│       "type": "document",                                                               │
│       "attributes": {                                                                   │
│         "classification": {"in": ["public", "internal"]}                              │
│       }                                                                                 │
│     },                                                                                  │
│                                                                                          │
│     "conditions": [                       // UNDER WHAT conditions?                    │
│       {                                                                                 │
│         "type": "attribute_match",                                                     │
│         "left": {"ref": "subject.department"},                                        │
│         "operator": "equals",                                                          │
│         "right": {"ref": "resource.department"}                                       │
│       },                                                                                │
│       {                                                                                 │
│         "type": "attribute_compare",                                                   │
│         "left": {"ref": "subject.clearance_level"},                                   │
│         "operator": "gte",                                                             │
│         "right": {"ref": "resource.classification_level"}                             │
│       },                                                                                │
│       {                                                                                 │
│         "type": "context_check",                                                       │
│         "attribute": "context.mfa_verified",                                          │
│         "operator": "equals",                                                          │
│         "value": true                                                                   │
│       }                                                                                 │
│     ],                                                                                  │
│                                                                                          │
│     "condition_logic": "AND"              // AND, OR, or custom expression            │
│   }                                                                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Common Policy Patterns

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         COMMON ABAC POLICY PATTERNS                                      │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PATTERN 1: Department Isolation                                                       │
│   ───────────────────────────────                                                       │
│   "Users can only access resources in their own department"                            │
│                                                                                          │
│   {                                                                                     │
│     "effect": "ALLOW",                                                                  │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "subject.department"},                                        │
│         "operator": "equals",                                                          │
│         "right": {"ref": "resource.department"}                                       │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PATTERN 2: Clearance Level                                                            │
│   ──────────────────────────                                                            │
│   "Users can only access resources at or below their clearance level"                  │
│                                                                                          │
│   {                                                                                     │
│     "effect": "ALLOW",                                                                  │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "subject.clearance"},                                         │
│         "operator": "gte",                                                             │
│         "right": {"ref": "resource.classification"}                                   │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PATTERN 3: Business Hours Only                                                        │
│   ──────────────────────────────                                                        │
│   "Contractors can only access during business hours"                                  │
│                                                                                          │
│   {                                                                                     │
│     "principal_spec": {                                                                 │
│       "attributes": {"employment_type": "contractor"}                                  │
│     },                                                                                  │
│     "effect": "ALLOW",                                                                  │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "context.current_hour"},                                      │
│         "operator": "between",                                                         │
│         "right": [9, 18]                                                               │
│       },                                                                                │
│       {                                                                                 │
│         "left": {"ref": "context.day_of_week"},                                       │
│         "operator": "in",                                                              │
│         "right": ["MON", "TUE", "WED", "THU", "FRI"]                                  │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PATTERN 4: IP Whitelist/Blacklist                                                     │
│   ─────────────────────────────────                                                     │
│   "Block access from outside corporate network for sensitive resources"                │
│                                                                                          │
│   {                                                                                     │
│     "resource_spec": {                                                                  │
│       "attributes": {"sensitivity": "high"}                                            │
│     },                                                                                  │
│     "effect": "DENY",                                                                   │
│     "priority": 1000,  // High priority - checked first                               │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "context.ip_address"},                                        │
│         "operator": "not_in_cidr",                                                     │
│         "right": ["10.0.0.0/8", "192.168.0.0/16"]                                     │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PATTERN 5: MFA Required for Sensitive Operations                                      │
│   ─────────────────────────────────────────────────                                     │
│   "Require MFA for write/delete operations on sensitive resources"                     │
│                                                                                          │
│   {                                                                                     │
│     "action_spec": {"actions": ["*:write", "*:delete"]},                               │
│     "resource_spec": {                                                                  │
│       "attributes": {"sensitivity": {"in": ["high", "critical"]}}                     │
│     },                                                                                  │
│     "effect": "DENY",                                                                   │
│     "priority": 900,                                                                    │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "context.mfa_verified"},                                      │
│         "operator": "not_equals",                                                      │
│         "right": true                                                                   │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PATTERN 6: Owner Override                                                             │
│   ─────────────────────────                                                             │
│   "Resource owners can always access their resources"                                  │
│                                                                                          │
│   {                                                                                     │
│     "effect": "ALLOW",                                                                  │
│     "priority": 500,                                                                    │
│     "conditions": [                                                                     │
│       {                                                                                 │
│         "left": {"ref": "subject.user_id"},                                           │
│         "operator": "equals",                                                          │
│         "right": {"ref": "resource.owner_id"}                                         │
│       }                                                                                 │
│     ]                                                                                   │
│   }                                                                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔧 Condition Operators

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         SUPPORTED OPERATORS                                              │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   COMPARISON OPERATORS:                                                                 │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  Operator      Description                      Example                        │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │  equals        Exact match                      dept == "engineering"          │    │
│   │  not_equals    Not equal                        status != "suspended"          │    │
│   │  gt            Greater than                     clearance > 3                  │    │
│   │  gte           Greater than or equal            level >= required_level        │    │
│   │  lt            Less than                        age < 30                       │    │
│   │  lte           Less than or equal               priority <= 5                  │    │
│   │  in            Value in list                    dept IN ["eng", "product"]     │    │
│   │  not_in        Value not in list                role NOT IN ["guest"]          │    │
│   │  contains      String contains                  email CONTAINS "@acme.com"     │    │
│   │  starts_with   String starts with               resource STARTS WITH "project/"│    │
│   │  ends_with     String ends with                 file ENDS WITH ".md"           │    │
│   │  matches       Regex match                      id MATCHES "^proj-[0-9]+$"     │    │
│   │  between       Value in range                   hour BETWEEN [9, 18]           │    │
│   │  exists        Attribute exists                 manager_id EXISTS              │    │
│   │  not_exists    Attribute doesn't exist          deleted_at NOT EXISTS          │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   NETWORK OPERATORS:                                                                    │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  in_cidr       IP in CIDR range                 ip IN_CIDR "10.0.0.0/8"        │    │
│   │  not_in_cidr   IP not in CIDR range             ip NOT_IN_CIDR "192.168.0.0/16"│    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   TIME OPERATORS:                                                                       │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  time_between  Time in range                    time BETWEEN ["09:00", "18:00"]│    │
│   │  day_of_week   Day matches                      day IN ["MON", "TUE", "WED"]   │    │
│   │  date_before   Date before                      date < "2024-12-31"            │    │
│   │  date_after    Date after                       date > "2024-01-01"            │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   SET OPERATORS:                                                                        │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  any_of        Any value matches                groups ANY_OF ["admin", "ops"] │    │
│   │  all_of        All values required              tags ALL_OF ["approved"]       │    │
│   │  none_of       No values match                  flags NONE_OF ["blocked"]      │    │
│   │  subset_of     Values are subset                roles SUBSET_OF allowed_roles  │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚙️ ABAC Policy Engine

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ABAC POLICY ENGINE                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   EVALUATION FLOW:                                                                      │
│                                                                                          │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   1. COLLECT ATTRIBUTES                                                          │ │
│   │   ─────────────────────                                                          │ │
│   │                                                                                   │ │
│   │   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐               │ │
│   │   │ Subject Attrs   │   │ Resource Attrs  │   │ Context         │               │ │
│   │   │                 │   │                 │   │                 │               │ │
│   │   │ user_id: alice  │   │ resource_id:    │   │ timestamp:      │               │ │
│   │   │ dept: engineering│  │   doc:readme    │   │   2024-01-15    │               │ │
│   │   │ clearance: 3    │   │ dept: engineering│  │   10:30:00      │               │ │
│   │   │ groups: [eng]   │   │ class: internal │   │ ip: 10.0.0.50   │               │ │
│   │   │ roles: [dev]    │   │ owner: alice    │   │ mfa: true       │               │ │
│   │   └─────────────────┘   └─────────────────┘   └─────────────────┘               │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   2. FIND APPLICABLE POLICIES                                                    │ │
│   │   ────────────────────────────                                                   │ │
│   │                                                                                   │ │
│   │   Filter policies where:                                                         │ │
│   │   ├── principal_spec matches subject (type, attributes)                         │ │
│   │   ├── action_spec matches requested action                                       │ │
│   │   ├── resource_spec matches resource (type, attributes)                          │ │
│   │   └── policy is ACTIVE                                                           │ │
│   │                                                                                   │ │
│   │   Sort by priority (descending)                                                  │ │
│   │                                                                                   │ │
│   │   Result: [policy_1000, policy_900, policy_500, policy_100, ...]                │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   3. EVALUATE CONDITIONS                                                         │ │
│   │   ──────────────────────                                                         │ │
│   │                                                                                   │ │
│   │   For each policy (in priority order):                                           │ │
│   │                                                                                   │ │
│   │   ┌──────────────────────────────────────────────────────────────────────────┐  │ │
│   │   │  Policy: policy_block_external (priority 1000, effect: DENY)             │  │ │
│   │   │                                                                           │  │ │
│   │   │  Condition: context.ip NOT_IN_CIDR "10.0.0.0/8"                          │  │ │
│   │   │  Evaluate:  "10.0.0.50" NOT_IN_CIDR "10.0.0.0/8"                         │  │ │
│   │   │  Result:    FALSE (IP is in corporate range)                             │  │ │
│   │   │                                                                           │  │ │
│   │   │  Policy doesn't match → Continue to next policy                          │  │ │
│   │   └──────────────────────────────────────────────────────────────────────────┘  │ │
│   │                                                                                   │ │
│   │   ┌──────────────────────────────────────────────────────────────────────────┐  │ │
│   │   │  Policy: policy_dept_access (priority 100, effect: ALLOW)                │  │ │
│   │   │                                                                           │  │ │
│   │   │  Condition 1: subject.dept == resource.dept                              │  │ │
│   │   │  Evaluate:    "engineering" == "engineering"                             │  │ │
│   │   │  Result:      TRUE                                                        │  │ │
│   │   │                                                                           │  │ │
│   │   │  Condition 2: subject.clearance >= resource.classification               │  │ │
│   │   │  Evaluate:    3 >= 2                                                      │  │ │
│   │   │  Result:      TRUE                                                        │  │ │
│   │   │                                                                           │  │ │
│   │   │  All conditions TRUE → Policy matches → effect: ALLOW                    │  │ │
│   │   └──────────────────────────────────────────────────────────────────────────┘  │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   4. COMBINE RESULTS                                                             │ │
│   │   ──────────────────                                                             │ │
│   │                                                                                   │ │
│   │   Combining Algorithm:                                                           │ │
│   │   ├── If ANY policy returns DENY → Final decision: DENY                        │ │
│   │   ├── If ANY policy returns ALLOW and no DENY → Final decision: ALLOW          │ │
│   │   ├── If NO policy matches → Final decision: DENY (default deny)               │ │
│   │                                                                                   │ │
│   │   This is "Deny Override" combining algorithm (AWS IAM uses this)               │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   5. RETURN DECISION                                                             │ │
│   │   ──────────────────                                                             │ │
│   │                                                                                   │ │
│   │   {                                                                               │ │
│   │     "allowed": true,                                                             │ │
│   │     "policy_id": "policy_dept_access",                                           │ │
│   │     "reason": "Department match + clearance sufficient",                         │ │
│   │     "conditions_evaluated": 2,                                                   │ │
│   │     "policies_checked": 5,                                                       │ │
│   │     "latency_ms": 0.45                                                           │ │
│   │   }                                                                               │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 ABAC Performance Optimization

### Problem: Policy Scanning is O(n)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         THE ABAC PERFORMANCE PROBLEM                                     │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   NAIVE APPROACH:                                                                       │
│   ───────────────                                                                       │
│   For each authorization request:                                                       │
│     for policy in ALL_POLICIES:           # O(n) where n = 500,000 policies            │
│       if policy.matches_principal():                                                    │
│         if policy.matches_action():                                                     │
│           if policy.matches_resource():                                                 │
│             if policy.evaluate_conditions():                                            │
│               apply(policy)                                                             │
│                                                                                          │
│   With 500K policies × 1M requests/sec = 500 billion operations/sec                    │
│   IMPOSSIBLE!                                                                           │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Solution: Policy Indexing

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         POLICY INDEXING STRATEGY                                         │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Instead of scanning all policies, BUILD INDEXES:                                      │
│                                                                                          │
│   1. ACTION INDEX                                                                       │
│   ─────────────────                                                                     │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: (tenant_id, action)                                                      │    │
│   │   Value: [policy_ids]                                                           │    │
│   │                                                                                  │    │
│   │   Example:                                                                       │    │
│   │   ("acme", "document:write") → [policy_001, policy_042, policy_103]            │    │
│   │   ("acme", "document:read")  → [policy_001, policy_002, policy_042, ...]       │    │
│   │   ("acme", "*:*")            → [policy_admin_all]                              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   2. RESOURCE TYPE INDEX                                                                │
│   ──────────────────────                                                                 │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: (tenant_id, resource_type)                                               │    │
│   │   Value: [policy_ids]                                                           │    │
│   │                                                                                  │    │
│   │   Example:                                                                       │    │
│   │   ("acme", "document") → [policy_001, policy_002, policy_003, ...]             │    │
│   │   ("acme", "folder")   → [policy_010, policy_011, ...]                         │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   3. PRINCIPAL TYPE INDEX                                                               │
│   ───────────────────────                                                                │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: (tenant_id, principal_type)                                              │    │
│   │   Value: [policy_ids]                                                           │    │
│   │                                                                                  │    │
│   │   Example:                                                                       │    │
│   │   ("acme", "user")            → [policy_001, policy_002, ...]                  │    │
│   │   ("acme", "service_account") → [policy_050, policy_051, ...]                  │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   LOOKUP ALGORITHM:                                                                     │
│   ─────────────────                                                                     │
│   candidate_policies = (                                                                │
│       action_index[action] ∩                                                            │
│       action_index["*:*"] ∩        // Wildcard policies                                │
│       resource_type_index[resource_type] ∩                                             │
│       principal_type_index[principal_type]                                             │
│   )                                                                                     │
│                                                                                          │
│   # Now only evaluate ~10-50 policies instead of 500,000!                              │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Solution: Compiled Policies

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         POLICY COMPILATION                                               │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Instead of interpreting policy JSON at runtime, COMPILE to efficient form:           │
│                                                                                          │
│   ORIGINAL POLICY JSON:                                                                 │
│   ─────────────────────                                                                 │
│   {                                                                                     │
│     "conditions": [                                                                     │
│       {"left": "subject.department", "operator": "equals", "right": "resource.department"},│
│       {"left": "subject.clearance", "operator": "gte", "right": "resource.classification"}│
│     ],                                                                                  │
│     "condition_logic": "AND"                                                            │
│   }                                                                                     │
│                                                                                          │
│   COMPILED FORM (pseudo-bytecode):                                                      │
│   ─────────────────────────────────                                                     │
│   {                                                                                     │
│     "compiled_expression": {                                                            │
│       "type": "AND",                                                                    │
│       "operands": [                                                                     │
│         {                                                                               │
│           "type": "EQUALS",                                                             │
│           "left_path": ["subject", "department"],   // Pre-parsed path                 │
│           "right_path": ["resource", "department"], // Pre-parsed path                 │
│         },                                                                              │
│         {                                                                               │
│           "type": "GTE",                                                                │
│           "left_path": ["subject", "clearance"],                                       │
│           "right_path": ["resource", "classification"],                                │
│         }                                                                               │
│       ]                                                                                 │
│     },                                                                                  │
│     "required_subject_attrs": ["department", "clearance"],  // For validation         │
│     "required_resource_attrs": ["department", "classification"],                       │
│   }                                                                                     │
│                                                                                          │
│   EVALUATION (Optimized):                                                               │
│   ────────────────────────                                                              │
│   def evaluate_compiled_policy(compiled, subject, resource, context):                  │
│       # Direct attribute access using pre-parsed paths                                 │
│       # No JSON parsing, no string operations                                          │
│                                                                                          │
│       left_val = subject["department"]     # O(1) dict lookup                         │
│       right_val = resource["department"]   # O(1) dict lookup                         │
│       cond1 = (left_val == right_val)      # Direct comparison                        │
│                                                                                          │
│       left_val = subject["clearance"]      # O(1)                                     │
│       right_val = resource["classification"] # O(1)                                   │
│       cond2 = (left_val >= right_val)      # Direct comparison                        │
│                                                                                          │
│       return cond1 and cond2               # AND logic                                │
│                                                                                          │
│   Performance: ~100 nanoseconds per policy evaluation                                  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 ABAC + RBAC Integration

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         RBAC + ABAC HYBRID                                               │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Real-world systems use BOTH models together:                                          │
│                                                                                          │
│   RBAC: "WHO can do WHAT"                                                               │
│   ABAC: "UNDER WHAT CONDITIONS"                                                         │
│                                                                                          │
│   EVALUATION ORDER:                                                                     │
│                                                                                          │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   STEP 1: Check RBAC (Fast path)                                                 │ │
│   │   ──────────────────────────────                                                 │ │
│   │                                                                                   │ │
│   │   Does user have permission via roles?                                           │ │
│   │   └── YES → Check if any ABAC conditions apply                                  │ │
│   │   └── NO  → DENY (no role grants the permission)                                │ │
│   │                                                                                   │ │
│   │   Why first? RBAC is O(1), instant rejection if no role has permission          │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼ (If RBAC allows)                              │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   STEP 2: Check ABAC Deny Policies (High priority)                               │ │
│   │   ─────────────────────────────────────────────────                              │ │
│   │                                                                                   │ │
│   │   Any DENY policy with matching conditions?                                      │ │
│   │   └── YES → DENY (explicit deny overrides)                                      │ │
│   │   └── NO  → Continue                                                            │ │
│   │                                                                                   │ │
│   │   Examples of DENY policies:                                                     │ │
│   │   • Block access from external IP                                               │ │
│   │   • Block access without MFA                                                    │ │
│   │   • Block access outside business hours                                         │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼ (If no DENY)                                  │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   STEP 3: Check ABAC Allow Policies (Additional conditions)                     │ │
│   │   ──────────────────────────────────────────────────────                         │ │
│   │                                                                                   │ │
│   │   Role assignment may have conditions attached:                                  │ │
│   │                                                                                   │ │
│   │   Example: Alice has "Editor" role WITH CONDITION:                              │ │
│   │   {                                                                               │ │
│   │     "role": "Editor",                                                            │ │
│   │     "condition": {                                                               │ │
│   │       "subject.department": {"equals": "resource.department"}                   │ │
│   │     }                                                                            │ │
│   │   }                                                                               │ │
│   │                                                                                   │ │
│   │   If condition matches → ALLOW                                                  │ │
│   │   If condition fails → Check other role assignments                            │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   FINAL DECISION                                                                 │ │
│   │   ──────────────                                                                 │ │
│   │                                                                                   │ │
│   │   └── ALLOW if: RBAC allows AND no ABAC DENY AND ABAC conditions met           │ │
│   │   └── DENY otherwise                                                            │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Architecture Improvement After ABAC Deep Dive

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                     ARCHITECTURE UPDATE: ABAC ENGINE                                     │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                           POLICY DECISION POINT (PDP)                            │  │
│   ├─────────────────────────────────────────────────────────────────────────────────┤  │
│   │                                                                                  │  │
│   │   ┌───────────────┐       ┌───────────────┐       ┌───────────────┐            │  │
│   │   │  RBAC Engine  │──────►│  ABAC Engine  │──────►│  Decision     │            │  │
│   │   │               │       │               │       │  Combiner     │            │  │
│   │   │  • Role check │       │  • Policy eval│       │               │            │  │
│   │   │  • O(1)       │       │  • Conditions │       │  • DENY wins  │            │  │
│   │   │  • Fast path  │       │  • O(log n)   │       │  • OR ALLOW   │            │  │
│   │   └───────────────┘       └───────────────┘       └───────────────┘            │  │
│   │          │                       │                                              │  │
│   │          │                       │                                              │  │
│   │          ▼                       ▼                                              │  │
│   │   ┌───────────────┐       ┌───────────────┐                                    │  │
│   │   │  Permissions  │       │  Policy       │                                    │  │
│   │   │  Cache        │       │  Index        │                                    │  │
│   │   │  (Redis)      │       │  (In-Memory)  │                                    │  │
│   │   └───────────────┘       └───────────────┘                                    │  │
│   │                                  │                                              │  │
│   │                                  ▼                                              │  │
│   │                           ┌───────────────┐                                    │  │
│   │                           │  Compiled     │                                    │  │
│   │                           │  Policies     │                                    │  │
│   │                           │  (In-Memory)  │                                    │  │
│   │                           └───────────────┘                                    │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   NEW COMPONENTS ADDED:                                                                 │
│   ├── ABAC Engine: Evaluates attribute-based policies                                 │
│   ├── Policy Index: Hash index by action, resource_type, principal_type              │
│   ├── Compiled Policies: Pre-parsed, optimized policy expressions                    │
│   └── Decision Combiner: Applies deny-override combining algorithm                   │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Performance Metrics After ABAC Optimization

| Metric | Before (Naive ABAC) | After (Optimized) | Target |
|--------|---------------------|-------------------|--------|
| **Policies scanned** | 500,000 | ~20 (indexed) | < 100 ✅ |
| **Latency per policy** | 1ms (JSON parse) | 100ns (compiled) | < 1μs ✅ |
| **Total ABAC latency** | 500ms | 0.2ms | < 1ms ✅ |
| **Memory for policies** | 1GB (raw JSON) | 200MB (compiled) | Acceptable ✅ |

---

## ⏭️ What's Next?

RBAC + ABAC handle role and attribute-based access well, but what about:
- "Alice can edit documents she owns"
- "Alice can view documents shared with her team"
- "Permissions inherited through folder structure"

These require **ReBAC (Relationship-Based Access Control)**:
- **[06-deep-dive-rebac.md](./06-deep-dive-rebac.md)** - Implementing Google Zanzibar-style relationship-based access.












