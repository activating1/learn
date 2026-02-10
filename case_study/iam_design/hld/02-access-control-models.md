# HLD-02: Access Control Models (RBAC, ABAC, ReBAC)

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   [✓] Problem Statement - Multi-model auth, sub-ms latency          │
│   [✓] API Design                                                     │
│   [✓] HLD-01: Identity Management - Users, Groups, Roles            │
│                                                                      │
│   [→] YOU ARE HERE: Deep dive into authorization models             │
│                                                                      │
│   [ ] HLD-03: Policy engine (evaluation, caching)                  │
│   [ ] HLD-04: Resource hierarchy (inheritance)                     │
│   [ ] HLD-05: Final architecture (scaling)                         │
│                                                                      │
├─────────────────────────────────────────────────────────────────────┤
│   WHAT PROBLEM ARE WE SOLVING IN THIS FILE?                         │
│   ─────────────────────────────────────────                         │
│   "Which access control model should we use?"                       │
│                                                                      │
│   ANSWER: It depends! Each model has strengths.                     │
│   Real systems (AWS IAM, Google Cloud IAM) use ALL of them.         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 The Three Models Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                  ACCESS CONTROL MODELS AT A GLANCE                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   RBAC (Role-Based Access Control)                                  │
│   ────────────────────────────────                                   │
│   "Admins can delete anything"                                      │
│   User → Role → Permission                                          │
│   Best for: Hierarchical organizations, simple permission models    │
│                                                                      │
│   ABAC (Attribute-Based Access Control)                             │
│   ─────────────────────────────────────                              │
│   "Engineering can access Engineering docs during business hours"   │
│   Subject Attrs × Object Attrs × Environment → Decision             │
│   Best for: Dynamic, contextual access rules                        │
│                                                                      │
│   ReBAC (Relationship-Based Access Control)                         │
│   ──────────────────────────────────────────                         │
│   "Users can edit documents they own or are shared with them"       │
│   Subject → Relationship → Object                                    │
│   Best for: Collaborative apps (Google Docs, sharing)               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 1️⃣ RBAC (Role-Based Access Control)

### The Core Idea

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RBAC MODEL                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   The Simple Chain:                                                  │
│                                                                      │
│   USER ──────► ROLE ──────► PERMISSIONS                             │
│                                                                      │
│   ┌─────────┐     ┌───────────┐     ┌─────────────────────────┐     │
│   │  Alice  │────►│  Editor   │────►│ documents:read          │     │
│   └─────────┘     └───────────┘     │ documents:write         │     │
│                                     │ documents:comment       │     │
│                                     └─────────────────────────┘     │
│                                                                      │
│   Question: "Can Alice write documents?"                            │
│   Answer: Alice → Editor → documents:write ✓                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Job Title Analogy

RBAC is like assigning **job titles** at a company:

```
Company                           IAM System
────────                          ──────────
"Manager" job title        →      "Manager" role
Duties: approve expenses   →      Permissions: expenses:approve
                                               reports:view

Hire Alice as Manager      →      Assign "Manager" role to Alice
Alice can now approve expenses!
```

### Standard RBAC Entities

