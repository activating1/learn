# HLD-01: Identity Management

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement - Multi-model auth, sub-ms latency          │
│   [✓] API Design - REST APIs for identity and authorization        │
│                                                                      │
│   [→] YOU ARE HERE: Understanding identity types and management     │
│                                                                      │
│   [ ] HLD-02: Access control models (RBAC, ABAC, ReBAC)            │
│   [ ] HLD-03: Policy engine (evaluation, caching)                  │
│   [ ] HLD-04: Resource hierarchy (inheritance)                     │
│   [ ] HLD-05: Final architecture (scaling)                         │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "Who can be a principal? How do we manage identities?"           │
│                                                                      │
│   TOPICS COVERED:                                                    │
│   1. Users - Human identities                                       │
│   2. Groups - Collections of users                                  │
│   3. Service Accounts - Machine identities                          │
│   4. Roles - Collections of permissions                             │
│   5. Federation - External identity providers                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 The Identity Hierarchy

In any IAM system, we need to answer: **"WHO is trying to access?"**

```
┌─────────────────────────────────────────────────────────────────────┐
│                     IDENTITY HIERARCHY                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│                         ┌─────────────┐                             │
│                         │  PRINCIPAL  │                             │
│                         │ (abstract)  │                             │
│                         └──────┬──────┘                             │
│                                │                                     │
│           ┌────────────────────┼────────────────────┐               │
│           │                    │                    │               │
│    ┌──────▼──────┐     ┌──────▼──────┐     ┌──────▼──────┐         │
│    │    USER     │     │   SERVICE   │     │  FEDERATED  │         │
│    │  (Human)    │     │   ACCOUNT   │     │   IDENTITY  │         │
│    │             │     │  (Machine)  │     │             │         │
│    └──────┬──────┘     └─────────────┘     └─────────────┘         │
│           │                                                          │
│           │ belongs to                                               │
│           ▼                                                          │
│    ┌─────────────┐                                                   │
│    │   GROUPS    │                                                   │
│    │             │                                                   │
│    └──────┬──────┘                                                   │
│           │                                                          │
│           │ assigned                                                 │
│           ▼                                                          │
│    ┌─────────────┐                                                   │
│    │   ROLES     │                                                   │
│    │             │                                                   │
│    └─────────────┘                                                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 1️⃣ Users (Human Identities)

### What is a User?

A User represents a **human being** who interacts with the system.

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER ENTITY                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  User                                                        │   │
│   │  ════════════════════════════════════════════════════════   │   │
│   │  id:           "user:alice@acme.com"                        │   │
│   │  email:        "alice@acme.com"                             │   │
│   │  display_name: "Alice Johnson"                              │   │
│   │  status:       ACTIVE | SUSPENDED | DELETED                 │   │
│   │                                                              │   │
│   │  ── AUTHENTICATION ──                                        │   │
│   │  password_hash: "bcrypt:..."                                │   │
│   │  mfa_enabled:   true                                        │   │
│   │  mfa_methods:   ["totp", "webauthn"]                        │   │
│   │                                                              │   │
│   │  ── ATTRIBUTES (for ABAC) ──                                │   │
│   │  department:     "engineering"                              │   │
│   │  location:       "nyc"                                      │   │
│   │  clearance:      "confidential"                             │   │
│   │  employee_type:  "full-time"                                │   │
│   │  hire_date:      "2023-01-15"                               │   │
│   │                                                              │   │
│   │  ── RELATIONSHIPS ──                                         │   │
│   │  groups:         ["engineering", "project-x"]               │   │
│   │  direct_roles:   ["developer"]                              │   │
│   │                                                              │   │
│   │  ── METADATA ──                                              │   │
│   │  created_at:     "2023-01-15T10:00:00Z"                     │   │
│   │  created_by:     "admin:hr@acme.com"                        │   │
│   │  last_login:     "2024-01-14T08:30:00Z"                     │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Why Attributes Matter

Attributes are like **tags on an employee badge:**

```
Traditional Badge:                 ABAC-Enabled Badge:
┌─────────────────┐               ┌─────────────────────────────┐
│  ALICE JOHNSON  │               │  ALICE JOHNSON              │
│  ID: 12345      │               │  Engineering • NYC • L3     │
│                 │               │  Project-X • Confidential   │
└─────────────────┘               └─────────────────────────────┘

