# 📋 Requirements & Entities

*[← Back to Overview](../README.md) | [Next: API Design →](./02-api-design.md)*

---

## 📑 Table of Contents

1. [Functional Requirements](#-functional-requirements)
2. [Non-Functional Requirements](#-non-functional-requirements)
3. [Core Entities](#-core-entities)
4. [Entity Relationship Diagram](#-entity-relationship-diagram)
5. [Entity Schemas](#-entity-schemas)
6. [Relationships Summary](#-relationships-summary)

---

## ✅ Functional Requirements

### Core Object Operations

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-01 | **Create Bucket** | Users can create globally unique named containers for objects |
| FR-02 | **Delete Bucket** | Users can delete empty buckets they own |
| FR-03 | **List Buckets** | Users can list all buckets in their account |
| FR-04 | **Upload Object** | Users can upload objects up to 5TB in size |
| FR-05 | **Download Object** | Users can download objects with support for range requests |
| FR-06 | **Delete Object** | Users can delete single or multiple objects |
| FR-07 | **List Objects** | Users can list objects with prefix filtering and pagination |
| FR-08 | **Head Object** | Users can retrieve object metadata without downloading content |
| FR-09 | **Copy Object** | Users can copy objects within or across buckets |

### Large Object Handling

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-10 | **Multipart Upload Init** | Initialize upload session for objects > 5GB |
| FR-11 | **Upload Part** | Upload individual parts (5MB - 5GB each) |
| FR-12 | **Complete Multipart** | Finalize upload by combining all parts |
| FR-13 | **Abort Multipart** | Cancel incomplete multipart uploads |
| FR-14 | **List Parts** | List uploaded parts for a multipart upload |

### Versioning

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-15 | **Enable Versioning** | Enable version history for bucket objects |
| FR-16 | **Get Object Version** | Retrieve specific version of an object |
| FR-17 | **Delete Object Version** | Permanently delete specific version |
| FR-18 | **List Object Versions** | List all versions of objects in bucket |

### Access Control

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-19 | **Bucket Policy** | Attach JSON policy for fine-grained access control |
| FR-20 | **Object ACL** | Set access control list on individual objects |
| FR-21 | **Pre-signed URL** | Generate time-limited URLs for temporary access |
| FR-22 | **Bucket ACL** | Set default access permissions for bucket |
| FR-23 | **CORS Configuration** | Configure cross-origin resource sharing |

### Lifecycle Management

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-24 | **Lifecycle Rules** | Define rules for automatic object transitions/deletions |
| FR-25 | **Storage Class Transition** | Move objects between storage tiers |
| FR-26 | **Expiration** | Auto-delete objects after specified period |
| FR-27 | **Abort Incomplete Uploads** | Clean up incomplete multipart uploads |

### Replication

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-28 | **Cross-Region Replication** | Automatically replicate objects to another region |
| FR-29 | **Same-Region Replication** | Replicate objects within same region |
| FR-30 | **Replication Rules** | Define which objects to replicate based on prefix/tags |

### Metadata & Tagging

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-31 | **Custom Metadata** | Store user-defined key-value metadata with objects |
| FR-32 | **Object Tagging** | Add up to 10 key-value tags for categorization |
| FR-33 | **Get Object Tags** | Retrieve tags for an object |
| FR-34 | **Delete Object Tags** | Remove all tags from an object |

### Events & Notifications

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-35 | **Event Notifications** | Send notifications on object events (create, delete) |
| FR-36 | **Lambda Triggers** | Invoke serverless functions on object events |
| FR-37 | **Queue Integration** | Send events to message queues (SQS, SNS) |

### Encryption

| ID | Requirement | Description |
|----|-------------|-------------|
| FR-38 | **Server-Side Encryption** | Encrypt objects at rest with managed keys |
| FR-39 | **Customer-Provided Keys** | Encrypt with customer-supplied encryption keys |
| FR-40 | **Bucket Default Encryption** | Apply default encryption to all objects |

---

## ⚡ Non-Functional Requirements

### Performance Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Read Latency (p50)** | < 50ms | Interactive applications need fast reads |
| **Read Latency (p99)** | < 200ms | Tail latency affects user experience |
| **Write Latency (p50)** | < 100ms | Real-time data ingestion use cases |
| **Time to First Byte** | < 100ms | Streaming media, progressive downloads |
| **Throughput (single stream)** | > 100 MB/s | Large file upload/download performance |
| **Concurrent Connections** | > 1M per region | High concurrency enterprise workloads |

### Durability & Availability

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Durability** | 99.999999999% (11 9s) | Data loss is unacceptable for most use cases |
| **Availability** | 99.99% (4 9s) | ~52 min/year downtime acceptable |
| **Availability (reduced)** | 99.9% for IA tiers | Cost-optimized tiers trade availability |
| **Recovery Time Objective** | < 1 hour | Fast recovery from failures |
| **Recovery Point Objective** | 0 (no data loss) | Strong consistency, no window for loss |

### Scalability Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Max Object Size** | 5 TB | Support large video, backup files |
| **Max Objects per Bucket** | Unlimited | No artificial limits on growth |
| **Max Buckets per Account** | 100-1000 | Reasonable organization limits |
| **Horizontal Scale** | 10,000+ nodes | Exabyte-scale storage capacity |
| **Request Rate per Prefix** | 5,500 reads/sec, 3,500 writes/sec | High-throughput applications |

### Consistency Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Read-after-Write** | Strong consistency | Immediate visibility of writes |
| **List Consistency** | Strong consistency | Lists reflect recent changes |
| **Delete Consistency** | Strong consistency | No stale reads after delete |
| **Metadata Consistency** | Strong consistency | Tags, ACLs immediately visible |

### Security Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Encryption at Rest** | AES-256 | Compliance, data protection |
| **Encryption in Transit** | TLS 1.2+ | Protect data during transfer |
| **Access Logging** | All operations | Audit, compliance, debugging |
| **Bucket Policy Granularity** | Per-object, per-action | Fine-grained access control |

### Operational Requirements

| Requirement | Target | Why It Matters |
|-------------|--------|----------------|
| **Monitoring Latency** | Real-time (< 1 min) | Fast incident detection |
| **Metric Retention** | 15 months | Long-term trend analysis |
| **Backup Recovery** | < 24 hours | Disaster recovery for metadata |
| **Zero-Downtime Upgrades** | Yes | Continuous operation |

---

## 🎯 Core Entities

### Entity Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           CORE ENTITIES                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   IDENTITY & ACCESS          STORAGE               OPERATIONS           │
│   ══════════════════         ═══════               ══════════           │
│                                                                          │
│   ┌──────────┐               ┌──────────┐          ┌──────────┐         │
│   │  Account │               │  Bucket  │          │ Multipart│         │
│   │          │               │          │          │  Upload  │         │
│   └──────────┘               └──────────┘          └──────────┘         │
│        │                          │                     │               │
│        │                          │                     │               │
│   ┌──────────┐               ┌──────────┐          ┌──────────┐         │
│   │  User    │               │  Object  │          │   Part   │         │
│   │          │               │          │          │          │         │
│   └──────────┘               └──────────┘          └──────────┘         │
│        │                          │                                     │
│        │                          │                                     │
│   ┌──────────┐               ┌──────────┐          ┌──────────┐         │
│   │AccessKey │               │ Version  │          │Lifecycle │         │
│   │          │               │          │          │  Rule    │         │
│   └──────────┘               └──────────┘          └──────────┘         │
│                                                                          │
│                                                                          │
│   POLICIES & RULES           METADATA              REPLICATION          │
│   ════════════════           ════════              ═══════════          │
│                                                                          │
│   ┌──────────┐               ┌──────────┐          ┌──────────┐         │
│   │  Bucket  │               │  Object  │          │Replicatio│         │
│   │  Policy  │               │   Tag    │          │   Rule   │         │
│   └──────────┘               └──────────┘          └──────────┘         │
│                                                                          │
│   ┌──────────┐               ┌──────────┐          ┌──────────┐         │
│   │   ACL    │               │ Custom   │          │Replicatio│         │
│   │          │               │ Metadata │          │  Status  │         │
│   └──────────┘               └──────────┘          └──────────┘         │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Entity Relationship Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                          ENTITY RELATIONSHIP DIAGRAM                             │
└─────────────────────────────────────────────────────────────────────────────────┘

                                    ┌──────────────┐
                                    │   ACCOUNT    │
                                    │──────────────│
                                    │ account_id   │
                                    │ email        │
                                    │ created_at   │
                                    └──────┬───────┘
                                           │
                          ┌────────────────┼────────────────┐
                          │                │                │
                          ▼                ▼                ▼
                   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
                   │    USER      │ │ ACCESS_KEY   │ │   BUCKET     │
                   │──────────────│ │──────────────│ │──────────────│
                   │ user_id      │ │ access_key_id│ │ bucket_name  │◄──────┐
                   │ account_id   │ │ secret_key   │ │ account_id   │       │
                   │ arn          │ │ user_id      │ │ region       │       │
                   │ type (IAM/   │ │ status       │ │ created_at   │       │
                   │   Root)      │ │ created_at   │ │ versioning   │       │
                   └──────────────┘ └──────────────┘ └──────┬───────┘       │
                                                           │               │
                    ┌──────────────────────────────────────┼───────────────┤
                    │                │                     │               │
                    ▼                ▼                     ▼               │
             ┌──────────────┐ ┌──────────────┐      ┌──────────────┐       │
             │BUCKET_POLICY │ │    ACL       │      │   OBJECT     │       │
             │──────────────│ │──────────────│      │──────────────│       │
             │ bucket_name  │ │ resource_arn │      │ bucket_name  │       │
             │ policy_json  │ │ grantee_id   │      │ object_key   │       │
             │ version      │ │ permission   │      │ version_id   │       │
             └──────────────┘ └──────────────┘      │ size         │       │
                                                    │ etag         │       │
                                                    │ storage_class│       │
                                                    │ content_type │       │
                    ┌───────────────────────────────┤ encrypted    │       │
                    │               │               │ created_at   │       │
                    │               │               └──────┬───────┘       │
                    ▼               ▼                      │               │
             ┌──────────────┐ ┌──────────────┐             │               │
             │  OBJECT_TAG  │ │CUSTOM_METADA │             │               │
             │──────────────│ │──────────────│             │               │
             │ bucket_name  │ │ bucket_name  │             │               │
             │ object_key   │ │ object_key   │             ▼               │
             │ version_id   │ │ version_id   │      ┌──────────────┐       │
             │ tag_key      │ │ meta_key     │      │   VERSION    │       │
             │ tag_value    │ │ meta_value   │      │──────────────│       │
             └──────────────┘ └──────────────┘      │ bucket_name  │       │
                                                    │ object_key   │       │
                                                    │ version_id   │       │
                                                    │ is_latest    │       │
             ┌──────────────┐                       │ is_delete_   │       │
             │MULTIPART_    │                       │   marker     │       │
             │   UPLOAD     │                       │ created_at   │       │
             │──────────────│                       └──────────────┘       │
             │ upload_id    │                                              │
             │ bucket_name  │                                              │
             │ object_key   │                                              │
             │ initiated    │      ┌──────────────┐                        │
             │ storage_class│      │LIFECYCLE_RULE│                        │
             └──────┬───────┘      │──────────────│                        │
                    │              │ rule_id      │                        │
                    │              │ bucket_name  │────────────────────────┤
                    ▼              │ prefix       │                        │
             ┌──────────────┐      │ status       │                        │
             │    PART      │      │ transitions  │                        │
             │──────────────│      │ expiration   │                        │
             │ upload_id    │      └──────────────┘                        │
             │ part_number  │                                              │
             │ size         │      ┌──────────────┐                        │
             │ etag         │      │REPLICATION_  │                        │
             │ last_modified│      │    RULE      │                        │
             └──────────────┘      │──────────────│                        │
                                   │ rule_id      │                        │
                                   │ bucket_name  │────────────────────────┘
                                   │ dest_bucket  │
                                   │ dest_region  │
                                   │ prefix       │
                                   │ status       │
                                   └──────────────┘
```

---

## 📝 Entity Schemas

### 1. Account

Represents a billing and ownership entity.

```typescript
interface Account {
  account_id: string;        // UUID, unique identifier
  email: string;             // Primary contact email
  display_name: string;      // Human-readable name
  status: AccountStatus;     // ACTIVE | SUSPENDED | CLOSED
  created_at: timestamp;     // Account creation time
  root_user_id: string;      // Reference to root user
  quota: {
    max_buckets: number;     // Default: 100
    max_storage_bytes: number; // Optional storage limit
  };
}

enum AccountStatus {
  ACTIVE = "ACTIVE",
  SUSPENDED = "SUSPENDED",
  CLOSED = "CLOSED"
}
```

**Example JSON:**
```json
{
  "account_id": "123456789012",
  "email": "admin@company.com",
  "display_name": "Company Inc.",
  "status": "ACTIVE",
  "created_at": "2024-01-15T10:30:00Z",
  "root_user_id": "usr_root_123456789012",
  "quota": {
    "max_buckets": 100,
    "max_storage_bytes": null
  }
}
```

---

### 2. User

Represents an identity that can perform operations.

```typescript
interface User {
  user_id: string;           // UUID
  account_id: string;        // Parent account
  arn: string;               // Amazon Resource Name
  user_type: UserType;       // ROOT | IAM_USER | SERVICE_ACCOUNT
  username: string;          // Unique within account
  path: string;              // Organizational path (e.g., /developers/)
  status: UserStatus;        // ACTIVE | INACTIVE
  created_at: timestamp;
  password_last_used: timestamp | null;
  mfa_enabled: boolean;
  attached_policies: string[]; // Policy ARNs
}

enum UserType {
  ROOT = "ROOT",
  IAM_USER = "IAM_USER",
  SERVICE_ACCOUNT = "SERVICE_ACCOUNT"
}
```

**Example JSON:**
```json
{
  "user_id": "usr_a1b2c3d4e5f6",
  "account_id": "123456789012",
  "arn": "arn:s3:iam::123456789012:user/developers/john",
  "user_type": "IAM_USER",
  "username": "john",
  "path": "/developers/",
  "status": "ACTIVE",
  "created_at": "2024-02-01T09:00:00Z",
  "password_last_used": "2024-03-15T14:22:00Z",
  "mfa_enabled": true,
  "attached_policies": [
    "arn:s3:iam::123456789012:policy/S3FullAccess"
  ]
}
```

---

### 3. AccessKey

Represents API credentials for programmatic access.

```typescript
interface AccessKey {
  access_key_id: string;     // 20-char identifier (e.g., AKIAIOSFODNN7EXAMPLE)
  secret_access_key: string; // 40-char secret (only shown once at creation)
  user_id: string;           // Owner user
  status: KeyStatus;         // ACTIVE | INACTIVE
  created_at: timestamp;
  last_used_at: timestamp | null;
  last_used_region: string | null;
  last_used_service: string | null;
}

enum KeyStatus {
  ACTIVE = "ACTIVE",
  INACTIVE = "INACTIVE"
}
```

**Example JSON:**
```json
{
  "access_key_id": "AKIAIOSFODNN7EXAMPLE",
  "secret_access_key": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
  "user_id": "usr_a1b2c3d4e5f6",
  "status": "ACTIVE",
  "created_at": "2024-02-01T09:05:00Z",
  "last_used_at": "2024-03-15T14:22:00Z",
  "last_used_region": "us-east-1",
  "last_used_service": "s3"
}
```

---

### 4. Bucket

Container for objects with global namespace.

```typescript
interface Bucket {
  bucket_name: string;       // Globally unique, 3-63 chars, DNS-compliant
  account_id: string;        // Owner account
  region: string;            // Primary region (e.g., us-east-1)
  created_at: timestamp;
  versioning_status: VersioningStatus;
  default_encryption: EncryptionConfig | null;
  public_access_block: PublicAccessBlockConfig;
  object_lock_enabled: boolean;
  logging_config: LoggingConfig | null;
  cors_config: CORSRule[] | null;
  website_config: WebsiteConfig | null;
  notification_config: NotificationConfig | null;
  tags: Record<string, string>;
}

enum VersioningStatus {
  DISABLED = "DISABLED",       // Never enabled
  ENABLED = "ENABLED",         // Currently enabled
  SUSPENDED = "SUSPENDED"      // Was enabled, now suspended
}

interface EncryptionConfig {
  algorithm: "AES256" | "aws:kms";
  kms_key_id?: string;
}

interface PublicAccessBlockConfig {
  block_public_acls: boolean;
  ignore_public_acls: boolean;
  block_public_policy: boolean;
  restrict_public_buckets: boolean;
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "account_id": "123456789012",
  "region": "us-east-1",
  "created_at": "2024-01-20T08:00:00Z",
  "versioning_status": "ENABLED",
  "default_encryption": {
    "algorithm": "AES256"
  },
  "public_access_block": {
    "block_public_acls": true,
    "ignore_public_acls": true,
    "block_public_policy": true,
    "restrict_public_buckets": true
  },
  "object_lock_enabled": false,
  "logging_config": {
    "target_bucket": "my-access-logs",
    "target_prefix": "assets/"
  },
  "cors_config": null,
  "website_config": null,
  "notification_config": null,
  "tags": {
    "Environment": "production",
    "Team": "platform"
  }
}
```

---

### 5. Object

Fundamental storage unit containing data and metadata.

```typescript
interface Object {
  bucket_name: string;       // Parent bucket
  object_key: string;        // Full path/name (e.g., "images/photo.jpg")
  version_id: string;        // Version identifier (null if versioning disabled)
  
  // Content metadata
  size: number;              // Size in bytes (max 5TB)
  etag: string;              // MD5 hash (or multipart etag format)
  content_type: string;      // MIME type
  content_encoding: string | null;
  content_language: string | null;
  content_disposition: string | null;
  cache_control: string | null;
  
  // Storage configuration
  storage_class: StorageClass;
  
  // Encryption
  server_side_encryption: "AES256" | "aws:kms" | null;
  sse_kms_key_id: string | null;
  
  // Timestamps
  created_at: timestamp;
  last_modified: timestamp;
  expires: timestamp | null;  // Optional expiration
  
  // Status
  is_delete_marker: boolean;  // Versioning: marks deletion
  replication_status: ReplicationStatus | null;
  
  // Physical storage (internal)
  data_location: DataLocation;  // Internal: where data is stored
}

enum StorageClass {
  STANDARD = "STANDARD",
  STANDARD_IA = "STANDARD_IA",        // Infrequent Access
  ONEZONE_IA = "ONEZONE_IA",
  INTELLIGENT_TIERING = "INTELLIGENT_TIERING",
  GLACIER = "GLACIER",
  GLACIER_IR = "GLACIER_IR",          // Instant Retrieval
  DEEP_ARCHIVE = "DEEP_ARCHIVE"
}

interface DataLocation {
  data_nodes: string[];      // Node IDs storing data chunks
  chunk_ids: string[];       // Chunk identifiers
  encoding: "REPLICATION" | "ERASURE_CODING";
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "object_key": "images/products/shoe-red-001.jpg",
  "version_id": "3sL4kqtJlcpXroDTDmJ.Hmq7KF.Zqdsv",
  "size": 2458624,
  "etag": "\"d41d8cd98f00b204e9800998ecf8427e\"",
  "content_type": "image/jpeg",
  "content_encoding": null,
  "content_language": null,
  "content_disposition": null,
  "cache_control": "max-age=31536000",
  "storage_class": "STANDARD",
  "server_side_encryption": "AES256",
  "sse_kms_key_id": null,
  "created_at": "2024-03-01T12:00:00Z",
  "last_modified": "2024-03-01T12:00:00Z",
  "expires": null,
  "is_delete_marker": false,
  "replication_status": "COMPLETE"
}
```

---

### 6. MultipartUpload

Tracks in-progress multipart upload sessions.

```typescript
interface MultipartUpload {
  upload_id: string;         // UUID for this upload session
  bucket_name: string;
  object_key: string;
  initiated_at: timestamp;   // When upload started
  initiator: {
    user_id: string;
    display_name: string;
  };
  storage_class: StorageClass;
  server_side_encryption: "AES256" | "aws:kms" | null;
  sse_kms_key_id: string | null;
  expires_at: timestamp;     // Auto-cleanup deadline
  parts_count: number;       // Number of uploaded parts
  bytes_uploaded: number;    // Total bytes so far
}
```

**Example JSON:**
```json
{
  "upload_id": "VXBsb2FkIElEIGZvciA2aW",
  "bucket_name": "my-application-assets",
  "object_key": "videos/training-2024.mp4",
  "initiated_at": "2024-03-10T09:00:00Z",
  "initiator": {
    "user_id": "usr_a1b2c3d4e5f6",
    "display_name": "john"
  },
  "storage_class": "STANDARD",
  "server_side_encryption": "AES256",
  "sse_kms_key_id": null,
  "expires_at": "2024-03-17T09:00:00Z",
  "parts_count": 15,
  "bytes_uploaded": 157286400
}
```

---

### 7. Part

Individual chunk of a multipart upload.

```typescript
interface Part {
  upload_id: string;         // Parent multipart upload
  part_number: number;       // 1 to 10,000
  size: number;              // Part size in bytes
  etag: string;              // MD5 hash of part
  last_modified: timestamp;
  
  // Internal storage
  data_location: DataLocation;
}
```

**Example JSON:**
```json
{
  "upload_id": "VXBsb2FkIElEIGZvciA2aW",
  "part_number": 5,
  "size": 10485760,
  "etag": "\"b54357faf0632cce46e942fa68356b38\"",
  "last_modified": "2024-03-10T09:15:00Z"
}
```

---

### 8. BucketPolicy

JSON-based access control policy attached to bucket.

```typescript
interface BucketPolicy {
  bucket_name: string;
  policy_version: string;    // e.g., "2012-10-17"
  policy_id: string | null;
  statements: PolicyStatement[];
  created_at: timestamp;
  last_modified: timestamp;
}

interface PolicyStatement {
  sid: string;               // Statement ID
  effect: "Allow" | "Deny";
  principal: Principal;
  action: string[];          // e.g., ["s3:GetObject"]
  resource: string[];        // e.g., ["arn:s3:::bucket/*"]
  condition: Record<string, Record<string, string>> | null;
}

interface Principal {
  AWS?: string[];            // Account/User ARNs
  Service?: string[];        // Service principals
  Federated?: string[];      // Federated identity providers
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "policy_version": "2012-10-17",
  "policy_id": "PolicyForAssetsBucket",
  "statements": [
    {
      "sid": "PublicReadGetObject",
      "effect": "Allow",
      "principal": {"AWS": ["*"]},
      "action": ["s3:GetObject"],
      "resource": ["arn:s3:::my-application-assets/public/*"],
      "condition": null
    },
    {
      "sid": "DenyUnencryptedUploads",
      "effect": "Deny",
      "principal": {"AWS": ["*"]},
      "action": ["s3:PutObject"],
      "resource": ["arn:s3:::my-application-assets/*"],
      "condition": {
        "StringNotEquals": {
          "s3:x-amz-server-side-encryption": "AES256"
        }
      }
    }
  ],
  "created_at": "2024-01-25T10:00:00Z",
  "last_modified": "2024-02-15T14:30:00Z"
}
```

---

### 9. ACL (Access Control List)

Legacy permission grants for buckets and objects.

```typescript
interface ACL {
  resource_type: "BUCKET" | "OBJECT";
  bucket_name: string;
  object_key: string | null;  // null for bucket ACL
  version_id: string | null;
  owner: {
    id: string;
    display_name: string;
  };
  grants: Grant[];
}

interface Grant {
  grantee: Grantee;
  permission: ACLPermission;
}

interface Grantee {
  type: "CanonicalUser" | "Group" | "AmazonCustomerByEmail";
  id?: string;               // Canonical user ID
  uri?: string;              // Predefined group URI
  email?: string;            // Email (deprecated)
}

enum ACLPermission {
  FULL_CONTROL = "FULL_CONTROL",
  READ = "READ",
  WRITE = "WRITE",
  READ_ACP = "READ_ACP",     // Read ACL
  WRITE_ACP = "WRITE_ACP"    // Write ACL
}
```

**Example JSON:**
```json
{
  "resource_type": "OBJECT",
  "bucket_name": "my-application-assets",
  "object_key": "images/products/shoe-red-001.jpg",
  "version_id": "3sL4kqtJlcpXroDTDmJ",
  "owner": {
    "id": "75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...",
    "display_name": "admin@company.com"
  },
  "grants": [
    {
      "grantee": {
        "type": "CanonicalUser",
        "id": "75aa57f09aa0c8caeab4f8c24e99d10f8e7faee..."
      },
      "permission": "FULL_CONTROL"
    },
    {
      "grantee": {
        "type": "Group",
        "uri": "http://acs.amazonaws.com/groups/global/AllUsers"
      },
      "permission": "READ"
    }
  ]
}
```

---

### 10. LifecycleRule

Automated object management rules.

```typescript
interface LifecycleConfiguration {
  bucket_name: string;
  rules: LifecycleRule[];
}

interface LifecycleRule {
  id: string;                // Unique rule identifier
  status: "Enabled" | "Disabled";
  filter: LifecycleFilter;
  transitions: Transition[];
  noncurrent_version_transitions: Transition[];
  expiration: Expiration | null;
  noncurrent_version_expiration: NoncurrentExpiration | null;
  abort_incomplete_multipart: AbortIncompleteMultipart | null;
}

interface LifecycleFilter {
  prefix?: string;
  tags?: Record<string, string>;
  object_size_greater_than?: number;
  object_size_less_than?: number;
  and?: LifecycleFilter[];
}

interface Transition {
  days: number;              // Days after object creation
  storage_class: StorageClass;
}

interface Expiration {
  days?: number;
  date?: timestamp;
  expired_object_delete_marker?: boolean;
}

interface NoncurrentExpiration {
  noncurrent_days: number;
  newer_noncurrent_versions?: number;
}

interface AbortIncompleteMultipart {
  days_after_initiation: number;
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "rules": [
    {
      "id": "MoveToIAAfter30Days",
      "status": "Enabled",
      "filter": {
        "prefix": "logs/"
      },
      "transitions": [
        {
          "days": 30,
          "storage_class": "STANDARD_IA"
        },
        {
          "days": 90,
          "storage_class": "GLACIER"
        }
      ],
      "noncurrent_version_transitions": [],
      "expiration": {
        "days": 365
      },
      "noncurrent_version_expiration": {
        "noncurrent_days": 30
      },
      "abort_incomplete_multipart": {
        "days_after_initiation": 7
      }
    }
  ]
}
```

---

### 11. ReplicationRule

Cross-region or same-region replication configuration.

```typescript
interface ReplicationConfiguration {
  bucket_name: string;
  role: string;              // IAM role ARN for replication
  rules: ReplicationRule[];
}

interface ReplicationRule {
  id: string;
  status: "Enabled" | "Disabled";
  priority: number;          // Higher = evaluated first
  filter: ReplicationFilter;
  destination: ReplicationDestination;
  delete_marker_replication: "Enabled" | "Disabled";
  existing_object_replication: "Enabled" | "Disabled";
  source_selection_criteria: SourceSelectionCriteria | null;
}

interface ReplicationFilter {
  prefix?: string;
  tags?: Record<string, string>;
  and?: ReplicationFilter[];
}

interface ReplicationDestination {
  bucket: string;            // Destination bucket ARN
  account: string | null;    // Cross-account replication
  storage_class: StorageClass | null;
  encryption_config: {
    replica_kms_key_id: string;
  } | null;
  replication_time: {
    status: "Enabled" | "Disabled";
    time_minutes: number;    // Target replication time (e.g., 15 min)
  } | null;
  metrics: {
    status: "Enabled" | "Disabled";
    event_threshold_minutes: number;
  } | null;
}

interface SourceSelectionCriteria {
  sse_kms_encrypted_objects: "Enabled" | "Disabled";
  replica_modifications: "Enabled" | "Disabled";
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "role": "arn:s3:iam::123456789012:role/S3ReplicationRole",
  "rules": [
    {
      "id": "ReplicateToDR",
      "status": "Enabled",
      "priority": 1,
      "filter": {
        "prefix": ""
      },
      "destination": {
        "bucket": "arn:s3:::my-application-assets-dr",
        "account": null,
        "storage_class": "STANDARD",
        "encryption_config": null,
        "replication_time": {
          "status": "Enabled",
          "time_minutes": 15
        },
        "metrics": {
          "status": "Enabled",
          "event_threshold_minutes": 15
        }
      },
      "delete_marker_replication": "Enabled",
      "existing_object_replication": "Disabled",
      "source_selection_criteria": null
    }
  ]
}
```

---

### 12. ObjectTag

Key-value metadata for categorization and lifecycle.

```typescript
interface ObjectTagSet {
  bucket_name: string;
  object_key: string;
  version_id: string | null;
  tags: Tag[];               // Max 10 tags per object
}

interface Tag {
  key: string;               // 1-128 chars
  value: string;             // 0-256 chars
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "object_key": "images/products/shoe-red-001.jpg",
  "version_id": "3sL4kqtJlcpXroDTDmJ",
  "tags": [
    {"key": "Environment", "value": "production"},
    {"key": "Category", "value": "footwear"},
    {"key": "Status", "value": "active"},
    {"key": "Reviewed", "value": "true"}
  ]
}
```

---

### 13. CustomMetadata

User-defined metadata stored with objects.

```typescript
interface CustomMetadata {
  bucket_name: string;
  object_key: string;
  version_id: string | null;
  metadata: Record<string, string>;  // Keys prefixed with x-amz-meta-
  // Total metadata limited to 2KB
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "object_key": "images/products/shoe-red-001.jpg",
  "version_id": "3sL4kqtJlcpXroDTDmJ",
  "metadata": {
    "x-amz-meta-photographer": "John Doe",
    "x-amz-meta-camera": "Canon EOS R5",
    "x-amz-meta-shoot-date": "2024-02-28",
    "x-amz-meta-product-id": "SHOE-RED-001"
  }
}
```

---

### 14. NotificationConfiguration

Event notification settings for a bucket.

```typescript
interface NotificationConfiguration {
  bucket_name: string;
  queue_configurations: QueueConfig[];
  topic_configurations: TopicConfig[];
  lambda_configurations: LambdaConfig[];
  event_bridge_configuration: {
    event_bridge_enabled: boolean;
  };
}

interface QueueConfig {
  id: string;
  queue_arn: string;         // SQS queue ARN
  events: S3Event[];
  filter: NotificationFilter | null;
}

interface TopicConfig {
  id: string;
  topic_arn: string;         // SNS topic ARN
  events: S3Event[];
  filter: NotificationFilter | null;
}

interface LambdaConfig {
  id: string;
  lambda_function_arn: string;
  events: S3Event[];
  filter: NotificationFilter | null;
}

interface NotificationFilter {
  key: {
    filter_rules: FilterRule[];
  };
}

interface FilterRule {
  name: "prefix" | "suffix";
  value: string;
}

enum S3Event {
  OBJECT_CREATED = "s3:ObjectCreated:*",
  OBJECT_CREATED_PUT = "s3:ObjectCreated:Put",
  OBJECT_CREATED_POST = "s3:ObjectCreated:Post",
  OBJECT_CREATED_COPY = "s3:ObjectCreated:Copy",
  OBJECT_CREATED_MULTIPART = "s3:ObjectCreated:CompleteMultipartUpload",
  OBJECT_REMOVED = "s3:ObjectRemoved:*",
  OBJECT_REMOVED_DELETE = "s3:ObjectRemoved:Delete",
  OBJECT_REMOVED_DELETE_MARKER = "s3:ObjectRemoved:DeleteMarkerCreated",
  OBJECT_RESTORE_POST = "s3:ObjectRestore:Post",
  OBJECT_RESTORE_COMPLETED = "s3:ObjectRestore:Completed",
  REPLICATION_FAILED = "s3:Replication:OperationFailedReplication"
}
```

**Example JSON:**
```json
{
  "bucket_name": "my-application-assets",
  "queue_configurations": [
    {
      "id": "ImageProcessingQueue",
      "queue_arn": "arn:aws:sqs:us-east-1:123456789012:image-processing",
      "events": ["s3:ObjectCreated:*"],
      "filter": {
        "key": {
          "filter_rules": [
            {"name": "prefix", "value": "uploads/"},
            {"name": "suffix", "value": ".jpg"}
          ]
        }
      }
    }
  ],
  "topic_configurations": [],
  "lambda_configurations": [
    {
      "id": "ThumbnailGenerator",
      "lambda_function_arn": "arn:aws:lambda:us-east-1:123456789012:function:GenerateThumbnails",
      "events": ["s3:ObjectCreated:*"],
      "filter": {
        "key": {
          "filter_rules": [
            {"name": "prefix", "value": "images/"}
          ]
        }
      }
    }
  ],
  "event_bridge_configuration": {
    "event_bridge_enabled": true
  }
}
```

---

## 🔗 Relationships Summary

| Relationship | Cardinality | Description |
|-------------|-------------|-------------|
| Account → Bucket | 1:N | Account owns multiple buckets |
| Account → User | 1:N | Account has multiple users (including root) |
| User → AccessKey | 1:N | User can have multiple access keys (max 2) |
| Bucket → Object | 1:N | Bucket contains unlimited objects |
| Object → Version | 1:N | Object can have multiple versions |
| Object → ObjectTag | 1:N | Object can have up to 10 tags |
| Object → CustomMetadata | 1:1 | Object has one metadata set |
| Bucket → BucketPolicy | 1:1 | Bucket has one policy |
| Bucket → ACL | 1:1 | Bucket has one ACL |
| Object → ACL | 1:1 | Object has one ACL |
| Bucket → LifecycleRule | 1:N | Bucket can have up to 1000 lifecycle rules |
| Bucket → ReplicationRule | 1:N | Bucket can have multiple replication rules |
| Bucket → NotificationConfig | 1:1 | Bucket has one notification configuration |
| MultipartUpload → Part | 1:N | Upload has 1 to 10,000 parts |

---

## 📊 Storage Classes Comparison

| Storage Class | Availability | Min Storage | Retrieval Time | Use Case |
|---------------|--------------|-------------|----------------|----------|
| STANDARD | 99.99% | None | Immediate | Frequently accessed data |
| STANDARD_IA | 99.9% | 30 days | Immediate | Infrequent access, quick retrieval |
| ONEZONE_IA | 99.5% | 30 days | Immediate | Infrequent, reproducible data |
| INTELLIGENT_TIERING | 99.9% | None | Immediate | Unknown access patterns |
| GLACIER_IR | 99.9% | 90 days | Milliseconds | Archive with instant access |
| GLACIER | 99.99% | 90 days | 1-5 min to hours | Long-term archive |
| DEEP_ARCHIVE | 99.99% | 180 days | 12-48 hours | Compliance, rarely accessed |

---

## 🔒 Security Model Summary

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         SECURITY LAYERS                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Layer 1: AUTHENTICATION                                                 │
│  ══════════════════════                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  Access Key + Secret Key  ───►  Signature V4  ───►  Identity   │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  Layer 2: AUTHORIZATION                                                  │
│  ═════════════════════                                                   │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                    POLICY EVALUATION                             │    │
│  │  ┌───────────┐   ┌───────────┐   ┌───────────┐                  │    │
│  │  │  Bucket   │ + │  Object   │ + │   IAM     │ = Final Decision │    │
│  │  │  Policy   │   │   ACL     │   │  Policy   │                  │    │
│  │  └───────────┘   └───────────┘   └───────────┘                  │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  Layer 3: ENCRYPTION                                                     │
│  ════════════════════                                                    │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  In Transit: TLS 1.2+        │  At Rest: AES-256 / KMS         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  Layer 4: AUDIT                                                          │
│  ═══════════════                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │  Access Logs  ───►  CloudTrail  ───►  Monitoring & Alerting    │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

*[← Back to Overview](../README.md) | [Next: API Design →](./02-api-design.md)*












