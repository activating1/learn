# Problem Statement & Requirements

## 🎯 The Business Context

Modern organizations need to control **who can access what** across their entire digital ecosystem. This includes:

1. **Internal users** - Employees accessing company resources
2. **External users** - Partners, contractors, customers
3. **Service accounts** - Applications and automated systems
4. **Federated identities** - Users from external identity providers

```
┌──────────────────────────────────────────────────────────────────────────┐
│                      IDENTITY & ACCESS MANAGEMENT ECOSYSTEM               │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│   WHO (Principals)              WHAT (Actions)          ON WHAT (Resources)
│   ───────────────               ─────────────           ─────────────────  
│                                                                           │
│   ┌─────────────┐              ┌─────────────┐         ┌─────────────┐   │
│   │    Users    │              │    Read     │         │    Files    │   │
│   │  (Humans)   │              │   Write     │         │  Databases  │   │
│   └─────────────┘              │   Delete    │         │    APIs     │   │
│                                │   Share     │         │  Services   │   │
│   ┌─────────────┐              │   Admin     │         │   Buckets   │   │
│   │   Groups    │              └─────────────┘         │   Secrets   │   │
│   │             │                                      └─────────────┘   │
│   └─────────────┘                     │                                   │
│                                       │                                   │
│   ┌─────────────┐                     ▼                                   │
│   │   Service   │         ┌─────────────────────┐                        │
│   │  Accounts   │         │   IAM SYSTEM        │                        │
│   │  (Apps)     │◄───────►│                     │                        │
│   └─────────────┘         │   "Can Principal X  │                        │
│                           │    perform Action Y │                        │
│   ┌─────────────┐         │    on Resource Z?" │                        │
│   │  Federated  │         │                     │                        │
│   │  Identities │         │   ALLOW or DENY    │                        │
│   │  (SSO/SAML) │         └─────────────────────┘                        │
│   └─────────────┘                                                         │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

### Real-World Examples

| System | Principals | Actions | Resources |
|--------|-----------|---------|-----------|
| **AWS** | Users, Roles, Services | s3:GetObject, ec2:StartInstance | S3 Buckets, EC2 Instances |
| **Google Workspace** | Users, Groups, Service Accounts | read, write, comment, share | Docs, Sheets, Drives |
| **GitHub** | Users, Teams, Apps | read, write, admin, triage | Repos, Orgs, Projects |
| **Kubernetes** | Users, ServiceAccounts | get, list, create, delete | Pods, Services, Secrets |

---

## 📋 Functional Requirements

### FR-1: Identity Management

> **Manage the lifecycle of all identity types in the system.**

```
┌────────────────────────────────────────────────────────────────────────┐
│                         IDENTITY MANAGEMENT                             │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   USERS                         GROUPS                                  │
│   ─────                         ──────                                  │
│   • Create/Update/Delete        • Create/Update/Delete                  │
│   • Attributes (dept, location) • Add/Remove members                    │
│   • Enable/Disable              • Nested groups support                 │
│   • Password policies           • Group-based permissions               │
│                                                                         │
│   SERVICE ACCOUNTS              ROLES                                   │
│   ────────────────              ─────                                   │
│   • For applications/services   • Collection of permissions             │
│   • API keys / credentials      • Assignable to users/groups            │
│   • Rotation policies           • Hierarchical roles                    │
│   • Scoped permissions          • Role inheritance                      │
│                                                                         │
│   FEDERATION                                                            │
│   ──────────                                                            │
│   • SAML 2.0 integration        • Claims mapping                        │
│   • OIDC integration            • Just-in-time provisioning             │
│   • External IdP trust          • Attribute synchronization             │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### FR-2: Permission & Policy Management

> **Define what actions principals can perform on resources.**