Traditional: "Is Alice on the access list?"
ABAC: "Is Alice in Engineering AND NYC AND has Confidential clearance?"
```

### User Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING: User Invited
    PENDING --> ACTIVE: User Activates Account
    ACTIVE --> SUSPENDED: Admin Suspends
    SUSPENDED --> ACTIVE: Admin Reactivates
    ACTIVE --> DELETED: User Offboarded
    SUSPENDED --> DELETED: User Offboarded
    DELETED --> [*]
    
    note right of SUSPENDED: Cannot login
    note right of DELETED: Data retained for audit
```

### 🧑‍🏫 User States Explained

| State | Can Login? | Can Access? | Data Retained? | Use Case |
|-------|------------|-------------|----------------|----------|
| **PENDING** | ❌ | ❌ | ✅ | User invited but hasn't set password |
| **ACTIVE** | ✅ | ✅ | ✅ | Normal operation |
| **SUSPENDED** | ❌ | ❌ | ✅ | Investigation, leave of absence |
| **DELETED** | ❌ | ❌ | ✅ (anonymized) | Offboarded, must keep audit trail |

---

## 2️⃣ Groups (Collections of Users)

### What is a Group?

A Group is a **collection of users** that can be assigned permissions together.

```
┌─────────────────────────────────────────────────────────────────────┐
│                         GROUP ENTITY                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Group                                                       │   │
│   │  ════════════════════════════════════════════════════════   │   │
│   │  id:           "group:engineering"                          │   │
│   │  display_name: "Engineering Team"                           │   │
│   │  description:  "All software engineers"                     │   │
│   │                                                              │   │
│   │  ── MEMBERSHIP ──                                            │   │
│   │  members:      ["user:alice@...", "user:bob@..."]           │   │
│   │  member_count: 150                                          │   │
│   │                                                              │   │
│   │  ── NESTED GROUPS ──                                         │   │
│   │  parent_groups:  ["group:all-employees"]                    │   │
│   │  child_groups:   ["group:frontend", "group:backend"]        │   │
│   │                                                              │   │
│   │  ── ASSIGNED ROLES ──                                        │   │
│   │  roles:         ["code-reader", "ci-runner"]                │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Why Groups?

**Without Groups (Admin nightmare):**
```
Give Alice access to Project X
Give Bob access to Project X
Give Carol access to Project X
... repeat 150 times ...

New project? Repeat everything!
Someone leaves? Find all their accesses!
```

**With Groups (Sanity):**
```
Add Alice to "engineering" group
Add Bob to "engineering" group
Give "engineering" group access to Project X

Done! 150 people now have access with 1 rule.
Someone leaves? Remove from group. Done!
```

### Nested Groups

Groups can contain other groups, creating a hierarchy:

```
┌─────────────────────────────────────────────────────────────────────┐
│                     NESTED GROUP HIERARCHY                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│                     ┌──────────────────┐                            │
│                     │  all-employees   │                            │
│                     │  (500 members)   │                            │
│                     └────────┬─────────┘                            │
│                              │                                       │
│              ┌───────────────┼───────────────┐                      │
│              │               │               │                      │
│     ┌────────▼───────┐ ┌─────▼──────┐ ┌─────▼──────┐               │
│     │  engineering   │ │   sales    │ │    ops     │               │
│     │  (150 members) │ │ (200 members) (150 members)               │
│     └────────┬───────┘ └────────────┘ └────────────┘               │
│              │                                                       │
│     ┌────────┴─────────┬────────────┐                               │
│     │                  │            │                               │
│  ┌──▼────────┐  ┌──────▼───┐  ┌─────▼────┐                         │
│  │ frontend  │  │ backend  │  │  devops  │                         │
│  │ (50)      │  │ (70)     │  │  (30)    │                         │
│  └───────────┘  └──────────┘  └──────────┘                         │
│                                                                      │
│   RULE: Members inherit permissions from parent groups              │
│   ─────────────────────────────────────────────────────             │
│   Alice in "frontend" →                                             │
│     inherits from "engineering" →                                   │
│       inherits from "all-employees"                                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### The Transitive Membership Problem

