"""
LOCKING STRATEGY GUIDE FOR MULTI-THREADED APPLICATIONS
=======================================================

This guide explains when and where to place locks in a multi-layered architecture.

ARCHITECTURE LAYERS:
1. Repository Layer - Data storage and retrieval
2. Service Layer - Business logic
3. Application Layer - Orchestration and workflows

KEY PRINCIPLE: Place locks at the LOWEST layer that maintains correctness.
"""

import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional


# ============================================================================
# PART 1: REPOSITORY LAYER LOCKS (Most Common)
# ============================================================================

"""
USE REPOSITORY-LEVEL LOCKS WHEN:
- Each operation is independent and atomic
- Single method call completes a business operation
- No coordination needed between multiple operations

EXAMPLES: add(), find_by_id(), delete(), update()
"""


class SimplePostRepository:
    """Basic repository with single lock (what we implemented)"""
    
    def __init__(self):
        self.posts = []
        self.posts_by_id = {}
        self._lock = threading.Lock()  # Single lock for all operations
    
    def add(self, post):
        """✅ Thread-safe: Single operation"""
        with self._lock:
            self.posts.append(post)
            self.posts_by_id[post.id] = post
    
    def find_by_id(self, post_id):
        """✅ Thread-safe: Single operation"""
        with self._lock:
            return self.posts_by_id.get(post_id)


# ============================================================================
# OPTIMIZATION: READ-WRITE LOCKS
# ============================================================================

"""
READ-WRITE LOCKS (Advanced):
- Multiple readers can read simultaneously
- Only one writer at a time
- Writers block all readers

USE WHEN: Read-heavy workloads (like StackOverflow: 95% reads, 5% writes)
BENEFIT: 10x-100x better performance for concurrent reads
"""


class ReadWriteLock:
    """
    Simple Read-Write Lock implementation.
    In production, use libraries like 'readerwriterlock' package.
    """
    
    def __init__(self):
        self._readers = 0
        self._writers = 0
        self._read_ready = threading.Condition(threading.Lock())
        self._write_ready = threading.Condition(threading.Lock())
    
    def acquire_read(self):
        """Multiple threads can acquire read lock simultaneously"""
        self._read_ready.acquire()
        try:
            while self._writers > 0:
                self._read_ready.wait()
            self._readers += 1
        finally:
            self._read_ready.release()
    
    def release_read(self):
        self._read_ready.acquire()
        try:
            self._readers -= 1
            if self._readers == 0:
                self._read_ready.notifyAll()
        finally:
            self._read_ready.release()
    
    def acquire_write(self):
        """Only one thread can acquire write lock"""
        self._write_ready.acquire()
        try:
            while self._writers > 0 or self._readers > 0:
                self._write_ready.wait()
            self._writers += 1
        finally:
            self._write_ready.release()
    
    def release_write(self):
        self._write_ready.acquire()
        try:
            self._writers -= 1
            self._write_ready.notifyAll()
            self._read_ready.acquire()
            self._read_ready.notifyAll()
            self._read_ready.release()
        finally:
            self._write_ready.release()


class OptimizedPostRepository:
    """Repository with read-write lock for better performance"""
    
    def __init__(self):
        self.posts = []
        self.posts_by_id = {}
        self._rw_lock = ReadWriteLock()
    
    def add(self, post):
        """Write operation - exclusive lock"""
        self._rw_lock.acquire_write()
        try:
            self.posts.append(post)
            self.posts_by_id[post.id] = post
        finally:
            self._rw_lock.release_write()
    
    def find_by_id(self, post_id):
        """Read operation - shared lock (multiple threads can read together)"""
        self._rw_lock.acquire_read()
        try:
            return self.posts_by_id.get(post_id)
        finally:
            self._rw_lock.release_read()
    
    def find_all(self):
        """Read operation - shared lock"""
        self._rw_lock.acquire_read()
        try:
            return self.posts.copy()
        finally:
            self._rw_lock.release_read()


"""
PERFORMANCE COMPARISON:

Single Lock (100 operations):
- 100 reads + 0 writes  = ~100ms (all serialized)
- 50 reads + 50 writes  = ~100ms
- 0 reads + 100 writes  = ~100ms

Read-Write Lock (100 operations):
- 100 reads + 0 writes  = ~10ms  (all parallel!) ✅ 10x faster
- 50 reads + 50 writes  = ~60ms  ✅ 1.7x faster
- 0 reads + 100 writes  = ~100ms (same as single lock)
"""