```
┌─────────────────────────────────────────────────────────────────────┐
│                     RBAC ENTITY RELATIONSHIPS                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                                                               │  │
│   │     ┌─────────┐                                              │  │
│   │     │  User   │──┐                                           │  │
│   │     └─────────┘  │                                           │  │
│   │                  │ member_of                                 │  │
│   │     ┌─────────┐  │       ┌──────────┐                       │  │
│   │     │  Group  │──┼──────►│   Role   │                       │  │
│   │     └─────────┘  │       └────┬─────┘                       │  │
│   │                  │            │                              │  │
│   │     ┌─────────┐  │            │ has                          │  │
│   │     │ Service │──┘            │                              │  │
│   │     │ Account │               ▼                              │  │
│   │     └─────────┘       ┌─────────────┐                       │  │
│   │                       │ Permissions │                       │  │
│   │                       └─────────────┘                       │  │
│   │                                                               │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│   Additional Concepts:                                               │
│   ─────────────────────                                              │
│   • Role Hierarchy: Admin inherits all Editor permissions           │
│   • Role Binding: Assign role at specific scope (project, folder)   │
│   • Separation of Duties: User can't have conflicting roles         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Role Hierarchy Example

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ROLE HIERARCHY                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│                         ┌─────────────┐                             │
│                         │   Owner     │                             │
│                         │ ─────────── │                             │
│                         │ billing:*   │                             │
│                         │ settings:*  │                             │
│                         └──────┬──────┘                             │
│                                │ inherits                            │
│                         ┌──────▼──────┐                             │
│                         │   Admin     │                             │
│                         │ ─────────── │                             │
│                         │ users:*     │                             │
│                         │ roles:*     │                             │
│                         └──────┬──────┘                             │
│                                │ inherits                            │
│                         ┌──────▼──────┐                             │
│                         │   Editor    │                             │
│                         │ ─────────── │                             │
│                         │ docs:read   │                             │
│                         │ docs:write  │                             │
│                         └──────┬──────┘                             │
│                                │ inherits                            │
│                         ┌──────▼──────┐                             │
│                         │   Viewer    │                             │
│                         │ ─────────── │                             │
│                         │ docs:read   │                             │
│                         └─────────────┘                             │
│                                                                      │
│   Owner has: billing:*, settings:*, users:*, roles:*, docs:*        │
│   (All permissions from itself + all inherited roles)               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### ❌ The Role Explosion Problem

```
┌─────────────────────────────────────────────────────────────────────┐
│                   RBAC LIMITATIONS: ROLE EXPLOSION                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   SCENARIO: Access based on multiple dimensions                     │
│                                                                      │
│   Dimensions:                                                        │
│   • Department: Engineering, Sales, Marketing (3)                   │
│   • Location: NYC, LA, London (3)                                   │
│   • Level: Junior, Senior, Lead (3)                                 │
│   • Access: Read, Write (2)                                         │
│                                                                      │
│   Pure RBAC Solution:                                                │
│   Create a role for EVERY combination!                              │
│   3 × 3 × 3 × 2 = 54 roles!                                         │
│                                                                      │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  Engineering-NYC-Senior-Write                               │    │
│   │  Engineering-NYC-Senior-Read                                │    │
│   │  Engineering-NYC-Junior-Write                               │    │
│   │  Engineering-NYC-Junior-Read                                │    │
│   │  Engineering-LA-Senior-Write                                │    │
│   │  ... 49 more roles ...                                      │    │
│   └────────────────────────────────────────────────────────────┘    │
│                                                                      │
│   Add ONE more dimension? Roles multiply!                           │
│   This is called ROLE EXPLOSION.                                     │
│                                                                      │
│   SOLUTION: Use ABAC for attribute-based decisions                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2️⃣ ABAC (Attribute-Based Access Control)

### The Core Idea

```
┌─────────────────────────────────────────────────────────────────────┐
│                         ABAC MODEL                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Access decision based on ATTRIBUTES:                              │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                                                              │   │
│   │   SUBJECT          ACTION        OBJECT         ENVIRONMENT │   │
│   │   ATTRIBUTES       ──────        ATTRIBUTES     ATTRIBUTES  │   │
│   │   ──────────                     ──────────     ───────────  │   │
│   │   department       read          classification time        │   │
│   │   clearance        write         owner          location    │   │
│   │   location         delete        department     ip_address  │   │
│   │                                                              │   │
│   │                         │                                    │   │
│   │                         ▼                                    │   │
│   │                 ┌─────────────┐                             │   │
│   │                 │   POLICY    │                             │   │
│   │                 │   ENGINE    │                             │   │
│   │                 └──────┬──────┘                             │   │
│   │                        │                                     │   │
│   │                        ▼                                     │   │
│   │                ┌──────────────┐                             │   │
│   │                │ ALLOW / DENY │                             │   │
│   │                └──────────────┘                             │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Security Guard Analogy

ABAC is like a **smart security guard** who checks multiple things:

```
RBAC Guard:                      ABAC Guard:
────────────                     ───────────
"Are you on the list?"           "Let me check..."
                                 ✓ Employee badge? Yes
Yes → Enter                      ✓ Department matches? Yes
No  → Denied                     ✓ Business hours? Yes
                                 ✓ Not on watchlist? Yes
                                 ✓ Valid project access? Yes
                                 → Enter!