```
┌─────────────────────────────────────────────────────────────────────┐
│                COMPUTING TRANSITIVE MEMBERSHIP                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   QUESTION: "Is Alice a member of all-employees?"                   │
│                                                                      │
│   NAIVE APPROACH:                                                    │
│   1. Is Alice directly in all-employees? No                         │
│   2. Is Alice in engineering? Check...                              │
│      a. Is Alice directly in engineering? No                        │
│      b. Is Alice in frontend? Yes!                                  │
│         → frontend is child of engineering                          │
│         → engineering is child of all-employees                     │
│   3. Answer: YES (via frontend → engineering → all-employees)       │
│                                                                      │
│   TIME COMPLEXITY: O(depth × branching_factor)                      │
│   With 5 levels deep, 10 groups per level = 50+ lookups!            │
│                                                                      │
│   SOLUTION: Pre-compute transitive closure                          │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  user_transitive_groups                                     │   │
│   │  ═══════════════════════════════════════════════════════   │   │
│   │  alice: [frontend, engineering, all-employees]              │   │
│   │  bob:   [backend, engineering, all-employees]               │   │
│   │  carol: [sales, all-employees]                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   NOW: "Is Alice in all-employees?" = O(1) lookup!                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3️⃣ Service Accounts (Machine Identities)

### What is a Service Account?

A Service Account represents a **non-human entity** - an application, microservice, or automated system.

```
┌─────────────────────────────────────────────────────────────────────┐
│                     SERVICE ACCOUNT ENTITY                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ServiceAccount                                              │   │
│   │  ════════════════════════════════════════════════════════   │   │
│   │  id:           "sa:payment-service@acme.com"                │   │
│   │  display_name: "Payment Processing Service"                 │   │
│   │  description:  "Handles payment transactions"               │   │
│   │  owner:        "user:alice@acme.com"                        │   │
│   │                                                              │   │
│   │  ── CREDENTIALS ──                                           │   │
│   │  api_keys: [                                                 │   │
│   │    {id: "key_abc", created: "2024-01-01", last_used: "..."}│   │
│   │    {id: "key_def", created: "2024-01-15", last_used: "..."}│   │
│   │  ]                                                           │   │
│   │                                                              │   │
│   │  ── SECURITY ──                                              │   │
│   │  allowed_ips:      ["10.0.0.0/8"]                           │   │
│   │  key_expiry_days:  90                                       │   │
│   │  require_rotation: true                                      │   │
│   │                                                              │   │
│   │  ── SCOPE ──                                                 │   │
│   │  allowed_actions:  ["payments:*", "orders:read"]            │   │
│   │  resource_scope:   ["project:payments"]                     │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 Why Service Accounts?

**The Problem:**
```
Payment Service needs to access User Database.

BAD: Use developer's credentials
├── What if developer leaves?
├── What if developer is on vacation?
├── Who accessed what? Can't tell!
└── Developer has MORE access than service needs
```

**The Solution:**
```
Payment Service gets its own identity!

GOOD: Use service account
├── Never expires (until you want it to)
├── Has ONLY the permissions it needs
├── All access is audited under service account name
└── Can be scoped to specific IPs/resources
```

### Service Account vs User

| Aspect | User | Service Account |
|--------|------|-----------------|
| **Represents** | Human | Application/Machine |
| **Authentication** | Password, MFA, SSO | API Key, JWT, mTLS |
| **Lifecycle** | Hire → Offboard | Deploy → Decommission |
| **Access Pattern** | Interactive, sporadic | Programmatic, continuous |
| **Permissions** | Often broad | Should be minimal |
| **Audit** | "Alice accessed X" | "PaymentService accessed X" |