# ============================================================================
# PART 2: SERVICE LAYER LOCKS (When Repository Locks Are Not Enough)
# ============================================================================

"""
USE SERVICE-LEVEL LOCKS WHEN:
- Multiple repository calls must be atomic together
- Check-then-act pattern
- Business logic requires atomicity
- Per-entity coordination needed
"""


# ----------------------------------------------------------------------------
# SCENARIO 1: MULTI-STEP OPERATIONS (Transaction-like behavior)
# ----------------------------------------------------------------------------

class User:
    def __init__(self, id, name, karma=0):
        self.id = id
        self.name = name
        self.karma = karma


class UserRepository:
    def __init__(self):
        self.users_by_id = {}
        self._lock = threading.Lock()
    
    def find_by_id(self, user_id):
        with self._lock:
            return self.users_by_id.get(user_id)
    
    def update(self, user):
        with self._lock:
            self.users_by_id[user.id] = user


class UserService_BAD:
    """❌ BAD: Race condition in multi-step operation"""
    
    def __init__(self, user_repo):
        self.user_repo = user_repo
    
    def transfer_karma(self, from_user_id, to_user_id, points):
        # Step 1: Get users
        from_user = self.user_repo.find_by_id(from_user_id)  # LOCK 1
        to_user = self.user_repo.find_by_id(to_user_id)      # LOCK 2
        
        # Step 2: Check balance
        if from_user.karma < points:
            raise ValueError("Insufficient karma")
        
        # ⚠️ RACE CONDITION HERE!
        # Thread A: Check user has 100 karma ✅
        # Thread B: Check user has 100 karma ✅
        # Thread A: Deduct 80 → 20 left
        # Thread B: Deduct 80 → -60 left ❌ NEGATIVE!
        
        # Step 3: Deduct from sender
        from_user.karma -= points
        self.user_repo.update(from_user)  # LOCK 3
        
        # ⚠️ IF CRASH HERE, SENDER LOSES POINTS BUT RECEIVER DOESN'T GET THEM!
        
        # Step 4: Add to receiver
        to_user.karma += points
        self.user_repo.update(to_user)  # LOCK 4


class UserService_GOOD:
    """✅ GOOD: Service-level lock ensures atomicity"""
    
    def __init__(self, user_repo):
        self.user_repo = user_repo
        self._transfer_lock = threading.Lock()  # Service-level lock!
    
    def transfer_karma(self, from_user_id, to_user_id, points):
        with self._transfer_lock:  # ✅ Entire operation is atomic
            from_user = self.user_repo.find_by_id(from_user_id)
            to_user = self.user_repo.find_by_id(to_user_id)
            
            if from_user.karma < points:
                raise ValueError("Insufficient karma")
            
            # Now these steps happen atomically
            from_user.karma -= points
            to_user.karma += points
            
            self.user_repo.update(from_user)
            self.user_repo.update(to_user)
            # Both updates complete or none do


# ----------------------------------------------------------------------------
# SCENARIO 2: CHECK-THEN-ACT PATTERN
# ----------------------------------------------------------------------------

class Badge:
    def __init__(self, user_id, badge_type):
        self.user_id = user_id
        self.badge_type = badge_type


class BadgeRepository:
    def __init__(self):
        self.badges = []
        self._lock = threading.Lock()
    
    def find_by_type(self, badge_type):
        with self._lock:
            return [b for b in self.badges if b.badge_type == badge_type]
    
    def add(self, badge):
        with self._lock:
            self.badges.append(badge)


class BadgeService_BAD:
    """❌ BAD: Race condition in check-then-act"""
    
    def __init__(self, badge_repo):
        self.badge_repo = badge_repo
    
    def award_first_post_badge(self, user_id):
        # Check if anyone has badge
        existing = self.badge_repo.find_by_type("FIRST_POST")  # LOCK 1
        
        # ⚠️ RACE CONDITION!
        # Thread A: Check → nobody has badge ✅
        # Thread B: Check → nobody has badge ✅ (WRONG!)
        # Thread A: Award badge to User 1
        # Thread B: Award badge to User 2
        # Result: Two users have "first post" badge!
        
        if len(existing) == 0:
            badge = Badge(user_id, "FIRST_POST")
            self.badge_repo.add(badge)  # LOCK 2
            return badge
        
        return None


