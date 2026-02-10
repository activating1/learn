# 🔬 Deep Dive #4: Large Object Handling

*[← Previous: Metadata at Scale](./04c-deep-dive-metadata.md) | [Next: Caching Strategy →](./04e-deep-dive-caching.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Naive Approach: Single PUT](#-naive-approach-single-put)
3. [Optimized Solution: Multipart Upload](#-optimized-solution-multipart-upload)
4. [Streaming Architecture](#-streaming-architecture)
5. [Part Management](#-part-management)
6. [Implementation Details](#-implementation-details)
7. [Performance Analysis](#-performance-analysis)
8. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we handle uploads of objects up to **5 TB** with:

1. **No memory exhaustion** - Can't buffer 5TB in RAM
2. **Resumable uploads** - Network failures shouldn't restart from zero
3. **Parallel upload** - Utilize available bandwidth
4. **Fast completion** - Don't block on final assembly
5. **Checksum validation** - Ensure data integrity

### Scale Context

| Object Size | Upload Time (100MB/s) | Memory if Buffered | Failure Cost |
|-------------|----------------------|-------------------|--------------|
| 100 MB | 1 second | 100 MB | Low |
| 1 GB | 10 seconds | 1 GB | Medium |
| 100 GB | 17 minutes | Impossible | High |
| 1 TB | 2.8 hours | Impossible | Very High |
| 5 TB | 14 hours | Impossible | Catastrophic |

---

## ❌ Naive Approach: Single PUT

### The Problem

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    SINGLE PUT - THE PROBLEMS                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Attempt: PUT 5TB object in single request                             │
│                                                                          │
│   Client ──────────────────────────────────────► API Server             │
│            5TB upload (14 hours at 100MB/s)                             │
│                                                                          │
│                                                                          │
│   PROBLEM 1: MEMORY EXHAUSTION                                          │
│   ═══════════════════════════                                            │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ API Server Memory: 32 GB                                         │   │
│   │ Object Size: 5 TB = 5,000 GB                                     │   │
│   │                                                                  │   │
│   │ Option A: Buffer entire object → OUT OF MEMORY                  │   │
│   │ Option B: Stream to disk → 5TB temp storage per request!        │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   PROBLEM 2: HTTP TIMEOUT                                                │
│   ═══════════════════════                                                │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Load balancer timeout: 60 seconds                                │   │
│   │ API gateway timeout: 30 seconds                                  │   │
│   │ Upload time for 5TB: 14 hours                                    │   │
│   │                                                                  │   │
│   │ Result: Connection terminated long before completion            │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   PROBLEM 3: NO RESUMABILITY                                            │
│   ══════════════════════════                                             │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Scenario:                                                        │   │
│   │ • Started upload at 9:00 AM                                      │   │
│   │ • Uploaded 4.5 TB by 10:00 PM (13 hours)                        │   │
│   │ • Network hiccup at 90% completion                               │   │
│   │ • Connection drops                                               │   │
│   │                                                                  │   │
│   │ Result: Start over from 0%. Waste 13 hours of upload.          │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   PROBLEM 4: NO PARALLEL UPLOAD                                         │
│   ═════════════════════════════                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Single TCP connection: Limited by congestion window             │   │
│   │ Available bandwidth: 1 Gbps = 125 MB/s                          │   │
│   │ Single stream achievable: ~50 MB/s (TCP overhead)               │   │
│   │                                                                  │   │
│   │ Wasted bandwidth: 75 MB/s (60%)                                 │   │
│   │ Time wasted for 5TB: ~8 additional hours                        │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## ✅ Optimized Solution: Multipart Upload

### Concept

Split large objects into smaller **parts** that are uploaded independently, then combined server-side.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      MULTIPART UPLOAD FLOW                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   5 TB Object → 50,000 parts × 100 MB each                              │
│                                                                          │
│                                                                          │
│   PHASE 1: INITIATE                                                      │
│   ═════════════════                                                      │
│                                                                          │
│   Client ──► POST /bucket/key?uploads ──► Server                        │
│                                                                          │
│   Response: { "UploadId": "abc123..." }                                 │
│                                                                          │
│   • Creates upload session                                               │
│   • Allocates tracking state                                            │
│   • Returns unique upload ID                                            │
│                                                                          │
│                                                                          │
│   PHASE 2: UPLOAD PARTS (Parallel)                                       │
│   ════════════════════════════════                                       │
│                                                                          │
│   ┌─────────┐                                          ┌─────────────┐  │
│   │ Thread 1│──► PUT ?partNumber=1&uploadId=abc ─────► │ Storage     │  │
│   ├─────────┤      100MB, Returns ETag                 │   Node A    │  │
│   │ Thread 2│──► PUT ?partNumber=2&uploadId=abc ─────► ├─────────────┤  │
│   ├─────────┤      100MB, Returns ETag                 │ Storage     │  │
│   │ Thread 3│──► PUT ?partNumber=3&uploadId=abc ─────► │   Node B    │  │
│   ├─────────┤      100MB, Returns ETag                 ├─────────────┤  │
│   │   ...   │                                          │ Storage     │  │
│   ├─────────┤                                          │   Node C    │  │
│   │Thread 10│──► PUT ?partNumber=10&uploadId=abc ────► │             │  │
│   └─────────┘      100MB, Returns ETag                 └─────────────┘  │
│                                                                          │
│   • Parts uploaded in parallel (10-100 connections)                     │
│   • Each part goes to storage nodes (erasure coded)                     │
│   • Part ETags returned for verification                                │
│   • Failed parts can be retried independently                           │
│                                                                          │
│                                                                          │
│   PHASE 3: COMPLETE                                                      │
│   ═════════════════                                                      │
│                                                                          │
│   Client ──► POST /bucket/key?uploadId=abc                              │
│                                                                          │
│   Body: [                                                                │
│     {"PartNumber": 1, "ETag": "aaa..."},                                │
│     {"PartNumber": 2, "ETag": "bbb..."},                                │
│     ...                                                                  │
│     {"PartNumber": 50000, "ETag": "zzz..."}                             │
│   ]                                                                      │
│                                                                          │
│   Server-side:                                                           │
│   • Verify all parts present and ETags match                            │
│   • Create composite object metadata                                    │
│   • Link parts as final object (no data copy!)                          │
│   • Return final ETag: "hash-50000"                                     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Part Size Recommendations

| Total Object Size | Recommended Part Size | Number of Parts | Parallel Streams |
|-------------------|----------------------|-----------------|------------------|
| 100 MB - 1 GB | 5-10 MB | 10-100 | 5-10 |
| 1 GB - 10 GB | 50-100 MB | 10-100 | 10-20 |
| 10 GB - 100 GB | 100-200 MB | 50-500 | 20-50 |
| 100 GB - 1 TB | 100-500 MB | 200-2000 | 50-100 |
| 1 TB - 5 TB | 100 MB - 1 GB | 1000-10000 | 100+ |

**Constraints**:
- Minimum part size: 5 MB (except last part)
- Maximum part size: 5 GB
- Maximum parts: 10,000
- Maximum object size: 5 TB

---

## 🌊 Streaming Architecture

### Zero-Copy Data Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    STREAMING DATA FLOW                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Client                API Server              Storage Nodes            │
│     │                       │                        │                   │
│     │   HTTP PUT            │                        │                   │
│     │   Transfer-Encoding:  │                        │                   │
│     │   chunked             │                        │                   │
│     │ ═══════════════════►  │                        │                   │
│     │                       │                        │                   │
│     │   [Chunk 1: 64KB]     │                        │                   │
│     │ ─────────────────────►│                        │                   │
│     │                       │──► Hash chunk          │                   │
│     │                       │──► Buffer (64KB)       │                   │
│     │                       │═════════════════════════►                  │
│     │                       │    Forward to nodes    │                   │
│     │                       │                        │                   │
│     │   [Chunk 2: 64KB]     │                        │                   │
│     │ ─────────────────────►│                        │                   │
│     │                       │══════════════════════════►                 │
│     │                       │                        │                   │
│     │         ...           │         ...            │                   │
│     │                       │                        │                   │
│     │   [Final Chunk]       │                        │                   │
│     │ ─────────────────────►│                        │                   │
│     │                       │══════════════════════════►                 │
│     │                       │                        │                   │
│     │                       │   ACK from all nodes  │                   │
│     │                       │◄═════════════════════════                 │
│     │   200 OK + ETag       │                        │                   │
│     │ ◄─────────────────────│                        │                   │
│                                                                          │
│                                                                          │
│   Memory Usage:                                                          │
│   ═════════════                                                          │
│   • Buffer size: 64KB - 1MB (configurable)                              │
│   • Max concurrent uploads: 10,000                                       │
│   • Total memory: 10,000 × 1MB = 10GB                                   │
│   • NOT 10,000 × 100MB = 1TB (if buffering parts)                       │
│                                                                          │
│                                                                          │
│   Key Technique: Pipe data through, don't buffer                        │
│   ═══════════════════════════════════════════════                        │
│   • Read from client socket                                             │
│   • Compute rolling hash                                                │
│   • Write to storage nodes immediately                                  │
│   • Never hold more than buffer size in memory                          │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Parallel Erasure Coding

For large parts, erasure coding is applied in a streaming fashion:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 STREAMING ERASURE CODING                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Input: 100 MB part                                                     │
│   Encoding: RS(12, 4) with 1MB stripe size                              │
│                                                                          │
│                                                                          │
│   Stripe 1 (12 MB input):                                               │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ D1 │ D2 │ D3 │ D4 │ D5 │ D6 │ D7 │ D8 │ D9 │D10│D11│D12│        │   │
│   │ 1M │ 1M │ 1M │ 1M │ 1M │ 1M │ 1M │ 1M │ 1M │1M │1M │1M │        │   │
│   └────────────────────────┬────────────────────────────────────────┘   │
│                            │ Encode (streaming)                          │
│                            ▼                                             │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ D1 │...│D12│ P1 │ P2 │ P3 │ P4 │                                │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│        │      │     │     │     │     │                                  │
│        ▼      ▼     ▼     ▼     ▼     ▼                                  │
│   ┌──────┐┌──────┐┌──────┐┌──────┐┌──────┐┌──────┐                      │
│   │Node 1││Node 2││......││Node13││Node14││......│                      │
│   └──────┘└──────┘└──────┘└──────┘└──────┘└──────┘                      │
│                                                                          │
│   Stripe 2 (next 12 MB):                                                │
│   ... Same process ...                                                  │
│                                                                          │
│   Stripe 8 (final 4 MB, padded):                                        │
│   ... Same process ...                                                  │
│                                                                          │
│                                                                          │
│   Total output: 100 MB × (16/12) = 133 MB across 16 nodes              │
│   Each node receives: 133 MB / 16 = 8.3 MB                              │
│   Memory per stripe: 16 MB (one stripe at a time)                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 📦 Part Management

### Part Storage

Each part is stored as an independent object with erasure coding:

```python
@dataclass
class PartMetadata:
    """
    Metadata for a single part of a multipart upload.
    """
    upload_id: str
    part_number: int
    size: int
    etag: str  # MD5 hash of part content
    
    # Storage location (erasure coded fragments)
    encoding: str  # "RS_12_4"
    fragments: List[FragmentLocation]
    
    # Timestamps
    uploaded_at: int
    expires_at: int  # For cleanup of incomplete uploads


@dataclass
class MultipartUploadState:
    """
    Tracks state of an in-progress multipart upload.
    """
    upload_id: str
    bucket: str
    object_key: str
    
    # Configuration
    storage_class: str
    encryption: Optional[EncryptionConfig]
    
    # Status
    initiated_at: int
    parts: Dict[int, PartMetadata]  # part_number -> metadata
    
    # For cleanup
    expires_at: int  # Auto-abort after 7 days by default
```

### Efficient Part Completion

The key insight: **Don't copy data during completion**. Instead, create a logical object from existing parts.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                  ZERO-COPY COMPLETION                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   NAIVE APPROACH (Wrong):                                               │
│   ═══════════════════════                                                │
│                                                                          │
│   Complete Multipart:                                                    │
│   1. Read Part 1 from storage         (100 MB read)                     │
│   2. Read Part 2 from storage         (100 MB read)                     │
│   3. ...                                                                 │
│   4. Read Part 50000 from storage     (100 MB read)                     │
│   5. Concatenate all parts            (5 TB in memory!!)                │
│   6. Write final object               (5 TB write)                      │
│                                                                          │
│   Time: 14+ hours for 5TB                                               │
│   Memory: Impossible                                                     │
│                                                                          │
│                                                                          │
│   OPTIMIZED APPROACH:                                                    │
│   ═══════════════════                                                    │
│                                                                          │
│   Complete Multipart:                                                    │
│   1. Verify all part ETags            (metadata only)                   │
│   2. Create composite object metadata:                                  │
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ ObjectMetadata:                                                  │   │
│   │   bucket: "my-bucket"                                            │   │
│   │   key: "large-video.mp4"                                        │   │
│   │   size: 5,000,000,000,000  (5 TB)                               │   │
│   │   etag: "abc123-50000"                                          │   │
│   │   object_type: "COMPOSITE"                                       │   │
│   │   parts: [                                                       │   │
│   │     { range: 0-100MB, part_ref: "upload/abc/part/1" },          │   │
│   │     { range: 100MB-200MB, part_ref: "upload/abc/part/2" },      │   │
│   │     ...                                                          │   │
│   │     { range: 4.99TB-5TB, part_ref: "upload/abc/part/50000" }    │   │
│   │   ]                                                              │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   3. Atomically publish object metadata                                 │
│   4. Mark parts as "committed" (not deletable)                          │
│   5. Return success to client                                           │
│                                                                          │
│   Time: < 1 second (metadata only!)                                     │
│   Memory: Negligible                                                     │
│                                                                          │
│                                                                          │
│   READ HANDLING:                                                         │
│   ═══════════════                                                        │
│                                                                          │
│   GET /bucket/large-video.mp4                                           │
│   Range: bytes=150000000-160000000  (150MB-160MB)                       │
│                                                                          │
│   1. Load object metadata (composite)                                   │
│   2. Find parts covering range:                                         │
│      - Part 2 (100MB-200MB) contains this range                        │
│   3. Read from part 2's fragments, offset 50MB                          │
│   4. Stream to client                                                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 💻 Implementation Details

### Multipart Upload Service

```python
class MultipartUploadService:
    """
    Manages multipart upload lifecycle.
    """
    
    def __init__(self):
        self.metadata_store = MetadataStore()
        self.fragment_distributor = FragmentDistributor()
        self.upload_cache = LRUCache(max_size=100_000)
    
    async def initiate_upload(
        self,
        bucket: str,
        key: str,
        storage_class: str = "STANDARD",
        encryption: EncryptionConfig = None
    ) -> str:
        """
        Initialize a new multipart upload session.
        """
        upload_id = generate_upload_id()
        
        state = MultipartUploadState(
            upload_id=upload_id,
            bucket=bucket,
            object_key=key,
            storage_class=storage_class,
            encryption=encryption,
            initiated_at=int(time.time()),
            parts={},
            expires_at=int(time.time()) + 7 * 24 * 3600  # 7 days
        )
        
        # Persist state
        await self.metadata_store.put_upload_state(state)
        
        return upload_id
    
    async def upload_part(
        self,
        upload_id: str,
        part_number: int,
        data_stream: AsyncIterator[bytes],
        content_length: int
    ) -> str:
        """
        Upload a single part with streaming.
        """
        # Validate
        if part_number < 1 or part_number > 10_000:
            raise InvalidPartNumber()
        
        state = await self._get_upload_state(upload_id)
        
        # Stream to storage with erasure coding
        hasher = hashlib.md5()
        fragment_locs = await self.fragment_distributor.store_streaming(
            key=f"uploads/{upload_id}/parts/{part_number}",
            data_stream=self._hash_wrapper(data_stream, hasher),
            size=content_length
        )
        
        etag = hasher.hexdigest()
        
        # Update part metadata
        part_meta = PartMetadata(
            upload_id=upload_id,
            part_number=part_number,
            size=content_length,
            etag=etag,
            encoding="RS_12_4",
            fragments=fragment_locs,
            uploaded_at=int(time.time()),
            expires_at=state.expires_at
        )
        
        await self.metadata_store.put_part(part_meta)
        
        return etag
    
    async def complete_upload(
        self,
        upload_id: str,
        parts: List[PartInfo]  # [(part_number, etag), ...]
    ) -> ObjectMetadata:
        """
        Complete multipart upload - creates composite object.
        """
        state = await self._get_upload_state(upload_id)
        
        # Validate parts
        total_size = 0
        composite_parts = []
        
        for part_info in sorted(parts, key=lambda p: p.part_number):
            stored_part = await self.metadata_store.get_part(
                upload_id, part_info.part_number
            )
            
            if not stored_part:
                raise NoSuchPart(part_info.part_number)
            
            if stored_part.etag != part_info.etag:
                raise ETagMismatch(part_info.part_number)
            
            composite_parts.append(CompositePartRef(
                part_number=part_info.part_number,
                byte_offset=total_size,
                size=stored_part.size,
                part_key=f"uploads/{upload_id}/parts/{part_info.part_number}",
                etag=stored_part.etag
            ))
            
            total_size += stored_part.size
        
        # Validate part sizes (all except last must be >= 5MB)
        for i, part in enumerate(composite_parts[:-1]):
            if part.size < 5 * 1024 * 1024:
                raise PartTooSmall(part.part_number)
        
        # Create composite object (ZERO DATA COPY!)
        final_etag = self._compute_multipart_etag(parts)
        
        object_metadata = ObjectMetadata(
            bucket=state.bucket,
            object_key=state.object_key,
            version_id=generate_version_id(),
            size=total_size,
            etag=final_etag,
            storage_class=state.storage_class,
            encryption=state.encryption,
            object_type="COMPOSITE",
            composite_parts=composite_parts,
            created_at=int(time.time()),
            is_latest=True
        )
        
        # Atomically publish object
        await self.metadata_store.put_object(object_metadata)
        
        # Mark upload as complete (parts now referenced by object)
        await self.metadata_store.complete_upload(upload_id)
        
        return object_metadata
    
    def _compute_multipart_etag(self, parts: List[PartInfo]) -> str:
        """
        Compute ETag for multipart object.
        Format: "{md5_of_md5s}-{part_count}"
        """
        md5_concat = b''.join(
            bytes.fromhex(p.etag.strip('"'))
            for p in parts
        )
        final_md5 = hashlib.md5(md5_concat).hexdigest()
        return f'"{final_md5}-{len(parts)}"'
```

### Reading Composite Objects

```python
class ObjectReadService:
    """
    Handles reading objects, including composite multipart objects.
    """
    
    async def get_object(
        self,
        bucket: str,
        key: str,
        range_header: Optional[str] = None
    ) -> AsyncIterator[bytes]:
        """
        Stream object content, handling range requests and composite objects.
        """
        metadata = await self.metadata_store.get_object(bucket, key)
        
        if not metadata:
            raise NoSuchKey()
        
        # Parse range if provided
        start, end = self._parse_range(range_header, metadata.size)
        
        if metadata.object_type == "COMPOSITE":
            async for chunk in self._read_composite(metadata, start, end):
                yield chunk
        else:
            async for chunk in self._read_simple(metadata, start, end):
                yield chunk
    
    async def _read_composite(
        self,
        metadata: ObjectMetadata,
        start: int,
        end: int
    ) -> AsyncIterator[bytes]:
        """
        Read from composite object by resolving part references.
        """
        for part in metadata.composite_parts:
            part_start = part.byte_offset
            part_end = part.byte_offset + part.size
            
            # Skip parts before our range
            if part_end <= start:
                continue
            
            # Stop after our range
            if part_start >= end:
                break
            
            # Calculate offsets within this part
            read_start = max(0, start - part_start)
            read_end = min(part.size, end - part_start)
            
            # Read from part's fragments
            async for chunk in self.fragment_distributor.read_streaming(
                key=part.part_key,
                start=read_start,
                end=read_end
            ):
                yield chunk
```

---

## 📊 Performance Analysis

### Upload Performance

| Configuration | Throughput | Time for 1TB | Time for 5TB |
|---------------|-----------|--------------|--------------|
| Single stream | 50 MB/s | 5.5 hours | 27.5 hours |
| 10 parallel streams | 300 MB/s | 55 minutes | 4.6 hours |
| 50 parallel streams | 800 MB/s | 21 minutes | 1.7 hours |
| 100 parallel streams | 1 GB/s | 17 minutes | 1.4 hours |

### Memory Usage

| Approach | Memory per Upload | 1000 Concurrent Uploads |
|----------|------------------|------------------------|
| Full buffering | Object size | Impossible |
| Streaming (64KB buffer) | 64 KB | 64 MB |
| Streaming (1MB buffer) | 1 MB | 1 GB |

### Completion Time

| Approach | Time for 5TB Object |
|----------|---------------------|
| Full concatenation | 14+ hours |
| Zero-copy metadata | < 1 second |

---

## 🏗️ Architecture Improvement

### Before: Buffered Upload

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           BEFORE                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Client ══════════════════════════════► API Server                     │
│           Single 5TB upload              ┌─────────────────────┐        │
│                                          │                     │        │
│                                          │  Buffer: 5TB !!     │        │
│                                          │  (Impossible)       │        │
│                                          │                     │        │
│                                          └─────────────────────┘        │
│                                                    │                     │
│                                                    ▼                     │
│                                          ┌─────────────────────┐        │
│                                          │    Storage Nodes    │        │
│                                          │   (Single write)    │        │
│                                          └─────────────────────┘        │
│                                                                          │
│   Problems:                                                              │
│   • Impossible memory requirements                                      │
│   • No parallelism                                                      │
│   • No resumability                                                     │
│   • 27+ hour upload time                                                │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### After: Multipart Streaming Upload

```
┌─────────────────────────────────────────────────────────────────────────┐
│                            AFTER                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                      CLIENT SDK                                  │   │
│   │                                                                  │   │
│   │   5TB File ──► Split into 100MB parts ──► Upload Manager        │   │
│   │                                                                  │   │
│   └──────────────────────────┬──────────────────────────────────────┘   │
│                              │                                           │
│            ┌─────────────────┼─────────────────┐                        │
│            │                 │                 │                        │
│            ▼                 ▼                 ▼                        │
│    ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                │
│    │   Part 1     │  │   Part 2     │  │   Part N     │  (Parallel)   │
│    │   100 MB     │  │   100 MB     │  │   100 MB     │                │
│    └──────┬───────┘  └──────┬───────┘  └──────┬───────┘                │
│           │                 │                 │                         │
│           ▼                 ▼                 ▼                         │
│    ┌─────────────────────────────────────────────────────────────────┐ │
│    │                    API SERVER POOL                               │ │
│    │                                                                  │ │
│    │   ┌────────────┐   ┌────────────┐   ┌────────────┐              │ │
│    │   │ Streaming  │   │ Streaming  │   │ Streaming  │              │ │
│    │   │ Buffer:1MB │   │ Buffer:1MB │   │ Buffer:1MB │              │ │
│    │   └─────┬──────┘   └─────┬──────┘   └─────┬──────┘              │ │
│    │         │                │                │                      │ │
│    └─────────┼────────────────┼────────────────┼──────────────────────┘ │
│              │                │                │                         │
│              ▼                ▼                ▼                         │
│    ┌─────────────────────────────────────────────────────────────────┐  │
│    │                 ERASURE CODING SERVICE                          │  │
│    │                                                                  │  │
│    │    Part 1 ──► 16 fragments ──► 16 storage nodes                │  │
│    │    Part 2 ──► 16 fragments ──► 16 storage nodes                │  │
│    │    Part N ──► 16 fragments ──► 16 storage nodes                │  │
│    │                                                                  │  │
│    └─────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│                                                                          │
│    ┌─────────────────────────────────────────────────────────────────┐  │
│    │                   MULTIPART MANAGER                              │  │
│    │                                                                  │  │
│    │    Upload State: { upload_id, parts[], status }                 │  │
│    │    ┌────────────────────────────────────────┐                   │  │
│    │    │ Part 1: ✓ ETag: aaa, Size: 100MB       │                   │  │
│    │    │ Part 2: ✓ ETag: bbb, Size: 100MB       │                   │  │
│    │    │ Part 3: ⋯ (uploading)                  │                   │  │
│    │    │ ...                                     │                   │  │
│    │    │ Part 50000: ○ (pending)                │                   │  │
│    │    └────────────────────────────────────────┘                   │  │
│    │                                                                  │  │
│    │    Complete: Create composite object (0 data copy)             │  │
│    │                                                                  │  │
│    └─────────────────────────────────────────────────────────────────┘  │
│                                                                          │
│   Capabilities:                                                          │
│   • 50+ parallel upload streams                                         │
│   • 1GB/s aggregate throughput                                          │
│   • Resume from any failed part                                         │
│   • <1s completion time (zero copy)                                     │
│   • 1MB memory per stream                                               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **Max object size** | ~5 GB (practical) | 5 TB | 1000x |
| **Upload throughput** | 50 MB/s | 1 GB/s | 20x |
| **5TB upload time** | Impossible | 1.4 hours | ∞ |
| **Memory per upload** | Object size | 1 MB | 5,000,000x |
| **Resumability** | No | Yes (per part) | ✅ |
| **Completion time** | O(object size) | O(1) | ∞ |
| **Failure recovery** | Start over | Retry failed part | ✅ |

---

## 🔜 What's Next

The next deep dive covers **Caching Strategy**:

- Multi-tier caching architecture
- CDN integration for global distribution
- Cache invalidation strategies
- Hot object handling

*[← Previous: Metadata at Scale](./04c-deep-dive-metadata.md) | [Next: Caching Strategy →](./04e-deep-dive-caching.md)*