---

## 4️⃣ Roles (Collections of Permissions)

### What is a Role?

A Role is a **named collection of permissions** that can be assigned to users, groups, or service accounts.

```
┌─────────────────────────────────────────────────────────────────────┐
│                         ROLE ENTITY                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Role: "editor"                                              │   │
│   │  ════════════════════════════════════════════════════════   │   │
│   │  id:           "role:editor"                                │   │
│   │  display_name: "Editor"                                     │   │
│   │  description:  "Can view and edit content"                  │   │
│   │                                                              │   │
│   │  ── PERMISSIONS INCLUDED ──                                  │   │
│   │  permissions: [                                              │   │
│   │    "documents:read",                                        │   │
│   │    "documents:write",                                       │   │
│   │    "documents:comment",                                     │   │
│   │    "folders:read",                                          │   │
│   │    "folders:list"                                           │   │
│   │  ]                                                           │   │
│   │                                                              │   │
│   │  ── INHERITANCE ──                                           │   │
│   │  inherits_from: ["role:viewer"]                             │   │
│   │                                                              │   │
│   │  ── CONSTRAINTS ──                                           │   │
│   │  max_assignees:  null  (unlimited)                          │   │
│   │  requires_approval: false                                    │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   Role Hierarchy Example:                                            │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │                                                             │    │
│   │         ┌─────────┐                                        │    │
│   │         │  Owner  │  Full control                          │    │
│   │         └────┬────┘                                        │    │
│   │              │ inherits                                    │    │
│   │         ┌────▼────┐                                        │    │
│   │         │ Editor  │  View + Edit                           │    │
│   │         └────┬────┘                                        │    │
│   │              │ inherits                                    │    │
│   │         ┌────▼────┐                                        │    │
│   │         │ Viewer  │  View only                             │    │
│   │         └─────────┘                                        │    │
│   │                                                             │    │
│   └────────────────────────────────────────────────────────────┘    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Job Title Analogy

Roles are like **job titles** at a company:

```
Job Title = Role
Job Duties = Permissions

"Software Engineer" role includes:
├── Access to codebase (code:read, code:write)
├── Access to CI/CD (pipeline:run)
├── Access to dev environments (env:dev:*)
└── NO access to production (env:prod:*) ← That's for "SRE" role

Instead of listing 50 permissions for each engineer,
just assign "Software Engineer" role!
```

### Role Assignment (Role Binding)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ROLE BINDING                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   A Role Binding connects: Principal + Role + Resource Scope        │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  RoleBinding                                                 │   │
│   │  ═══════════════════════════════════════════════════════   │   │
│   │  id:        "rb:alice-editor-projectx"                      │   │
│   │  principal: "user:alice@acme.com"                           │   │
│   │  role:      "role:editor"                                   │   │
│   │  scope:     "project:project-x"                             │   │
│   │                                                              │   │
│   │  Meaning: "Alice is an Editor on Project X"                 │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   Different scopes = Different access levels:                        │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Alice + Editor + org:acme     → Editor on EVERYTHING       │   │
│   │  Alice + Editor + project:x    → Editor on Project X only   │   │
│   │  Alice + Editor + folder:docs  → Editor on /docs folder only│   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 5️⃣ Federation (External Identity Providers)

### What is Federation?

Federation allows users to **authenticate using external identity providers** (IdPs) while your system handles authorization.

```
┌─────────────────────────────────────────────────────────────────────┐
│                     FEDERATION FLOW                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   WITHOUT Federation:                                                │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  User → Your App → Your User Database                       │   │
│   │                                                              │   │
│   │  Problems:                                                   │   │
│   │  • User has yet another password to remember                │   │
│   │  • You're responsible for password security                 │   │
│   │  • No SSO - user logs in separately                         │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   WITH Federation:                                                   │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                                                              │   │
│   │  User → Your App → Redirect to → Corporate IdP → Back      │   │
│   │              │                     (Okta/Azure AD)          │   │
│   │              │                           │                   │   │
│   │              │                    ┌──────▼──────┐           │   │
│   │              │                    │ SAML/OIDC   │           │   │
│   │              │                    │ Assertion   │           │   │
│   │              ◄────────────────────┤ "This is    │           │   │
│   │                                   │  alice@corp │           │   │
│   │                                   │  groups:[..]│           │   │
│   │                                   └─────────────┘           │   │
│   │                                                              │   │
│   │  Benefits:                                                   │   │
│   │  • User uses existing corporate credentials                 │   │
│   │  • SSO across all apps                                      │   │
│   │  • MFA handled by IdP                                       │   │
│   │  • User offboarding handled centrally                       │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### SAML vs OIDC

