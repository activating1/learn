# 🔌 API Design

*[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)*

---

## 📑 Table of Contents

1. [API Overview](#-api-overview)
2. [Authentication](#-authentication)
3. [Common Headers & Response Format](#-common-headers--response-format)
4. [Bucket Operations](#-bucket-operations)
5. [Object Operations](#-object-operations)
6. [Multipart Upload Operations](#-multipart-upload-operations)
7. [Access Control Operations](#-access-control-operations)
8. [Lifecycle & Replication](#-lifecycle--replication-operations)
9. [Pre-signed URLs](#-pre-signed-urls)
10. [Error Codes](#-error-codes)

---

## 🌐 API Overview

S3 uses a **RESTful API** where:
- **Buckets** are addressable as: `https://{bucket}.s3.{region}.amazonaws.com/`
- **Objects** are addressable as: `https://{bucket}.s3.{region}.amazonaws.com/{key}`

### URL Styles

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           S3 URL STYLES                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  VIRTUAL-HOSTED STYLE (Recommended)                                      │
│  ═════════════════════════════════                                       │
│  https://{bucket-name}.s3.{region}.amazonaws.com/{key}                  │
│  https://my-bucket.s3.us-east-1.amazonaws.com/images/photo.jpg          │
│                                                                          │
│  PATH STYLE (Legacy)                                                     │
│  ═══════════════════                                                     │
│  https://s3.{region}.amazonaws.com/{bucket-name}/{key}                  │
│  https://s3.us-east-1.amazonaws.com/my-bucket/images/photo.jpg          │
│                                                                          │
│  S3 ACCESS POINT                                                         │
│  ═══════════════                                                         │
│  https://{access-point}.s3-accesspoint.{region}.amazonaws.com/{key}     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### HTTP Methods Mapping

| HTTP Method | Operation Type | Examples |
|-------------|---------------|----------|
| GET | Read data/list | GetObject, ListObjects, ListBuckets |
| PUT | Create/Update | PutObject, PutBucketPolicy |
| POST | Complex operations | CompleteMultipartUpload, CreateBucket |
| DELETE | Remove | DeleteObject, DeleteBucket |
| HEAD | Get metadata | HeadObject, HeadBucket |

---

## 🔐 Authentication

### AWS Signature Version 4

All API requests must be signed using **Signature Version 4 (SigV4)**.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      SIGNATURE V4 PROCESS                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Step 1: CREATE CANONICAL REQUEST                                       │
│   ════════════════════════════════                                       │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  HTTPMethod + \n                                                 │   │
│   │  CanonicalURI + \n                                               │   │
│   │  CanonicalQueryString + \n                                       │   │
│   │  CanonicalHeaders + \n                                           │   │
│   │  SignedHeaders + \n                                              │   │
│   │  HashedPayload                                                   │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                              │                                           │
│                              ▼                                           │
│   Step 2: CREATE STRING TO SIGN                                          │
│   ═════════════════════════════                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  Algorithm + \n                                                  │   │
│   │  RequestDateTime + \n                                            │   │
│   │  CredentialScope + \n                                            │   │
│   │  Hash(CanonicalRequest)                                          │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                              │                                           │
│                              ▼                                           │
│   Step 3: CALCULATE SIGNATURE                                            │
│   ═══════════════════════════                                            │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  kSecret  = "AWS4" + SecretKey                                   │   │
│   │  kDate    = HMAC-SHA256(kSecret, Date)                           │   │
│   │  kRegion  = HMAC-SHA256(kDate, Region)                           │   │
│   │  kService = HMAC-SHA256(kRegion, "s3")                           │   │
│   │  kSigning = HMAC-SHA256(kService, "aws4_request")                │   │
│   │  Signature = HMAC-SHA256(kSigning, StringToSign)                 │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                              │                                           │
│                              ▼                                           │
│   Step 4: ADD TO REQUEST                                                 │
│   ══════════════════════════                                             │
│   Authorization: AWS4-HMAC-SHA256                                        │
│   Credential={AccessKey}/{Date}/{Region}/s3/aws4_request,               │
│   SignedHeaders={headers},                                               │
│   Signature={signature}                                                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Example Signed Request

```http
PUT /images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: image/jpeg
Content-Length: 2458624
x-amz-content-sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-amz-date: 20240315T123456Z
Authorization: AWS4-HMAC-SHA256 
  Credential=AKIAIOSFODNN7EXAMPLE/20240315/us-east-1/s3/aws4_request,
  SignedHeaders=content-type;host;x-amz-content-sha256;x-amz-date,
  Signature=fe5f80f77d5fa3beca038a248ff027d0445342fe2855ddc963176630326f1024
```

---

## 📋 Common Headers & Response Format

### Common Request Headers

| Header | Required | Description |
|--------|----------|-------------|
| `Host` | Yes | Virtual-hosted bucket endpoint |
| `x-amz-date` | Yes* | Request timestamp (ISO 8601) |
| `x-amz-content-sha256` | Yes* | SHA256 hash of payload |
| `Authorization` | Yes | Signature V4 authorization string |
| `Content-Type` | Conditional | MIME type for PUT/POST |
| `Content-Length` | Conditional | Payload size in bytes |
| `x-amz-security-token` | Conditional | Session token for temporary credentials |

### Common Response Headers

| Header | Description |
|--------|-------------|
| `x-amz-request-id` | Unique request identifier for debugging |
| `x-amz-id-2` | Extended request ID |
| `x-amz-server-side-encryption` | Encryption algorithm used |
| `ETag` | Object hash (MD5 or multipart) |
| `Last-Modified` | Object modification timestamp |
| `x-amz-version-id` | Object version (if versioning enabled) |

### Standard Response Format

**Success Response (XML)**:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Name>my-bucket</Name>
  <Prefix></Prefix>
  <KeyCount>2</KeyCount>
  <MaxKeys>1000</MaxKeys>
  <IsTruncated>false</IsTruncated>
  <Contents>
    <Key>images/photo.jpg</Key>
    <LastModified>2024-03-15T12:00:00.000Z</LastModified>
    <ETag>"d41d8cd98f00b204e9800998ecf8427e"</ETag>
    <Size>2458624</Size>
    <StorageClass>STANDARD</StorageClass>
  </Contents>
</ListBucketResult>
```

**Error Response**:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>NoSuchBucket</Code>
  <Message>The specified bucket does not exist</Message>
  <BucketName>nonexistent-bucket</BucketName>
  <RequestId>4442587FB7D0A2F9</RequestId>
  <HostId>UTapQBdU+fLx...lR+qnFwJPN3w=</HostId>
</Error>
```

---

## 🪣 Bucket Operations

### 1. Create Bucket

**Request**:
```http
PUT / HTTP/1.1
Host: my-new-bucket.s3.us-east-1.amazonaws.com
Content-Length: 137
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<CreateBucketConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <LocationConstraint>us-east-1</LocationConstraint>
</CreateBucketConfiguration>
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
Location: /my-new-bucket
Date: Fri, 15 Mar 2024 12:00:00 GMT
Content-Length: 0
```

**Response** (409 Conflict - Bucket Exists):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>BucketAlreadyExists</Code>
  <Message>The requested bucket name is not available. 
           The bucket namespace is shared by all users of the system.</Message>
  <BucketName>my-new-bucket</BucketName>
  <RequestId>4442587FB7D0A2F9</RequestId>
</Error>
```

---

### 2. Delete Bucket

**Request**:
```http
DELETE / HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

**Response** (409 Conflict - Not Empty):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Error>
  <Code>BucketNotEmpty</Code>
  <Message>The bucket you tried to delete is not empty</Message>
  <BucketName>my-bucket</BucketName>
  <RequestId>4442587FB7D0A2F9</RequestId>
</Error>
```

---

### 3. List Buckets

**Request**:
```http
GET / HTTP/1.1
Host: s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListAllMyBucketsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Owner>
    <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
    <DisplayName>admin@company.com</DisplayName>
  </Owner>
  <Buckets>
    <Bucket>
      <Name>my-assets</Name>
      <CreationDate>2024-01-15T10:30:00.000Z</CreationDate>
    </Bucket>
    <Bucket>
      <Name>my-backups</Name>
      <CreationDate>2024-02-20T08:00:00.000Z</CreationDate>
    </Bucket>
  </Buckets>
</ListAllMyBucketsResult>
```

---

### 4. Head Bucket

Check if bucket exists and is accessible.

**Request**:
```http
HEAD / HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
x-amz-bucket-region: us-east-1
Date: Fri, 15 Mar 2024 12:00:00 GMT
Content-Length: 0
```

---

### 5. Get Bucket Location

**Request**:
```http
GET /?location HTTP/1.1
Host: my-bucket.s3.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<LocationConstraint xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  us-west-2
</LocationConstraint>
```

---

## 📦 Object Operations

### 1. Put Object (Upload)

**Request**:
```http
PUT /images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: image/jpeg
Content-Length: 2458624
x-amz-content-sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-amz-date: 20240315T120000Z
x-amz-storage-class: STANDARD
x-amz-server-side-encryption: AES256
x-amz-meta-photographer: John Doe
x-amz-meta-camera: Canon EOS R5
Cache-Control: max-age=31536000
Authorization: AWS4-HMAC-SHA256 Credential=...

[Binary image data]
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
x-amz-version-id: 3sL4kqtJlcpXroDTDmJ.Hmq7KF.Zqdsv
ETag: "d41d8cd98f00b204e9800998ecf8427e"
x-amz-server-side-encryption: AES256
Date: Fri, 15 Mar 2024 12:00:00 GMT
Content-Length: 0
```

---

### 2. Get Object (Download)

**Request**:
```http
GET /images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
x-amz-version-id: 3sL4kqtJlcpXroDTDmJ.Hmq7KF.Zqdsv
ETag: "d41d8cd98f00b204e9800998ecf8427e"
Content-Type: image/jpeg
Content-Length: 2458624
Last-Modified: Fri, 15 Mar 2024 12:00:00 GMT
x-amz-server-side-encryption: AES256
x-amz-meta-photographer: John Doe
x-amz-meta-camera: Canon EOS R5
Cache-Control: max-age=31536000

[Binary image data]
```

#### Get Object with Range Request

**Request**:
```http
GET /videos/movie.mp4 HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Range: bytes=0-1048575
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (206 Partial Content):
```http
HTTP/1.1 206 Partial Content
x-amz-request-id: 4442587FB7D0A2F9
Content-Range: bytes 0-1048575/1073741824
Content-Length: 1048576
Content-Type: video/mp4
Accept-Ranges: bytes

[First 1MB of video data]
```

#### Get Specific Version

**Request**:
```http
GET /images/photo.jpg?versionId=3sL4kqtJlcpXroDTDmJ HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

---

### 3. Head Object

**Request**:
```http
HEAD /images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
x-amz-version-id: 3sL4kqtJlcpXroDTDmJ.Hmq7KF.Zqdsv
ETag: "d41d8cd98f00b204e9800998ecf8427e"
Content-Type: image/jpeg
Content-Length: 2458624
Last-Modified: Fri, 15 Mar 2024 12:00:00 GMT
x-amz-storage-class: STANDARD
x-amz-server-side-encryption: AES256
x-amz-meta-photographer: John Doe
Cache-Control: max-age=31536000
```

---

### 4. Delete Object

**Request**:
```http
DELETE /images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
x-amz-delete-marker: true
x-amz-version-id: 4sL5krtLmcpXrpEUDnK.Inr8LG.Aqetw
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

#### Delete Multiple Objects (Batch)

**Request**:
```http
POST /?delete HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
Content-Length: 350
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<Delete>
  <Quiet>false</Quiet>
  <Object>
    <Key>images/photo1.jpg</Key>
  </Object>
  <Object>
    <Key>images/photo2.jpg</Key>
    <VersionId>3sL4kqtJlcpXroDTDmJ</VersionId>
  </Object>
  <Object>
    <Key>images/photo3.jpg</Key>
  </Object>
</Delete>
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<DeleteResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Deleted>
    <Key>images/photo1.jpg</Key>
    <DeleteMarker>true</DeleteMarker>
    <DeleteMarkerVersionId>5sM6lstMncqYspFVEoL</DeleteMarkerVersionId>
  </Deleted>
  <Deleted>
    <Key>images/photo2.jpg</Key>
    <VersionId>3sL4kqtJlcpXroDTDmJ</VersionId>
  </Deleted>
  <Error>
    <Key>images/photo3.jpg</Key>
    <Code>AccessDenied</Code>
    <Message>Access Denied</Message>
  </Error>
</DeleteResult>
```

---

### 5. Copy Object

**Request**:
```http
PUT /backup/photo.jpg HTTP/1.1
Host: my-backup-bucket.s3.us-east-1.amazonaws.com
x-amz-copy-source: my-bucket/images/photo.jpg
x-amz-copy-source-if-match: "d41d8cd98f00b204e9800998ecf8427e"
x-amz-metadata-directive: COPY
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<CopyObjectResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <LastModified>2024-03-15T12:00:00.000Z</LastModified>
  <ETag>"d41d8cd98f00b204e9800998ecf8427e"</ETag>
</CopyObjectResult>
```

---

### 6. List Objects (v2)

**Request**:
```http
GET /?list-type=2&prefix=images/&max-keys=100&delimiter=/ HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Name>my-bucket</Name>
  <Prefix>images/</Prefix>
  <Delimiter>/</Delimiter>
  <KeyCount>3</KeyCount>
  <MaxKeys>100</MaxKeys>
  <IsTruncated>false</IsTruncated>
  <CommonPrefixes>
    <Prefix>images/thumbnails/</Prefix>
  </CommonPrefixes>
  <Contents>
    <Key>images/photo1.jpg</Key>
    <LastModified>2024-03-15T12:00:00.000Z</LastModified>
    <ETag>"d41d8cd98f00b204e9800998ecf8427e"</ETag>
    <Size>2458624</Size>
    <StorageClass>STANDARD</StorageClass>
  </Contents>
  <Contents>
    <Key>images/photo2.jpg</Key>
    <LastModified>2024-03-14T10:30:00.000Z</LastModified>
    <ETag>"e4b0d55299gb2c150bgbg5d9997gc92528bf52f5750c935db596980c8963c956"</ETag>
    <Size>1843200</Size>
    <StorageClass>STANDARD</StorageClass>
  </Contents>
</ListBucketResult>
```

#### Paginated List (Continuation)

**Request** (with continuation token):
```http
GET /?list-type=2&prefix=logs/&max-keys=1000&continuation-token=1ueGcxLPRx1Tr HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
```

---

### 7. List Object Versions

**Request**:
```http
GET /?versions&prefix=images/photo.jpg HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListVersionsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Name>my-bucket</Name>
  <Prefix>images/photo.jpg</Prefix>
  <KeyMarker></KeyMarker>
  <VersionIdMarker></VersionIdMarker>
  <MaxKeys>1000</MaxKeys>
  <IsTruncated>false</IsTruncated>
  <Version>
    <Key>images/photo.jpg</Key>
    <VersionId>3sL4kqtJlcpXroDTDmJ.Hmq7KF.Zqdsv</VersionId>
    <IsLatest>true</IsLatest>
    <LastModified>2024-03-15T12:00:00.000Z</LastModified>
    <ETag>"d41d8cd98f00b204e9800998ecf8427e"</ETag>
    <Size>2458624</Size>
    <StorageClass>STANDARD</StorageClass>
    <Owner>
      <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
      <DisplayName>admin@company.com</DisplayName>
    </Owner>
  </Version>
  <Version>
    <Key>images/photo.jpg</Key>
    <VersionId>2rK3jpsKkcnWrnCTCmL.Flo6JE.Ypbrt</VersionId>
    <IsLatest>false</IsLatest>
    <LastModified>2024-03-10T08:00:00.000Z</LastModified>
    <ETag>"a31c8bc97e11a205d8889809dcf8326c"</ETag>
    <Size>2350080</Size>
    <StorageClass>STANDARD</StorageClass>
    <Owner>
      <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
      <DisplayName>admin@company.com</DisplayName>
    </Owner>
  </Version>
  <DeleteMarker>
    <Key>images/photo.jpg</Key>
    <VersionId>1qJ2hnoJjamVmoCRBlK.Dlp5HD.Xocqu</VersionId>
    <IsLatest>false</IsLatest>
    <LastModified>2024-03-08T14:00:00.000Z</LastModified>
    <Owner>
      <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
      <DisplayName>admin@company.com</DisplayName>
    </Owner>
  </DeleteMarker>
</ListVersionsResult>
```

---

## 📤 Multipart Upload Operations

### Multipart Upload Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      MULTIPART UPLOAD FLOW                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   1. INITIATE                2. UPLOAD PARTS          3. COMPLETE        │
│   ══════════                 ═════════════════        ══════════         │
│                                                                          │
│   ┌─────────────┐            ┌─────────────┐          ┌─────────────┐   │
│   │ POST        │            │ PUT Part 1  │          │ POST        │   │
│   │ ?uploads    │ ─────►     │ PUT Part 2  │ ─────►   │ ?uploadId=  │   │
│   │             │            │ PUT Part 3  │          │ Complete    │   │
│   │ Returns:    │            │ ...         │          │             │   │
│   │ UploadId    │            │ PUT Part N  │          │ Final ETag  │   │
│   └─────────────┘            └─────────────┘          └─────────────┘   │
│                                    │                                     │
│                                    │ (Can be parallel)                   │
│                                    │ (Can be retried)                    │
│                                    │ (5MB - 5GB each)                    │
│                                                                          │
│   Constraints:                                                           │
│   • Max 10,000 parts                                                     │
│   • Max 5TB total                                                        │
│   • Part size: 5MB - 5GB (last part can be smaller)                     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1. Initiate Multipart Upload

**Request**:
```http
POST /videos/large-movie.mp4?uploads HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: video/mp4
x-amz-storage-class: STANDARD
x-amz-server-side-encryption: AES256
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<InitiateMultipartUploadResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Bucket>my-bucket</Bucket>
  <Key>videos/large-movie.mp4</Key>
  <UploadId>VXBsb2FkIElEIGZvciA2aW1hZ2UuanBnIGJvdXQgdGhlIGVsc2V3aGVyZS5t</UploadId>
</InitiateMultipartUploadResult>
```

---

### 2. Upload Part

**Request**:
```http
PUT /videos/large-movie.mp4?partNumber=1&uploadId=VXBsb2FkIElEIGZvciA2aW HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Length: 104857600
x-amz-content-sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

[100MB of binary video data]
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
x-amz-request-id: 4442587FB7D0A2F9
ETag: "b54357faf0632cce46e942fa68356b38"
x-amz-server-side-encryption: AES256
Date: Fri, 15 Mar 2024 12:01:00 GMT
Content-Length: 0
```

---

### 3. List Parts

**Request**:
```http
GET /videos/large-movie.mp4?uploadId=VXBsb2FkIElEIGZvciA2aW HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListPartsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Bucket>my-bucket</Bucket>
  <Key>videos/large-movie.mp4</Key>
  <UploadId>VXBsb2FkIElEIGZvciA2aW</UploadId>
  <Initiator>
    <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
    <DisplayName>admin@company.com</DisplayName>
  </Initiator>
  <StorageClass>STANDARD</StorageClass>
  <PartNumberMarker>0</PartNumberMarker>
  <NextPartNumberMarker>10</NextPartNumberMarker>
  <MaxParts>1000</MaxParts>
  <IsTruncated>false</IsTruncated>
  <Part>
    <PartNumber>1</PartNumber>
    <LastModified>2024-03-15T12:01:00.000Z</LastModified>
    <ETag>"b54357faf0632cce46e942fa68356b38"</ETag>
    <Size>104857600</Size>
  </Part>
  <Part>
    <PartNumber>2</PartNumber>
    <LastModified>2024-03-15T12:02:00.000Z</LastModified>
    <ETag>"c65468gbg1743ddf57f053gb79467c49"</ETag>
    <Size>104857600</Size>
  </Part>
  <!-- More parts... -->
</ListPartsResult>
```

---

### 4. Complete Multipart Upload

**Request**:
```http
POST /videos/large-movie.mp4?uploadId=VXBsb2FkIElEIGZvciA2aW HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
Content-Length: 450
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<CompleteMultipartUpload xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Part>
    <PartNumber>1</PartNumber>
    <ETag>"b54357faf0632cce46e942fa68356b38"</ETag>
  </Part>
  <Part>
    <PartNumber>2</PartNumber>
    <ETag>"c65468gbg1743ddf57f053gb79467c49"</ETag>
  </Part>
  <Part>
    <PartNumber>3</PartNumber>
    <ETag>"d76579chc2854eeg68g164hc80578d50"</ETag>
  </Part>
</CompleteMultipartUpload>
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<CompleteMultipartUploadResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Location>https://my-bucket.s3.us-east-1.amazonaws.com/videos/large-movie.mp4</Location>
  <Bucket>my-bucket</Bucket>
  <Key>videos/large-movie.mp4</Key>
  <ETag>"b54357faf0632cce46e942fa68356b38-3"</ETag>
</CompleteMultipartUploadResult>
```

> **Note**: Multipart ETags have the format `"hash-partCount"` (e.g., `"b54357faf0632cce46e942fa68356b38-3"`)

---

### 5. Abort Multipart Upload

**Request**:
```http
DELETE /videos/large-movie.mp4?uploadId=VXBsb2FkIElEIGZvciA2aW HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

---

### 6. List In-Progress Multipart Uploads

**Request**:
```http
GET /?uploads HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<ListMultipartUploadsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Bucket>my-bucket</Bucket>
  <KeyMarker></KeyMarker>
  <UploadIdMarker></UploadIdMarker>
  <MaxUploads>1000</MaxUploads>
  <IsTruncated>false</IsTruncated>
  <Upload>
    <Key>videos/large-movie.mp4</Key>
    <UploadId>VXBsb2FkIElEIGZvciA2aW</UploadId>
    <Initiator>
      <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
      <DisplayName>admin@company.com</DisplayName>
    </Initiator>
    <StorageClass>STANDARD</StorageClass>
    <Initiated>2024-03-15T12:00:00.000Z</Initiated>
  </Upload>
</ListMultipartUploadsResult>
```

---

## 🔒 Access Control Operations

### 1. Put Bucket Policy

**Request**:
```http
PUT /?policy HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/json
Content-Length: 560
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

{
  "Version": "2012-10-17",
  "Id": "PublicReadPolicy",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::my-bucket/public/*"]
    },
    {
      "Sid": "DenyNonHTTPS",
      "Effect": "Deny",
      "Principal": "*",
      "Action": ["s3:*"],
      "Resource": [
        "arn:aws:s3:::my-bucket",
        "arn:aws:s3:::my-bucket/*"
      ],
      "Condition": {
        "Bool": {
          "aws:SecureTransport": "false"
        }
      }
    }
  ]
}
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

---

### 2. Get Bucket Policy

**Request**:
```http
GET /?policy HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 560
x-amz-request-id: 4442587FB7D0A2F9

{
  "Version": "2012-10-17",
  "Id": "PublicReadPolicy",
  "Statement": [
    {
      "Sid": "PublicReadGetObject",
      "Effect": "Allow",
      "Principal": "*",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::my-bucket/public/*"]
    }
  ]
}
```

---

### 3. Delete Bucket Policy

**Request**:
```http
DELETE /?policy HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

---

### 4. Put Object ACL

**Request**:
```http
PUT /images/photo.jpg?acl HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<AccessControlPolicy xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Owner>
    <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
    <DisplayName>admin@company.com</DisplayName>
  </Owner>
  <AccessControlList>
    <Grant>
      <Grantee xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" 
               xsi:type="CanonicalUser">
        <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
        <DisplayName>admin@company.com</DisplayName>
      </Grantee>
      <Permission>FULL_CONTROL</Permission>
    </Grant>
    <Grant>
      <Grantee xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" 
               xsi:type="Group">
        <URI>http://acs.amazonaws.com/groups/global/AllUsers</URI>
      </Grantee>
      <Permission>READ</Permission>
    </Grant>
  </AccessControlList>
</AccessControlPolicy>
```

---

### 5. Get Object ACL

**Request**:
```http
GET /images/photo.jpg?acl HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<AccessControlPolicy xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Owner>
    <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
    <DisplayName>admin@company.com</DisplayName>
  </Owner>
  <AccessControlList>
    <Grant>
      <Grantee xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" 
               xsi:type="CanonicalUser">
        <ID>75aa57f09aa0c8caeab4f8c24e99d10f8e7faee...</ID>
        <DisplayName>admin@company.com</DisplayName>
      </Grantee>
      <Permission>FULL_CONTROL</Permission>
    </Grant>
  </AccessControlList>
</AccessControlPolicy>
```

---

### 6. Put Bucket CORS

**Request**:
```http
PUT /?cors HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<CORSConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <CORSRule>
    <AllowedOrigin>https://www.example.com</AllowedOrigin>
    <AllowedMethod>GET</AllowedMethod>
    <AllowedMethod>PUT</AllowedMethod>
    <AllowedMethod>POST</AllowedMethod>
    <AllowedHeader>*</AllowedHeader>
    <ExposeHeader>ETag</ExposeHeader>
    <ExposeHeader>x-amz-meta-*</ExposeHeader>
    <MaxAgeSeconds>3600</MaxAgeSeconds>
  </CORSRule>
</CORSConfiguration>
```

---

## 🔄 Lifecycle & Replication Operations

### 1. Put Bucket Lifecycle Configuration

**Request**:
```http
PUT /?lifecycle HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<LifecycleConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Rule>
    <ID>MoveLogsToIA</ID>
    <Filter>
      <Prefix>logs/</Prefix>
    </Filter>
    <Status>Enabled</Status>
    <Transition>
      <Days>30</Days>
      <StorageClass>STANDARD_IA</StorageClass>
    </Transition>
    <Transition>
      <Days>90</Days>
      <StorageClass>GLACIER</StorageClass>
    </Transition>
    <Expiration>
      <Days>365</Days>
    </Expiration>
    <NoncurrentVersionExpiration>
      <NoncurrentDays>30</NoncurrentDays>
    </NoncurrentVersionExpiration>
    <AbortIncompleteMultipartUpload>
      <DaysAfterInitiation>7</DaysAfterInitiation>
    </AbortIncompleteMultipartUpload>
  </Rule>
</LifecycleConfiguration>
```

---

### 2. Get Bucket Lifecycle Configuration

**Request**:
```http
GET /?lifecycle HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

---

### 3. Put Bucket Replication

**Request**:
```http
PUT /?replication HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<ReplicationConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Role>arn:aws:iam::123456789012:role/S3ReplicationRole</Role>
  <Rule>
    <ID>ReplicateToDR</ID>
    <Priority>1</Priority>
    <Filter>
      <Prefix></Prefix>
    </Filter>
    <Status>Enabled</Status>
    <Destination>
      <Bucket>arn:aws:s3:::my-bucket-dr</Bucket>
      <StorageClass>STANDARD</StorageClass>
      <ReplicationTime>
        <Status>Enabled</Status>
        <Time>
          <Minutes>15</Minutes>
        </Time>
      </ReplicationTime>
      <Metrics>
        <Status>Enabled</Status>
        <EventThreshold>
          <Minutes>15</Minutes>
        </EventThreshold>
      </Metrics>
    </Destination>
    <DeleteMarkerReplication>
      <Status>Enabled</Status>
    </DeleteMarkerReplication>
  </Rule>
</ReplicationConfiguration>
```

---

### 4. Put Bucket Versioning

**Request**:
```http
PUT /?versioning HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<VersioningConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <Status>Enabled</Status>
</VersioningConfiguration>
```

---

## 🔗 Pre-signed URLs

Pre-signed URLs provide temporary, authenticated access to objects without requiring API credentials.

### Generating a Pre-signed URL

```python
# Pseudo-code for generating pre-signed URL
def generate_presigned_url(
    bucket: str,
    key: str,
    method: str,          # GET or PUT
    expires_in: int,      # seconds (max 7 days for IAM, 36 hours for STS)
    content_type: str = None
) -> str:
    
    # Build canonical request
    expiration = current_time + expires_in
    credential_scope = f"{date}/{region}/s3/aws4_request"
    
    # Query parameters
    params = {
        "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
        "X-Amz-Credential": f"{access_key}/{credential_scope}",
        "X-Amz-Date": iso_timestamp,
        "X-Amz-Expires": expires_in,
        "X-Amz-SignedHeaders": "host",
    }
    
    # Calculate signature
    string_to_sign = create_string_to_sign(method, bucket, key, params)
    signature = calculate_signature(string_to_sign, secret_key)
    
    params["X-Amz-Signature"] = signature
    
    return f"https://{bucket}.s3.{region}.amazonaws.com/{key}?{urlencode(params)}"
```

### Pre-signed GET URL Example

```
https://my-bucket.s3.us-east-1.amazonaws.com/images/photo.jpg?
  X-Amz-Algorithm=AWS4-HMAC-SHA256&
  X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20240315%2Fus-east-1%2Fs3%2Faws4_request&
  X-Amz-Date=20240315T120000Z&
  X-Amz-Expires=3600&
  X-Amz-SignedHeaders=host&
  X-Amz-Signature=fe5f80f77d5fa3beca038a248ff027d0445342fe2855ddc963176630326f1024
```

### Pre-signed PUT URL Example

For uploads, you can also specify content constraints:

```
https://my-bucket.s3.us-east-1.amazonaws.com/uploads/document.pdf?
  X-Amz-Algorithm=AWS4-HMAC-SHA256&
  X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20240315%2Fus-east-1%2Fs3%2Faws4_request&
  X-Amz-Date=20240315T120000Z&
  X-Amz-Expires=900&
  X-Amz-SignedHeaders=host%3Bcontent-type&
  X-Amz-Signature=abc123...
```

**Using the pre-signed PUT URL**:
```http
PUT /uploads/document.pdf?X-Amz-Algorithm=... HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/pdf
Content-Length: 1048576

[PDF binary data]
```

### Pre-signed URL Constraints

| Credential Type | Max Expiration | Use Case |
|-----------------|----------------|----------|
| IAM User | 7 days (604800s) | Long-lived sharing |
| STS Temporary | 36 hours | Short-term access |
| Session Token | Session duration | Federated users |

---

## 🏷️ Tagging Operations

### 1. Put Object Tags

**Request**:
```http
PUT /images/photo.jpg?tagging HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
Content-Type: application/xml
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...

<?xml version="1.0" encoding="UTF-8"?>
<Tagging xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <TagSet>
    <Tag>
      <Key>Environment</Key>
      <Value>production</Value>
    </Tag>
    <Tag>
      <Key>Project</Key>
      <Value>website-redesign</Value>
    </Tag>
    <Tag>
      <Key>CostCenter</Key>
      <Value>12345</Value>
    </Tag>
  </TagSet>
</Tagging>
```

---

### 2. Get Object Tags

**Request**:
```http
GET /images/photo.jpg?tagging HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (200 OK):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<Tagging xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
  <TagSet>
    <Tag>
      <Key>Environment</Key>
      <Value>production</Value>
    </Tag>
    <Tag>
      <Key>Project</Key>
      <Value>website-redesign</Value>
    </Tag>
  </TagSet>
</Tagging>
```

---

### 3. Delete Object Tags

**Request**:
```http
DELETE /images/photo.jpg?tagging HTTP/1.1
Host: my-bucket.s3.us-east-1.amazonaws.com
x-amz-date: 20240315T120000Z
Authorization: AWS4-HMAC-SHA256 Credential=...
```

**Response** (204 No Content):
```http
HTTP/1.1 204 No Content
x-amz-request-id: 4442587FB7D0A2F9
x-amz-version-id: 3sL4kqtJlcpXroDTDmJ
Date: Fri, 15 Mar 2024 12:00:00 GMT
```

---

## ❌ Error Codes

### Client Errors (4xx)

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `AccessDenied` | 403 | Access denied |
| `AccountProblem` | 403 | Account issue preventing operation |
| `BucketAlreadyExists` | 409 | Bucket name already taken globally |
| `BucketAlreadyOwnedByYou` | 409 | You already own this bucket |
| `BucketNotEmpty` | 409 | Cannot delete non-empty bucket |
| `EntityTooLarge` | 400 | PUT exceeds maximum allowed size |
| `EntityTooSmall` | 400 | PUT is below minimum size |
| `ExpiredToken` | 400 | Security token has expired |
| `InvalidAccessKeyId` | 403 | Access key doesn't exist |
| `InvalidArgument` | 400 | Invalid argument value |
| `InvalidBucketName` | 400 | Bucket name doesn't meet requirements |
| `InvalidDigest` | 400 | Content-MD5 doesn't match |
| `InvalidPart` | 400 | Part doesn't exist |
| `InvalidPartOrder` | 400 | Parts not in ascending order |
| `InvalidRange` | 416 | Range cannot be satisfied |
| `InvalidRequest` | 400 | Request is malformed |
| `InvalidSecurity` | 403 | Security credentials invalid |
| `InvalidStorageClass` | 400 | Invalid storage class |
| `InvalidURI` | 400 | Could not parse the URI |
| `KeyTooLongError` | 400 | Key exceeds 1024 bytes |
| `MalformedPolicy` | 400 | Policy document is invalid |
| `MalformedXML` | 400 | XML is malformed |
| `MaxMessageLengthExceeded` | 400 | Request too large |
| `MaxPostPreDataLengthExceeded` | 400 | POST form fields too large |
| `MetadataTooLarge` | 400 | Metadata headers exceed limit |
| `MethodNotAllowed` | 405 | Method not allowed |
| `MissingContentLength` | 411 | Content-Length required |
| `MissingRequestBodyError` | 400 | Empty request body |
| `MissingSecurityHeader` | 400 | Required security header missing |
| `NoSuchBucket` | 404 | Bucket doesn't exist |
| `NoSuchKey` | 404 | Object doesn't exist |
| `NoSuchLifecycleConfiguration` | 404 | No lifecycle configuration |
| `NoSuchUpload` | 404 | Multipart upload doesn't exist |
| `NoSuchVersion` | 404 | Version doesn't exist |
| `NotSignedUp` | 403 | Account not signed up for S3 |
| `PreconditionFailed` | 412 | Precondition not met |
| `RequestTimeout` | 400 | Socket connection timeout |
| `SignatureDoesNotMatch` | 403 | Signature verification failed |
| `TooManyBuckets` | 400 | Bucket limit exceeded |
| `UnexpectedContent` | 400 | Request has body when not expected |

### Server Errors (5xx)

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `InternalError` | 500 | Internal server error |
| `NotImplemented` | 501 | Feature not implemented |
| `ServiceUnavailable` | 503 | Service temporarily unavailable |
| `SlowDown` | 503 | Reduce request rate |

---

## 📊 API Summary Table

| Category | Operation | Method | Path | Query |
|----------|-----------|--------|------|-------|
| **Bucket** | Create | PUT | / | - |
| | Delete | DELETE | / | - |
| | List All | GET | / | - |
| | Head | HEAD | / | - |
| | Get Location | GET | / | ?location |
| **Object** | Put | PUT | /{key} | - |
| | Get | GET | /{key} | - |
| | Head | HEAD | /{key} | - |
| | Delete | DELETE | /{key} | - |
| | Delete Multiple | POST | / | ?delete |
| | Copy | PUT | /{key} | x-amz-copy-source |
| | List | GET | / | ?list-type=2 |
| | List Versions | GET | / | ?versions |
| **Multipart** | Initiate | POST | /{key} | ?uploads |
| | Upload Part | PUT | /{key} | ?partNumber=&uploadId= |
| | List Parts | GET | /{key} | ?uploadId= |
| | Complete | POST | /{key} | ?uploadId= |
| | Abort | DELETE | /{key} | ?uploadId= |
| | List Uploads | GET | / | ?uploads |
| **ACL** | Get Bucket | GET | / | ?acl |
| | Put Bucket | PUT | / | ?acl |
| | Get Object | GET | /{key} | ?acl |
| | Put Object | PUT | /{key} | ?acl |
| **Policy** | Get | GET | / | ?policy |
| | Put | PUT | / | ?policy |
| | Delete | DELETE | / | ?policy |
| **Versioning** | Get | GET | / | ?versioning |
| | Put | PUT | / | ?versioning |
| **Lifecycle** | Get | GET | / | ?lifecycle |
| | Put | PUT | / | ?lifecycle |
| | Delete | DELETE | / | ?lifecycle |
| **Replication** | Get | GET | / | ?replication |
| | Put | PUT | / | ?replication |
| | Delete | DELETE | / | ?replication |
| **Tags** | Get Object | GET | /{key} | ?tagging |
| | Put Object | PUT | /{key} | ?tagging |
| | Delete Object | DELETE | /{key} | ?tagging |
| **CORS** | Get | GET | / | ?cors |
| | Put | PUT | / | ?cors |
| | Delete | DELETE | / | ?cors |

---

*[← Previous: Requirements & Entities](./01-requirements-and-entities.md) | [Next: Basic HLD →](./03-basic-hld.md)*