```
┌────────────────────────────────────────────────────────────────────────┐
│                       PERMISSION MODELS                                 │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   RBAC (Role-Based)                                                     │
│   ─────────────────                                                     │
│   User ──► Role ──► Permissions                                         │
│                                                                         │
│   Example:                                                              │
│   ┌──────────┐    ┌───────────────┐    ┌─────────────────────────┐     │
│   │  Alice   │───►│    Editor     │───►│ documents:read          │     │
│   └──────────┘    │    (Role)     │    │ documents:write         │     │
│                   └───────────────┘    │ documents:delete        │     │
│                                        └─────────────────────────┘     │
│                                                                         │
│   ABAC (Attribute-Based)                                               │
│   ──────────────────────                                                │
│   Policy evaluates: Subject Attrs + Object Attrs + Environment         │
│                                                                         │
│   Example Policy:                                                       │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  ALLOW read ON documents                                        │   │
│   │  WHERE subject.department == resource.department                │   │
│   │  AND   subject.clearance_level >= resource.classification      │   │
│   │  AND   environment.time BETWEEN '09:00' AND '18:00'            │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│   ReBAC (Relationship-Based)                                           │
│   ──────────────────────────                                           │
│   Access based on relationship graph                                    │
│                                                                         │
│   Example (Google Docs style):                                         │
│   ┌─────────────────────────────────────────────────────────────┐      │
│   │        owner                    viewer                       │      │
│   │  Alice ────────► Document1 ◄──────────── Bob                │      │
│   │                      │                                       │      │
│   │                      │ parent                                │      │
│   │                      ▼                                       │      │
│   │                  Folder1 ◄──────── Carol (editor)           │      │
│   │                                                              │      │
│   │  Rule: "viewer" of parent implies "viewer" of child        │      │
│   │  Result: Carol can view Document1 (inherited from Folder1) │      │
│   └─────────────────────────────────────────────────────────────┘      │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### FR-3: Authorization Decision

> **Evaluate access requests in real-time.**

```
┌────────────────────────────────────────────────────────────────────────┐
│                      AUTHORIZATION DECISION FLOW                        │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   INPUT (Authorization Request):                                        │
│   ┌─────────────────────────────────────────────────────────────────┐  │
│   │  {                                                               │  │
│   │    "principal": "user:alice@company.com",                        │  │
│   │    "action": "documents:write",                                  │  │
│   │    "resource": "document:project-x/report.docx",                │  │
│   │    "context": {                                                  │  │
│   │      "ip_address": "10.0.0.50",                                 │  │
│   │      "timestamp": "2024-01-15T10:30:00Z",                       │  │
│   │      "mfa_verified": true                                       │  │
│   │    }                                                             │  │
│   │  }                                                               │  │
│   └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│   EVALUATION STEPS:                                                     │
│   ┌─────────────────────────────────────────────────────────────────┐  │
│   │  1. Resolve principal identity                                   │  │
│   │     └── user:alice → groups: [engineering, project-x]           │  │
│   │     └── roles: [developer, project-x-contributor]               │  │
│   │     └── attributes: {dept: "engineering", level: "senior"}      │  │
│   │                                                                  │  │
│   │  2. Resolve resource hierarchy                                   │  │
│   │     └── document:project-x/report.docx                          │  │
│   │     └── parent: folder:project-x                                │  │
│   │     └── grandparent: org:acme-corp                              │  │
│   │                                                                  │  │
│   │  3. Gather applicable policies                                   │  │
│   │     └── Direct policies on resource                             │  │
│   │     └── Inherited policies from parents                         │  │
│   │     └── Role-based policies                                     │  │
│   │     └── Organization-wide policies                              │  │
│   │                                                                  │  │
│   │  4. Evaluate all policies                                        │  │
│   │     └── Check conditions (time, location, MFA, etc.)            │  │
│   │     └── Apply precedence rules                                  │  │
│   │                                                                  │  │
│   │  5. Return decision                                              │  │
│   └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│   OUTPUT (Authorization Decision):                                      │
│   ┌─────────────────────────────────────────────────────────────────┐  │
│   │  {                                                               │  │
│   │    "decision": "ALLOW",                                         │  │
│   │    "reason": "Role 'project-x-contributor' grants write access",│  │
│   │    "policies_evaluated": ["policy-123", "policy-456"],          │  │
│   │    "decision_id": "dec-789abc"                                  │  │
│   │  }                                                               │  │
│   └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### FR-4: Resource Hierarchy & Inheritance

> **Support hierarchical resource organization with permission inheritance.**