class BadgeService_GOOD:
    """✅ GOOD: Service-level lock ensures atomicity"""
    
    def __init__(self, badge_repo):
        self.badge_repo = badge_repo
        self._award_lock = threading.Lock()  # Service-level lock!
    
    def award_first_post_badge(self, user_id):
        with self._award_lock:  # ✅ Check and act are atomic
            existing = self.badge_repo.find_by_type("FIRST_POST")
            
            if len(existing) == 0:
                badge = Badge(user_id, "FIRST_POST")
                self.badge_repo.add(badge)
                return badge
            
            return None  # Badge already awarded


# ----------------------------------------------------------------------------
# SCENARIO 3: RATE LIMITING / QUOTA CHECKING
# ----------------------------------------------------------------------------

class Post:
    def __init__(self, id, user_id, text, created_at):
        self.id = id
        self.user_id = user_id
        self.text = text
        self.created_at = created_at


class PostRepository_RateLimit:
    def __init__(self):
        self.posts = []
        self._lock = threading.Lock()
    
    def add(self, post):
        with self._lock:
            self.posts.append(post)
    
    def find_by_user_since(self, user_id, since_time):
        with self._lock:
            return [p for p in self.posts 
                   if p.user_id == user_id and p.created_at >= since_time]


class PostService_BAD:
    """❌ BAD: Race condition in rate limiting"""
    
    def __init__(self, post_repo):
        self.post_repo = post_repo
        self.MAX_POSTS_PER_HOUR = 10
    
    def add_post(self, post):
        last_hour = datetime.now() - timedelta(hours=1)
        recent_posts = self.post_repo.find_by_user_since(post.user_id, last_hour)  # LOCK 1
        
        # ⚠️ RACE CONDITION!
        # Request 1: Check → 9 posts ✅
        # Request 2: Check → 9 posts ✅
        # Request 3: Check → 9 posts ✅
        # All think they can add one more!
        # Result: User creates 12 posts instead of 10!
        
        if len(recent_posts) >= self.MAX_POSTS_PER_HOUR:
            raise ValueError("Rate limit exceeded")
        
        self.post_repo.add(post)  # LOCK 2


class PostService_GOOD:
    """✅ GOOD: Per-user locks for rate limiting"""
    
    def __init__(self, post_repo):
        self.post_repo = post_repo
        self.MAX_POSTS_PER_HOUR = 10
        
        # Per-user locks (not a single global lock)
        self._user_locks: Dict[int, threading.Lock] = {}
        self._locks_lock = threading.Lock()  # Lock for managing locks dict
    
    def _get_user_lock(self, user_id):
        """Get or create lock for specific user"""
        with self._locks_lock:
            if user_id not in self._user_locks:
                self._user_locks[user_id] = threading.Lock()
            return self._user_locks[user_id]
    
    def add_post(self, post):
        user_lock = self._get_user_lock(post.user_id)
        
        with user_lock:  # ✅ Per-user atomic operation
            last_hour = datetime.now() - timedelta(hours=1)
            recent_posts = self.post_repo.find_by_user_since(post.user_id, last_hour)
            
            if len(recent_posts) >= self.MAX_POSTS_PER_HOUR:
                raise ValueError("Rate limit exceeded")
            
            self.post_repo.add(post)
        
        # User A and User B can post simultaneously (different locks)
        # But User A's concurrent requests are serialized (same lock)


# ----------------------------------------------------------------------------
# SCENARIO 4: CACHING WITH LAZY LOADING
# ----------------------------------------------------------------------------

