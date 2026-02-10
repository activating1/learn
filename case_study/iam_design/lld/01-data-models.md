# LLD-01: Data Models

---

## 📍 Overview

This document defines all entities, their fields, and relationships for the IAM system.

```
┌─────────────────────────────────────────────────────────────────────┐
│                     ENTITY CATEGORIES                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   1. IDENTITY ENTITIES                                              │
│      └── User, Group, ServiceAccount, FederatedIdentity            │
│                                                                      │
│   2. ACCESS CONTROL ENTITIES                                        │
│      └── Role, Permission, Policy, RoleBinding                      │
│                                                                      │
│   3. RELATIONSHIP ENTITIES (ReBAC)                                  │
│      └── RelationshipTuple, RelationshipSchema                      │
│                                                                      │
│   4. RESOURCE ENTITIES                                              │
│      └── Resource, ResourceType, ResourceAncestor                   │
│                                                                      │
│   5. AUDIT ENTITIES                                                  │
│      └── AuditLog, PolicyChangeLog, AccessDecisionLog              │
│                                                                      │
│   6. CACHE/DERIVED ENTITIES                                         │
│      └── EffectivePermission, DenyListEntry, DecisionCache         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 1️⃣ IDENTITY ENTITIES

### User

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                           USER                                       │
├─────────────────────────────────────────────────────────────────────┤
│  Represents a human identity in the system                          │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE users (
    -- Primary Key
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(255) UNIQUE,          -- e.g., "user:alice@acme.com"
    email               VARCHAR(255) UNIQUE NOT NULL,
    username            VARCHAR(100) UNIQUE,
    display_name        VARCHAR(255),
    
    -- Status
    status              VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                        -- PENDING, ACTIVE, SUSPENDED, DELETED
    status_reason       TEXT,                         -- Reason for suspension/deletion
    
    -- Authentication
    password_hash       VARCHAR(255),                 -- bcrypt hash
    password_changed_at TIMESTAMP WITH TIME ZONE,
    mfa_enabled         BOOLEAN DEFAULT FALSE,
    mfa_methods         JSONB DEFAULT '[]',           -- ["totp", "webauthn", "sms"]
    
    -- ABAC Attributes (extensible)
    attributes          JSONB DEFAULT '{}',
    /*
      {
        "department": "engineering",
        "location": "nyc",
        "clearance_level": 3,
        "employee_type": "full-time",
        "cost_center": "CC-1234",
        "manager_id": "user:bob@acme.com",
        "hire_date": "2023-01-15",
        "title": "Senior Engineer"
      }
    */
    
    -- Federation (if externally managed)
    identity_provider_id UUID REFERENCES identity_providers(id),
    federated_subject    VARCHAR(255),                -- Subject from IdP
    
    -- Tenant (for multi-tenancy)
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login_at       TIMESTAMP WITH TIME ZONE,
    deleted_at          TIMESTAMP WITH TIME ZONE      -- Soft delete
);

-- Indexes
CREATE INDEX idx_users_tenant ON users(tenant_id);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_status ON users(status);
CREATE INDEX idx_users_department ON users((attributes->>'department'));
CREATE INDEX idx_users_identity_provider ON users(identity_provider_id);
```

### Group

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                           GROUP                                      │
├─────────────────────────────────────────────────────────────────────┤
│  Collection of users for bulk permission management                 │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE groups (
    -- Primary Key
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(255) UNIQUE,          -- e.g., "group:engineering"
    name                VARCHAR(100) NOT NULL,
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Hierarchy
    parent_group_id     UUID REFERENCES groups(id),   -- For nested groups
    
    -- Type
    group_type          VARCHAR(50) DEFAULT 'STANDARD',
                        -- STANDARD, DYNAMIC, SYSTEM
    
    -- Dynamic Group (auto-membership based on attributes)
    membership_rule     JSONB,                        -- For DYNAMIC groups
    /*
      {
        "condition": "user.department == 'engineering' AND user.location == 'nyc'"
      }
    */
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(tenant_id, name)
);

-- Group Membership (many-to-many)
CREATE TABLE group_memberships (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id            UUID NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    
    -- Member can be user or another group
    member_type         VARCHAR(20) NOT NULL,         -- USER, GROUP, SERVICE_ACCOUNT
    member_id           UUID NOT NULL,
    
    -- Membership metadata
    membership_type     VARCHAR(20) DEFAULT 'DIRECT', -- DIRECT, INHERITED, DYNAMIC
    expires_at          TIMESTAMP WITH TIME ZONE,     -- Time-bound membership
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    
    UNIQUE(group_id, member_type, member_id)
);

