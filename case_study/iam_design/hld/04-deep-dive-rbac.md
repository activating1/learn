# Deep Dive: Role-Based Access Control (RBAC)

## 📋 Overview

RBAC is the most common access control model, used when:
- Access is based on job function (Developer, Manager, Admin)
- Permissions are relatively static
- You need easy-to-understand access policies

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              RBAC CORE CONCEPT                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│    ┌─────────┐         ┌─────────┐         ┌─────────────────┐                          │
│    │  USER   │────────►│  ROLE   │────────►│   PERMISSIONS   │                          │
│    │ (Alice) │  has    │ (Editor)│  grants │  (doc:read,     │                          │
│    └─────────┘         └─────────┘         │   doc:write)    │                          │
│                                            └─────────────────┘                          │
│                                                                                          │
│    Instead of:  "Alice can read document X"                                             │
│    We say:      "Alice has role Editor, Editors can read documents"                     │
│                                                                                          │
│    Benefits:                                                                             │
│    ├── Add new users easily (just assign role)                                          │
│    ├── Change permissions for all users at once (modify role)                           │
│    └── Easy to audit ("Who has Admin role?")                                            │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ RBAC Data Model

### Core Entities

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              RBAC ENTITY MODEL                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ROLE                              PERMISSION                                          │
│   ────                              ──────────                                          │
│   role_id (PK)                      permission_id (PK)                                  │
│   name                              resource_type                                       │
│   description                       action                                              │
│   parent_role_id (FK → Role)        description                                        │
│   is_system                                                                              │
│                                                                                          │
│   ROLE_PERMISSION                   ROLE_ASSIGNMENT                                     │
│   ───────────────                   ───────────────                                     │
│   role_id (FK)                      assignment_id (PK)                                  │
│   permission_id (FK)                principal_type (USER/GROUP)                         │
│                                     principal_id                                        │
│                                     role_id (FK)                                        │
│                                     resource_scope (nullable)                           │
│                                     condition (nullable, for ABAC hybrid)               │
│                                     expires_at (nullable)                               │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Role Hierarchy

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ROLE HIERARCHY                                              │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Roles can inherit from parent roles, creating a hierarchy:                            │
│                                                                                          │
│                    ┌────────────────────┐                                               │
│                    │       Admin        │                                               │
│                    │  (all permissions) │                                               │
│                    └─────────┬──────────┘                                               │
│                              │                                                          │
│               ┌──────────────┼──────────────┐                                           │
│               │              │              │                                           │
│               ▼              ▼              ▼                                           │
│        ┌──────────┐   ┌──────────┐   ┌──────────┐                                       │
│        │  Manager │   │ Developer│   │  Auditor │                                       │
│        │          │   │          │   │          │                                       │
│        └────┬─────┘   └────┬─────┘   └──────────┘                                       │
│             │              │                                                            │
│             │         ┌────┴─────┐                                                      │
│             │         │          │                                                      │
│             ▼         ▼          ▼                                                      │
│        ┌──────────┐ ┌──────────┐ ┌──────────┐                                           │
│        │Team Lead │ │Sr. Dev   │ │Jr. Dev   │                                           │
│        │          │ │          │ │          │                                           │
│        └──────────┘ └──────────┘ └──────────┘                                           │
│                                                                                          │
│   INHERITANCE RULES:                                                                    │
│   ├── Child role inherits ALL permissions from parent                                  │
│   ├── Child can add MORE permissions                                                   │
│   ├── Child CANNOT remove parent's permissions                                         │
│   └── Diamond inheritance allowed (role can have multiple parents)                     │
│                                                                                          │
│   EXAMPLE:                                                                              │
│   • Developer role has: code:read, code:write, doc:read                                │
│   • Sr. Developer inherits from Developer                                              │
│   • Sr. Developer adds: code:review, code:deploy                                       │
│   • Sr. Developer effective permissions:                                               │
│     code:read, code:write, doc:read, code:review, code:deploy                          │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔍 RBAC Evaluation: Naive vs Optimized