```

### ABAC Policy Examples

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ABAC POLICY EXAMPLES                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   POLICY 1: Department Match                                         │
│   ──────────────────────────                                         │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ALLOW read ON documents                                     │   │
│   │  WHERE subject.department == resource.department             │   │
│   └─────────────────────────────────────────────────────────────┘   │
│   "Engineers can only read Engineering documents"                   │
│                                                                      │
│   POLICY 2: Clearance Level                                          │
│   ─────────────────────────                                          │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ALLOW read ON documents                                     │   │
│   │  WHERE subject.clearance >= resource.classification          │   │
│   │                                                              │   │
│   │  Classification hierarchy:                                   │   │
│   │  public(0) < internal(1) < confidential(2) < secret(3)      │   │
│   └─────────────────────────────────────────────────────────────┘   │
│   "Users can only read docs at or below their clearance level"      │
│                                                                      │
│   POLICY 3: Time-Based Access                                        │
│   ───────────────────────────                                        │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ALLOW write ON production                                   │   │
│   │  WHERE environment.time BETWEEN '09:00' AND '17:00'         │   │
│   │  AND   environment.day_of_week IN ['Mon','Tue','Wed','Thu','Fri']│
│   └─────────────────────────────────────────────────────────────┘   │
│   "Production changes only during business hours on weekdays"       │
│                                                                      │
│   POLICY 4: Location-Based Access                                    │
│   ───────────────────────────────                                    │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ALLOW access ON sensitive_data                              │   │
│   │  WHERE environment.ip_address IN corporate_network           │   │
│   │  OR    subject.mfa_verified == true                         │   │
│   └─────────────────────────────────────────────────────────────┘   │
│   "Sensitive data only from office OR with MFA"                     │
│                                                                      │
│   POLICY 5: Complex Condition                                        │
│   ───────────────────────────                                        │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  ALLOW delete ON customer_data                               │   │
│   │  WHERE subject.role == 'admin'                              │   │
│   │  AND   subject.department == resource.department             │   │
│   │  AND   environment.mfa_verified == true                     │   │
│   │  AND   resource.age_days > 365                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│   "Admins can delete year-old data in their dept with MFA"          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### ABAC Policy Language

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ABAC POLICY STRUCTURE                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  {                                                           │   │
│   │    "id": "policy-001",                                      │   │
│   │    "description": "Engineers access engineering docs",       │   │
│   │                                                              │   │
│   │    "effect": "ALLOW",                                       │   │
│   │                                                              │   │
│   │    "subjects": {                                            │   │
│   │      "condition": "subject.department == 'engineering'"     │   │
│   │    },                                                       │   │
│   │                                                              │   │
│   │    "actions": ["read", "write"],                            │   │
│   │                                                              │   │
│   │    "resources": {                                           │   │
│   │      "type": "document",                                    │   │
│   │      "condition": "resource.department == 'engineering'"    │   │
│   │    },                                                       │   │
│   │                                                              │   │
│   │    "conditions": [                                          │   │
│   │      "environment.time >= '09:00'",                         │   │
│   │      "environment.time <= '18:00'"                          │   │
│   │    ]                                                        │   │
│   │  }                                                          │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   COMPONENTS:                                                        │
│   • Effect: ALLOW or DENY                                           │
│   • Subjects: WHO the policy applies to                             │
│   • Actions: WHAT operations are controlled                         │
│   • Resources: WHAT objects are accessed                            │
│   • Conditions: WHEN the policy applies                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### ❌ ABAC Limitations

```
┌─────────────────────────────────────────────────────────────────────┐
│                      ABAC LIMITATIONS                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. COMPLEXITY                                                      │
│   ─────────────                                                      │
│   Policies can become very complex and hard to understand:          │
│   "Why was Alice denied?" → Check 50 policies with conditions       │
│                                                                      │
│   2. AUDITABILITY                                                    │
│   ─────────────                                                      │
│   RBAC: "Who has admin access?" → List role members                 │
│   ABAC: "Who can delete customer data?" → Depends on 10 attributes! │
│                                                                      │
│   3. NO RELATIONSHIP MODELING                                        │
│   ──────────────────────────                                         │
│   ABAC can't easily express:                                         │
│   • "Users can edit files they own"                                 │
│   • "Managers can approve their direct reports' requests"           │
│   • "Users can view documents shared with them"                     │
│                                                                      │
│   These require RELATIONSHIPS, not just attributes!                 │
│   → This is where ReBAC comes in                                    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3️⃣ ReBAC (Relationship-Based Access Control)

