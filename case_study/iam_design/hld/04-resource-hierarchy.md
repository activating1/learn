# HLD-04: Resource Hierarchy & Inheritance

---

## 📍 PROGRESS TRACKER

```
┌─────────────────────────────────────────────────────────────────────┐
│                     WHERE ARE WE IN THE JOURNEY?                     │
├─────────────────────────────────────────────────────────────────────┤
│   [✓] HLD-01: Identity Management                                   │
│   [✓] HLD-02: Access Control Models                                 │
│   [✓] HLD-03: Policy Engine                                         │
│   [→] YOU ARE HERE: Resource Hierarchy                              │
│   [ ] HLD-05: Final Architecture                                    │
├─────────────────────────────────────────────────────────────────────┤
│   PROBLEM: "How do permissions flow down a resource tree?"         │
│   SOLUTION: Hierarchical inheritance with override rules           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Why Resource Hierarchy?

```
┌─────────────────────────────────────────────────────────────────────┐
│                     THE PROBLEM                                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   WITHOUT HIERARCHY:                                                 │
│   ─────────────────                                                  │
│   Organization has 1000 projects, each with 100 folders,            │
│   each folder with 100 files = 10,000,000 resources                │
│                                                                      │
│   "Give Engineering access to all engineering resources"            │
│   → Create 10 million permission entries? IMPOSSIBLE!               │
│                                                                      │
│   WITH HIERARCHY:                                                    │
│   ────────────────                                                   │
│   Set permission ONCE at top level, inherit downward!               │
│                                                                      │
│   ┌───────────────────────────────────────────────────────────┐     │
│   │  org:acme ◄── Engineering has access here                  │     │
│   │  └── project:eng-main                   ↓ inherited       │     │
│   │      └── folder:src                     ↓ inherited       │     │
│   │          └── file:main.py               ↓ inherited ✓     │     │
│   └───────────────────────────────────────────────────────────┘     │
│                                                                      │
│   ONE permission rule → millions of resources covered!              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Resource Hierarchy Model