```
┌────────────────────────────────────────────────────────────────────────┐
│                     RESOURCE HIERARCHY EXAMPLE                          │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│                        ┌───────────────────┐                           │
│                        │   Organization    │                           │
│                        │   (acme-corp)     │                           │
│                        │                   │                           │
│                        │  Policy: "Admins  │                           │
│                        │  can manage all"  │                           │
│                        └────────┬──────────┘                           │
│                                 │                                       │
│                    ┌────────────┴────────────┐                         │
│                    │                         │                          │
│           ┌────────▼────────┐      ┌────────▼────────┐                 │
│           │    Project A    │      │    Project B    │                 │
│           │                 │      │                 │                  │
│           │ Policy: "Team A │      │ Policy: "Team B │                 │
│           │ can edit"       │      │ can edit"       │                 │
│           └────────┬────────┘      └────────┬────────┘                 │
│                    │                        │                           │
│        ┌───────────┴───────────┐           │                           │
│        │                       │           │                           │
│  ┌─────▼─────┐          ┌─────▼─────┐  ┌──▼──────────┐                │
│  │  Folder   │          │  Folder   │  │   Folder    │                │
│  │   /docs   │          │   /src    │  │   /config   │                │
│  │           │          │           │  │             │                 │
│  │ Inherits  │          │ Inherits  │  │ Policy:     │                │
│  │ parent    │          │ parent    │  │ "Only leads │                │
│  │ policies  │          │ policies  │  │ can access" │                │
│  └───────────┘          └───────────┘  └─────────────┘                │
│                                                                         │
│   INHERITANCE RULES:                                                    │
│   ─────────────────                                                     │
│   1. Child inherits all parent permissions by default                   │
│   2. Child can ADD more specific permissions                            │
│   3. Explicit DENY at any level blocks access                          │
│   4. DENY always takes precedence over ALLOW                           │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### FR-5: Audit & Compliance

> **Complete audit trail of all access decisions and changes.**

```
┌────────────────────────────────────────────────────────────────────────┐
│                        AUDIT REQUIREMENTS                               │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   ACCESS LOGS (Every authorization decision)                            │
│   ───────────                                                           │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  timestamp: 2024-01-15T10:30:00Z                                │   │
│   │  principal: user:alice@company.com                              │   │
│   │  action: documents:write                                        │   │
│   │  resource: document:project-x/report.docx                       │   │
│   │  decision: ALLOW                                                │   │
│   │  policies_matched: [policy-123]                                 │   │
│   │  client_ip: 10.0.0.50                                          │   │
│   │  user_agent: "Mozilla/5.0..."                                   │   │
│   │  request_id: "req-abc123"                                       │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│   CHANGE LOGS (Every policy/permission change)                          │
│   ───────────                                                           │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  timestamp: 2024-01-15T09:00:00Z                                │   │
│   │  actor: admin:bob@company.com                                   │   │
│   │  action: POLICY_CREATED                                         │   │
│   │  target: policy:engineering-access                              │   │
│   │  old_value: null                                                │   │
│   │  new_value: { ... policy definition ... }                       │   │
│   │  approval_ticket: "JIRA-1234"                                   │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│   COMPLIANCE REQUIREMENTS:                                              │
│   ────────────────────────                                              │
│   • SOC2: Access reviews, change management                            │
│   • HIPAA: PHI access logging, minimum necessary access                │
│   • GDPR: Data access tracking, right to access logs                   │
│   • PCI-DSS: Cardholder data access controls                           │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

---

## ⚡ Non-Functional Requirements

### 1. Performance: Sub-millisecond Authorization