### The Core Idea

```
┌─────────────────────────────────────────────────────────────────────┐
│                         ReBAC MODEL                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Access based on RELATIONSHIPS between subjects and objects:       │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                                                              │   │
│   │     SUBJECT ────── RELATIONSHIP ────── OBJECT               │   │
│   │                                                              │   │
│   │     alice    ─────── owner ──────────► document_1           │   │
│   │     bob      ─────── editor ─────────► document_1           │   │
│   │     carol    ─────── viewer ─────────► folder_a             │   │
│   │                                                              │   │
│   │     folder_a ─────── parent ─────────► document_1           │   │
│   │                                                              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   QUESTION: "Can Carol view document_1?"                            │
│   ANSWER: Carol → viewer → folder_a → parent → document_1 ✓        │
│           (Inherited through relationship graph!)                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 🧑‍🏫 The Google Docs Analogy

ReBAC is exactly how **Google Docs sharing** works:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    GOOGLE DOCS SHARING = ReBAC                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Alice creates "Budget.xlsx"                                        │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  alice ─── owner ───► Budget.xlsx                           │    │
│   └────────────────────────────────────────────────────────────┘    │
│                                                                      │
│   Alice shares with Bob as Editor                                    │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  alice ─── owner ───► Budget.xlsx                           │    │
│   │  bob   ─── editor ──► Budget.xlsx                           │    │
│   └────────────────────────────────────────────────────────────┘    │
│                                                                      │
│   Alice shares folder with Carol as Viewer                          │
│   ┌────────────────────────────────────────────────────────────┐    │
│   │  Finance/                                                   │    │
│   │  ├── Budget.xlsx  (owned by alice, bob is editor)         │    │
│   │  └── Report.docx                                            │    │
│   │                                                             │    │
│   │  carol ─── viewer ──► Finance/                             │    │
│   │  Finance/ ── parent ─► Budget.xlsx                         │    │
│   │  Finance/ ── parent ─► Report.docx                         │    │
│   │                                                             │    │
│   │  Result: Carol can VIEW both files (inherited from folder) │    │
│   └────────────────────────────────────────────────────────────┘    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### The Relationship Tuple Model (Zanzibar)

```
┌─────────────────────────────────────────────────────────────────────┐
│                   RELATIONSHIP TUPLES                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Every relationship is stored as a TUPLE:                          │
│                                                                      │
│   (object, relation, subject)                                        │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  TUPLES:                                                     │   │
│   │  ───────                                                     │   │
│   │  (document:1, owner, user:alice)                            │   │
│   │  (document:1, editor, user:bob)                             │   │
│   │  (folder:finance, viewer, user:carol)                       │   │
│   │  (document:1, parent, folder:finance)                       │   │
│   │                                                              │   │
│   │  Can also reference groups or computed relations:            │   │
│   │  (document:1, viewer, group:engineering#member)             │   │
│   │  "All members of engineering group can view document:1"     │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   This is the model used by:                                         │
│   • Google Zanzibar (powers Google Drive, Cloud IAM)                │
│   • SpiceDB (open source Zanzibar)                                  │
│   • Ory Keto                                                         │
│   • AuthZed                                                          │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Defining Relationship Rules (Schema)

```
┌─────────────────────────────────────────────────────────────────────┐
│                   ReBAC SCHEMA DEFINITION                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Define WHAT relationships exist and HOW they compose:             │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  definition folder {                                         │   │
│   │    relation parent: folder                                  │   │
│   │    relation owner: user                                     │   │
│   │    relation editor: user | group#member                    │   │
│   │    relation viewer: user | group#member                    │   │
│   │                                                              │   │
│   │    // Computed permissions                                   │   │
│   │    permission view = viewer + editor + owner                │   │
│   │    permission edit = editor + owner                         │   │
│   │    permission delete = owner                                │   │
│   │  }                                                          │   │
│   │                                                              │   │
│   │  definition document {                                       │   │
│   │    relation parent: folder                                  │   │
│   │    relation owner: user                                     │   │
│   │    relation editor: user | group#member                    │   │
│   │    relation viewer: user | group#member                    │   │
│   │                                                              │   │
│   │    // Inherit permissions from parent folder!               │   │
│   │    permission view = viewer + editor + owner + parent->view │   │
│   │    permission edit = editor + owner + parent->edit          │   │
│   │    permission delete = owner                                │   │
│   │  }                                                          │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   KEY INSIGHT: parent->view means                                    │
│   "Anyone who can view the parent can also view this"              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### ReBAC Check Algorithm

```
┌─────────────────────────────────────────────────────────────────────┐
│                  ReBAC CHECK ALGORITHM                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   CHECK: Can carol view document:1?                                 │
│                                                                      │
│   STEP 1: Expand the "view" permission for document:1               │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  view = viewer + editor + owner + parent->view              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   STEP 2: Check each component                                       │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  Is carol a viewer of document:1?  → NO tuple found         │   │
│   │  Is carol an editor of document:1? → NO tuple found         │   │
│   │  Is carol an owner of document:1?  → NO tuple found         │   │
│   │                                                              │   │
│   │  Check parent->view:                                        │   │
│   │  └── Find parent: (document:1, parent, folder:finance) ✓   │   │
│   │  └── Can carol view folder:finance?                        │   │
│   │      └── Is carol a viewer of folder:finance? ✓ YES!       │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   RESULT: ALLOW (via inheritance from folder:finance)               │
│                                                                      │
│   This is essentially a GRAPH TRAVERSAL!                            │
│                                                                      │
│            carol ──viewer──► folder:finance                         │
│                                    │                                 │
│                                  parent                              │
│                                    │                                 │
│                                    ▼                                 │
│                              document:1                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### ❌ ReBAC Limitations

```
┌─────────────────────────────────────────────────────────────────────┐
│                      ReBAC LIMITATIONS                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. GRAPH COMPLEXITY                                                │
│   ──────────────────                                                 │
│   Deep hierarchies = many graph traversals                          │
│   Org → Project → Folder → Subfolder → File = 5 hops               │
│                                                                      │
│   2. NO ATTRIBUTE CONDITIONS                                         │
│   ──────────────────────────                                         │
│   Pure ReBAC can't express:                                          │
│   "Editors can edit, but only during business hours"                │
│   → Needs ABAC for conditions                                       │
│                                                                      │
│   3. STORAGE SCALE                                                   │
│   ────────────────                                                   │
│   Every share = a tuple                                              │
│   1M users × 1000 docs × avg 3 shares = 3 billion tuples!          │
│                                                                      │
│   4. CONSISTENCY CHALLENGES                                          │
│   ─────────────────────────                                          │
│   When you remove a folder, all child permissions must update       │
│   → Need strong consistency for security                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Combining All Three Models

Real-world IAM systems use **ALL THREE** models together!

```
┌─────────────────────────────────────────────────────────────────────┐
│                   HYBRID ACCESS CONTROL                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   LAYER 1: ReBAC (Relationships)                                    │
│   ─────────────────────────────                                      │
│   "Does Alice have ANY relationship to document:1?"                 │
│   • Owner? Editor? Viewer? Inherited from parent?                   │
│                                                                      │
│         ↓ YES, Alice is editor                                      │
│                                                                      │
│   LAYER 2: RBAC (Roles)                                             │
│   ─────────────────────                                              │
│   "Does Alice's role allow editing documents?"                      │
│   • Alice has "content-creator" role                                │
│   • Role includes "documents:write" permission                      │
│                                                                      │
│         ↓ YES, role allows                                          │
│                                                                      │
│   LAYER 3: ABAC (Conditions)                                        │
│   ──────────────────────────                                         │
│   "Are all conditions satisfied?"                                   │
│   • Is it business hours? ✓                                         │
│   • Is document not frozen? ✓                                       │
│   • Is MFA verified (for sensitive docs)? ✓                        │
│                                                                      │
│         ↓ YES, all conditions met                                   │
│                                                                      │
│   FINAL DECISION: ALLOW                                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### AWS IAM Example: All Three Models

```
┌─────────────────────────────────────────────────────────────────────┐
│                  AWS IAM: HYBRID MODEL                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  AWS IAM Policy                                              │   │
│   │  ════════════════════════════════════════════════════════   │   │
│   │  {                                                          │   │
│   │    "Effect": "Allow",                                       │   │
│   │                                                              │   │
│   │    // RBAC: Actions grouped by service                      │   │
│   │    "Action": [                                              │   │
│   │      "s3:GetObject",                                        │   │
│   │      "s3:PutObject"                                         │   │
│   │    ],                                                       │   │
│   │                                                              │   │
│   │    // ReBAC: Resource hierarchy via ARN                     │   │
│   │    "Resource": "arn:aws:s3:::my-bucket/projects/*",         │   │
│   │                                                              │   │
│   │    // ABAC: Conditions on attributes                        │   │
│   │    "Condition": {                                           │   │
│   │      "StringEquals": {                                      │   │
│   │        "s3:ExistingObjectTag/department":                   │   │
│   │          "${aws:PrincipalTag/department}"                   │   │
│   │      },                                                     │   │
│   │      "IpAddress": {                                         │   │
│   │        "aws:SourceIp": "10.0.0.0/8"                        │   │
│   │      },                                                     │   │
│   │      "Bool": {                                              │   │
│   │        "aws:MultiFactorAuthPresent": "true"                │   │
│   │      }                                                      │   │
│   │    }                                                        │   │
│   │  }                                                          │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   This policy uses:                                                  │
│   • RBAC: "s3:GetObject" permission (from IAM Role)                │
│   • ReBAC: "my-bucket/projects/*" (resource hierarchy)             │
│   • ABAC: Conditions on tags, IP, MFA                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 When to Use Which Model

```
┌─────────────────────────────────────────────────────────────────────┐
│                   MODEL SELECTION GUIDE                              │
├────────────────────┬────────────────────────────────────────────────┤
│      USE CASE      │              RECOMMENDED MODEL                  │
├────────────────────┼────────────────────────────────────────────────┤
│ Job function-based │ RBAC                                           │
│ access             │ "Admins can manage users"                      │
├────────────────────┼────────────────────────────────────────────────┤
│ Department-based   │ ABAC                                           │
│ restrictions       │ "Sales can only see Sales data"               │
├────────────────────┼────────────────────────────────────────────────┤
│ Time/location      │ ABAC                                           │
│ restrictions       │ "Only during business hours from office"      │
├────────────────────┼────────────────────────────────────────────────┤
│ Document sharing   │ ReBAC                                          │
│ (Google Docs)      │ "Alice shared this with Bob"                  │
├────────────────────┼────────────────────────────────────────────────┤
│ Folder hierarchy   │ ReBAC                                          │
│ inheritance        │ "Folder permissions apply to contents"        │
├────────────────────┼────────────────────────────────────────────────┤
│ Team/project       │ RBAC + ReBAC                                   │
│ membership         │ "Project-X team can access Project-X"         │
├────────────────────┼────────────────────────────────────────────────┤
│ Compliance rules   │ ABAC                                           │
│ (PII, HIPAA)       │ "Only doctors can access patient records"     │
├────────────────────┼────────────────────────────────────────────────┤
│ Multi-tenant SaaS  │ ReBAC + RBAC                                   │
│                    │ "Tenant isolation + roles within tenant"      │
├────────────────────┴────────────────────────────────────────────────┤
│                                                                      │
│  RULE OF THUMB:                                                      │
│  ──────────────                                                      │
│  Start with RBAC (simple), add ReBAC (relationships),               │
│  layer ABAC (conditions) as needed.                                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│                ACCESS CONTROL MODELS SUMMARY                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   RBAC: Simple and auditable                                         │
│   ├── Best for: Job-function based access                           │
│   ├── Weakness: Role explosion with many dimensions                 │
│   └── Use when: Organization has clear role hierarchy               │
│                                                                      │
│   ABAC: Flexible and dynamic                                         │
│   ├── Best for: Context-aware access (time, location, attributes)  │
│   ├── Weakness: Complex policies, hard to audit                     │
│   └── Use when: Access depends on dynamic conditions                │
│                                                                      │
│   ReBAC: Natural for sharing                                         │
│   ├── Best for: Collaborative apps, resource hierarchies           │
│   ├── Weakness: Requires graph storage and traversal                │
│   └── Use when: "Can user X access resource Y they own/were shared"│
│                                                                      │
│   REAL SYSTEMS: Combine all three!                                   │
│   └── ReBAC for relationships, RBAC for roles, ABAC for conditions │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**Now that we understand the access control models...**

We need to understand how to EVALUATE them efficiently:

- Policy storage and indexing
- Evaluation algorithms
- Caching strategies
- Sub-millisecond performance

→ **[HLD-03: Policy Engine](./03-policy-engine.md)**