-- Transitive Group Membership (pre-computed for performance)
CREATE TABLE group_memberships_transitive (
    user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    group_id            UUID NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    path                UUID[],                       -- Path from user to group
    depth               INTEGER,                      -- Distance in hierarchy
    
    PRIMARY KEY (user_id, group_id)
);

CREATE INDEX idx_group_memberships_member ON group_memberships(member_type, member_id);
CREATE INDEX idx_group_memberships_trans_user ON group_memberships_transitive(user_id);
```

### ServiceAccount

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                       SERVICE ACCOUNT                                │
├─────────────────────────────────────────────────────────────────────┤
│  Machine identity for applications and automated systems           │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE service_accounts (
    -- Primary Key
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(255) UNIQUE,          -- e.g., "sa:payment-service"
    name                VARCHAR(100) NOT NULL,
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Status
    status              VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                        -- ACTIVE, DISABLED, DELETED
    
    -- Ownership
    owner_user_id       UUID REFERENCES users(id),    -- Human owner
    owner_group_id      UUID REFERENCES groups(id),   -- Or group owner
    
    -- Security Constraints
    allowed_ips         CIDR[],                       -- IP allowlist
    allowed_actions     TEXT[],                       -- Scope of actions
    resource_scope      TEXT[],                       -- Resource patterns
    
    -- Attributes (for ABAC)
    attributes          JSONB DEFAULT '{}',
    /*
      {
        "service_type": "backend",
        "environment": "production",
        "team": "payments"
      }
    */
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_used_at        TIMESTAMP WITH TIME ZONE,
    
    UNIQUE(tenant_id, name)
);

-- API Keys for Service Accounts
CREATE TABLE api_keys (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_account_id  UUID NOT NULL REFERENCES service_accounts(id) ON DELETE CASCADE,
    
    -- Key data
    key_prefix          VARCHAR(10) NOT NULL,         -- First chars for identification
    key_hash            VARCHAR(255) NOT NULL,        -- SHA-256 of full key
    
    -- Metadata
    name                VARCHAR(100),
    description         TEXT,
    
    -- Lifecycle
    status              VARCHAR(20) DEFAULT 'ACTIVE', -- ACTIVE, REVOKED
    expires_at          TIMESTAMP WITH TIME ZONE,
    last_used_at        TIMESTAMP WITH TIME ZONE,
    last_used_ip        INET,
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    revoked_at          TIMESTAMP WITH TIME ZONE,
    revoked_by          UUID REFERENCES users(id)
);

CREATE INDEX idx_api_keys_prefix ON api_keys(key_prefix);
CREATE INDEX idx_api_keys_service_account ON api_keys(service_account_id);
```