```
┌─────────────────────────────────────────────────────────────────────┐
│                   TYPICAL RESOURCE HIERARCHY                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                    Organization                              │   │
│   │                    (org:acme-corp)                          │   │
│   │                          │                                   │   │
│   │          ┌───────────────┼───────────────┐                  │   │
│   │          ▼               ▼               ▼                  │   │
│   │    ┌──────────┐   ┌──────────┐   ┌──────────┐              │   │
│   │    │ Project  │   │ Project  │   │ Project  │              │   │
│   │    │ Alpha    │   │ Beta     │   │ Gamma    │              │   │
│   │    └────┬─────┘   └──────────┘   └──────────┘              │   │
│   │         │                                                    │   │
│   │    ┌────┴────┬─────────┐                                    │   │
│   │    ▼         ▼         ▼                                    │   │
│   │ ┌──────┐ ┌──────┐ ┌──────┐                                 │   │
│   │ │Folder│ │Folder│ │Folder│                                 │   │
│   │ │ /src │ │/docs │ │/test │                                 │   │
│   │ └──┬───┘ └──────┘ └──────┘                                 │   │
│   │    │                                                        │   │
│   │    ├─► file:main.py                                        │   │
│   │    ├─► file:utils.py                                       │   │
│   │    └─► folder:components/                                   │   │
│   │            └─► file:button.tsx                             │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   RESOURCE TYPES:                                                    │
│   • organization, project, folder, file                             │
│   • database, schema, table, row                                    │
│   • service, namespace, deployment, pod                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Inheritance Rules

```
┌─────────────────────────────────────────────────────────────────────┐
│                   PERMISSION INHERITANCE                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   RULE 1: Child inherits parent permissions by default              │
│   ─────────────────────────────────────────────────                  │
│   If Alice can view folder:docs → Alice can view folder:docs/*     │
│                                                                      │
│   RULE 2: Child can ADD more permissions                            │
│   ───────────────────────────────────                                │
│   Parent: Engineering can READ                                       │
│   Child: Bob can WRITE (in addition to inherited READ)              │
│                                                                      │
│   RULE 3: DENY at any level blocks access                           │
│   ────────────────────────────────────────                           │
│   Parent: Everyone can READ                                          │
│   Child: Alice is DENIED                                             │
│   → Alice cannot access child (or its descendants)                  │
│                                                                      │
│   RULE 4: Explicit DENY beats inherited ALLOW                       │
│   ─────────────────────────────────────────────                      │
│   Parent: Alice can READ (inherited)                                │
│   Child: Alice is DENIED READ                                        │
│   → Alice cannot READ child (DENY wins)                             │
│                                                                      │
│   RULE 5: Inheritance can be broken                                  │
│   ─────────────────────────────────                                  │
│   Some resources "break inheritance":                               │
│   "Stop inheriting from parent, define own permissions"             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🧮 Computing Effective Permissions

```
┌─────────────────────────────────────────────────────────────────────┐
│                   EFFECTIVE PERMISSIONS                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   EXAMPLE HIERARCHY:                                                 │
│                                                                      │
│   org:acme                                                          │
│   ├─ Policy: "admins" → ALL permissions                             │
│   │                                                                  │
│   └─ project:alpha                                                  │
│      ├─ Policy: "engineering" → read, write                        │
│      │                                                               │
│      └─ folder:sensitive                                            │
│         ├─ Policy: "engineering" → DENIED                          │
│         ├─ Policy: "security-team" → read                          │
│         │                                                            │
│         └─ file:secrets.txt                                         │
│                                                                      │
│   QUESTION: What can Alice (engineering team) do with secrets.txt? │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  STEP 1: Collect all applicable policies                    │   │
│   │                                                              │   │
│   │  From org:acme           → (admins, ALL)                    │   │
│   │  From project:alpha      → (engineering, read+write)        │   │
│   │  From folder:sensitive   → (engineering, DENY)              │   │
│   │  From folder:sensitive   → (security-team, read)            │   │
│   │  From file:secrets.txt   → (none)                           │   │
│   │                                                              │   │
│   │  STEP 2: Filter to Alice's principals                       │   │
│   │                                                              │   │
│   │  Alice is in: [engineering]                                 │   │
│   │  Applicable: (engineering, read+write), (engineering, DENY) │   │
│   │                                                              │   │
│   │  STEP 3: Resolve conflicts (DENY wins)                      │   │
│   │                                                              │   │
│   │  Inherited ALLOW from project:alpha                         │   │
│   │  Explicit DENY from folder:sensitive                        │   │
│   │  → DENY wins!                                               │   │
│   │                                                              │   │
│   │  RESULT: Alice CANNOT access secrets.txt                    │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Performance: Materialized Permissions

```
┌─────────────────────────────────────────────────────────────────────┐
│                  MATERIALIZED PERMISSIONS                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   PROBLEM: Computing effective permissions requires traversing      │
│   the entire ancestor chain on EVERY request. Too slow!             │
│                                                                      │
│   SOLUTION: Pre-compute and materialize effective permissions       │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  materialized_permissions table                              │   │
│   │  ═══════════════════════════════════════════════════════    │   │
│   │  resource_id     │ principal  │ permissions  │ source       │   │
│   │  ─────────────────┼────────────┼──────────────┼──────────    │   │
│   │  file:secrets.txt│ user:bob   │ read,write   │ inherited    │   │
│   │  file:secrets.txt│ group:eng  │ DENIED       │ direct       │   │
│   │  folder:docs     │ group:eng  │ read,write   │ inherited    │   │
│   │  project:alpha   │ group:eng  │ read,write   │ direct       │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   QUERY: O(1) lookup instead of O(depth) traversal!                 │
│                                                                      │
│   TRADE-OFF:                                                         │
│   • More storage (materialized data)                                │
│   • Slower writes (must update materializations)                    │
│   • Much faster reads (direct lookup)                               │
│                                                                      │
│   WHEN TO UPDATE:                                                    │
│   • Permission added/removed → Update resource + all descendants    │
│   • Resource moved → Update resource + all descendants              │
│   • Principal added to group → Update all affected resources        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Handling Resource Operations

```
┌─────────────────────────────────────────────────────────────────────┐
│                  RESOURCE OPERATIONS                                 │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   CREATE RESOURCE:                                                   │
│   ─────────────────                                                  │
│   1. Create resource with parent reference                          │
│   2. Inherit permissions from parent                                │
│   3. Materialize effective permissions                              │
│                                                                      │
│   MOVE RESOURCE:                                                     │
│   ───────────────                                                    │
│   1. Update parent reference                                        │
│   2. Recompute permissions from new parent                          │
│   3. Update all descendants' materialized permissions               │
│   ⚠️ Can be expensive for large subtrees!                           │
│                                                                      │
│   DELETE RESOURCE:                                                   │
│   ────────────────                                                   │
│   1. Soft delete (mark as deleted, don't remove)                    │
│   2. Revoke all permissions                                         │
│   3. Keep audit trail                                               │
│   4. Hard delete after retention period                             │
│                                                                      │
│   CHANGE PERMISSIONS:                                                │
│   ───────────────────                                                │
│   1. Update direct permission                                       │
│   2. Propagate to all descendants                                   │
│   3. Invalidate caches                                              │
│   ⚠️ DENY changes must propagate IMMEDIATELY                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Data Model

```
┌─────────────────────────────────────────────────────────────────────┐
│                     DATA MODEL                                       │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   resources                                                          │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  id          │ parent_id   │ type    │ path                 │   │
│   │  ────────────┼─────────────┼─────────┼──────────────────    │   │
│   │  res_001     │ null        │ org     │ /                    │   │
│   │  res_002     │ res_001     │ project │ /alpha               │   │
│   │  res_003     │ res_002     │ folder  │ /alpha/src           │   │
│   │  res_004     │ res_003     │ file    │ /alpha/src/main.py   │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   resource_permissions (direct)                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  resource_id │ principal   │ permission │ effect            │   │
│   │  ────────────┼─────────────┼────────────┼────────────────   │   │
│   │  res_002     │ group:eng   │ read       │ ALLOW             │   │
│   │  res_002     │ group:eng   │ write      │ ALLOW             │   │
│   │  res_003     │ user:alice  │ delete     │ DENY              │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   resource_ancestors (for fast ancestry queries)                    │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  resource_id │ ancestor_id │ depth                          │   │
│   │  ────────────┼─────────────┼────────                        │   │
│   │  res_004     │ res_004     │ 0  (self)                      │   │
│   │  res_004     │ res_003     │ 1  (parent)                    │   │
│   │  res_004     │ res_002     │ 2  (grandparent)               │   │
│   │  res_004     │ res_001     │ 3  (root)                      │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
│   This closure table enables O(1) ancestor queries!                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Key Takeaways

```
┌─────────────────────────────────────────────────────────────────────┐
│               RESOURCE HIERARCHY SUMMARY                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. HIERARCHY enables scalable permission management               │
│      One rule at parent → applies to millions of children           │
│                                                                      │
│   2. INHERITANCE flows downward by default                          │
│      Child inherits all parent permissions                          │
│                                                                      │
│   3. DENY always wins                                                │
│      Explicit deny at any level blocks access                       │
│                                                                      │
│   4. MATERIALIZE for performance                                    │
│      Pre-compute effective permissions, update on change            │
│                                                                      │
│   5. CLOSURE TABLE for fast queries                                  │
│      Store all ancestors for O(1) ancestry lookups                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## ➡️ What's Next?

**Now we have all the pieces!**

Let's put everything together into a complete, scalable architecture:

→ **[HLD-05: Final Architecture](./05-final-architecture.md)**