### Naive Approach (What NOT to do)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         NAIVE RBAC EVALUATION                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Question: Can Alice perform "document:write" on "doc:readme.md"?                      │
│                                                                                          │
│   STEP 1: Get Alice's direct roles                                                      │
│   ─────────────────────────────────                                                     │
│   Query: SELECT role_id FROM role_assignments                                           │
│          WHERE principal_id = 'alice' AND principal_type = 'USER'                       │
│   Result: [role_developer]                                                              │
│                                                                                          │
│   STEP 2: Get Alice's groups                                                            │
│   ─────────────────────────                                                             │
│   Query: SELECT group_id FROM group_memberships WHERE user_id = 'alice'                │
│   Result: [group_engineering, group_project_x]                                         │
│                                                                                          │
│   STEP 3: Get roles from groups (including nested groups!)                             │
│   ─────────────────────────────────────────────────────────                             │
│   For each group, recursively:                                                          │
│   Query: SELECT role_id FROM role_assignments                                           │
│          WHERE principal_id = ? AND principal_type = 'GROUP'                            │
│   Result: [role_editor] (from group_engineering)                                       │
│                                                                                          │
│   STEP 4: Get parent roles (inheritance chain)                                          │
│   ─────────────────────────────────────────────                                         │
│   For each role, traverse up:                                                           │
│   Query: WITH RECURSIVE role_tree AS (...)                                              │
│          SELECT * FROM roles WHERE role_id IN (...)                                    │
│   Result: [role_developer, role_editor, role_viewer (parent of editor)]               │
│                                                                                          │
│   STEP 5: Get all permissions from all roles                                            │
│   ──────────────────────────────────────────────                                        │
│   Query: SELECT permission FROM role_permissions                                        │
│          WHERE role_id IN (?)                                                           │
│   Result: [doc:read, doc:write, doc:comment, code:read, code:write, ...]               │
│                                                                                          │
│   STEP 6: Check if requested permission exists                                          │
│   ──────────────────────────────────────────────                                        │
│   Check: "document:write" IN [doc:read, doc:write, ...]                                │
│   Result: TRUE (ALLOW)                                                                  │
│                                                                                          │
│   TOTAL QUERIES: 5-10 database round trips                                              │
│   LATENCY: 25-50ms                                                                      │
│   PROBLEM: Way too slow for 1M requests/sec                                            │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Optimized Approach

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         OPTIMIZED RBAC EVALUATION                                        │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   KEY INSIGHT: Pre-compute everything at write time!                                    │
│                                                                                          │
│   PRE-COMPUTED DATA STRUCTURES:                                                         │
│                                                                                          │
│   1. EFFECTIVE_PERMISSIONS (Pre-computed per user)                                      │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   user_id: alice                                                                │    │
│   │   effective_permissions: {                                                      │    │
│   │     "global": ["doc:read", "doc:write", "doc:comment", "code:read", ...],      │    │
│   │     "project:project-x": ["admin:*"],  -- scoped permissions                   │    │
│   │   }                                                                             │    │
│   │   computed_at: "2024-01-15T10:00:00Z"                                          │    │
│   │   version: 42                                                                   │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   2. ROLE_EFFECTIVE_PERMISSIONS (Pre-computed per role, including inheritance)         │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   role_id: role_editor                                                          │    │
│   │   direct_permissions: ["doc:write", "doc:comment"]                             │    │
│   │   inherited_permissions: ["doc:read"]  -- from parent viewer role              │    │
│   │   effective_permissions: ["doc:read", "doc:write", "doc:comment"]              │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   3. USER_GROUPS (Flattened, including nested groups)                                   │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   user_id: alice                                                                │    │
│   │   all_groups: ["engineering", "backend-team", "project-x"]                     │    │
│   │   -- includes direct memberships AND transitive (nested group) memberships     │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   OPTIMIZED EVALUATION (0.3ms):                                                         │
│                                                                                          │
│   Question: Can Alice perform "document:write"?                                         │
│                                                                                          │
│   STEP 1: Lookup pre-computed permissions (O(1) hash lookup)                           │
│   ────────────────────────────────────────────────────────────                          │
│   Cache lookup: effective_permissions["alice"]["global"]                               │
│   Result: ["doc:read", "doc:write", "doc:comment", ...]                                │
│                                                                                          │
│   STEP 2: Check permission (O(1) set lookup)                                            │
│   ─────────────────────────────────────────────                                         │
│   Check: "document:write" IN effective_permissions                                      │
│   Result: TRUE (ALLOW)                                                                  │
│                                                                                          │
│   TOTAL OPERATIONS: 2 hash lookups                                                      │
│   LATENCY: 0.3ms                                                                        │
│   NO DATABASE QUERIES!                                                                  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Pre-Computation Engine

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         PRE-COMPUTATION ENGINE                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   TRIGGER EVENTS (When to recompute):                                                   │
│   ─────────────────────────────────────                                                 │
│   ├── User added to group          → Recompute user's permissions                      │
│   ├── User removed from group      → Recompute user's permissions                      │
│   ├── Role assigned to user/group  → Recompute affected users' permissions             │
│   ├── Role unassigned              → Recompute affected users' permissions             │
│   ├── Role permissions changed     → Recompute all users with that role               │
│   ├── Role hierarchy changed       → Recompute all users with descendant roles        │
│   └── Group hierarchy changed      → Recompute all users in affected groups            │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   RECOMPUTATION FLOW:                                                                   │
│                                                                                          │
│   ┌─────────────┐     ┌─────────────────┐     ┌─────────────────┐                       │
│   │   Event     │────►│   Compute       │────►│   Write to      │                       │
│   │  (e.g. role │     │   Affected      │     │   Cache +       │                       │
│   │   assigned) │     │   Users         │     │   Database      │                       │
│   └─────────────┘     └─────────────────┘     └─────────────────┘                       │
│                              │                         │                                │
│                              │                         │                                │
│                              ▼                         ▼                                │
│                       ┌─────────────────┐     ┌─────────────────┐                       │
│                       │  For each user: │     │  Invalidation   │                       │
│                       │  1. Get groups  │     │  Broadcast      │                       │
│                       │  2. Get roles   │     │  (Pub/Sub)      │                       │
│                       │  3. Flatten     │     └─────────────────┘                       │
│                       │  4. Compute     │                                               │
│                       │     effective   │                                               │
│                       └─────────────────┘                                               │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   PSEUDO-CODE FOR PERMISSION COMPUTATION:                                               │
│                                                                                          │
│   def compute_effective_permissions(user_id: str) -> Set[str]:                         │
│       permissions = set()                                                               │
│                                                                                          │
│       # Step 1: Get all groups (including nested)                                       │
│       all_groups = get_transitive_groups(user_id)                                      │
│                                                                                          │
│       # Step 2: Get all role assignments                                                │
│       role_assignments = []                                                             │
│       role_assignments += get_direct_role_assignments(user_id)                         │
│       for group_id in all_groups:                                                       │
│           role_assignments += get_role_assignments_for_group(group_id)                 │
│                                                                                          │
│       # Step 3: For each role, get effective permissions (including inheritance)       │
│       for assignment in role_assignments:                                              │
│           role_perms = get_role_effective_permissions(assignment.role_id)              │
│                                                                                          │
│           if assignment.resource_scope:                                                │
│               # Scoped permissions - store separately                                  │
│               scoped_permissions[assignment.resource_scope].update(role_perms)        │
│           else:                                                                         │
│               # Global permissions                                                     │
│               permissions.update(role_perms)                                           │
│                                                                                          │
│       return permissions                                                                │
│                                                                                          │
│   def get_role_effective_permissions(role_id: str) -> Set[str]:                        │
│       # Get from cache or compute                                                       │
│       if role_id in role_permission_cache:                                             │
│           return role_permission_cache[role_id]                                        │
│                                                                                          │
│       permissions = set()                                                               │
│                                                                                          │
│       # Get role and all ancestors                                                     │
│       role_chain = get_role_inheritance_chain(role_id)  # e.g., [editor, viewer]     │
│                                                                                          │
│       for role in role_chain:                                                          │
│           direct_perms = get_direct_role_permissions(role)                             │
│           permissions.update(direct_perms)                                              │
│                                                                                          │
│       role_permission_cache[role_id] = permissions                                     │
│       return permissions                                                                │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📦 Cache Structure for RBAC

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              RBAC CACHE STRUCTURE                                        │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   REDIS CACHE KEYS:                                                                     │
│                                                                                          │
│   1. User Effective Permissions                                                         │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "iam:{tenant}:user_perms:{user_id}"                                     │    │
│   │   Value: {                                                                      │    │
│   │     "global": ["doc:read", "doc:write", "code:read", ...],                     │    │
│   │     "scoped": {                                                                 │    │
│   │       "project:x": ["admin:*"],                                                │    │
│   │       "folder:shared": ["doc:read"]                                            │    │
│   │     },                                                                          │    │
│   │     "version": 42,                                                             │    │
│   │     "computed_at": 1705312800                                                  │    │
│   │   }                                                                             │    │
│   │   TTL: 5 minutes (with active invalidation)                                    │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   2. Role Effective Permissions (includes inheritance)                                  │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "iam:{tenant}:role_perms:{role_id}"                                     │    │
│   │   Value: ["doc:read", "doc:write", "doc:comment", ...]                         │    │
│   │   TTL: 1 hour (roles change rarely)                                            │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   3. User Groups (flattened)                                                            │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "iam:{tenant}:user_groups:{user_id}"                                    │    │
│   │   Value: ["engineering", "backend-team", "project-x", ...]                     │    │
│   │   TTL: 5 minutes                                                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   4. Role Hierarchy Cache                                                               │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "iam:{tenant}:role_hierarchy:{role_id}"                                 │    │
│   │   Value: {                                                                      │    │
│   │     "ancestors": ["viewer"],                                                   │    │
│   │     "descendants": ["senior_editor", "lead_editor"]                            │    │
│   │   }                                                                             │    │
│   │   TTL: 1 hour                                                                   │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   IN-MEMORY CACHE (per server):                                                         │
│                                                                                          │
│   • Role definitions (name, description)                                               │
│   • Permission definitions                                                              │
│   • Hot user permissions (top 10K users by request frequency)                          │
│   • TTL: 30 seconds                                                                     │
│                                                                                          │
│   BLOOM FILTER (Optional optimization):                                                │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "iam:{tenant}:perm_bloom:{user_id}"                                     │    │
│   │   Purpose: Quick "definitely no" check                                          │    │
│   │   Usage: If permission NOT in bloom filter → DENY immediately                  │    │
│   │          If permission IN bloom filter → check actual cache                    │    │
│   │   Benefit: Reduces cache lookups for DENY cases by 90%                         │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔐 Scoped Roles

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              SCOPED ROLES                                                │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Roles can be assigned at different scopes:                                            │
│                                                                                          │
│   1. GLOBAL SCOPE                                                                       │
│   ────────────────                                                                       │
│   Alice has "Developer" role globally                                                   │
│   → Alice can read code in ALL projects                                                 │
│                                                                                          │
│   2. RESOURCE-SCOPED                                                                    │
│   ───────────────────                                                                    │
│   Alice has "Admin" role on "project:project-x" only                                   │
│   → Alice is admin only for project-x                                                   │
│   → Alice is NOT admin for project-y                                                    │
│                                                                                          │
│   3. RESOURCE-TYPE-SCOPED                                                               │
│   ────────────────────────                                                               │
│   Alice has "Reviewer" role on all "pull_request" resources                            │
│   → Alice can review any pull request                                                  │
│   → Alice cannot review documents                                                       │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   EVALUATION WITH SCOPED ROLES:                                                         │
│                                                                                          │
│   Question: Can Alice delete "doc:project-x/readme.md"?                                │
│                                                                                          │
│   Step 1: Get Alice's global permissions                                                │
│           → ["code:read", "code:write"]  (from Developer role)                         │
│           → No "doc:delete" → Continue checking                                        │
│                                                                                          │
│   Step 2: Get resource's scope hierarchy                                                │
│           → ["doc:project-x/readme.md", "folder:project-x", "project:project-x"]      │
│                                                                                          │
│   Step 3: Check scoped permissions at each level                                        │
│           → Alice has "Admin" role scoped to "project:project-x"                       │
│           → Admin role includes "doc:delete"                                           │
│           → ALLOW!                                                                      │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   CACHE STRUCTURE FOR SCOPED ROLES:                                                     │
│                                                                                          │
│   {                                                                                     │
│     "user_id": "alice",                                                                 │
│     "permissions": {                                                                    │
│       "global": ["code:read", "code:write"],                                           │
│       "project:project-x": ["admin:*", "doc:delete", "user:manage"],                  │
│       "project:project-y": ["doc:read"]                                                │
│     }                                                                                   │
│   }                                                                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## ⚠️ Handling Role Explosion

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ROLE EXPLOSION PROBLEM                                      │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   THE PROBLEM:                                                                          │
│   ─────────────                                                                          │
│   As organizations grow, they create too many roles:                                    │
│                                                                                          │
│   • NYC-Engineering-Senior-ReadWrite                                                    │
│   • NYC-Engineering-Junior-ReadOnly                                                     │
│   • SF-Marketing-Manager-FullAccess                                                     │
│   • London-Sales-Lead-EditCustomers                                                     │
│                                                                                          │
│   Formula: Locations × Departments × Levels × Access Types = 1000s of roles            │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   SOLUTIONS:                                                                            │
│                                                                                          │
│   1. PARAMETERIZED ROLES                                                                │
│   ──────────────────────                                                                 │
│   Instead of: NYC-Engineering-Senior                                                    │
│   Use:        Senior + Conditions (location=NYC, dept=engineering)                     │
│                                                                                          │
│   This is where ABAC comes in! (See next deep dive)                                    │
│                                                                                          │
│   2. ROLE COMPOSITION                                                                   │
│   ────────────────────                                                                   │
│   Instead of: One mega-role with all permissions                                        │
│   Use:        Multiple smaller roles combined                                           │
│                                                                                          │
│   Example:                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │   User Alice:                                                                    │  │
│   │     └── Role: BaseEmployee (all employees have this)                            │  │
│   │     └── Role: Developer (job function)                                          │  │
│   │     └── Role: ProjectXContributor (project-specific)                            │  │
│   │     └── Role: SeniorEngineer (level)                                            │  │
│   │                                                                                  │  │
│   │   Effective permissions = Union of all roles                                    │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   3. DYNAMIC GROUPS (Attribute-based membership)                                        │
│   ────────────────────────────────────────────────                                       │
│   Group: "NYC Engineers" (membership rule: location=NYC AND dept=engineering)          │
│   Role "Editor" assigned to group                                                       │
│   → Anyone matching criteria automatically gets role                                   │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Architecture Improvement After RBAC Deep Dive

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                         ARCHITECTURE UPDATE: RBAC ENGINE                                 │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   BEFORE (V1):                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │  IAM Server → Database queries at request time                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   AFTER (V2 with RBAC):                                                                 │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                                  │  │
│   │   ┌──────────────────────┐                                                      │  │
│   │   │   Authorization      │                                                      │  │
│   │   │   Request            │                                                      │  │
│   │   └──────────┬───────────┘                                                      │  │
│   │              │                                                                   │  │
│   │              ▼                                                                   │  │
│   │   ┌──────────────────────┐     ┌─────────────────────┐                         │  │
│   │   │   RBAC Engine        │◄───►│   In-Memory Cache   │                         │  │
│   │   │                      │     │   (Hot permissions) │                         │  │
│   │   │   • O(1) lookups     │     └─────────────────────┘                         │  │
│   │   │   • Pre-computed     │                                                      │  │
│   │   │     permissions      │                                                      │  │
│   │   └──────────┬───────────┘                                                      │  │
│   │              │ (cache miss)                                                     │  │
│   │              ▼                                                                   │  │
│   │   ┌──────────────────────┐     ┌─────────────────────┐                         │  │
│   │   │   Redis Cache        │◄───►│   Pre-computation   │                         │  │
│   │   │                      │     │   Worker            │                         │  │
│   │   │   • User perms       │     │                     │                         │  │
│   │   │   • Role perms       │     │   Triggered by:     │                         │  │
│   │   │   • Group members    │     │   • Role changes    │                         │  │
│   │   └──────────────────────┘     │   • Group changes   │                         │  │
│   │                                │   • Assignment      │                         │  │
│   │                                │     changes         │                         │  │
│   │                                └─────────────────────┘                         │  │
│   │                                          │                                      │  │
│   │                                          ▼                                      │  │
│   │                                ┌─────────────────────┐                         │  │
│   │                                │   Database          │                         │  │
│   │                                │   (Source of Truth) │                         │  │
│   │                                └─────────────────────┘                         │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   NEW COMPONENTS:                                                                       │
│   ├── RBAC Engine: Stateless evaluator using cached data                              │
│   ├── Pre-computation Worker: Computes effective permissions on changes               │
│   ├── In-Memory Cache: Hot data for sub-millisecond lookups                           │
│   └── Redis Cache: Distributed cache for all pre-computed data                        │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Performance Metrics After RBAC Optimization

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **Latency (p50)** | 25ms | 0.3ms | **83x faster** |
| **Latency (p99)** | 100ms | 0.8ms | **125x faster** |
| **DB Queries/request** | 5-10 | 0 (cache hit) | **100% reduction** |
| **Memory (per node)** | 100MB | 2GB | +20x (for caching) |
| **Pre-computation time** | N/A | 10ms/user | Background task |

---

## ⏭️ What's Next?

RBAC handles role-based permissions efficiently, but what about:
- "Only allow access during business hours"
- "Only allow if user's department matches resource's department"
- "Only allow if MFA is verified"

These require **ABAC (Attribute-Based Access Control)**:
- **[05-deep-dive-abac.md](./05-deep-dive-abac.md)** - Adding conditions and attributes to our authorization model.