### IdentityProvider (Federation)

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                    IDENTITY PROVIDER                                 │
├─────────────────────────────────────────────────────────────────────┤
│  External identity provider configuration (SAML/OIDC)              │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE identity_providers (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    name                VARCHAR(100) NOT NULL,
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Type
    provider_type       VARCHAR(20) NOT NULL,         -- SAML, OIDC
    
    -- Status
    status              VARCHAR(20) DEFAULT 'ACTIVE', -- ACTIVE, DISABLED
    
    -- SAML Configuration
    saml_metadata_url   TEXT,
    saml_metadata_xml   TEXT,
    saml_entity_id      VARCHAR(500),
    saml_sso_url        VARCHAR(500),
    saml_certificate    TEXT,                         -- X.509 cert
    
    -- OIDC Configuration
    oidc_issuer         VARCHAR(500),
    oidc_client_id      VARCHAR(255),
    oidc_client_secret  VARCHAR(500),                 -- Encrypted
    oidc_scopes         TEXT[] DEFAULT ARRAY['openid', 'email', 'profile'],
    
    -- Attribute Mapping
    attribute_mapping   JSONB,
    /*
      {
        "email": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/email",
        "firstName": "givenName",
        "lastName": "surname",
        "department": "custom:department",
        "groups": "memberOf"
      }
    */
    
    -- Group Mapping
    group_mapping       JSONB,
    /*
      {
        "IdP-Admins": "group:admins",
        "IdP-Engineering": "group:engineering"
      }
    */
    
    -- Provisioning Settings
    jit_provisioning    BOOLEAN DEFAULT TRUE,         -- Create user on first login
    auto_update_attrs   BOOLEAN DEFAULT TRUE,         -- Update attrs on each login
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(tenant_id, name)
);
```

---

## 2️⃣ ACCESS CONTROL ENTITIES

### Role

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                            ROLE                                      │
├─────────────────────────────────────────────────────────────────────┤
│  Named collection of permissions                                    │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE roles (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(255) UNIQUE,          -- e.g., "role:editor"
    name                VARCHAR(100) NOT NULL,
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Type
    role_type           VARCHAR(20) DEFAULT 'CUSTOM',
                        -- SYSTEM (built-in), CUSTOM, TEMPLATE
    
    -- Hierarchy
    parent_role_id      UUID REFERENCES roles(id),    -- Inherits permissions
    
    -- Scope
    scope_type          VARCHAR(20) DEFAULT 'GLOBAL',
                        -- GLOBAL, ORGANIZATION, PROJECT, RESOURCE
    
    -- Constraints
    max_assignments     INTEGER,                      -- Max users with this role
    requires_approval   BOOLEAN DEFAULT FALSE,
    approval_workflow   VARCHAR(100),
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    is_system_role      BOOLEAN DEFAULT FALSE,        -- Can't be deleted
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(tenant_id, name)
);

-- Role Inheritance (for transitive permissions)
CREATE TABLE role_inheritance (
    child_role_id       UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    parent_role_id      UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    depth               INTEGER,
    
    PRIMARY KEY (child_role_id, parent_role_id)
);
```

### Permission

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                         PERMISSION                                   │
├─────────────────────────────────────────────────────────────────────┤
│  Atomic access right (action on resource type)                     │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE permissions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    name                VARCHAR(100) NOT NULL,        -- e.g., "documents:write"
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Components
    resource_type       VARCHAR(100) NOT NULL,        -- e.g., "documents"
    action              VARCHAR(100) NOT NULL,        -- e.g., "write"
    
    -- Dependencies
    implies             UUID[],                       -- Other permissions this implies
    
    -- Metadata
    is_system           BOOLEAN DEFAULT FALSE,
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(resource_type, action)
);

-- Role Permissions (many-to-many)
CREATE TABLE role_permissions (
    role_id             UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id       UUID NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    
    -- Optional conditions (for ABAC within role)
    conditions          JSONB,
    
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    PRIMARY KEY (role_id, permission_id)
);
```

### Policy (ABAC)

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                           POLICY                                     │
├─────────────────────────────────────────────────────────────────────┤
│  ABAC policy with conditions                                        │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE policies (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(255) UNIQUE,
    name                VARCHAR(100) NOT NULL,
    description         TEXT,
    
    -- Effect
    effect              VARCHAR(10) NOT NULL,         -- ALLOW, DENY
    priority            INTEGER DEFAULT 0,            -- Higher = evaluated first
    
    -- Targets
    principal_conditions JSONB,
    /*
      {
        "type": ["user", "service_account"],
        "attributes": {
          "department": {"$eq": "engineering"},
          "clearance_level": {"$gte": 3}
        },
        "groups": ["engineering"],
        "roles": ["developer"]
      }
    */
    
    actions             TEXT[] NOT NULL,              -- ["documents:read", "documents:write"]
    
    resource_conditions JSONB,
    /*
      {
        "type": ["document", "folder"],
        "attributes": {
          "classification": {"$lte": "$subject.clearance_level"},
          "department": {"$eq": "$subject.department"}
        },
        "path_pattern": "/projects/*/docs/*"
      }
    */
    
    -- Context Conditions
    context_conditions  JSONB,
    /*
      {
        "time": {"$between": ["09:00", "18:00"]},
        "day_of_week": {"$in": ["Mon", "Tue", "Wed", "Thu", "Fri"]},
        "ip_address": {"$in_cidr": ["10.0.0.0/8"]},
        "mfa_verified": {"$eq": true}
      }
    */
    
    -- Compiled version (for performance)
    compiled_condition  BYTEA,                        -- Compiled to bytecode
    condition_hash      VARCHAR(64),                  -- For cache invalidation
    
    -- Scope
    scope_resource_id   UUID REFERENCES resources(id), -- Attached to specific resource
    scope_type          VARCHAR(20) DEFAULT 'GLOBAL',
    
    -- Status
    status              VARCHAR(20) DEFAULT 'ACTIVE', -- ACTIVE, DISABLED, DRAFT
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    version             INTEGER DEFAULT 1,
    
    UNIQUE(tenant_id, name)
);

-- Policy Index (for fast lookup)
CREATE INDEX idx_policies_effect ON policies(effect);
CREATE INDEX idx_policies_actions ON policies USING GIN(actions);
CREATE INDEX idx_policies_status ON policies(status);
CREATE INDEX idx_policies_scope ON policies(scope_resource_id);
```