```
┌────────────────────────────────────────────────────────────────────────┐
│                     PERFORMANCE REQUIREMENTS                            │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   Target: < 1ms for 99th percentile authorization decisions           │
│                                                                         │
│   Why so strict?                                                        │
│   ├── Every API call needs authorization                               │
│   ├── A 10ms auth latency on a 50ms API = 20% overhead                 │
│   ├── Multiple auth checks per request compound latency                │
│   └── Slow auth = slow everything in the system                        │
│                                                                         │
│   Scale Targets:                                                        │
│   ├── 1,000,000 authorization requests per second                      │
│   ├── 10,000 policy evaluations per second per node                   │
│   ├── Horizontal scaling for increased load                            │
│   └── No degradation during policy updates                             │
│                                                                         │
│   LATENCY BREAKDOWN TARGET:                                             │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  Identity Resolution:    0.1ms (cached)                         │   │
│   │  Policy Lookup:          0.1ms (indexed)                        │   │
│   │  Policy Evaluation:      0.3ms (compiled)                       │   │
│   │  Hierarchy Resolution:   0.2ms (cached)                         │   │
│   │  Logging (async):        0.0ms (non-blocking)                   │   │
│   │  ─────────────────────────────                                  │   │
│   │  Total:                  0.7ms                                  │   │
│   │  Buffer for p99:         0.3ms                                  │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### 2. Availability: 99.99% Uptime

```
┌────────────────────────────────────────────────────────────────────────┐
│                     AVAILABILITY REQUIREMENTS                           │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   99.99% = "Four Nines"                                                │
│                                                                         │
│   Allowed Downtime:                                                     │
│   ├── Per Year:  52.56 minutes                                         │
│   ├── Per Month: 4.38 minutes                                          │
│   ├── Per Week:  1.01 minutes                                          │
│   └── Per Day:   8.64 seconds                                          │
│                                                                         │
│   CRITICAL: IAM is on the CRITICAL PATH                                │
│   ─────────────────────────────────────                                │
│   If IAM is down:                                                       │
│   ├── No authentication = No logins                                    │
│   ├── No authorization = No API calls work                             │
│   └── Entire system effectively DOWN                                   │
│                                                                         │
│   IMPLICATIONS:                                                         │
│   ├── No single points of failure                                      │
│   ├── Geographic redundancy                                            │
│   ├── Graceful degradation strategies                                  │
│   │   └── Allow cached decisions during partial outage                 │
│   ├── Circuit breakers for downstream dependencies                     │
│   └── Read replicas for authorization queries                          │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### 3. Consistency: Strong Consistency for Critical Operations

```
┌────────────────────────────────────────────────────────────────────────┐
│                     CONSISTENCY REQUIREMENTS                            │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   STRONG CONSISTENCY REQUIRED FOR:                                      │
│   ─────────────────────────────────                                     │
│   • Permission revocation (immediate effect)                            │
│   • User disabling/deletion (immediate lockout)                        │
│   • Explicit deny rules (immediate enforcement)                         │
│                                                                         │
│   Example Scenario:                                                     │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │  Time T0: Admin revokes Alice's access to "Secret Project"     │   │
│   │  Time T1: Alice tries to access "Secret Project"               │   │
│   │                                                                 │   │
│   │  REQUIREMENT: If T1 > T0, access MUST be denied                │   │
│   │  UNACCEPTABLE: Stale cache allows access for N seconds         │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│   EVENTUAL CONSISTENCY ACCEPTABLE FOR:                                  │
│   ──────────────────────────────────────                               │
│   • Adding new permissions (slight delay OK)                           │
│   • Audit log propagation                                              │
│   • Analytics and reporting                                            │
│                                                                         │
│   STRATEGY: "New Permissions Eventually, Revocations Immediately"      │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### 4. Security: Defense in Depth

```
┌────────────────────────────────────────────────────────────────────────┐
│                      SECURITY REQUIREMENTS                              │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   PRINCIPLE OF LEAST PRIVILEGE                                          │
│   ───────────────────────────                                           │
│   • Default deny - explicit allow required                              │
│   • Minimum permissions for each role                                   │
│   • Time-bound access where possible                                    │
│   • Regular access reviews                                              │
│                                                                         │
│   SEPARATION OF DUTIES                                                  │
│   ─────────────────────                                                 │
│   • Policy authors ≠ Policy approvers                                   │
│   • Cannot grant yourself permissions                                   │
│   • Multi-party approval for sensitive changes                          │
│                                                                         │
│   SECURE BY DEFAULT                                                     │
│   ─────────────────                                                     │
│   • No public access by default                                         │
│   • Encryption at rest and in transit                                   │
│   • Secrets never logged                                                │
│   • Audit trail immutable                                               │
│                                                                         │
│   ATTACK VECTORS TO DEFEND AGAINST:                                     │
│   ─────────────────────────────────                                     │
│   • Privilege escalation                                                │
│   • Policy injection                                                    │
│   • Cache poisoning                                                     │
│   • Token theft/replay                                                  │
│   • Confused deputy attacks                                             │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 📐 Back-of-the-Envelope Estimation

### Scale Estimation