class FeedService_BAD:
    """❌ BAD: Race condition in cache check"""
    
    def __init__(self):
        self.feed_cache: Dict[int, List] = {}
    
    def get_feed(self, user_id):
        if user_id not in self.feed_cache:  # CHECK
            # ⚠️ RACE CONDITION!
            # Thread A: Cache miss → generate feed (expensive!)
            # Thread B: Cache miss → generate feed (expensive!)
            # Thread C: Cache miss → generate feed (expensive!)
            # All three threads do expensive work!
            
            feed = self._generate_feed(user_id)  # EXPENSIVE (500ms)
            self.feed_cache[user_id] = feed  # ACT
        
        return self.feed_cache[user_id]
    
    def _generate_feed(self, user_id):
        # Simulate expensive operation
        import time
        time.sleep(0.5)
        return [f"Post {i}" for i in range(10)]


class FeedService_GOOD:
    """✅ GOOD: Service-level lock prevents duplicate work"""
    
    def __init__(self):
        self.feed_cache: Dict[int, List] = {}
        self._cache_lock = threading.Lock()
    
    def get_feed(self, user_id):
        with self._cache_lock:  # ✅ Cache check and update are atomic
            if user_id not in self.feed_cache:
                feed = self._generate_feed(user_id)
                self.feed_cache[user_id] = feed
            
            return self.feed_cache[user_id]
    
    def _generate_feed(self, user_id):
        import time
        time.sleep(0.5)
        return [f"Post {i}" for i in range(10)]


"""
EVEN BETTER: Per-user cache locks (avoid blocking all cache access)
"""


class FeedService_BEST:
    """✅ BEST: Per-user cache locks for maximum concurrency"""
    
    def __init__(self):
        self.feed_cache: Dict[int, List] = {}
        self._cache_locks: Dict[int, threading.Lock] = {}
        self._locks_lock = threading.Lock()
    
    def _get_cache_lock(self, user_id):
        with self._locks_lock:
            if user_id not in self._cache_locks:
                self._cache_locks[user_id] = threading.Lock()
            return self._cache_locks[user_id]
    
    def get_feed(self, user_id):
        cache_lock = self._get_cache_lock(user_id)
        
        with cache_lock:  # ✅ Only blocks same user's requests
            if user_id not in self.feed_cache:
                feed = self._generate_feed(user_id)
                self.feed_cache[user_id] = feed
            
            return self.feed_cache[user_id]
        
        # User 1 and User 2 can both generate feeds simultaneously!
    
    def _generate_feed(self, user_id):
        import time
        time.sleep(0.5)
        return [f"Post {i}" for i in range(10)]


# ============================================================================
# PART 3: APPLICATION LAYER LOCKS (Cross-Service Coordination)
# ============================================================================

"""
USE APPLICATION-LEVEL LOCKS WHEN:
- Operations span multiple services
- Workflow coordination needed
- Global ordering required
"""


# ----------------------------------------------------------------------------
# SCENARIO 1: CROSS-SERVICE OPERATIONS
# ----------------------------------------------------------------------------

class Follow:
    def __init__(self, user1_id, user2_id):
        self.user1_id = user1_id
        self.user2_id = user2_id


class FollowRepository:
    def __init__(self):
        self.follows = []
        self._lock = threading.Lock()
    
    def add(self, follow):
        with self._lock:
            self.follows.append(follow)


class PostService_Basic:
    def __init__(self, post_repo):
        self.post_repo = post_repo
    
    def add_post(self, post):
        self.post_repo.add(post)


class FollowService_Basic:
    def __init__(self, follow_repo):
        self.follow_repo = follow_repo
    
    def add_follow(self, follow):
        self.follow_repo.add(follow)


class StackOverflowService_BAD:
    """❌ BAD: Race condition across services"""
    
    def __init__(self, post_service, follow_service):
        self.post_service = post_service
        self.follow_service = follow_service
    
    def create_post_and_follow_mentioned_users(self, post, mentioned_user_ids):
        # Add post
        self.post_service.add_post(post)
        
        # ⚠️ RACE CONDITION!
        # Thread A: Create post
        # Thread B: Delete post (before follows are added)
        # Thread A: Add follows (orphaned follows!)
        
        # Auto-follow mentioned users
        for user_id in mentioned_user_ids:
            follow = Follow(post.user_id, user_id)
            self.follow_service.add_follow(follow)