### RoleBinding

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                       ROLE BINDING                                   │
├─────────────────────────────────────────────────────────────────────┤
│  Assigns a role to a principal at a specific scope                 │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE role_bindings (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Principal (who)
    principal_type      VARCHAR(20) NOT NULL,         -- USER, GROUP, SERVICE_ACCOUNT
    principal_id        UUID NOT NULL,
    
    -- Role (what)
    role_id             UUID NOT NULL REFERENCES roles(id),
    
    -- Scope (where)
    scope_type          VARCHAR(20) NOT NULL,         -- ORGANIZATION, PROJECT, RESOURCE
    scope_resource_id   UUID REFERENCES resources(id),
    
    -- Time bounds
    starts_at           TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at          TIMESTAMP WITH TIME ZONE,
    
    -- Conditions (additional ABAC)
    conditions          JSONB,
    
    -- Approval
    approval_status     VARCHAR(20) DEFAULT 'APPROVED',
                        -- PENDING, APPROVED, REJECTED
    approved_by         UUID REFERENCES users(id),
    approved_at         TIMESTAMP WITH TIME ZONE,
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    
    UNIQUE(principal_type, principal_id, role_id, scope_resource_id)
);

CREATE INDEX idx_role_bindings_principal ON role_bindings(principal_type, principal_id);
CREATE INDEX idx_role_bindings_role ON role_bindings(role_id);
CREATE INDEX idx_role_bindings_scope ON role_bindings(scope_resource_id);
```

---

## 3️⃣ RELATIONSHIP ENTITIES (ReBAC)

### RelationshipTuple

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                    RELATIONSHIP TUPLE                                │
├─────────────────────────────────────────────────────────────────────┤
│  Core ReBAC tuple: (object, relation, subject)                     │
│  Based on Google Zanzibar model                                    │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE relationship_tuples (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Object (resource being accessed)
    object_type         VARCHAR(100) NOT NULL,        -- e.g., "document"
    object_id           VARCHAR(255) NOT NULL,        -- e.g., "doc-123"
    
    -- Relation (type of relationship)
    relation            VARCHAR(100) NOT NULL,        -- e.g., "owner", "editor", "viewer"
    
    -- Subject (who has the relation)
    subject_type        VARCHAR(100) NOT NULL,        -- "user", "group", "service_account"
    subject_id          VARCHAR(255) NOT NULL,        -- e.g., "alice@acme.com"
    subject_relation    VARCHAR(100),                 -- For userset: "member"
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID,
    expires_at          TIMESTAMP WITH TIME ZONE,
    
    -- Tenant
    tenant_id           UUID NOT NULL,
    
    -- Unique constraint
    UNIQUE(tenant_id, object_type, object_id, relation, subject_type, subject_id, subject_relation)
);

-- Optimized indexes for ReBAC queries
CREATE INDEX idx_tuples_object ON relationship_tuples(object_type, object_id);
CREATE INDEX idx_tuples_subject ON relationship_tuples(subject_type, subject_id);
CREATE INDEX idx_tuples_relation ON relationship_tuples(object_type, relation);
CREATE INDEX idx_tuples_lookup ON relationship_tuples(
    object_type, object_id, relation, subject_type, subject_id
);

/*
  EXAMPLE TUPLES:
  ───────────────
  ("document", "doc-123", "owner", "user", "alice@acme.com", NULL)
  ("document", "doc-123", "editor", "user", "bob@acme.com", NULL)
  ("document", "doc-123", "viewer", "group", "engineering", "member")
  ("folder", "folder-1", "parent", "document", "doc-123", NULL)
  
  The last tuple establishes hierarchy: folder-1 is parent of doc-123
*/
```