```
┌────────────────────────────────────────────────────────────────────────┐
│                        SCALE ESTIMATION                                 │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   IDENTITIES:                                                           │
│   ├── Users:              100,000                                       │
│   ├── Groups:             10,000                                        │
│   ├── Service Accounts:   50,000                                        │
│   └── Roles:              1,000                                         │
│                                                                         │
│   RESOURCES:                                                            │
│   ├── Total resources:    100,000,000                                   │
│   ├── Average depth:      5 levels                                      │
│   └── Resources per user: 10,000 (accessible)                           │
│                                                                         │
│   POLICIES:                                                             │
│   ├── Organization policies:  100                                       │
│   ├── Role policies:          5,000                                     │
│   ├── Resource policies:      500,000                                   │
│   └── Total policies:         ~500,000                                  │
│                                                                         │
│   REQUESTS:                                                             │
│   ├── Auth decisions/sec:     1,000,000                                 │
│   ├── Policy changes/day:     10,000                                    │
│   └── Audit events/day:       86,400,000,000 (1M * 86400)              │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### Storage Estimation

```
┌────────────────────────────────────────────────────────────────────────┐
│                       STORAGE ESTIMATION                                │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   IDENTITY DATA:                                                        │
│   ├── Users (100K × 1KB):           100 MB                             │
│   ├── Groups (10K × 500B):          5 MB                               │
│   ├── Service Accounts (50K × 1KB): 50 MB                              │
│   ├── Roles (1K × 2KB):             2 MB                               │
│   └── Group Memberships:            50 MB                              │
│   ───────────────────────────────────                                   │
│   Total Identity Data:              ~200 MB                            │
│                                                                         │
│   POLICY DATA:                                                          │
│   ├── Policies (500K × 2KB):        1 GB                               │
│   ├── Compiled policies:            500 MB                             │
│   └── Policy indexes:               200 MB                             │
│   ───────────────────────────────────                                   │
│   Total Policy Data:                ~2 GB                              │
│                                                                         │
│   RESOURCE HIERARCHY:                                                   │
│   ├── Resource nodes (100M × 200B): 20 GB                              │
│   ├── Hierarchy edges:              10 GB                              │
│   └── Permission cache:             50 GB                              │
│   ───────────────────────────────────                                   │
│   Total Resource Data:              ~80 GB                             │
│                                                                         │
│   AUDIT LOGS (30 days retention):                                       │
│   ├── 86B events/day × 30 days × 500B: ~1.3 PB                        │
│   ├── With compression (10x):          ~130 TB                         │
│   └── Hot storage (7 days):            ~30 TB                          │
│                                                                         │
│   TOTAL ACTIVE STORAGE: ~100 GB (fits in memory!)                      │
│   TOTAL AUDIT STORAGE: ~130 TB (cold storage)                          │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 🚧 The Core Challenges

### Challenge 1: Policy Evaluation at Scale

```
┌────────────────────────────────────────────────────────────────────────┐
│                   POLICY EVALUATION CHALLENGE                           │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   NAIVE APPROACH:                                                       │
│   ───────────────                                                       │
│   For each authorization request:                                       │
│     1. Load all policies (500,000)                                     │
│     2. Filter to applicable policies                                   │
│     3. Evaluate each policy                                            │
│     4. Combine results                                                 │
│                                                                         │
│   Time: O(policies) = O(500,000) per request                           │
│   At 1M req/sec = 500 billion operations/sec = IMPOSSIBLE              │
│                                                                         │
│   SOLUTION PREVIEW:                                                     │
│   ─────────────────                                                     │
│   • Pre-index policies by principal, action, resource                  │
│   • Compile policies to efficient data structures                      │
│   • Cache computed permissions                                          │
│   • Only evaluate changed policies                                     │
│                                                                         │
│   Target: O(1) to O(log n) per request                                 │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### Challenge 2: Hierarchy Resolution

```
┌────────────────────────────────────────────────────────────────────────┐
│                   HIERARCHY RESOLUTION CHALLENGE                        │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   PROBLEM:                                                              │
│   ────────                                                              │
│   To check if Alice can read file.txt:                                 │
│                                                                         │
│   1. Check policies on file.txt                                        │
│   2. Check policies on parent folder                                   │
│   3. Check policies on grandparent                                     │
│   4. ... up to organization root                                       │
│   5. Also check Alice's groups (can be nested!)                        │
│   6. Also check each group's roles                                     │
│                                                                         │
│   With depth 5 hierarchy × 10 group memberships × 5 roles each:        │
│   = 250 lookups per authorization request                              │
│   × 1M requests/sec = 250M lookups/sec                                 │
│                                                                         │
│   SOLUTION PREVIEW:                                                     │
│   ─────────────────                                                     │
│   • Pre-compute effective permissions at each level                    │
│   • Flatten group memberships transitively                             │
│   • Cache hot paths in hierarchy                                       │
│   • Invalidate incrementally on changes                                │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### Challenge 3: Consistency vs Performance Trade-off

