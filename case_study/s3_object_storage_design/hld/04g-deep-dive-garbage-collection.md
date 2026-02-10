# 🔬 Deep Dive #7: Garbage Collection

*[← Previous: Consistency Model](./04f-deep-dive-consistency.md) | [Next: Final HLD →](./05-final-hld.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Sources of Orphaned Data](#-sources-of-orphaned-data)
3. [GC Strategies](#-gc-strategies)
4. [Implementation Details](#-implementation-details)
5. [Lifecycle Management](#-lifecycle-management)
6. [Performance Analysis](#-performance-analysis)
7. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we reclaim storage from orphaned and expired data while:

1. **Not deleting active data** - Safety is paramount
2. **Minimizing I/O impact** - GC shouldn't affect user traffic
3. **Handling scale** - Trillions of objects to scan
4. **Supporting lifecycle** - Automatic expiration and transitions

### Scale Context

| Metric | Value | Impact |
|--------|-------|--------|
| Total objects | 100 trillion | Can't scan all frequently |
| Failed operations/day | 10 million | Potential orphans |
| Deleted objects/day | 1 billion | Data to reclaim |
| Expired versions/day | 500 million | Version cleanup |
| Aborted multiparts/day | 10 million | Part cleanup |
| Storage waste potential | 1% of total | 100 PB at exabyte scale |

---

## 📦 Sources of Orphaned Data

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    SOURCES OF ORPHANED DATA                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   1. INCOMPLETE MULTIPART UPLOADS                                        │
│   ═══════════════════════════════                                        │
│                                                                          │
│   ┌───────────┐    ┌───────────┐    ┌───────────┐                       │
│   │ Part 1    │    │ Part 2    │    │ Part 3    │    Client crashed    │
│   │ Uploaded  │    │ Uploaded  │    │ Uploaded  │    before Complete   │
│   │ 100 MB    │    │ 100 MB    │    │ 100 MB    │    → 300 MB orphaned │
│   └───────────┘    └───────────┘    └───────────┘                       │
│                                                                          │
│                                                                          │
│   2. FAILED WRITES (PARTIAL)                                            │
│   ══════════════════════════                                             │
│                                                                          │
│   Write to 3 replicas:                                                   │
│   ┌─────────┐  ┌─────────┐  ┌─────────┐                                │
│   │ Node A  │  │ Node B  │  │ Node C  │                                │
│   │   ✓     │  │   ✓     │  │   ✗     │  ◄── Timeout                  │
│   └─────────┘  └─────────┘  └─────────┘                                │
│                     │                                                    │
│                     ▼                                                    │
│              Transaction rolled back                                     │
│              Metadata not written                                        │
│              BUT: Data on A and B still exists!                         │
│              → 200 MB orphaned                                          │
│                                                                          │
│                                                                          │
│   3. DELETED OBJECTS (ASYNC DELETION)                                   │
│   ════════════════════════════════════                                   │
│                                                                          │
│   Client: DELETE object                                                  │
│   System: Delete metadata immediately (fast response)                   │
│           Queue data deletion (background)                              │
│                                                                          │
│   If queue is lost or processing fails:                                 │
│   → Data remains without metadata reference                             │
│   → Orphaned                                                            │
│                                                                          │
│                                                                          │
│   4. OLD VERSIONS (Versioning)                                          │
│   ═════════════════════════════                                          │
│                                                                          │
│   object.txt versions:                                                   │
│   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐                   │
│   │   v1    │  │   v2    │  │   v3    │  │   v4    │                   │
│   │  1 MB   │  │  1 MB   │  │  1 MB   │  │  1 MB   │  (current)        │
│   └─────────┘  └─────────┘  └─────────┘  └─────────┘                   │
│      │            │            │                                         │
│      │            │            │                                         │
│      ▼            ▼            ▼                                         │
│   Should be deleted per lifecycle rule                                  │
│   (keep only 2 versions)                                                │
│   → 2 MB should be reclaimed                                            │
│                                                                          │
│                                                                          │
│   5. DELETE MARKERS WITHOUT DATA                                        │
│   ══════════════════════════════                                         │
│                                                                          │
│   With versioning, DELETE creates delete marker                         │
│   If all versions are later removed:                                    │
│   → Delete marker remains (orphaned metadata)                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🗑️ GC Strategies

### Strategy 1: Reference Counting

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      REFERENCE COUNTING                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Each data fragment has a reference counter:                           │
│                                                                          │
│   Fragment: bucket/key/chunk-001                                        │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  Data: [binary data...]                                          │   │
│   │  RefCount: 2                                                     │   │
│   │  References:                                                      │   │
│   │    - bucket/key:v1 (object)                                      │   │
│   │    - bucket/key:v2 (object, deduped)                             │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Operations:                                                            │
│   ════════════                                                           │
│   • Object created: RefCount++                                          │
│   • Object deleted: RefCount--                                          │
│   • RefCount == 0:  Queue for deletion                                  │
│                                                                          │
│   Pros: Simple, immediate identification of orphans                     │
│   Cons: Can't detect lost references (reference itself is orphaned)    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Strategy 2: Mark and Sweep

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       MARK AND SWEEP                                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   PHASE 1: MARK (Scan metadata, mark live data)                         │
│   ═══════════════════════════════════════════                            │
│                                                                          │
│   Scan all object metadata:                                              │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ For each object in metadata:                                     │   │
│   │   For each fragment/chunk referenced:                            │   │
│   │     Mark fragment as LIVE                                        │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Live Set (in bloom filter for space efficiency):                      │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │  [fragment-001: LIVE]                                            │   │
│   │  [fragment-002: LIVE]                                            │   │
│   │  [fragment-003: not marked]  ◄── Potentially dead               │   │
│   │  [fragment-004: LIVE]                                            │   │
│   │  [fragment-005: not marked]  ◄── Potentially dead               │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│                                                                          │
│   PHASE 2: SWEEP (Delete unmarked data)                                 │
│   ═════════════════════════════════════                                  │
│                                                                          │
│   Scan all stored fragments:                                             │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ For each fragment on disk:                                       │   │
│   │   If fragment NOT in live set:                                   │   │
│   │     If fragment age > grace_period (24h):                        │   │
│   │       Delete fragment                                            │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Grace period prevents deleting recently created data                  │
│   that might not be in metadata yet (consistency window)                │
│                                                                          │
│                                                                          │
│   Pros: Catches all orphans, including lost references                  │
│   Cons: Expensive full scan, must be done periodically                  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Strategy 3: Hybrid Approach (Recommended)

```python
class HybridGarbageCollector:
    """
    Combines reference counting for immediate cleanup
    with periodic mark-and-sweep for catching edge cases.
    """
    
    def __init__(self):
        self.ref_counter = ReferenceCounter()
        self.sweep_scheduler = SweepScheduler()
        self.deletion_queue = DeletionQueue()
    
    # Immediate cleanup via reference counting
    async def on_object_deleted(self, object_metadata: ObjectMetadata) -> None:
        """
        Called when object is deleted - decrement references.
        """
        for fragment in object_metadata.fragments:
            new_count = await self.ref_counter.decrement(fragment.id)
            
            if new_count == 0:
                # Queue for deletion after grace period
                await self.deletion_queue.add(
                    fragment_id=fragment.id,
                    delete_after=time.time() + 86400  # 24h grace
                )
    
    # Periodic sweep for catching edge cases
    async def run_sweep(self, partition: int) -> SweepResult:
        """
        Mark-and-sweep for a partition of data.
        Run daily across all partitions.
        """
        # Build live set from metadata
        live_set = BloomFilter(expected_items=1_000_000_000, fp_rate=0.01)
        
        async for object_meta in self.metadata_store.scan_partition(partition):
            for fragment in object_meta.fragments:
                live_set.add(fragment.id)
        
        # Sweep storage
        orphans_found = 0
        bytes_reclaimed = 0
        
        async for fragment in self.storage.scan_partition(partition):
            if not live_set.contains(fragment.id):
                # Not in live set - potentially orphan
                # Double-check with precise lookup (bloom filter has FPs)
                if not await self.metadata_store.fragment_referenced(fragment.id):
                    if fragment.created_at < time.time() - 86400:  # Grace period
                        await self.storage.delete_fragment(fragment.id)
                        orphans_found += 1
                        bytes_reclaimed += fragment.size
        
        return SweepResult(
            partition=partition,
            orphans_found=orphans_found,
            bytes_reclaimed=bytes_reclaimed
        )
```

---

## 💻 Implementation Details

### Multipart Upload Cleanup

```python
class MultipartUploadCleaner:
    """
    Cleans up incomplete/abandoned multipart uploads.
    """
    
    async def run_cleanup(self) -> CleanupResult:
        """
        Find and delete expired multipart uploads.
        Run hourly.
        """
        expired_count = 0
        parts_deleted = 0
        bytes_reclaimed = 0
        
        # Find uploads older than expiration threshold (default: 7 days)
        threshold = time.time() - 7 * 24 * 3600
        
        async for upload in self.metadata_store.scan_incomplete_uploads():
            if upload.initiated_at < threshold:
                # Check if there's a lifecycle rule with different expiration
                lifecycle = await self.get_bucket_lifecycle(upload.bucket)
                abort_days = lifecycle.get_abort_incomplete_days() or 7
                
                if upload.initiated_at < time.time() - abort_days * 86400:
                    # Abort this upload
                    result = await self.abort_upload(upload)
                    expired_count += 1
                    parts_deleted += result.parts_deleted
                    bytes_reclaimed += result.bytes_reclaimed
        
        return CleanupResult(
            uploads_aborted=expired_count,
            parts_deleted=parts_deleted,
            bytes_reclaimed=bytes_reclaimed
        )
    
    async def abort_upload(self, upload: MultipartUpload) -> AbortResult:
        """
        Abort a single multipart upload, cleaning up all parts.
        """
        parts_deleted = 0
        bytes_reclaimed = 0
        
        # Delete all parts
        async for part in self.metadata_store.list_parts(upload.upload_id):
            # Delete part data from storage
            await self.storage.delete_fragments(part.fragments)
            
            # Delete part metadata
            await self.metadata_store.delete_part(upload.upload_id, part.part_number)
            
            parts_deleted += 1
            bytes_reclaimed += part.size
        
        # Delete upload record
        await self.metadata_store.delete_upload(upload.upload_id)
        
        return AbortResult(
            parts_deleted=parts_deleted,
            bytes_reclaimed=bytes_reclaimed
        )
```

### Version Expiration

```python
class VersionExpirationService:
    """
    Handles automatic expiration of old object versions.
    """
    
    async def process_bucket(self, bucket: str) -> ExpirationResult:
        """
        Apply expiration rules to a bucket.
        """
        lifecycle = await self.get_bucket_lifecycle(bucket)
        if not lifecycle or not lifecycle.has_version_expiration():
            return ExpirationResult(versions_deleted=0)
        
        versions_deleted = 0
        bytes_reclaimed = 0
        
        # For each object with versions
        async for object_key in self.metadata_store.list_versioned_objects(bucket):
            versions = await self.metadata_store.list_versions(bucket, object_key)
            
            # Apply expiration rules
            for version in versions:
                if version.is_latest:
                    continue  # Never expire current version
                
                should_expire = False
                
                # Rule: Expire after N days
                if lifecycle.noncurrent_days:
                    age_days = (time.time() - version.became_noncurrent) / 86400
                    if age_days > lifecycle.noncurrent_days:
                        should_expire = True
                
                # Rule: Keep only N newer versions
                if lifecycle.newer_noncurrent_versions:
                    if version.newer_count > lifecycle.newer_noncurrent_versions:
                        should_expire = True
                
                if should_expire:
                    await self.delete_version(bucket, object_key, version.version_id)
                    versions_deleted += 1
                    bytes_reclaimed += version.size
        
        return ExpirationResult(
            versions_deleted=versions_deleted,
            bytes_reclaimed=bytes_reclaimed
        )
```

### Delete Marker Cleanup

```python
class DeleteMarkerCleaner:
    """
    Removes orphaned delete markers.
    """
    
    async def clean_bucket(self, bucket: str) -> int:
        """
        Remove delete markers that are the only version.
        """
        markers_removed = 0
        
        async for object_key in self.metadata_store.list_delete_markers(bucket):
            versions = await self.metadata_store.list_all_versions(
                bucket, object_key
            )
            
            # If only version is a delete marker, remove it
            if len(versions) == 1 and versions[0].is_delete_marker:
                await self.metadata_store.delete_version(
                    bucket, object_key, versions[0].version_id
                )
                markers_removed += 1
        
        return markers_removed
```

---

## 🔄 Lifecycle Management

### Lifecycle Rule Processing

```python
class LifecycleProcessor:
    """
    Executes lifecycle rules for buckets.
    Runs daily for all buckets.
    """
    
    async def process_bucket(self, bucket: str) -> LifecycleResult:
        """
        Apply all lifecycle rules to a bucket.
        """
        lifecycle = await self.get_lifecycle_config(bucket)
        if not lifecycle:
            return LifecycleResult()
        
        result = LifecycleResult()
        
        for rule in lifecycle.rules:
            if rule.status != "Enabled":
                continue
            
            # Process objects matching rule filter
            async for obj in self.match_objects(bucket, rule.filter):
                # Transition actions
                for transition in rule.transitions:
                    if self.should_transition(obj, transition):
                        await self.transition_object(obj, transition.storage_class)
                        result.transitions += 1
                
                # Expiration actions
                if rule.expiration:
                    if self.should_expire(obj, rule.expiration):
                        await self.delete_object(obj)
                        result.expirations += 1
                
                # Noncurrent version expiration
                if rule.noncurrent_version_expiration:
                    result.version_expirations += await self.expire_versions(
                        obj, rule.noncurrent_version_expiration
                    )
        
        return result
    
    async def transition_object(
        self,
        obj: ObjectMetadata,
        target_class: str
    ) -> None:
        """
        Move object to different storage class.
        """
        if obj.storage_class == target_class:
            return
        
        # For Glacier transitions, move data to cold storage
        if target_class in ["GLACIER", "DEEP_ARCHIVE"]:
            await self.archive_service.archive(obj)
        else:
            # Just update metadata for other transitions
            await self.metadata_store.update_storage_class(
                obj.bucket, obj.key, obj.version_id, target_class
            )
```

---

## 📊 Performance Analysis

### GC Resource Usage

| Operation | Frequency | Duration | CPU Impact | I/O Impact |
|-----------|-----------|----------|------------|------------|
| Ref count update | Per operation | < 1ms | Negligible | Negligible |
| Part cleanup | Hourly | 10 min | 5% | 2% |
| Version expiration | Daily | 2 hours | 10% | 5% |
| Full sweep | Weekly | 24 hours | 20% | 10% |

### Storage Reclamation

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    STORAGE RECLAMATION METRICS                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   At 10 EB scale:                                                        │
│                                                                          │
│   Daily Cleanup:                                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ Source              │ Volume    │ % of Storage │ Value         │   │
│   │─────────────────────────────────────────────────────────────────│   │
│   │ Incomplete uploads  │ 500 TB    │ 0.005%       │ $10K/day     │   │
│   │ Expired versions    │ 100 TB    │ 0.001%       │ $2K/day      │   │
│   │ Deleted objects     │ 500 TB    │ 0.005%       │ $10K/day     │   │
│   │ Failed writes       │ 10 TB     │ 0.0001%      │ $200/day     │   │
│   │─────────────────────────────────────────────────────────────────│   │
│   │ Total daily         │ ~1 PB     │ 0.01%        │ ~$22K/day    │   │
│   │ Monthly savings     │ 30 PB     │ 0.3%         │ $660K/month  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   Without GC (accumulated over 1 year):                                 │
│   • Orphaned data: 365 PB                                               │
│   • Wasted cost: ~$8M/year                                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Improvement

### Updated Architecture with GC Components

```
┌─────────────────────────────────────────────────────────────────────────┐
│                 GC LAYER IN ARCHITECTURE                                 │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    GC ORCHESTRATOR                               │   │
│   │                                                                  │   │
│   │  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐       │   │
│   │  │  Multipart    │  │  Lifecycle    │  │  Mark-Sweep   │       │   │
│   │  │  Cleaner      │  │  Processor    │  │  Scanner      │       │   │
│   │  │  (Hourly)     │  │  (Daily)      │  │  (Weekly)     │       │   │
│   │  └───────┬───────┘  └───────┬───────┘  └───────┬───────┘       │   │
│   │          │                  │                  │                │   │
│   │          └──────────────────┼──────────────────┘                │   │
│   │                             │                                    │   │
│   │                             ▼                                    │   │
│   │                    ┌─────────────────┐                          │   │
│   │                    │ Deletion Queue  │                          │   │
│   │                    │ (With grace     │                          │   │
│   │                    │  period)        │                          │   │
│   │                    └────────┬────────┘                          │   │
│   │                             │                                    │   │
│   └─────────────────────────────┼───────────────────────────────────┘   │
│                                 │                                        │
│                                 ▼                                        │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                   DELETION WORKERS                               │   │
│   │                                                                  │   │
│   │   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐           │   │
│   │   │ Worker  │  │ Worker  │  │ Worker  │  │ Worker  │   ×100   │   │
│   │   │   1     │  │   2     │  │   3     │  │   N     │           │   │
│   │   └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘           │   │
│   │        │            │            │            │                 │   │
│   └────────┼────────────┼────────────┼────────────┼─────────────────┘   │
│            │            │            │            │                      │
│            ▼            ▼            ▼            ▼                      │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │                    STORAGE NODES                                 │   │
│   │                                                                  │   │
│   │   Fragments deleted during low-traffic periods                  │   │
│   │   Rate-limited to avoid I/O contention                          │   │
│   │                                                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   NEW COMPONENTS:                                                        │
│   • GC Orchestrator: Schedules and coordinates cleanup                  │
│   • Reference Counter: Tracks references to fragments                   │
│   • Deletion Queue: Holds items for grace period                        │
│   • Deletion Workers: Execute actual storage deletion                   │
│   • Lifecycle Processor: Executes bucket lifecycle rules               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before (No GC) | After (Full GC) | Improvement |
|--------|----------------|-----------------|-------------|
| **Orphaned data/year** | 365 PB | < 1 PB | 99.7% reduced |
| **Storage waste** | 3.6% | < 0.01% | 360x better |
| **Cost savings** | $0 | $8M/year | ✅ |
| **Incomplete uploads** | Accumulate forever | Cleaned in 7 days | ✅ |
| **Old versions** | Never deleted | Per lifecycle rules | ✅ |

---

## 🔜 What's Next

The next document is the **Final HLD** which brings together all the deep dives into a complete production architecture:

- Complete architecture diagram
- All components integrated
- Performance metrics summary
- Technology stack
- Production considerations

*[← Previous: Consistency Model](./04f-deep-dive-consistency.md) | [Next: Final HLD →](./05-final-hld.md)*