```
┌─────────────────────────────────────────────────────────────────────┐
│                    SAML vs OIDC COMPARISON                           │
├────────────────────┬────────────────────┬───────────────────────────┤
│      Aspect        │       SAML 2.0     │        OIDC               │
├────────────────────┼────────────────────┼───────────────────────────┤
│ Format             │ XML-based          │ JSON/JWT-based            │
│ Age                │ 2005               │ 2014                      │
│ Complexity         │ Complex            │ Simpler                   │
│ Mobile friendly    │ ❌ Not really      │ ✅ Yes                    │
│ Enterprise         │ ✅ Very common     │ ✅ Growing                │
│ Token              │ Assertion (XML)    │ ID Token (JWT)            │
│ Use case           │ Enterprise SSO     │ Modern apps, mobile       │
├────────────────────┴────────────────────┴───────────────────────────┤
│                                                                      │
│  RULE OF THUMB:                                                      │
│  • Enterprise B2B? → Support SAML (they'll ask for it)              │
│  • Consumer/B2C? → OIDC (Google, Apple Sign-in)                     │
│  • Both? → Support both!                                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Just-in-Time (JIT) Provisioning

```
┌─────────────────────────────────────────────────────────────────────┐
│                   JIT PROVISIONING                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   PROBLEM: How do federated users get created in our system?        │
│                                                                      │
│   OPTION 1: Pre-provisioning (SCIM)                                 │
│   ─────────────────────────────────                                  │
│   IdP pushes user data to your system BEFORE first login            │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  Okta → SCIM API → Your System                              │    │
│   │  "Here's Alice, she's in Engineering group"                 │    │
│   └────────────────────────────────────────────────────────────┘    │
│   ✅ Users exist before they login                                   │
│   ❌ Requires SCIM integration (more work)                          │
│                                                                      │
│   OPTION 2: Just-in-Time Provisioning                               │
│   ─────────────────────────────────────                              │
│   User is created on FIRST login                                     │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  1. Alice logs in via Okta (first time)                     │    │
│   │  2. Okta sends SAML assertion with claims                   │    │
│   │  3. Your system: "Never seen alice@corp, creating now..."   │    │
│   │  4. Create user with attributes from assertion              │    │
│   │  5. Map groups from claims to local groups                  │    │
│   │  6. Alice is logged in!                                     │    │
│   └────────────────────────────────────────────────────────────┘    │
│   ✅ Simple - no SCIM needed                                        │
│   ❌ Users don't exist until first login (can't pre-assign)        │
│                                                                      │
│   BEST PRACTICE: Use JIT + SCIM for full sync                       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Identity Resolution at Runtime

When an authorization request comes in, we need to resolve the full identity:

```
┌─────────────────────────────────────────────────────────────────────┐
│                   IDENTITY RESOLUTION                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   INPUT: Authorization request with principal "user:alice@acme.com" │
│                                                                      │
│   STEP 1: Load direct user attributes                               │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  alice.department = "engineering"                            │   │
│   │  alice.location = "nyc"                                      │   │
│   │  alice.clearance = "confidential"                            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   STEP 2: Expand group memberships (transitive)                     │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  alice.groups = [                                            │   │
│   │    "frontend",          (direct membership)                  │   │
│   │    "engineering",       (via frontend)                       │   │
│   │    "all-employees"      (via engineering)                    │   │
│   │  ]                                                           │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   STEP 3: Collect all roles (user + groups)                         │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  alice.effective_roles = [                                   │   │
│   │    "developer",         (assigned to alice directly)         │   │
│   │    "code-reader",       (assigned to frontend group)         │   │
│   │    "employee",          (assigned to all-employees group)    │   │
│   │  ]                                                           │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   OUTPUT: Fully resolved identity ready for policy evaluation       │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  {                                                           │   │
│   │    "id": "user:alice@acme.com",                             │   │
│   │    "type": "user",                                          │   │
│   │    "attributes": {                                          │   │
│   │      "department": "engineering",                           │   │
│   │      "location": "nyc",                                     │   │
│   │      "clearance": "confidential"                            │   │
│   │    },                                                       │   │
│   │    "groups": ["frontend", "engineering", "all-employees"],  │   │
│   │    "roles": ["developer", "code-reader", "employee"]        │   │
│   │  }                                                          │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Performance Optimization

```
┌─────────────────────────────────────────────────────────────────────┐
│              IDENTITY RESOLUTION PERFORMANCE                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   TARGET: < 0.1ms for identity resolution                           │
│                                                                      │
│   CHALLENGES:                                                        │
│   • User → Groups → Roles = Multiple DB queries                     │
│   • Transitive group membership = Graph traversal                    │
│   • Role inheritance = More graph traversal                          │
│                                                                      │
│   SOLUTION: Multi-level caching                                      │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  L1: Session Cache (per-request)                             │   │
│   │  ───────────────────────────────                             │   │
│   │  • Resolved identity for current session                     │   │
│   │  • TTL: Duration of request                                  │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                          ↓ miss                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  L2: Identity Cache (distributed, Redis)                     │   │
│   │  ────────────────────────────────────                        │   │
│   │  • Pre-computed: user → [groups, roles, attributes]          │   │
│   │  • TTL: 5 minutes (configurable)                             │   │
│   │  • Invalidation: On user/group/role change                   │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                          ↓ miss                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  L3: Database                                                │   │
│   │  ──────────────────                                          │   │
│   │  • Compute from source tables                                │   │
│   │  • Populate L2 cache on read                                 │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   CACHE INVALIDATION EVENTS:                                         │
│   • User attributes changed → Invalidate user's cache               │
│   • User added/removed from group → Invalidate user's cache         │
│   • Group membership changed → Invalidate all members' caches       │
│   • Role permissions changed → Invalidate all with that role        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│                     IDENTITY MANAGEMENT SUMMARY                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   USERS: Human identities with attributes for ABAC                  │
│   ├── Have lifecycle states (active, suspended, deleted)            │
│   └── Can belong to groups and have roles                           │
│                                                                      │
│   GROUPS: Collections for bulk permission management                │
│   ├── Can be nested (child inherits from parent)                    │
│   └── Pre-compute transitive membership for performance             │
│                                                                      │
│   SERVICE ACCOUNTS: Machine identities for applications             │
│   ├── Use API keys instead of passwords                             │
│   └── Should have minimal, scoped permissions                       │
│                                                                      │
│   ROLES: Named collections of permissions                           │
│   ├── Can inherit from other roles                                  │
│   └── Bound to principals at specific resource scopes               │
│                                                                      │
│   FEDERATION: External authentication with local authorization      │
│   ├── SAML for enterprise, OIDC for modern/consumer                 │
│   └── JIT provisioning creates users on first login                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**Now that we understand WHO can be a principal...**

We need to understand HOW to model their permissions:

- **RBAC** - Simple role-based access
- **ABAC** - Attribute-based conditions
- **ReBAC** - Relationship-based sharing

→ **[HLD-02: Access Control Models](./02-access-control-models.md)**












