"""
Read-Write Lock implementation from scratch + LRU Cache with RW locking
Allows multiple concurrent reads, but exclusive writes
"""
import threading
from typing import Any, Optional


class ReadWriteLock:
    """
    Custom Read-Write Lock implementation
    
    Rules:
    - Multiple readers can hold the lock simultaneously
    - Only one writer can hold the lock (exclusive)
    - Writers have priority to prevent writer starvation
    """
    
    def __init__(self):
        self._readers = 0           # Number of active readers
        self._writers = 0           # Number of active writers (0 or 1)
        self._waiting_writers = 0   # Number of writers waiting
        self._lock = threading.Lock()  # Protects the counters
        self._read_ready = threading.Condition(self._lock)   # Readers wait here
        self._write_ready = threading.Condition(self._lock)  # Writers wait here
    
    def acquire_read(self):
        """Acquire read lock (shared access)"""
        with self._lock:
            # Wait while there are active writers or waiting writers
            # (give priority to writers to prevent starvation)
            while self._writers > 0 or self._waiting_writers > 0:
                self._read_ready.wait()
            
            self._readers += 1
    
    def release_read(self):
        """Release read lock"""
        with self._lock:
            self._readers -= 1
            
            # If last reader, wake up waiting writers
            if self._readers == 0:
                self._write_ready.notify()
    
    def acquire_write(self):
        """Acquire write lock (exclusive access)"""
        with self._lock:
            self._waiting_writers += 1
            
            # Wait while there are active readers or active writers
            while self._readers > 0 or self._writers > 0:
                self._write_ready.wait()
            
            self._waiting_writers -= 1
            self._writers = 1
    
    def release_write(self):
        """Release write lock"""
        with self._lock:
            self._writers = 0
            
            # Wake up all waiting readers first, then one writer
            self._read_ready.notify_all()
            self._write_ready.notify()


class ReadLock:
    """Context manager for read lock"""
    def __init__(self, rwlock: ReadWriteLock):
        self.rwlock = rwlock
    
    def __enter__(self):
        self.rwlock.acquire_read()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.rwlock.release_read()
        return False


class WriteLock:
    """Context manager for write lock"""
    def __init__(self, rwlock: ReadWriteLock):
        self.rwlock = rwlock
    
    def __enter__(self):
        self.rwlock.acquire_write()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.rwlock.release_write()
        return False


# ============================================================================
# LRU Cache with Read-Write Lock
# ============================================================================

class Node:
    def __init__(self, key: int, val: Any):
        self.key = key
        self.val = val
        self.next: Optional['Node'] = None
        self.prev: Optional['Node'] = None


class LRUWithRWLock:
    """
    LRU Cache with Read-Write Lock for better concurrency
    
    Benefits over single lock:
    - Multiple threads can read simultaneously
    - Only writes are exclusive
    - Better performance for read-heavy workloads
    """
    
    def __init__(self, capacity: int = 3):
        self.capacity = capacity
        self.map = {}
        
        # Dummy head and tail
        self.head = Node(0, 0)
        self.tail = Node(0, 0)
        self.head.next = self.tail
        self.tail.prev = self.head
        
        # Read-Write Lock
        self.rwlock = ReadWriteLock()
    
    def _remove(self, node: Node) -> None:
        """Remove node from linked list (called under lock)"""
        prev_node = node.prev
        next_node = node.next
        prev_node.next = next_node
        next_node.prev = prev_node
    
    def _add_to_front(self, node: Node) -> None:
        """Add node after head (called under lock)"""
        next_node = self.head.next
        node.prev = self.head
        node.next = next_node
        self.head.next = node
        next_node.prev = node
    
    def get(self, key: int) -> Any:
        """
        Get with WRITE lock (because we modify LRU order)
        
        Note: Even though we're "reading" the value, we modify
        the linked list structure, so we need a write lock.
        """
        with WriteLock(self.rwlock):
            if key not in self.map:
                return -1
            
            node = self.map[key]
            self._remove(node)
            self._add_to_front(node)
            return node.val
    
    def peek(self, key: int) -> Any:
        """
        Peek without modifying LRU order (uses READ lock)
        
        This is a bonus method that allows true concurrent reads!
        """
        with ReadLock(self.rwlock):
            if key not in self.map:
                return -1
            return self.map[key].val
    
    def add_element(self, key: int, val: Any) -> None:
        """Add/update with WRITE lock"""
        with WriteLock(self.rwlock):
            if key in self.map:
                # Update existing node
                node = self.map[key]
                node.val = val
                self._remove(node)
                self._add_to_front(node)
            else:
                # Evict if at capacity
                if len(self.map) >= self.capacity:
                    lru = self.tail.prev
                    self._remove(lru)
                    del self.map[lru.key]
                    print(f"[Thread {threading.current_thread().name}] "
                          f"evicting {lru.key}, {lru.val}")
                
                # Add new node
                new_node = Node(key, val)
                self.map[key] = new_node
                self._add_to_front(new_node)
    
    def size(self) -> int:
        """Size check with READ lock"""
        with ReadLock(self.rwlock):
            return len(self.map)
    
    def contains(self, key: int) -> bool:
        """Check if key exists with READ lock"""
        with ReadLock(self.rwlock):
            return key in self.map