### RelationshipSchema

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                   RELATIONSHIP SCHEMA                                │
├─────────────────────────────────────────────────────────────────────┤
│  Defines valid relations and computed permissions                   │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE relationship_schemas (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Object type definition
    object_type         VARCHAR(100) NOT NULL,
    
    -- Schema definition (SpiceDB format stored as JSON)
    schema_definition   JSONB NOT NULL,
    /*
      {
        "relations": {
          "owner": {"types": ["user"]},
          "editor": {"types": ["user", "group#member"]},
          "viewer": {"types": ["user", "group#member"]},
          "parent": {"types": ["folder"]}
        },
        "permissions": {
          "view": {"union": ["viewer", "editor", "owner", "parent->view"]},
          "edit": {"union": ["editor", "owner", "parent->edit"]},
          "delete": {"union": ["owner"]}
        }
      }
    */
    
    -- Compiled schema for fast evaluation
    compiled_schema     BYTEA,
    
    -- Version
    version             INTEGER DEFAULT 1,
    
    -- Tenant
    tenant_id           UUID NOT NULL,
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(tenant_id, object_type)
);
```

---

## 4️⃣ RESOURCE ENTITIES

### Resource

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                          RESOURCE                                    │
├─────────────────────────────────────────────────────────────────────┤
│  Any object that can be protected (file, folder, project, etc.)   │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE resources (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    external_id         VARCHAR(500) UNIQUE,          -- e.g., "document:project-x/report.docx"
    name                VARCHAR(255) NOT NULL,
    
    -- Type
    resource_type_id    UUID NOT NULL REFERENCES resource_types(id),
    
    -- Hierarchy
    parent_id           UUID REFERENCES resources(id),
    path                TEXT NOT NULL,                -- e.g., "/org/project-x/docs/report.docx"
    depth               INTEGER NOT NULL DEFAULT 0,
    
    -- Inheritance
    inherit_permissions BOOLEAN DEFAULT TRUE,         -- Inherit from parent
    
    -- Attributes (for ABAC)
    attributes          JSONB DEFAULT '{}',
    /*
      {
        "classification": "confidential",
        "department": "engineering",
        "created_by_dept": "engineering",
        "sensitivity": 3,
        "tags": ["pii", "financial"]
      }
    */
    
    -- Status
    status              VARCHAR(20) DEFAULT 'ACTIVE', -- ACTIVE, ARCHIVED, DELETED
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID REFERENCES users(id),
    updated_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    deleted_at          TIMESTAMP WITH TIME ZONE
);

-- Indexes
CREATE INDEX idx_resources_parent ON resources(parent_id);
CREATE INDEX idx_resources_path ON resources USING GIST (path gist_trgm_ops);
CREATE INDEX idx_resources_type ON resources(resource_type_id);
CREATE INDEX idx_resources_tenant ON resources(tenant_id);
```

### ResourceType

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                       RESOURCE TYPE                                  │
├─────────────────────────────────────────────────────────────────────┤
│  Definition of a resource type and its available actions           │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE resource_types (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Identity
    name                VARCHAR(100) NOT NULL,        -- e.g., "document", "folder"
    display_name        VARCHAR(255),
    description         TEXT,
    
    -- Available Actions
    actions             TEXT[] NOT NULL,              -- ["read", "write", "delete", "share"]
    
    -- Hierarchy rules
    allowed_parents     TEXT[],                       -- Resource types that can be parent
    
    -- Default Attributes Schema
    attribute_schema    JSONB,
    /*
      {
        "classification": {"type": "string", "enum": ["public", "internal", "confidential"]},
        "department": {"type": "string"},
        "sensitivity": {"type": "integer", "min": 1, "max": 5}
      }
    */
    
    -- Tenant
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    UNIQUE(tenant_id, name)
);
```

### ResourceAncestor (Closure Table)

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                    RESOURCE ANCESTOR                                 │
├─────────────────────────────────────────────────────────────────────┤
│  Closure table for O(1) ancestry queries                           │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE resource_ancestors (
    resource_id         UUID NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    ancestor_id         UUID NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    depth               INTEGER NOT NULL,             -- 0 = self, 1 = parent, etc.
    
    PRIMARY KEY (resource_id, ancestor_id)
);

/*
  EXAMPLE:
  For path: /org/project-x/docs/report.docx
  
  resource_id (report.docx) | ancestor_id   | depth
  ─────────────────────────────────────────────────
  report.docx               | report.docx   | 0
  report.docx               | docs          | 1
  report.docx               | project-x     | 2
  report.docx               | org           | 3
  
  Query: "Get all ancestors of report.docx"
  SELECT ancestor_id FROM resource_ancestors 
  WHERE resource_id = 'report.docx' ORDER BY depth;
*/

CREATE INDEX idx_ancestors_resource ON resource_ancestors(resource_id);
CREATE INDEX idx_ancestors_ancestor ON resource_ancestors(ancestor_id);
```

