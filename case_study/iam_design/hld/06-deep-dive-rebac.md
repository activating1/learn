# Deep Dive: Relationship-Based Access Control (ReBAC)

## 📋 Overview

ReBAC (also known as the Zanzibar model, after Google's authorization system) is used when:
- Access is based on **relationships** between users and resources
- You need **fine-grained sharing** (like Google Docs/Drive)
- Permissions can be **inherited** through resource hierarchies
- You need **transitive** permissions (viewers of parent folder can view child documents)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              ReBAC CORE CONCEPT                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   RBAC:  "Editors can write documents"         (role-based, coarse-grained)            │
│   ABAC:  "Users in engineering dept can write" (attribute-based)                       │
│   ReBAC: "Alice can write THIS document"       (relationship-based, fine-grained)      │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   THE TUPLE MODEL:                                                                      │
│                                                                                          │
│   Every permission is stored as a TUPLE:                                                │
│                                                                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │                                                                                 │    │
│   │     object:object_id    #    relation    @    subject                          │    │
│   │     ─────────────────        ────────        ───────                           │    │
│   │                                                                                 │    │
│   │     document:readme     #    owner       @    user:alice                       │    │
│   │     document:readme     #    viewer      @    user:bob                         │    │
│   │     folder:docs         #    editor      @    group:engineering#member         │    │
│   │     document:readme     #    parent      @    folder:docs                      │    │
│   │                                                                                 │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   READ AS:                                                                              │
│   • "user:alice is the owner of document:readme"                                       │
│   • "user:bob is a viewer of document:readme"                                          │
│   • "members of group:engineering are editors of folder:docs"                          │
│   • "folder:docs is the parent of document:readme"                                     │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   RELATION DEFINITIONS (Schema):                                                        │
│                                                                                          │
│   definition document {                                                                 │
│     relation owner: user                                                               │
│     relation editor: user | group#member                                               │
│     relation viewer: user | group#member                                               │
│     relation parent: folder                                                            │
│                                                                                          │
│     // Computed permissions (not stored, derived)                                      │
│     permission read = viewer + editor + owner + parent->read                          │
│     permission write = editor + owner                                                  │
│     permission delete = owner                                                          │
│   }                                                                                     │
│                                                                                          │
│   definition folder {                                                                   │
│     relation owner: user                                                               │
│     relation editor: user | group#member                                               │
│     relation viewer: user | group#member                                               │
│     relation parent: folder | project                                                  │
│                                                                                          │
│     permission read = viewer + editor + owner + parent->read                          │
│     permission write = editor + owner                                                  │
│   }                                                                                     │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ ReBAC Data Model

### Relation Tuples

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              RELATION TUPLE SCHEMA                                       │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   CREATE TABLE relation_tuples (                                                        │
│       tuple_id        UUID PRIMARY KEY,                                                 │
│       tenant_id       UUID NOT NULL,                                                    │
│       object_type     VARCHAR(64) NOT NULL,   -- e.g., "document"                      │
│       object_id       VARCHAR(256) NOT NULL,  -- e.g., "readme.md"                     │
│       relation        VARCHAR(64) NOT NULL,   -- e.g., "owner", "viewer"               │
│       subject_type    VARCHAR(64) NOT NULL,   -- e.g., "user", "group"                 │
│       subject_id      VARCHAR(256) NOT NULL,  -- e.g., "alice", "engineering"          │
│       subject_relation VARCHAR(64),           -- e.g., "member" (for group#member)     │
│       created_at      TIMESTAMP NOT NULL,                                              │
│       created_by      UUID,                                                            │
│                                                                                          │
│       -- Uniqueness constraint                                                          │
│       UNIQUE(tenant_id, object_type, object_id, relation,                              │
│              subject_type, subject_id, subject_relation)                               │
│   );                                                                                    │
│                                                                                          │
│   -- Indexes for efficient lookups                                                      │
│   CREATE INDEX idx_tuples_object ON relation_tuples                                    │
│       (tenant_id, object_type, object_id);                                             │
│                                                                                          │
│   CREATE INDEX idx_tuples_subject ON relation_tuples                                   │
│       (tenant_id, subject_type, subject_id);                                           │
│                                                                                          │
│   CREATE INDEX idx_tuples_relation ON relation_tuples                                  │
│       (tenant_id, object_type, relation);                                              │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   TUPLE EXAMPLES:                                                                       │
│                                                                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │ Object           │ Relation │ Subject                    │ Meaning            │    │
│   ├────────────────────────────────────────────────────────────────────────────────┤    │
│   │ document:readme  │ owner    │ user:alice                 │ Alice owns readme  │    │
│   │ document:readme  │ viewer   │ user:bob                   │ Bob can view       │    │
│   │ document:readme  │ parent   │ folder:docs                │ readme is in docs  │    │
│   │ folder:docs      │ editor   │ group:engineering#member   │ Eng team can edit  │    │
│   │ folder:docs      │ parent   │ project:backend            │ docs is in backend │    │
│   │ project:backend  │ owner    │ user:carol                 │ Carol owns project │    │
│   │ group:engineering│ member   │ user:alice                 │ Alice is in group  │    │
│   │ group:engineering│ member   │ user:bob                   │ Bob is in group    │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Relation Definitions (Schema)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          RELATION DEFINITIONS                                            │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   CREATE TABLE relation_definitions (                                                   │
│       definition_id    UUID PRIMARY KEY,                                                │
│       tenant_id        UUID NOT NULL,                                                   │
│       object_type      VARCHAR(64) NOT NULL,                                           │
│       relation_name    VARCHAR(64) NOT NULL,                                           │
│       allowed_subjects JSONB NOT NULL,  -- Who can have this relation                  │
│       computed_from    JSONB,           -- For computed permissions                    │
│                                                                                          │
│       UNIQUE(tenant_id, object_type, relation_name)                                    │
│   );                                                                                    │
│                                                                                          │
│   EXAMPLE DEFINITIONS:                                                                  │
│                                                                                          │
│   {                                                                                     │
│     "object_type": "document",                                                          │
│     "relations": {                                                                      │
│       "owner": {                                                                        │
│         "allowed_subjects": ["user"]                                                   │
│       },                                                                                │
│       "editor": {                                                                       │
│         "allowed_subjects": ["user", "group#member"]                                   │
│       },                                                                                │
│       "viewer": {                                                                       │
│         "allowed_subjects": ["user", "group#member"]                                   │
│       },                                                                                │
│       "parent": {                                                                       │
│         "allowed_subjects": ["folder"]                                                 │
│       }                                                                                 │
│     },                                                                                  │
│     "permissions": {                                                                    │
│       "read": {                                                                         │
│         "computed_from": {                                                              │
│           "union": ["viewer", "editor", "owner", "parent->read"]                       │
│         }                                                                               │
│       },                                                                                │
│       "write": {                                                                        │
│         "computed_from": {                                                              │
│           "union": ["editor", "owner"]                                                 │
│         }                                                                               │
│       },                                                                                │
│       "delete": {                                                                       │
│         "computed_from": {                                                              │
│           "direct": ["owner"]                                                          │
│         }                                                                               │
│       }                                                                                 │
│     }                                                                                   │
│   }                                                                                     │
│                                                                                          │
│   KEY CONCEPTS:                                                                         │
│   ├── "viewer", "editor", "owner" are DIRECT relations (stored as tuples)             │
│   ├── "read", "write", "delete" are COMPUTED permissions (derived at query time)      │
│   ├── "parent->read" means "inherit read permission from parent"                       │
│   ├── "group#member" means "subject must have 'member' relation to a group"           │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔍 Permission Check Algorithm

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          ReBAC PERMISSION CHECK                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   QUESTION: Can user:alice READ document:readme.md?                                    │
│                                                                                          │
│   ALGORITHM: Graph Traversal (BFS/DFS)                                                 │
│                                                                                          │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   Step 1: Expand the permission to relations                                     │ │
│   │   ─────────────────────────────────────────                                      │ │
│   │                                                                                   │ │
│   │   permission read = viewer + editor + owner + parent->read                       │ │
│   │                                                                                   │ │
│   │   This means: alice has read permission if:                                      │ │
│   │   ├── alice is a viewer of document:readme, OR                                  │ │
│   │   ├── alice is an editor of document:readme, OR                                 │ │
│   │   ├── alice is the owner of document:readme, OR                                 │ │
│   │   ├── alice has read permission on parent of document:readme                    │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   Step 2: Check direct relations                                                 │ │
│   │   ──────────────────────────────                                                 │ │
│   │                                                                                   │ │
│   │   Query: SELECT * FROM relation_tuples WHERE                                     │ │
│   │          object_type = 'document' AND object_id = 'readme.md'                   │ │
│   │          AND subject_type = 'user' AND subject_id = 'alice'                     │ │
│   │          AND relation IN ('viewer', 'editor', 'owner')                          │ │
│   │                                                                                   │ │
│   │   Result: No direct tuples found                                                 │ │
│   │   → Continue to group check                                                     │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   Step 3: Check group memberships                                                │ │
│   │   ───────────────────────────────                                                │ │
│   │                                                                                   │ │
│   │   Query: Which groups is alice a member of?                                      │ │
│   │          SELECT subject_id FROM relation_tuples WHERE                            │ │
│   │          object_type = 'group' AND relation = 'member'                          │ │
│   │          AND subject_type = 'user' AND subject_id = 'alice'                     │ │
│   │                                                                                   │ │
│   │   Result: alice is member of [group:engineering]                                │ │
│   │                                                                                   │ │
│   │   Query: Does any of alice's groups have relation to document:readme?           │ │
│   │          SELECT * FROM relation_tuples WHERE                                     │ │
│   │          object_type = 'document' AND object_id = 'readme.md'                   │ │
│   │          AND subject_type = 'group' AND subject_id IN ('engineering')           │ │
│   │          AND relation IN ('viewer', 'editor', 'owner')                          │ │
│   │                                                                                   │ │
│   │   Result: No group relations found on document directly                         │ │
│   │   → Continue to parent check                                                    │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   Step 4: Check parent (recursive)                                               │ │
│   │   ────────────────────────────────                                               │ │
│   │                                                                                   │ │
│   │   Query: What is the parent of document:readme?                                  │ │
│   │          SELECT * FROM relation_tuples WHERE                                     │ │
│   │          object_type = 'document' AND object_id = 'readme.md'                   │ │
│   │          AND relation = 'parent'                                                │ │
│   │                                                                                   │ │
│   │   Result: parent is folder:docs                                                  │ │
│   │                                                                                   │ │
│   │   RECURSIVE: Can alice READ folder:docs?                                        │ │
│   │   (Apply same algorithm to folder:docs)                                          │ │
│   │                                                                                   │ │
│   │   Query: Does group:engineering have relation to folder:docs?                   │ │
│   │          SELECT * FROM relation_tuples WHERE                                     │ │
│   │          object_type = 'folder' AND object_id = 'docs'                          │ │
│   │          AND subject_type = 'group' AND subject_id = 'engineering'              │ │
│   │                                                                                   │ │
│   │   Result: FOUND! group:engineering#member is EDITOR of folder:docs              │ │
│   │                                                                                   │ │
│   │   editor implies read permission → ALLOW!                                       │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                         │                                               │
│                                         ▼                                               │
│   ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│   │                                                                                   │ │
│   │   RESULT: ALLOW                                                                  │ │
│   │                                                                                   │ │
│   │   Explanation Path:                                                              │ │
│   │   ├── user:alice is member of group:engineering                                 │ │
│   │   ├── group:engineering#member is editor of folder:docs                         │ │
│   │   ├── folder:docs is parent of document:readme                                  │ │
│   │   ├── editor implies read permission                                            │ │
│   │   └── parent->read grants read to children                                      │ │
│   │                                                                                   │ │
│   └──────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 ReBAC Performance Optimization

### Problem: Graph Traversal is Expensive

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          PERFORMANCE CHALLENGES                                          │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   PROBLEM 1: Deep Hierarchies                                                           │
│   ───────────────────────────                                                           │
│   org → project → folder → subfolder → subfolder → document                            │
│   Each level requires database queries                                                  │
│   5 levels × 3 queries/level = 15 queries per check!                                   │
│                                                                                          │
│   PROBLEM 2: Group Expansion                                                            │
│   ──────────────────────────                                                            │
│   User is in groups → groups can be nested → each group needs checking                 │
│   10 groups × 3 levels nesting = 30 additional queries                                 │
│                                                                                          │
│   PROBLEM 3: Many Tuples                                                                │
│   ──────────────────────                                                                 │
│   100M resources × 10 relations each = 1 billion tuples                                │
│   Scanning is not an option!                                                            │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Solution 1: Tuple Indexing

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          TUPLE INDEXING                                                  │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Store tuples with multiple indexes for O(1) lookups:                                 │
│                                                                                          │
│   INDEX 1: By Object (Forward lookup)                                                   │
│   ─────────────────────────────────────                                                 │
│   Key: (tenant, object_type, object_id)                                                │
│   Value: [(relation, subject), ...]                                                    │
│                                                                                          │
│   "document:readme" → [                                                                 │
│     (owner, user:alice),                                                                │
│     (viewer, user:bob),                                                                 │
│     (parent, folder:docs)                                                               │
│   ]                                                                                     │
│                                                                                          │
│   INDEX 2: By Subject (Reverse lookup)                                                  │
│   ───────────────────────────────────                                                   │
│   Key: (tenant, subject_type, subject_id)                                              │
│   Value: [(object, relation), ...]                                                     │
│                                                                                          │
│   "user:alice" → [                                                                      │
│     (document:readme, owner),                                                           │
│     (folder:shared, editor),                                                            │
│     (group:engineering, member)                                                         │
│   ]                                                                                     │
│                                                                                          │
│   INDEX 3: By Object + Relation                                                         │
│   ─────────────────────────────                                                         │
│   Key: (tenant, object_type, object_id, relation)                                      │
│   Value: [subjects...]                                                                 │
│                                                                                          │
│   "document:readme#viewer" → [user:bob, user:charlie, group:readers#member]            │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Solution 2: Pre-computed Transitive Closure

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          TRANSITIVE CLOSURE                                              │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Instead of traversing at query time, pre-compute reachability:                       │
│                                                                                          │
│   ORIGINAL TUPLES:                                                                      │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  document:readme  #parent    @folder:docs                                       │    │
│   │  folder:docs      #parent    @project:backend                                   │    │
│   │  folder:docs      #editor    @group:engineering#member                          │    │
│   │  group:engineering#member    @user:alice                                        │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   PRE-COMPUTED CLOSURE (Materialized):                                                  │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  user:alice  CAN_READ  document:readme  (via: group→folder→document)           │    │
│   │  user:alice  CAN_READ  folder:docs      (via: group→folder)                    │    │
│   │  user:alice  CAN_WRITE document:readme  (via: group→folder→document)           │    │
│   │  user:alice  CAN_WRITE folder:docs      (via: group→folder)                    │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   QUERY NOW:                                                                            │
│   ─────────────                                                                          │
│   Can alice read document:readme?                                                       │
│   → Single hash lookup: closure["user:alice"]["document:readme"]["read"]               │
│   → O(1) instead of O(depth × groups)                                                  │
│                                                                                          │
│   ─────────────────────────────────────────────────────────────────────────────────     │
│                                                                                          │
│   TRADE-OFFS:                                                                           │
│                                                                                          │
│   ✅ Pros:                                                                              │
│   ├── O(1) permission checks                                                           │
│   ├── No graph traversal at runtime                                                    │
│   └── Predictable latency                                                              │
│                                                                                          │
│   ❌ Cons:                                                                              │
│   ├── Storage: N users × M resources × K permissions = huge                           │
│   ├── Write amplification: 1 tuple change → many closure updates                      │
│   └── Consistency: Need to recompute on every change                                   │
│                                                                                          │
│   HYBRID APPROACH (Recommended):                                                        │
│   ├── Full closure for hot paths (top 1% of resources by access)                      │
│   ├── Partial closure for frequently accessed user-resource pairs                      │
│   └── On-demand traversal with caching for cold paths                                  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

### Solution 3: Changelog-based Computation (Zanzibar Approach)

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                     ZANZIBAR-STYLE CHANGE TOKENS                                         │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   Google Zanzibar uses "zookies" (consistency tokens) for freshness:                   │
│                                                                                          │
│   PROBLEM:                                                                              │
│   ─────────                                                                              │
│   1. Alice shares document with Bob at T0                                              │
│   2. Bob requests access at T1                                                         │
│   3. If cache is stale, Bob might be denied                                            │
│                                                                                          │
│   SOLUTION: Consistency Tokens                                                          │
│   ────────────────────────────                                                          │
│                                                                                          │
│   On Write:                                                                             │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  1. Write tuple to database                                                     │    │
│   │  2. Get changelog position (e.g., "changelog:12345")                           │    │
│   │  3. Return consistency token to client                                          │    │
│   │                                                                                  │    │
│   │  Response: {                                                                     │    │
│   │    "tuple": "document:readme#viewer@user:bob",                                 │    │
│   │    "consistency_token": "ct_12345"                                             │    │
│   │  }                                                                               │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   On Read:                                                                              │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │  1. Client sends: "Can Bob read document:readme? Token: ct_12345"              │    │
│   │  2. Server ensures it has processed changelog up to position 12345             │    │
│   │  3. Then evaluates permission                                                   │    │
│   │                                                                                  │    │
│   │  This guarantees "read your writes" consistency!                               │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CACHE STRATEGY:                                                                       │
│   ─────────────────                                                                      │
│   • Cache results with changelog position                                              │
│   • If client token > cache token → invalidate and recompute                          │
│   • If client token <= cache token → use cached result                                │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📦 ReBAC Cache Structure

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                          ReBAC CACHE STRUCTURE                                           │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   CACHE LAYER 1: Permission Results (Computed)                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "rebac:{tenant}:check:{user}:{permission}:{object}"                     │    │
│   │   Value: {                                                                      │    │
│   │     "allowed": true,                                                           │    │
│   │     "path": ["group:eng#member", "folder:docs#editor", "parent"],             │    │
│   │     "changelog_position": 12345,                                               │    │
│   │     "computed_at": 1705312800                                                  │    │
│   │   }                                                                             │    │
│   │   TTL: 5 minutes                                                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CACHE LAYER 2: User Group Memberships (Flattened)                                    │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "rebac:{tenant}:user_groups:{user}"                                     │    │
│   │   Value: ["group:engineering", "group:backend-team", "group:project-x"]        │    │
│   │   TTL: 5 minutes                                                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CACHE LAYER 3: Resource Hierarchy (Parents)                                          │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "rebac:{tenant}:ancestors:{object}"                                     │    │
│   │   Value: ["folder:docs", "project:backend", "org:acme"]                        │    │
│   │   TTL: 1 hour (hierarchies change rarely)                                      │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   CACHE LAYER 4: Direct Relations                                                       │
│   ┌────────────────────────────────────────────────────────────────────────────────┐    │
│   │   Key: "rebac:{tenant}:tuples:{object}"                                        │    │
│   │   Value: [                                                                      │    │
│   │     {"relation": "owner", "subject": "user:alice"},                            │    │
│   │     {"relation": "viewer", "subject": "user:bob"},                             │    │
│   │     {"relation": "parent", "subject": "folder:docs"}                           │    │
│   │   ]                                                                             │    │
│   │   TTL: 5 minutes                                                                │    │
│   └────────────────────────────────────────────────────────────────────────────────┘    │
│                                                                                          │
│   INVALIDATION STRATEGY:                                                                │
│   ──────────────────────                                                                 │
│   On tuple write:                                                                       │
│   1. Invalidate cache for the object                                                   │
│   2. Invalidate cache for all descendants (if hierarchy-affecting)                     │
│   3. Invalidate affected user's permission caches                                      │
│   4. Publish changelog event for cross-node sync                                       │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Architecture Improvement After ReBAC Deep Dive

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                     ARCHITECTURE UPDATE: ReBAC ENGINE                                    │
├─────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│   ┌─────────────────────────────────────────────────────────────────────────────────┐  │
│   │                           POLICY DECISION POINT (PDP)                            │  │
│   ├─────────────────────────────────────────────────────────────────────────────────┤  │
│   │                                                                                  │  │
│   │   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐   ┌──────────────┐ │  │
│   │   │  RBAC Engine  │   │  ABAC Engine  │   │ ReBAC Engine  │   │  Decision    │ │  │
│   │   │               │   │               │   │               │   │  Combiner    │ │  │
│   │   │  • Role perms │   │  • Policies   │   │  • Graph walk │   │              │ │  │
│   │   │  • O(1)       │   │  • Conditions │   │  • Tuples     │   │  • DENY wins │ │  │
│   │   └───────────────┘   └───────────────┘   └───────────────┘   └──────────────┘ │  │
│   │          │                   │                   │                              │  │
│   │          ▼                   ▼                   ▼                              │  │
│   │   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐                    │  │
│   │   │  Permissions  │   │  Policy       │   │  Tuple        │                    │  │
│   │   │  Cache        │   │  Index        │   │  Store        │                    │  │
│   │   └───────────────┘   └───────────────┘   └───────────────┘                    │  │
│   │                                                  │                              │  │
│   │                                                  ▼                              │  │
│   │                                           ┌───────────────┐                    │  │
│   │                                           │  Graph DB /   │                    │  │
│   │                                           │  Tuple Index  │                    │  │
│   │                                           │               │                    │  │
│   │                                           │  • Forward    │                    │  │
│   │                                           │  • Reverse    │                    │  │
│   │                                           │  • Hierarchy  │                    │  │
│   │                                           └───────────────┘                    │  │
│   │                                                                                  │  │
│   └─────────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                          │
│   NEW COMPONENTS ADDED:                                                                 │
│   ├── ReBAC Engine: Graph traversal for relationship-based checks                     │
│   ├── Tuple Store: Indexed relation tuples for fast lookups                           │
│   ├── Graph DB/Index: Forward, reverse, and hierarchy indexes                         │
│   └── Consistency Tokens: For read-your-writes guarantee                              │
│                                                                                          │
│   DATABASE OPTIONS FOR TUPLE STORE:                                                     │
│   ├── PostgreSQL with proper indexing (up to 100M tuples)                             │
│   ├── Apache Cassandra / ScyllaDB (for billions of tuples)                            │
│   ├── Neo4j / Dgraph (native graph queries)                                           │
│   └── SpiceDB (purpose-built Zanzibar implementation)                                  │
│                                                                                          │
└─────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📈 Performance Metrics After ReBAC Optimization

| Metric | Before (Naive Graph) | After (Optimized) | Target |
|--------|----------------------|-------------------|--------|
| **Average depth traversed** | 5 levels | 1 (cached) | ≤ 2 ✅ |
| **Queries per check** | 15-30 | 1-3 | < 5 ✅ |
| **Latency (p50)** | 50ms | 0.5ms | < 1ms ✅ |
| **Latency (p99)** | 200ms | 2ms | < 5ms ✅ |
| **Cache hit rate** | N/A | 95% | > 90% ✅ |

---

## ⏭️ What's Next?

Now that we understand RBAC, ABAC, and ReBAC individually, we need to:
- **Combine them** into a unified evaluation flow
- **Handle conflicts** between different models
- **Optimize** the combined evaluation

**[07-deep-dive-policy-engine.md](./07-deep-dive-policy-engine.md)** - Building the unified policy evaluation engine.