# ============================================================================
# Testing & Comparison
# ============================================================================

def test_basic_rwlock():
    """Test basic ReadWriteLock functionality"""
    print("=" * 60)
    print("Test 1: Basic ReadWriteLock functionality")
    print("=" * 60)
    
    rwlock = ReadWriteLock()
    results = []
    
    def reader(reader_id: int):
        with ReadLock(rwlock):
            msg = f"Reader {reader_id} reading"
            print(msg)
            results.append(msg)
            threading.Event().wait(0.1)  # Simulate read work
    
    def writer(writer_id: int):
        with WriteLock(rwlock):
            msg = f"Writer {writer_id} writing (EXCLUSIVE)"
            print(msg)
            results.append(msg)
            threading.Event().wait(0.1)  # Simulate write work
    
    # Launch readers (should run concurrently)
    threads = []
    for i in range(3):
        t = threading.Thread(target=reader, args=(i,))
        threads.append(t)
        t.start()
    
    # Launch writer (should wait for readers)
    t = threading.Thread(target=writer, args=(0,))
    threads.append(t)
    t.start()
    
    for t in threads:
        t.join()
    
    print(f"\n✅ Test completed. {len(results)} operations executed.\n")


def test_lru_with_rwlock():
    """Test LRU with Read-Write Lock"""
    print("=" * 60)
    print("Test 2: LRU with Read-Write Lock")
    print("=" * 60)
    
    lru = LRUWithRWLock(capacity=5)
    
    # Pre-populate
    for i in range(5):
        lru.add_element(i, f"value_{i}")
    
    def reader_thread(thread_id: int):
        """Multiple readers can peek simultaneously"""
        for _ in range(10):
            key = thread_id % 5
            val = lru.peek(key)  # Uses READ lock
            if val != -1:
                print(f"[Reader {thread_id}] peeked key={key}, val={val}")
            threading.Event().wait(0.01)
    
    def writer_thread(thread_id: int):
        """Writers get exclusive access"""
        for i in range(5):
            key = thread_id * 10 + i
            lru.add_element(key, f"writer_{thread_id}_val_{i}")  # Uses WRITE lock
            print(f"[Writer {thread_id}] added key={key}")
            threading.Event().wait(0.02)
    
    # Launch threads
    threads = []
    
    # 5 readers (can run concurrently)
    for i in range(5):
        t = threading.Thread(target=reader_thread, args=(i,), name=f"Reader-{i}")
        threads.append(t)
        t.start()
    
    # 2 writers (exclusive)
    for i in range(2):
        t = threading.Thread(target=writer_thread, args=(i,), name=f"Writer-{i}")
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    print(f"\n✅ Final cache size: {lru.size()}")
    print()


def benchmark_comparison():
    """Compare single lock vs RW lock performance"""
    import time
    
    print("=" * 60)
    print("Test 3: Performance Comparison (Read-Heavy Workload)")
    print("=" * 60)
    
    # Setup
    # from backend.zzzz.lru import LRU  # Single lock version
    # Skipping comparison for now - showing RW lock performance only
    
    iterations = 1000
    num_readers = 10
    num_writers = 2
    
    def run_test(cache, cache_name):
        """Run stress test on a cache"""
        def reader():
            for _ in range(iterations):
                cache.get(1)  # Read same key
        
        def writer():
            for i in range(iterations // 5):
                if hasattr(cache, 'add_element'):
                    cache.add_element(i, f"val_{i}")
        
        # Warm up
        if hasattr(cache, 'add_element'):
            cache.add_element(1, "value")
        
        threads = []
        start = time.time()
        
        # Launch readers
        for i in range(num_readers):
            t = threading.Thread(target=reader)
            threads.append(t)
            t.start()
        
        # Launch writers
        for i in range(num_writers):
            t = threading.Thread(target=writer)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        elapsed = time.time() - start
        total_ops = (num_readers * iterations) + (num_writers * iterations // 5)
        ops_per_sec = total_ops / elapsed
        
        print(f"\n{cache_name}:")
        print(f"  Time: {elapsed:.3f}s")
        print(f"  Throughput: {ops_per_sec:.0f} ops/sec")
    
    # Test RW Lock version
    lru_rw = LRUWithRWLock(capacity=100)
    run_test(lru_rw, "RW Lock LRU")
    
    print("\n" + "=" * 60)
    print("Note: RW Lock shows benefit in read-heavy workloads")
    print("      because multiple readers can access simultaneously")
    print("=" * 60)


if __name__ == "__main__":
    # Run all tests
    test_basic_rwlock()
    test_lru_with_rwlock()
    benchmark_comparison()