---

## 5️⃣ AUDIT ENTITIES

### AuditLog

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                         AUDIT LOG                                    │
├─────────────────────────────────────────────────────────────────────┤
│  Immutable log of all authorization decisions                      │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE audit_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Decision Reference
    decision_id         VARCHAR(50) UNIQUE NOT NULL,
    
    -- Request
    principal_type      VARCHAR(20) NOT NULL,
    principal_id        VARCHAR(255) NOT NULL,
    action              VARCHAR(100) NOT NULL,
    resource_type       VARCHAR(100),
    resource_id         VARCHAR(500),
    
    -- Decision
    decision            VARCHAR(10) NOT NULL,         -- ALLOW, DENY
    decision_reason     TEXT,
    
    -- Policies that were evaluated
    policies_evaluated  UUID[],
    policy_matched      UUID,                         -- The policy that determined outcome
    
    -- Context
    context             JSONB,
    /*
      {
        "ip_address": "10.0.0.50",
        "user_agent": "Mozilla/5.0...",
        "mfa_verified": true,
        "session_id": "sess-123",
        "request_id": "req-abc"
      }
    */
    
    -- Performance
    latency_ms          DECIMAL(10,3),
    cache_hit           BOOLEAN DEFAULT FALSE,
    
    -- Tenant
    tenant_id           UUID NOT NULL,
    
    -- Timestamp (partitioning key)
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Create partitions (monthly)
CREATE TABLE audit_logs_2024_01 PARTITION OF audit_logs
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
-- ... more partitions

CREATE INDEX idx_audit_principal ON audit_logs(principal_id, created_at);
CREATE INDEX idx_audit_resource ON audit_logs(resource_id, created_at);
CREATE INDEX idx_audit_decision ON audit_logs(decision, created_at);
```

### PolicyChangeLog

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                    POLICY CHANGE LOG                                 │
├─────────────────────────────────────────────────────────────────────┤
│  Audit trail for all policy/permission changes                     │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE policy_change_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- What changed
    entity_type         VARCHAR(50) NOT NULL,         -- POLICY, ROLE, ROLE_BINDING, etc.
    entity_id           UUID NOT NULL,
    
    -- Change type
    action              VARCHAR(20) NOT NULL,         -- CREATE, UPDATE, DELETE
    
    -- Change details
    old_value           JSONB,
    new_value           JSONB,
    changed_fields      TEXT[],
    
    -- Who made the change
    actor_type          VARCHAR(20) NOT NULL,
    actor_id            UUID NOT NULL,
    
    -- Approval (if required)
    approval_ticket     VARCHAR(100),
    approved_by         UUID,
    
    -- Tenant
    tenant_id           UUID NOT NULL,
    
    -- Timestamp
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_policy_change_entity ON policy_change_logs(entity_type, entity_id);
CREATE INDEX idx_policy_change_actor ON policy_change_logs(actor_id);
```

---

## 6️⃣ CACHE/DERIVED ENTITIES

### EffectivePermission (Materialized)

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                  EFFECTIVE PERMISSION                                │
├─────────────────────────────────────────────────────────────────────┤
│  Pre-computed permissions for fast authorization                   │
└─────────────────────────────────────────────────────────────────────┘

CREATE TABLE effective_permissions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Principal
    principal_type      VARCHAR(20) NOT NULL,
    principal_id        UUID NOT NULL,
    
    -- Resource
    resource_id         UUID NOT NULL REFERENCES resources(id),
    
    -- Permissions
    permissions         TEXT[] NOT NULL,              -- ["read", "write"]
    denied_permissions  TEXT[],                       -- Explicit denies
    
    -- Source
    source_type         VARCHAR(20) NOT NULL,         -- DIRECT, INHERITED, ROLE
    source_id           UUID,                         -- Role binding or policy ID
    
    -- Validity
    computed_at         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    expires_at          TIMESTAMP WITH TIME ZONE,
    
    -- Tenant
    tenant_id           UUID NOT NULL
);

