# Requirements Recap & Core Entities

## 📋 Functional Requirements (Quick Recap)

| ID | Requirement | Description |
|----|-------------|-------------|
| **FR-1** | Identity Management | CRUD operations for Users, Groups, Service Accounts, Roles |
| **FR-2** | Permission & Policy Management | Define RBAC, ABAC, and ReBAC policies |
| **FR-3** | Authorization Decision | Real-time access control evaluation (ALLOW/DENY) |
| **FR-4** | Resource Hierarchy | Hierarchical resources with permission inheritance |
| **FR-5** | Audit & Compliance | Complete audit trail of all decisions and changes |

---

## ⚡ Non-Functional Requirements (Quick Recap)

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Latency** | < 1ms p99 | Every API call needs auth; slow auth = slow everything |
| **Throughput** | 1M decisions/sec | Enterprise scale, every microservice calls IAM |
| **Availability** | 99.99% | IAM down = entire system down |
| **Consistency** | Immediate revocation | Security critical - deny must be instant |
| **Scale** | 100M+ resources | Enterprise resource counts |

---

## 🏗️ Core Entities

This section defines all the entities in our IAM system and their relationships.

### Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           IAM ENTITY RELATIONSHIP DIAGRAM                            │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                      │
│     ┌──────────────┐         ┌──────────────┐         ┌──────────────┐              │
│     │    TENANT    │─────────│  NAMESPACE   │─────────│   RESOURCE   │              │
│     │              │   1:N   │              │   1:N   │   TYPE       │              │
│     └──────────────┘         └──────────────┘         └──────────────┘              │
│            │                                                 │                       │
│            │ 1:N                                            │ 1:N                   │
│            ▼                                                ▼                       │
│     ┌──────────────┐         ┌──────────────┐        ┌──────────────┐               │
│     │    USER      │◄────────│   GROUP      │        │   RESOURCE   │               │
│     │              │   N:M   │              │        │              │               │
│     └──────────────┘         └──────────────┘        └──────────────┘               │
│            │                        │                       │                        │
│            │ N:M                    │ N:M                   │ 1:N                    │
│            ▼                        ▼                       ▼                        │
│     ┌──────────────┐         ┌──────────────┐        ┌──────────────┐               │
│     │    ROLE      │◄────────│  ROLE        │        │  RESOURCE    │               │
│     │              │         │  ASSIGNMENT  │        │  HIERARCHY   │               │
│     └──────────────┘         └──────────────┘        └──────────────┘               │
│            │                                                │                        │
│            │ 1:N                                           │                        │
│            ▼                                               ▼                        │
│     ┌──────────────┐         ┌──────────────┐        ┌──────────────┐               │
│     │  PERMISSION  │◄────────│   POLICY     │────────│  RELATION    │               │
│     │              │   N:M   │              │        │   TUPLE      │               │
│     └──────────────┘         └──────────────┘        └──────────────┘               │
│                                     │                                                │
│                                     │ 1:N                                           │
│                                     ▼                                               │
│                              ┌──────────────┐                                       │
│                              │  CONDITION   │                                       │
│                              │  (ABAC)      │                                       │
│                              └──────────────┘                                       │
│                                                                                      │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 📦 Entity Definitions

### 1. Tenant

Multi-tenancy support for SaaS deployments.