```
┌────────────────────────────────────────────────────────────────────────┐
│               CONSISTENCY VS PERFORMANCE TRADE-OFF                      │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   THE DILEMMA:                                                          │
│   ─────────────                                                         │
│                                                                         │
│   STRONG CONSISTENCY                    EVENTUAL CONSISTENCY            │
│   ───────────────────                   ────────────────────            │
│   • Every read sees latest write        • Reads may be stale           │
│   • Requires coordination               • No coordination needed       │
│   • Higher latency                       • Lower latency                │
│   • Lower throughput                     • Higher throughput            │
│                                                                         │
│   ┌──────────────────────────────────────────────────────────────┐     │
│   │                                                               │     │
│   │   Performance ◄─────────────────────────────────► Security   │     │
│   │                                                               │     │
│   │   Fast reads           Tradeoff Zone          Immediate      │     │
│   │   (cached)             (smart invalidation)   revocation     │     │
│   │                                                               │     │
│   └──────────────────────────────────────────────────────────────┘     │
│                                                                         │
│   OUR APPROACH: Asymmetric Consistency                                  │
│   ─────────────────────────────────────                                 │
│   • Permission GRANTS: Eventually consistent (slight delay OK)         │
│   • Permission REVOKES: Strongly consistent (immediate)                │
│   • New policies: Eventually consistent                                 │
│   • Deny rules: Strongly consistent (pushed immediately)               │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

### Challenge 4: Multi-Tenancy

```
┌────────────────────────────────────────────────────────────────────────┐
│                     MULTI-TENANCY CHALLENGE                             │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   REQUIREMENTS:                                                         │
│   ─────────────                                                         │
│   • Complete isolation between tenants                                 │
│   • One tenant's policies cannot affect another                        │
│   • Tenant admin cannot escalate to platform admin                     │
│   • Noisy neighbor protection                                          │
│                                                                         │
│   ISOLATION STRATEGIES:                                                 │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │                                                                 │   │
│   │   Database per Tenant    Schema per Tenant    Row-level        │   │
│   │   ─────────────────────  ──────────────────   ─────────        │   │
│   │   ✅ Strongest isolation ✅ Good isolation   ❌ Weak isolation  │   │
│   │   ❌ Expensive at scale  ⚠️ Medium cost      ✅ Cost effective  │   │
│   │   ❌ Complex ops         ⚠️ Medium ops       ✅ Simple ops      │   │
│   │                                                                 │   │
│   │   Our choice: Hybrid                                            │   │
│   │   • Large tenants: Dedicated resources                          │   │
│   │   • Small tenants: Shared with row-level isolation             │   │
│   │                                                                 │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Summary of Requirements

| Category | Requirement | Priority |
|----------|-------------|----------|
| **Identity** | User/Group/Role/Service Account management | 🔴 Critical |
| **RBAC** | Role-based access control | 🔴 Critical |
| **ABAC** | Attribute-based policies with conditions | 🟠 High |
| **ReBAC** | Relationship-based access (sharing model) | 🟠 High |
| **Hierarchy** | Resource hierarchy with inheritance | 🔴 Critical |
| **Performance** | < 1ms authorization latency | 🔴 Critical |
| **Availability** | 99.99% uptime | 🔴 Critical |
| **Consistency** | Immediate revocation | 🔴 Critical |
| **Audit** | Complete audit trail | 🟠 High |
| **Multi-tenancy** | Tenant isolation | 🟡 Medium |

---

## 📚 What's Next?

Now that we understand the problem, let's explore solutions:

1. **[API Design](./02-api-design.md)** - Define the interface
2. **[HLD: Identity Management](./hld/01-identity-management.md)** - Users, Groups, Roles
3. **[HLD: Access Control Models](./hld/02-access-control-models.md)** - RBAC, ABAC, ReBAC
4. **[HLD: Policy Engine](./hld/03-policy-engine.md)** - Efficient evaluation
5. **[HLD: Resource Hierarchy](./hld/04-resource-hierarchy.md)** - Hierarchy & inheritance
6. **[HLD: Final Architecture](./hld/05-final-architecture.md)** - Put it all together