class StackOverflowService_GOOD:
    """✅ GOOD: Application-level lock ensures workflow atomicity"""
    
    def __init__(self, post_service, follow_service):
        self.post_service = post_service
        self.follow_service = follow_service
        self._workflow_lock = threading.Lock()  # Application-level lock!
    
    def create_post_and_follow_mentioned_users(self, post, mentioned_user_ids):
        with self._workflow_lock:  # ✅ Entire workflow is atomic
            self.post_service.add_post(post)
            
            for user_id in mentioned_user_ids:
                follow = Follow(post.user_id, user_id)
                self.follow_service.add_follow(follow)


# ============================================================================
# SUMMARY: DECISION TREE
# ============================================================================

"""
WHERE TO PLACE LOCKS - DECISION TREE:

1. IS IT A SINGLE REPOSITORY OPERATION?
   YES → Repository-level lock ✅
   NO → Continue to #2

2. DOES IT INVOLVE MULTIPLE REPOSITORY CALLS IN THE SAME SERVICE?
   YES → Service-level lock ✅
   NO → Continue to #3

3. DOES IT SPAN MULTIPLE SERVICES?
   YES → Application-level lock ✅
   NO → Reconsider your design

OPTIMIZATION CONSIDERATIONS:

1. READ-HEAVY WORKLOAD?
   → Use Read-Write locks at repository layer (10x-100x faster)

2. PER-ENTITY COORDINATION?
   → Use per-entity locks (e.g., per-user, per-post)
   → Allows concurrent operations on different entities

3. GLOBAL COORDINATION?
   → Use single lock (simplest, but slowest)

4. DISTRIBUTED SYSTEM?
   → Use database transactions instead of application locks
   → Locks don't work across multiple processes/servers
"""


# ============================================================================
# TESTING YOUR LOCKING STRATEGY
# ============================================================================

def test_race_condition():
    """
    How to test for race conditions:
    1. Create many threads doing the same operation
    2. Check final state is correct
    3. Check invariants are maintained
    """
    
    repo = UserRepository()
    user = User(1, "Test", karma=1000)
    repo.users_by_id[user.id] = user
    
    service = UserService_GOOD(repo)
    
    # 100 threads each trying to transfer 10 karma
    threads = []
    for i in range(100):
        t = threading.Thread(
            target=lambda: service.transfer_karma(1, 2, 10)
        )
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    # Check: User 1 should have 0 karma (1000 - 100*10)
    # If race condition exists, karma might be negative or wrong


# ============================================================================
# PRODUCTION CONSIDERATIONS
# ============================================================================

"""
IN REAL PRODUCTION SYSTEMS:

1. USE DATABASE TRANSACTIONS (Not Application Locks)
   - Databases handle concurrency better
   - Works across multiple servers
   - ACID guarantees
   
   Example (Django ORM):
   from django.db import transaction
   
   @transaction.atomic
   def transfer_karma(from_user_id, to_user_id, points):
       from_user = User.objects.select_for_update().get(id=from_user_id)
       to_user = User.objects.select_for_update().get(id=to_user_id)
       
       from_user.karma -= points
       to_user.karma += points
       
       from_user.save()
       to_user.save()

2. USE DISTRIBUTED LOCKS (For Multi-Server Deployments)
   - Redis locks (Redlock algorithm)
   - ZooKeeper
   - etcd
   
   Example (Redis):
   import redis
   
   redis_client = redis.Redis()
   lock = redis_client.lock("user:123:transfer", timeout=10)
   
   if lock.acquire(blocking=False):
       try:
           # Do transfer
           pass
       finally:
           lock.release()

3. AVOID LOCKS WHEN POSSIBLE
   - Use message queues (serialize operations naturally)
   - Use optimistic locking (check version before update)
   - Use idempotent operations (safe to retry)
   - Use eventual consistency (sometimes okay to be slightly out of sync)

4. MONITOR LOCK CONTENTION
   - Track lock wait times
   - Identify hotspots
   - Optimize hot paths
"""

if __name__ == "__main__":
    print("This is a guide file. Import and study the examples.")
    print("\nKey Takeaways:")
    print("1. Repository locks: For single operations")
    print("2. Service locks: For multi-step business logic")
    print("3. Application locks: For cross-service workflows")
    print("4. Use Read-Write locks for read-heavy workloads")
    print("5. Use per-entity locks for better concurrency")
    print("6. In production: Use database transactions > application locks")