```
┌─────────────────────────────────────────────────────────────┐
│                         TENANT                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  tenant_id      : UUID (PK)                                 │
│  name           : string                                    │
│  status         : enum (ACTIVE, SUSPENDED, DELETED)         │
│  tier           : enum (FREE, PRO, ENTERPRISE)              │
│  settings       : JSON                                      │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│                                                              │
│  EXAMPLE:                                                   │
│  {                                                          │
│    "tenant_id": "tenant_acme_corp",                         │
│    "name": "Acme Corporation",                              │
│    "status": "ACTIVE",                                      │
│    "tier": "ENTERPRISE",                                    │
│    "settings": {                                            │
│      "max_users": 10000,                                    │
│      "sso_enabled": true,                                   │
│      "audit_retention_days": 365                            │
│    }                                                        │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 2. User (Principal)

The human identity that accesses resources.

```
┌─────────────────────────────────────────────────────────────┐
│                          USER                                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  user_id        : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  email          : string (unique per tenant)                │
│  display_name   : string                                    │
│  status         : enum (ACTIVE, INACTIVE, SUSPENDED)        │
│  type           : enum (HUMAN, SERVICE_ACCOUNT)             │
│  attributes     : JSON (for ABAC)                           │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│  last_login_at  : timestamp                                 │
│                                                              │
│  EXAMPLE:                                                   │
│  {                                                          │
│    "user_id": "user_alice_123",                             │
│    "tenant_id": "tenant_acme_corp",                         │
│    "email": "alice@acme.com",                               │
│    "display_name": "Alice Smith",                           │
│    "status": "ACTIVE",                                      │
│    "type": "HUMAN",                                         │
│    "attributes": {                                          │
│      "department": "engineering",                           │
│      "location": "NYC",                                     │
│      "clearance_level": 3,                                  │
│      "cost_center": "CC-1001"                               │
│    }                                                        │
│  }                                                          │
│                                                              │
│  NOTE: Attributes are key for ABAC policy evaluation        │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 3. Group

Collection of users for easier permission management.