CREATE UNIQUE INDEX idx_effective_perm_lookup ON effective_permissions(
    principal_type, principal_id, resource_id
);
```

### DenyListEntry (Redis-backed, schema for reference)

```sql
┌─────────────────────────────────────────────────────────────────────┐
│                     DENY LIST ENTRY                                  │
├─────────────────────────────────────────────────────────────────────┤
│  Fast lookup for immediate revocations (stored in Redis)           │
└─────────────────────────────────────────────────────────────────────┘

-- This is the logical schema; actual storage is Redis
-- Redis Key Pattern: deny:{tenant_id}:{principal_id}:{action}:{resource_pattern}

/*
  Redis Structure:
  
  SET deny:tenant-1:user:alice:*:*
  SET deny:tenant-1:*:documents:write:doc-secret-*
  SET deny:tenant-1:user:bob:*:project-x/*
  
  Checked on EVERY request before cache lookup
*/

-- Backing table for persistence/recovery
CREATE TABLE deny_list_entries (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Pattern
    principal_pattern   VARCHAR(255) NOT NULL,        -- "user:alice" or "*"
    action_pattern      VARCHAR(100) NOT NULL,        -- "documents:write" or "*"
    resource_pattern    VARCHAR(500) NOT NULL,        -- "doc-secret-*" or "*"
    
    -- Reason
    reason              TEXT,
    
    -- Validity
    expires_at          TIMESTAMP WITH TIME ZONE,
    
    -- Tenant
    tenant_id           UUID NOT NULL,
    
    -- Metadata
    created_at          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    created_by          UUID
);
```

---

## 📊 Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                    ENTITY RELATIONSHIPS                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────┐     ┌──────────────────┐     ┌──────────────┐       │
│   │  Tenant  │────<│      User        │────<│   API Key    │       │
│   └────┬─────┘     └────────┬─────────┘     └──────────────┘       │
│        │                    │                                        │
│        │           ┌────────┴─────────┐                             │
│        │           │                  │                             │
│        │    ┌──────▼──────┐    ┌──────▼──────┐                     │
│        │    │    Group    │    │   Service   │                     │
│        │    │ Membership  │    │   Account   │                     │
│        │    └──────┬──────┘    └─────────────┘                     │
│        │           │                                                │
│        │    ┌──────▼──────┐                                        │
│        │    │    Group    │◄────────┐                              │
│        │    └──────┬──────┘         │ (nested)                     │
│        │           │                │                              │
│        │           └────────────────┘                              │
│        │                                                            │
│        │    ┌─────────────┐     ┌──────────────┐                   │
│        ├───<│    Role     │────<│  Permission  │                   │
│        │    └──────┬──────┘     └──────────────┘                   │
│        │           │                                                │
│        │    ┌──────▼──────┐                                        │
│        │    │ RoleBinding │────► [User/Group/SA]                   │
│        │    └──────┬──────┘                                        │
│        │           │                                                │
│        │           ▼                                                │
│        │    ┌─────────────┐     ┌──────────────┐                   │
│        ├───<│  Resource   │◄───<│  Ancestors   │                   │
│        │    └──────┬──────┘     └──────────────┘                   │
│        │           │                                                │
│        │    ┌──────▼──────┐                                        │
│        ├───<│   Policy    │                                        │
│        │    └─────────────┘                                        │
│        │                                                            │
│        │    ┌─────────────────┐                                    │
│        └───<│ Relationship    │                                    │
│             │     Tuple       │                                    │
│             └─────────────────┘                                    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

Legend:
  ────< = One to Many
  ────► = Reference
```

---

## 🎯 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **JSONB for attributes** | Flexible schema for ABAC without schema migrations |
| **Closure table for hierarchy** | O(1) ancestor queries instead of recursive CTEs |
| **Separate relationship tuples** | Optimized for ReBAC graph traversal |
| **Partitioned audit logs** | Fast writes, efficient archival |
| **Pre-computed permissions** | Trade storage for read performance |
| **Deny list in Redis** | Immediate revocation, checked on every request |

---

## ➡️ Next Steps

For implementation details:

→ **[LLD-02: Implementation](./02-implementation.md)** - Code examples












