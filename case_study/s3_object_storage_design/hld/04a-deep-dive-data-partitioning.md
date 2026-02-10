# 🔬 Deep Dive #1: Data Partitioning

*[← Back to Deep Dives Index](./04-deep-dives.md) | [Next: Durability & Replication →](./04b-deep-dive-durability.md)*

---

## 📑 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [Naive Approach](#-naive-approach)
3. [Optimized Solution: Consistent Hashing](#-optimized-solution-consistent-hashing)
4. [Virtual Nodes](#-virtual-nodes)
5. [Implementation Details](#-implementation-details)
6. [Performance Analysis](#-performance-analysis)
7. [Architecture Improvement](#-architecture-improvement)

---

## 🎯 Problem Statement

### The Challenge

How do we distribute **100 trillion objects** across **thousands of storage nodes** in a way that:

1. **Evenly distributes load** - No node is overloaded while others are idle
2. **Minimizes data movement** - Adding/removing nodes doesn't reshuffles everything
3. **Enables horizontal scaling** - Add nodes to handle more data
4. **Handles hot spots** - Popular prefixes don't overload single nodes

### Scale Context

| Metric | Value | Implication |
|--------|-------|-------------|
| Total Objects | 100 trillion | Can't fit on single node |
| Objects per Bucket | Up to 100 billion | Need sub-bucket partitioning |
| Storage Nodes | 10,000+ | Need efficient node lookup |
| Node Churn | 10 nodes/day | Failures and additions |
| Request Rate | 1M+ req/sec | Fast routing required |

---

## ❌ Naive Approach

### Approach 1: Modular Hashing

```python
def get_storage_node(object_key: str, num_nodes: int) -> int:
    """Simple modular hash - PROBLEMATIC!"""
    hash_value = hash(object_key)
    return hash_value % num_nodes
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      MODULAR HASHING - THE PROBLEM                       │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Initial: 4 nodes                                                       │
│   ═══════════════                                                        │
│                                                                          │
│   hash("images/a.jpg") % 4 = 2  → Node 2                                │
│   hash("images/b.jpg") % 4 = 0  → Node 0                                │
│   hash("images/c.jpg") % 4 = 1  → Node 1                                │
│   hash("images/d.jpg") % 4 = 3  → Node 3                                │
│                                                                          │
│                                                                          │
│   After adding 1 node (now 5):                                          │
│   ════════════════════════════                                          │
│                                                                          │
│   hash("images/a.jpg") % 5 = 3  → Node 3  (was 2, MOVED!)              │
│   hash("images/b.jpg") % 5 = 1  → Node 1  (was 0, MOVED!)              │
│   hash("images/c.jpg") % 5 = 2  → Node 2  (was 1, MOVED!)              │
│   hash("images/d.jpg") % 5 = 4  → Node 4  (was 3, MOVED!)              │
│                                                                          │
│                                                                          │
│   PROBLEM: Adding 1 node moved ~80% of keys!                            │
│   ════════════════════════════════════════════                          │
│                                                                          │
│   With 100 trillion objects:                                             │
│   • Keys to move: 80 trillion                                           │
│   • Average object size: 100KB                                          │
│   • Data to move: 8 EB (Exabytes)!                                      │
│   • At 10GB/s cluster throughput: 25+ years to rebalance!               │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Approach 2: Range-Based Partitioning

```python
def get_storage_node(object_key: str, ranges: List[Range]) -> int:
    """Range-based partitioning - still problematic"""
    for i, range in enumerate(ranges):
        if range.start <= object_key < range.end:
            return i
    return len(ranges) - 1
```

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    RANGE PARTITIONING - THE PROBLEM                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Partitions by key prefix:                                              │
│   ═════════════════════════                                              │
│                                                                          │
│   Node 0: a-f     Node 1: g-l     Node 2: m-r     Node 3: s-z           │
│                                                                          │
│                                                                          │
│   Problem: Uneven Distribution                                           │
│   ════════════════════════════                                          │
│                                                                          │
│   Bucket: logs-bucket                                                    │
│   All logs written with timestamp prefix:                               │
│                                                                          │
│   logs-bucket/2024-03-15-00-00-001.log                                  │
│   logs-bucket/2024-03-15-00-00-002.log                                  │
│   logs-bucket/2024-03-15-00-00-003.log                                  │
│   ...                                                                    │
│                                                                          │
│   ALL keys start with "2" → ALL go to Node 0!                           │
│                                                                          │
│   ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐        │
│   │  Node 0    │  │  Node 1    │  │  Node 2    │  │  Node 3    │        │
│   │ ██████████ │  │            │  │            │  │            │        │
│   │   100%     │  │    0%      │  │    0%      │  │    0%      │        │
│   └────────────┘  └────────────┘  └────────────┘  └────────────┘        │
│       💥 HOT                                                             │
│                                                                          │
│   Result: Hot partition, single point of failure                        │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## ✅ Optimized Solution: Consistent Hashing

### Concept

Consistent hashing arranges the hash space as a **ring** (0 to 2^32-1). Both nodes and keys are hashed to positions on this ring. Each key is assigned to the **first node encountered** when walking clockwise from the key's position.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      CONSISTENT HASH RING                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                              0                                           │
│                              ●                                           │
│                         ╱    │    ╲                                     │
│                       ╱      │      ╲                                   │
│                     ╱        │        ╲                                 │
│                   ●──────────┼──────────●                               │
│                Node D        │        Node A                             │
│               (3.5B)         │         (500M)                            │
│                  │           │           │                               │
│                  │           │           │                               │
│       3B ●───────┘           │           └───────● 1B                   │
│                              │                                           │
│                  │           │           │                               │
│                  │           │           │                               │
│                  ●───────────┼───────────●                               │
│                Node C        │        Node B                             │
│                (2.5B)        │         (1.5B)                            │
│                     ╲        │        ╱                                 │
│                       ╲      │      ╱                                   │
│                         ╲    │    ╱                                     │
│                              ●                                           │
│                             2B                                           │
│                                                                          │
│                                                                          │
│   Key Assignment:                                                        │
│   ═══════════════                                                        │
│                                                                          │
│   hash("images/photo.jpg") = 600M                                       │
│   Walk clockwise from 600M → first node is Node B (1.5B)                │
│   → Object stored on Node B                                              │
│                                                                          │
│   hash("videos/movie.mp4") = 2.8B                                       │
│   Walk clockwise from 2.8B → first node is Node D (3.5B)                │
│   → Object stored on Node D                                              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Benefits of Consistent Hashing

| Benefit | Explanation |
|---------|-------------|
| **Minimal redistribution** | Adding/removing node only affects K/N keys (K=total keys, N=nodes) |
| **Even distribution** | Hash function ensures uniform spread around ring |
| **Easy node lookup** | O(log N) with sorted list or O(1) with ring structure |
| **Fault tolerance** | If node fails, only its keys move to next node |

### Adding a Node

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    ADDING NODE E TO THE RING                             │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   BEFORE:                           AFTER:                               │
│                                                                          │
│        A (500M)                          A (500M)                        │
│           │                                 │                            │
│           │ Keys: 0-500M                    │ Keys: 0-500M              │
│           ▼                                 ▼                            │
│        B (1.5B)                          E (1B) ◄── NEW NODE             │
│           │                                 │                            │
│           │ Keys: 500M-1.5B                 │ Keys: 500M-1B              │
│           ▼                                 ▼                            │
│        C (2.5B)                          B (1.5B)                        │
│           │                                 │                            │
│           │ Keys: 1.5B-2.5B                 │ Keys: 1B-1.5B ◄─ REDUCED  │
│           ▼                                 ▼                            │
│        D (3.5B)                          C (2.5B)                        │
│                                             │                            │
│                                             ▼                            │
│                                          D (3.5B)                        │
│                                                                          │
│                                                                          │
│   Keys Moved: Only 500M-1B range (from B to E)                          │
│   ═══════════════════════════════════════════                           │
│                                                                          │
│   Percentage moved: ~12.5% (vs 80% with modular hashing!)               │
│                                                                          │
│   General formula: When adding node to N-node cluster,                  │
│                    only K/N keys need to move                           │
│                    (K = total keys)                                      │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Virtual Nodes

### The Problem with Basic Consistent Hashing

With just one position per physical node, we can have:

1. **Uneven distribution** - Some nodes cover more ring space
2. **Uneven load on node changes** - Only one neighboring node affected
3. **Capacity differences ignored** - All nodes treated equally regardless of capacity

### Solution: Virtual Nodes (VNodes)

Each physical node is assigned **multiple positions** on the ring, called virtual nodes.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         VIRTUAL NODES                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Physical Node A → 4 virtual nodes: A0, A1, A2, A3                     │
│   Physical Node B → 4 virtual nodes: B0, B1, B2, B3                     │
│   Physical Node C → 4 virtual nodes: C0, C1, C2, C3                     │
│                                                                          │
│                              0                                           │
│                              ●                                           │
│                         A0 ●─┼─● C2                                     │
│                       ╱      │      ╲                                   │
│                  B1 ●        │        ● A1                              │
│                    │         │         │                                 │
│                    │         │         │                                 │
│              C0 ●──┘         │         └──● B0                          │
│                              │                                           │
│              A2 ●────────────┼────────────● C3                          │
│                    │         │         │                                 │
│                    │         │         │                                 │
│                  B2 ●        │        ● A3                              │
│                       ╲      │      ╱                                   │
│                        C1 ●──┼──● B3                                    │
│                              ●                                           │
│                              │                                           │
│                                                                          │
│   Benefits:                                                              │
│   ═════════                                                              │
│                                                                          │
│   1. Even distribution: Each node covers ~equal ring space              │
│                                                                          │
│   2. Load spreading on failure:                                          │
│      If Node A fails, its keys spread to B and C                        │
│      (not all to one neighbor)                                          │
│                                                                          │
│   3. Capacity-based allocation:                                          │
│      • 8TB node → 8 virtual nodes                                       │
│      • 16TB node → 16 virtual nodes                                     │
│      (Proportional capacity handling)                                   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Virtual Node Count Selection

| Factor | Fewer VNodes (10-50) | More VNodes (100-500) |
|--------|---------------------|----------------------|
| **Distribution evenness** | Less even | More even |
| **Memory usage** | Lower | Higher |
| **Rebalance granularity** | Coarse | Fine |
| **Lookup speed** | Faster | Slightly slower |
| **Metadata size** | Smaller | Larger |

**Recommendation**: 100-200 virtual nodes per physical node provides good balance.

---

## 💻 Implementation Details

### Hash Function Selection

```python
import hashlib
import struct

def consistent_hash(key: str) -> int:
    """
    Generate consistent hash value for a key.
    Uses SHA-256 for uniform distribution.
    Returns value in range [0, 2^32)
    """
    hash_bytes = hashlib.sha256(key.encode()).digest()
    # Take first 4 bytes, interpret as unsigned 32-bit int
    return struct.unpack('>I', hash_bytes[:4])[0]
```

**Why SHA-256?**
- Uniform distribution
- No clustering
- Deterministic
- Fast enough (< 1μs per hash)

### Ring Data Structure

```python
from typing import Dict, List, Tuple, Optional
import bisect

class ConsistentHashRing:
    def __init__(self, virtual_nodes: int = 150):
        self.virtual_nodes = virtual_nodes
        self.ring: Dict[int, str] = {}  # hash_value -> physical_node_id
        self.sorted_hashes: List[int] = []
        self.nodes: Dict[str, int] = {}  # node_id -> vnode_count
    
    def add_node(self, node_id: str, weight: int = 1) -> None:
        """Add a node with optional weight (for capacity-based allocation)"""
        vnode_count = self.virtual_nodes * weight
        self.nodes[node_id] = vnode_count
        
        for i in range(vnode_count):
            virtual_key = f"{node_id}:vnode:{i}"
            hash_value = consistent_hash(virtual_key)
            self.ring[hash_value] = node_id
            bisect.insort(self.sorted_hashes, hash_value)
    
    def remove_node(self, node_id: str) -> None:
        """Remove a node and all its virtual nodes"""
        if node_id not in self.nodes:
            return
        
        vnode_count = self.nodes[node_id]
        for i in range(vnode_count):
            virtual_key = f"{node_id}:vnode:{i}"
            hash_value = consistent_hash(virtual_key)
            del self.ring[hash_value]
            self.sorted_hashes.remove(hash_value)
        
        del self.nodes[node_id]
    
    def get_node(self, key: str) -> Optional[str]:
        """Get the node responsible for a given key"""
        if not self.ring:
            return None
        
        hash_value = consistent_hash(key)
        
        # Find first hash >= key's hash (clockwise walk)
        idx = bisect.bisect_right(self.sorted_hashes, hash_value)
        
        # Wrap around if we've gone past the end
        if idx == len(self.sorted_hashes):
            idx = 0
        
        return self.ring[self.sorted_hashes[idx]]
    
    def get_nodes_for_replication(self, key: str, replica_count: int = 3) -> List[str]:
        """Get multiple nodes for replication (different physical nodes)"""
        if not self.ring:
            return []
        
        hash_value = consistent_hash(key)
        idx = bisect.bisect_right(self.sorted_hashes, hash_value)
        
        nodes = []
        seen_physical = set()
        
        for i in range(len(self.sorted_hashes)):
            actual_idx = (idx + i) % len(self.sorted_hashes)
            node = self.ring[self.sorted_hashes[actual_idx]]
            
            if node not in seen_physical:
                nodes.append(node)
                seen_physical.add(node)
            
            if len(nodes) >= replica_count:
                break
        
        return nodes
```

### Partition Manager Service

```python
class PartitionManager:
    """
    Manages partition assignment for the entire cluster.
    Runs as a service, coordinates with storage nodes.
    """
    
    def __init__(self):
        self.ring = ConsistentHashRing(virtual_nodes=150)
        self.node_registry: Dict[str, NodeInfo] = {}
        self.rebalance_lock = threading.Lock()
    
    def register_node(self, node_info: NodeInfo) -> None:
        """Called when a storage node joins the cluster"""
        with self.rebalance_lock:
            # Weight based on capacity (1 per TB)
            weight = node_info.capacity_tb
            self.ring.add_node(node_info.node_id, weight)
            self.node_registry[node_info.node_id] = node_info
            
            # Trigger background rebalancing
            self._schedule_rebalance()
    
    def get_storage_nodes(self, bucket: str, key: str) -> List[str]:
        """Get nodes for storing an object (primary + replicas)"""
        full_key = f"{bucket}/{key}"
        return self.ring.get_nodes_for_replication(full_key, replica_count=3)
    
    def handle_node_failure(self, node_id: str) -> None:
        """Called when a node fails or is decommissioned"""
        with self.rebalance_lock:
            self.ring.remove_node(node_id)
            del self.node_registry[node_id]
            
            # Trigger re-replication for affected data
            self._schedule_repair()
    
    def _schedule_rebalance(self) -> None:
        """Background task to rebalance data after node changes"""
        # Identify keys that need to move
        # Stream data to new nodes
        # Update metadata
        pass
    
    def _schedule_repair(self) -> None:
        """Background task to re-replicate under-replicated data"""
        # Find objects that lost replicas
        # Create new replicas on healthy nodes
        pass
```

### Object Key Partitioning Strategy

For S3, we partition by the **full object path** (bucket + key):

```python
def get_partition_key(bucket: str, object_key: str) -> str:
    """
    Generate partition key for an object.
    
    Strategy: Hash the full path for even distribution.
    Alternative: Prefix with random bytes to avoid hot spots.
    """
    return f"{bucket}/{object_key}"


def get_partition_key_with_entropy(bucket: str, object_key: str) -> str:
    """
    Add entropy to avoid hot spots from sequential keys.
    
    Problem: logs/2024-03-15-00001.log, logs/2024-03-15-00002.log
             all hash to similar positions
    
    Solution: Hash prefix of key, use as additional entropy
    """
    # Use first part of hash as prefix
    key_hash = consistent_hash(object_key)
    entropy = format(key_hash % 256, '02x')
    return f"{entropy}/{bucket}/{object_key}"
```

---

## 📊 Performance Analysis

### Time Complexity

| Operation | Complexity | Notes |
|-----------|------------|-------|
| Get node for key | O(log N) | Binary search on sorted hash list |
| Add node | O(V log(NV)) | V = virtual nodes, insert each |
| Remove node | O(V log(NV)) | Remove each virtual node |
| Get N replicas | O(N) | Walk ring for N unique physical nodes |

### Space Complexity

| Component | Memory Usage | Example (10K nodes, 150 VNodes) |
|-----------|--------------|--------------------------------|
| Hash ring | O(N × V) | 10K × 150 × 12 bytes = 18 MB |
| Sorted hashes | O(N × V) | 10K × 150 × 4 bytes = 6 MB |
| Node registry | O(N) | 10K × 1KB = 10 MB |
| **Total** | ~35 MB | Easily fits in memory |

### Distribution Analysis

With 150 virtual nodes per physical node:

| Metric | Value |
|--------|-------|
| Standard deviation of load | < 5% of mean |
| Max/Min load ratio | < 1.1 |
| Keys moved on node add | K/N (where K=keys, N=nodes) |
| Keys moved on node remove | K/N |

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    LOAD DISTRIBUTION COMPARISON                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   100 million keys, 100 nodes:                                           │
│                                                                          │
│   MODULAR HASHING:                                                       │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ ████████████████████████  Max: 1.8M keys                        │   │
│   │ ██████████              Min: 0.5M keys                          │   │
│   │ ███████████████████████████████████████████████  Mean: 1M keys  │   │
│   │                                                                  │   │
│   │ Standard Deviation: 35% of mean                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   CONSISTENT HASHING (1 VNode per node):                                │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ ██████████████████████████  Max: 1.5M keys                      │   │
│   │ █████████████████          Min: 0.7M keys                       │   │
│   │ ███████████████████████████████████████████████  Mean: 1M keys  │   │
│   │                                                                  │   │
│   │ Standard Deviation: 20% of mean                                  │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│   CONSISTENT HASHING (150 VNodes per node):                             │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │ █████████████████████████████████████████████████ Max: 1.05M   │   │
│   │ ███████████████████████████████████████████████  Min: 0.95M    │   │
│   │ ███████████████████████████████████████████████  Mean: 1M      │   │
│   │                                                                  │   │
│   │ Standard Deviation: 3% of mean ✓                                │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🏗️ Architecture Improvement

### Before: Single Node Assignment

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           BEFORE                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│   Client ──► API Server ──► Storage Node (hardcoded/random)             │
│                                                                          │
│   Problems:                                                              │
│   • Random assignment = no way to find data later                       │
│   • Single node = no redundancy                                         │
│   • No scaling strategy                                                 │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### After: Consistent Hash Ring with Partition Manager

```
┌─────────────────────────────────────────────────────────────────────────┐
│                            AFTER                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                            ┌────────────────────┐                       │
│                            │ Partition Manager  │                       │
│                            │ ┌────────────────┐ │                       │
│                            │ │ Consistent     │ │                       │
│                            │ │ Hash Ring      │ │                       │
│                            │ │                │ │                       │
│                            │ │ ┌──●──●──●──┐  │ │                       │
│                            │ │ │   Ring    │  │ │                       │
│                            │ │ └──●──●──●──┘  │ │                       │
│                            │ └────────────────┘ │                       │
│                            └─────────┬──────────┘                       │
│                                      │                                   │
│                                      │ get_nodes(bucket, key)           │
│                                      │                                   │
│   Client ──► API Server ─────────────┘                                  │
│                 │                                                        │
│                 │ Returns [Node A, Node C, Node E]                      │
│                 │                                                        │
│                 ├───────────────────► Node A (primary)                  │
│                 ├───────────────────► Node C (replica 1)                │
│                 └───────────────────► Node E (replica 2)                │
│                                                                          │
│   Benefits:                                                              │
│   • Deterministic placement: Can always find where data lives           │
│   • Multi-node: Data replicated across 3 nodes                          │
│   • Scalable: Add nodes, only K/N keys move                            │
│   • Fault tolerant: Node failure only affects 1/N of data              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Updated System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    UPDATED ARCHITECTURE DIAGRAM                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│                              Clients                                     │
│                                 │                                        │
│                                 ▼                                        │
│                         ┌──────────────┐                                │
│                         │ Load Balancer│                                │
│                         └──────┬───────┘                                │
│                                │                                         │
│                    ┌───────────┼───────────┐                            │
│                    ▼           ▼           ▼                            │
│              ┌──────────┐ ┌──────────┐ ┌──────────┐                     │
│              │API Server│ │API Server│ │API Server│                     │
│              └────┬─────┘ └────┬─────┘ └────┬─────┘                     │
│                   │            │            │                            │
│                   └────────────┼────────────┘                            │
│                                │                                         │
│         ┌──────────────────────┼──────────────────────┐                 │
│         │                      │                      │                 │
│         ▼                      ▼                      ▼                 │
│  ┌─────────────┐     ┌──────────────────┐    ┌─────────────┐           │
│  │  Metadata   │     │    Partition     │    │    Auth     │           │
│  │   Store     │     │    Manager       │    │   Service   │           │
│  │             │     │  ┌────────────┐  │    │             │           │
│  │             │     │  │  CH Ring   │  │    │             │           │
│  └─────────────┘     │  │ [N1,N2,N3] │  │    └─────────────┘           │
│                      │  └────────────┘  │                               │
│                      │                  │                               │
│                      │  Node Registry:  │                               │
│                      │  • Node health   │                               │
│                      │  • Capacity      │                               │
│                      │  • Location      │                               │
│                      └────────┬─────────┘                               │
│                               │                                          │
│            ┌──────────────────┼──────────────────┐                      │
│            ▼                  ▼                  ▼                      │
│    ┌──────────────┐   ┌──────────────┐   ┌──────────────┐              │
│    │ Storage Node │   │ Storage Node │   │ Storage Node │  ...         │
│    │      A       │   │      B       │   │      C       │              │
│    │  VNodes:     │   │  VNodes:     │   │  VNodes:     │              │
│    │  A0,A1...A149│   │  B0,B1...B149│   │  C0,C1...C149│              │
│    └──────────────┘   └──────────────┘   └──────────────┘              │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Comparison: Before vs After

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Data distribution | Random/Uneven | Uniform (<5% variance) | ✅ Even load |
| Node addition impact | 80% keys move | 1/N keys move | ✅ 80x less movement |
| Node failure impact | Total data loss | 1/N data affected | ✅ Graceful degradation |
| Horizontal scaling | Not possible | Linear scaling | ✅ Add nodes anytime |
| Hot spot handling | Common | Rare (with entropy) | ✅ Avoided |
| Replica placement | Manual | Automatic | ✅ Self-managing |

---

## 🔜 What's Next

The next deep dive covers **Durability & Replication**:

- Why 3x replication isn't enough for 11 9s
- How erasure coding achieves higher durability with less overhead
- Reed-Solomon encoding explained
- Integration with consistent hashing for fragment distribution

*[← Back to Deep Dives Index](./04-deep-dives.md) | [Next: Durability & Replication →](./04b-deep-dive-durability.md)*