```
┌─────────────────────────────────────────────────────────────┐
│                         GROUP                                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  group_id       : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  name           : string (unique per tenant)                │
│  description    : string                                    │
│  type           : enum (STATIC, DYNAMIC)                    │
│  parent_group_id: UUID (FK → Group, nullable) -- for nesting│
│  attributes     : JSON                                      │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│                                                              │
│  EXAMPLE (Static Group):                                    │
│  {                                                          │
│    "group_id": "group_engineering",                         │
│    "tenant_id": "tenant_acme_corp",                         │
│    "name": "Engineering Team",                              │
│    "description": "All engineering staff",                  │
│    "type": "STATIC",                                        │
│    "parent_group_id": null                                  │
│  }                                                          │
│                                                              │
│  EXAMPLE (Dynamic Group - membership by attribute):         │
│  {                                                          │
│    "group_id": "group_nyc_employees",                       │
│    "tenant_id": "tenant_acme_corp",                         │
│    "name": "NYC Employees",                                 │
│    "type": "DYNAMIC",                                       │
│    "attributes": {                                          │
│      "membership_rule": "user.location == 'NYC'"            │
│    }                                                        │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 4. Group Membership

Many-to-many relationship between Users and Groups.

```
┌─────────────────────────────────────────────────────────────┐
│                    GROUP_MEMBERSHIP                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  user_id        : UUID (FK → User)                          │
│  group_id       : UUID (FK → Group)                         │
│  added_by       : UUID (FK → User)                          │
│  added_at       : timestamp                                 │
│  expires_at     : timestamp (nullable) -- for time-bound    │
│                                                              │
│  PRIMARY KEY: (user_id, group_id)                           │
│                                                              │
│  EXAMPLE:                                                   │
│  {                                                          │
│    "user_id": "user_alice_123",                             │
│    "group_id": "group_engineering",                         │
│    "added_by": "user_admin_001",                            │
│    "added_at": "2024-01-15T10:00:00Z",                      │
│    "expires_at": null                                       │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 5. Role

A named collection of permissions (RBAC foundation).

```
┌─────────────────────────────────────────────────────────────┐
│                          ROLE                                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  role_id        : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  name           : string (unique per tenant)                │
│  description    : string                                    │
│  type           : enum (SYSTEM, CUSTOM)                     │
│  parent_role_id : UUID (FK → Role, nullable) -- inheritance │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│                                                              │
│  EXAMPLE (System Role):                                     │
│  {                                                          │
│    "role_id": "role_admin",                                 │
│    "tenant_id": "tenant_acme_corp",                         │
│    "name": "Administrator",                                 │
│    "description": "Full access to all resources",           │
│    "type": "SYSTEM",                                        │
│    "parent_role_id": null                                   │
│  }                                                          │
│                                                              │
│  EXAMPLE (Custom Role with Inheritance):                    │
│  {                                                          │
│    "role_id": "role_senior_dev",                            │
│    "tenant_id": "tenant_acme_corp",                         │
│    "name": "Senior Developer",                              │
│    "description": "Developer with deployment access",       │
│    "type": "CUSTOM",                                        │
│    "parent_role_id": "role_developer" -- inherits from dev  │
│  }                                                          │
│                                                              │
│  ROLE HIERARCHY EXAMPLE:                                    │
│  ┌───────────────────────────────────────────┐              │
│  │                                           │              │
│  │          Admin                            │              │
│  │            │                              │              │
│  │     ┌──────┴──────┐                       │              │
│  │     ▼             ▼                       │              │
│  │  Manager      Developer                   │              │
│  │                   │                       │              │
│  │            ┌──────┴──────┐                │              │
│  │            ▼             ▼                │              │
│  │     Senior Dev      Junior Dev            │              │
│  │                                           │              │
│  └───────────────────────────────────────────┘              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 6. Permission

Atomic access right on a resource type.

```
┌─────────────────────────────────────────────────────────────┐
│                       PERMISSION                             │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  permission_id  : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  resource_type  : string                                    │
│  action         : string                                    │
│  description    : string                                    │
│                                                              │
│  UNIQUE: (tenant_id, resource_type, action)                 │
│                                                              │
│  NAMING CONVENTION: {resource_type}:{action}                │
│                                                              │
│  EXAMPLES:                                                  │
│  ┌─────────────────────────────────────────────────────┐    │
│  │  Permission ID      Resource Type    Action         │    │
│  ├─────────────────────────────────────────────────────┤    │
│  │  perm_doc_read      document         read           │    │
│  │  perm_doc_write     document         write          │    │
│  │  perm_doc_delete    document         delete         │    │
│  │  perm_doc_share     document         share          │    │
│  │  perm_folder_create folder           create         │    │
│  │  perm_user_invite   user             invite         │    │
│  │  perm_role_assign   role             assign         │    │
│  │  perm_billing_view  billing          view           │    │
│  │  perm_*_*           *                *  (wildcard)  │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                              │
│  WILDCARD SUPPORT:                                          │
│  • "document:*" = all actions on document                   │
│  • "*:read" = read action on all resource types             │
│  • "*:*" = all actions on all resources (admin)             │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 7. Role Permission (Role → Permission mapping)

```
┌─────────────────────────────────────────────────────────────┐
│                    ROLE_PERMISSION                           │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  role_id        : UUID (FK → Role)                          │
│  permission_id  : UUID (FK → Permission)                    │
│  created_at     : timestamp                                 │
│                                                              │
│  PRIMARY KEY: (role_id, permission_id)                      │
│                                                              │
│  EXAMPLE (Editor Role):                                     │
│  ┌────────────────────────────────────────────────────┐     │
│  │  Role: Editor                                       │     │
│  │  Permissions:                                       │     │
│  │    ├── document:read                               │     │
│  │    ├── document:write                              │     │
│  │    ├── document:comment                            │     │
│  │    ├── folder:read                                 │     │
│  │    └── folder:create                               │     │
│  └────────────────────────────────────────────────────┘     │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 8. Role Assignment

Assigns roles to users/groups, optionally scoped to resources.

```
┌─────────────────────────────────────────────────────────────┐
│                    ROLE_ASSIGNMENT                           │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  assignment_id  : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  principal_type : enum (USER, GROUP, SERVICE_ACCOUNT)       │
│  principal_id   : UUID (FK → User/Group)                    │
│  role_id        : UUID (FK → Role)                          │
│  resource_type  : string (nullable) -- scope to type        │
│  resource_id    : string (nullable) -- scope to instance    │
│  condition      : JSON (nullable)   -- for ABAC conditions  │
│  created_by     : UUID (FK → User)                          │
│  created_at     : timestamp                                 │
│  expires_at     : timestamp (nullable) -- time-bound access │
│                                                              │
│  EXAMPLE (Global Role):                                     │
│  {                                                          │
│    "assignment_id": "assign_001",                           │
│    "principal_type": "USER",                                │
│    "principal_id": "user_alice_123",                        │
│    "role_id": "role_developer",                             │
│    "resource_type": null,     -- applies everywhere         │
│    "resource_id": null,                                     │
│    "condition": null                                        │
│  }                                                          │
│                                                              │
│  EXAMPLE (Scoped Role - Alice is Admin of Project X):       │
│  {                                                          │
│    "assignment_id": "assign_002",                           │
│    "principal_type": "USER",                                │
│    "principal_id": "user_alice_123",                        │
│    "role_id": "role_admin",                                 │
│    "resource_type": "project",                              │
│    "resource_id": "project_x",  -- only for project X       │
│    "condition": null                                        │
│  }                                                          │
│                                                              │
│  EXAMPLE (Conditional Role - Editor during business hours): │
│  {                                                          │
│    "assignment_id": "assign_003",                           │
│    "principal_type": "GROUP",                               │
│    "principal_id": "group_contractors",                     │
│    "role_id": "role_editor",                                │
│    "resource_type": null,                                   │
│    "resource_id": null,                                     │
│    "condition": {                                           │
│      "time_range": {                                        │
│        "start": "09:00",                                    │
│        "end": "18:00",                                      │
│        "timezone": "America/New_York"                       │
│      }                                                      │
│    }                                                        │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 9. Resource

The object being accessed (documents, folders, projects, etc.)

```
┌─────────────────────────────────────────────────────────────┐
│                        RESOURCE                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  resource_id    : string (PK) -- e.g., "doc:project-x/readme"│
│  tenant_id      : UUID (FK → Tenant)                        │
│  resource_type  : string                                    │
│  parent_id      : string (FK → Resource, nullable)          │
│  owner_id       : UUID (FK → User)                          │
│  attributes     : JSON (for ABAC)                           │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│                                                              │
│  RESOURCE ID FORMAT: {type}:{path}                          │
│                                                              │
│  EXAMPLE (File in nested hierarchy):                        │
│  {                                                          │
│    "resource_id": "document:engineering/designs/arch.md",   │
│    "tenant_id": "tenant_acme_corp",                         │
│    "resource_type": "document",                             │
│    "parent_id": "folder:engineering/designs",               │
│    "owner_id": "user_alice_123",                            │
│    "attributes": {                                          │
│      "classification": "confidential",                      │
│      "department": "engineering",                           │
│      "created_year": 2024                                   │
│    }                                                        │
│  }                                                          │
│                                                              │
│  HIERARCHY EXAMPLE:                                         │
│  ┌───────────────────────────────────────────────────────┐  │
│  │                                                        │  │
│  │   org:acme-corp                                       │  │
│  │       │                                               │  │
│  │       ├── project:engineering                         │  │
│  │       │       │                                       │  │
│  │       │       ├── folder:designs                      │  │
│  │       │       │       │                               │  │
│  │       │       │       ├── document:arch.md            │  │
│  │       │       │       └── document:spec.md            │  │
│  │       │       │                                       │  │
│  │       │       └── folder:code                         │  │
│  │       │               │                               │  │
│  │       │               └── file:main.py                │  │
│  │       │                                               │  │
│  │       └── project:marketing                           │  │
│  │               │                                       │  │
│  │               └── folder:campaigns                    │  │
│  │                                                        │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 10. Relation Tuple (ReBAC - Zanzibar Style)

Represents relationships between users and resources for fine-grained sharing.

```
┌─────────────────────────────────────────────────────────────┐
│                     RELATION_TUPLE                           │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  tuple_id       : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  resource_type  : string                                    │
│  resource_id    : string                                    │
│  relation       : string                                    │
│  subject_type   : string                                    │
│  subject_id     : string                                    │
│  subject_relation: string (nullable) -- for usersets        │
│  created_at     : timestamp                                 │
│                                                              │
│  FORMAT: resource_type:resource_id#relation@subject         │
│                                                              │
│  EXAMPLE (Direct User Relationship):                        │
│  "Alice is the owner of document:readme.md"                 │
│  {                                                          │
│    "resource_type": "document",                             │
│    "resource_id": "readme.md",                              │
│    "relation": "owner",                                     │
│    "subject_type": "user",                                  │
│    "subject_id": "alice",                                   │
│    "subject_relation": null                                 │
│  }                                                          │
│  Tuple notation: document:readme.md#owner@user:alice        │
│                                                              │
│  EXAMPLE (Direct Viewer):                                   │
│  "Bob can view document:readme.md"                          │
│  {                                                          │
│    "resource_type": "document",                             │
│    "resource_id": "readme.md",                              │
│    "relation": "viewer",                                    │
│    "subject_type": "user",                                  │
│    "subject_id": "bob",                                     │
│    "subject_relation": null                                 │
│  }                                                          │
│  Tuple notation: document:readme.md#viewer@user:bob         │
│                                                              │
│  EXAMPLE (Group Relationship):                              │
│  "Engineering group can edit project:backend"               │
│  {                                                          │
│    "resource_type": "project",                              │
│    "resource_id": "backend",                                │
│    "relation": "editor",                                    │
│    "subject_type": "group",                                 │
│    "subject_id": "engineering",                             │
│    "subject_relation": "member"                             │
│  }                                                          │
│  Tuple notation: project:backend#editor@group:engineering#member│
│                                                              │
│  EXAMPLE (Parent Relationship - Inheritance):               │
│  "document:readme.md is in folder:docs"                     │
│  {                                                          │
│    "resource_type": "document",                             │
│    "resource_id": "readme.md",                              │
│    "relation": "parent",                                    │
│    "subject_type": "folder",                                │
│    "subject_id": "docs",                                    │
│    "subject_relation": null                                 │
│  }                                                          │
│  Tuple notation: document:readme.md#parent@folder:docs      │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 11. Policy (ABAC)

Complex access rules with conditions.

```
┌─────────────────────────────────────────────────────────────┐
│                         POLICY                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  policy_id      : UUID (PK)                                 │
│  tenant_id      : UUID (FK → Tenant)                        │
│  name           : string                                    │
│  description    : string                                    │
│  effect         : enum (ALLOW, DENY)                        │
│  priority       : int (higher = evaluated first)            │
│  principal_spec : JSON                                      │
│  action_spec    : JSON                                      │
│  resource_spec  : JSON                                      │
│  conditions     : JSON                                      │
│  status         : enum (ACTIVE, INACTIVE)                   │
│  created_at     : timestamp                                 │
│  updated_at     : timestamp                                 │
│                                                              │
│  EXAMPLE (ABAC Policy - Department-based access):           │
│  {                                                          │
│    "policy_id": "policy_dept_access",                       │
│    "name": "Department Document Access",                    │
│    "effect": "ALLOW",                                       │
│    "priority": 100,                                         │
│    "principal_spec": {                                      │
│      "type": "user",                                        │
│      "attributes": {                                        │
│        "status": "ACTIVE"                                   │
│      }                                                      │
│    },                                                       │
│    "action_spec": {                                         │
│      "actions": ["read", "write"]                           │
│    },                                                       │
│    "resource_spec": {                                       │
│      "type": "document"                                     │
│    },                                                       │
│    "conditions": [                                          │
│      {                                                      │
│        "attribute": "subject.department",                   │
│        "operator": "equals",                                │
│        "value": {"ref": "resource.department"}              │
│      },                                                     │
│      {                                                      │
│        "attribute": "subject.clearance_level",              │
│        "operator": "gte",                                   │
│        "value": {"ref": "resource.classification_level"}    │
│      }                                                      │
│    ]                                                        │
│  }                                                          │
│                                                              │
│  EXAMPLE (Deny Policy - Block external access):             │
│  {                                                          │
│    "policy_id": "policy_block_external",                    │
│    "name": "Block External IP Access",                      │
│    "effect": "DENY",                                        │
│    "priority": 1000,  -- high priority, checked first       │
│    "principal_spec": {                                      │
│      "type": "*"  -- all principals                         │
│    },                                                       │
│    "action_spec": {                                         │
│      "actions": ["*"]                                       │
│    },                                                       │
│    "resource_spec": {                                       │
│      "type": "secret",                                      │
│      "attributes": {                                        │
│        "sensitivity": "critical"                            │
│      }                                                      │
│    },                                                       │
│    "conditions": [                                          │
│      {                                                      │
│        "attribute": "context.ip_address",                   │
│        "operator": "not_in_cidr",                           │
│        "value": "10.0.0.0/8"                                │
│      }                                                      │
│    ]                                                        │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

### 12. Audit Log

Immutable record of all access decisions and changes.

```
┌─────────────────────────────────────────────────────────────┐
│                       AUDIT_LOG                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  log_id         : UUID (PK)                                 │
│  tenant_id      : UUID                                      │
│  timestamp      : timestamp                                 │
│  event_type     : enum (ACCESS_DECISION, POLICY_CHANGE,     │
│                         ROLE_CHANGE, USER_CHANGE, ...)      │
│  principal_id   : string                                    │
│  action         : string                                    │
│  resource_id    : string                                    │
│  decision       : enum (ALLOW, DENY)                        │
│  decision_reason: string                                    │
│  policies_evaluated: JSON (array of policy IDs)             │
│  context        : JSON (IP, user agent, etc.)               │
│  request_id     : string                                    │
│                                                              │
│  STORAGE: Append-only, immutable                            │
│  RETENTION: Configurable per tenant (30-365 days)           │
│  INDEXING: By tenant_id, timestamp, principal_id, resource  │
│                                                              │
│  EXAMPLE:                                                   │
│  {                                                          │
│    "log_id": "log_abc123",                                  │
│    "tenant_id": "tenant_acme_corp",                         │
│    "timestamp": "2024-01-15T10:30:00Z",                     │
│    "event_type": "ACCESS_DECISION",                         │
│    "principal_id": "user:alice",                            │
│    "action": "document:write",                              │
│    "resource_id": "document:project-x/readme.md",           │
│    "decision": "ALLOW",                                     │
│    "decision_reason": "Role 'editor' grants write access",  │
│    "policies_evaluated": ["policy_123", "policy_456"],      │
│    "context": {                                             │
│      "ip_address": "10.0.0.50",                            │
│      "user_agent": "Mozilla/5.0...",                       │
│      "mfa_verified": true                                   │
│    }                                                        │
│  }                                                          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔗 Entity Relationships Summary

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RELATIONSHIP SUMMARY                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. TENANT → USERS/GROUPS/ROLES/RESOURCES (1:N)                             │
│     └── All entities belong to a tenant for isolation                       │
│                                                                              │
│  2. USER ↔ GROUP (N:M via GROUP_MEMBERSHIP)                                 │
│     └── Users can belong to multiple groups                                 │
│     └── Groups can have multiple users                                      │
│     └── Groups can nest (parent_group_id)                                   │
│                                                                              │
│  3. ROLE → PERMISSIONS (1:N via ROLE_PERMISSION)                            │
│     └── A role bundles multiple permissions                                 │
│     └── Roles can inherit from parent roles                                 │
│                                                                              │
│  4. USER/GROUP → ROLE (N:M via ROLE_ASSIGNMENT)                             │
│     └── Users/Groups can have multiple roles                                │
│     └── Roles can be scoped to specific resources                           │
│                                                                              │
│  5. RESOURCE → RESOURCE (1:N via parent_id)                                 │
│     └── Resources form a hierarchy (org → project → folder → file)         │
│     └── Permissions can inherit down the hierarchy                          │
│                                                                              │
│  6. USER/GROUP ↔ RESOURCE (N:M via RELATION_TUPLE)                          │
│     └── ReBAC: Direct relationships (owner, editor, viewer)                 │
│     └── Enables Google-Docs style sharing                                   │
│                                                                              │
│  7. POLICY → (PRINCIPAL_SPEC, ACTION_SPEC, RESOURCE_SPEC, CONDITIONS)       │
│     └── ABAC: Complex attribute-based rules                                 │
│     └── Evaluated at runtime against context                                │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## ⏭️ What's Next?

Now that we understand the core entities, let's design:
1. **[02-api-design.md](./02-api-design.md)** - RESTful APIs for these entities
2. **[03-basic-hld.md](./03-basic-hld.md)** - Initial High-Level Design diagram












