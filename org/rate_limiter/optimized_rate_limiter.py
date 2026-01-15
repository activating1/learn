"""
Optimized Rate Limiter with Fine-Grained Locking
------------------------------------------------
Single instance with dictionary-based user tracking and per-user locks.
Best performance with lowest memory overhead.
"""

import threading
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from time import time
from typing import Dict, Any, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# Configuration and Models
# ============================================================================

class UserTier(Enum):
    FREE = "free"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting"""
    max_requests: int
    window_seconds: float
    burst_multiplier: float = 1.0  # For bursty traffic


@dataclass
class RateLimitResult:
    """Result of rate limit check"""
    allowed: bool
    remaining: int
    reset_time: float
    retry_after: float
    user_id: str


# ============================================================================
# Base Rate Limiter with Fine-Grained Locking
# ============================================================================

class BaseFineLockRateLimiter(ABC):
    """
    Base class using dictionary + per-user locks.
    This provides the best performance with lowest memory overhead.
    """
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        
        # User data: user_id -> state dict
        self.user_data: Dict[str, Dict[str, Any]] = {}
        
        # Per-user locks for fine-grained concurrency
        self.user_locks: Dict[str, threading.RLock] = defaultdict(threading.RLock)
        
        # Global lock only for rare operations (cleanup, stats)
        self._global_lock = threading.RLock()
        
        # Stats
        self.total_requests = 0
        self.total_allowed = 0
        self.total_denied = 0
    
    def _get_user_lock(self, user_id: str) -> threading.RLock:
        """
        Get lock for specific user.
        defaultdict is thread-safe for getting existing items.
        """
        return self.user_locks[user_id]
    
    @abstractmethod
    def _check_limit_logic(self, user_id: str, user_state: Dict[str, Any], 
                          cost: int) -> Tuple[bool, Dict[str, Any]]:
        """
        Implement algorithm-specific logic.
        Must be called within user lock.
        
        Returns:
            (allowed, metadata_dict)
        """
        pass
    
    def check_if_request_is_allowed(self, user_id: str, cost: int = 1) -> RateLimitResult:
        """
        Main entry point for rate limit check.
        Thread-safe with per-user locking.
        """
        user_lock = self._get_user_lock(user_id)
        
        with user_lock:  # Only locks THIS user's data
            # Update stats
            self.total_requests += 1
            
            # Initialize user state if needed
            if user_id not in self.user_data:
                self.user_data[user_id] = self._init_user_state()
            
            user_state = self.user_data[user_id]
            
            # Algorithm-specific logic
            allowed, metadata = self._check_limit_logic(user_id, user_state, cost)
            
            # Update stats
            if allowed:
                self.total_allowed += 1
            else:
                self.total_denied += 1
            
            return RateLimitResult(
                allowed=allowed,
                remaining=metadata.get('remaining', 0),
                reset_time=metadata.get('reset_time', time()),
                retry_after=metadata.get('retry_after', 0),
                user_id=user_id
            )
    
    @abstractmethod
    def _init_user_state(self) -> Dict[str, Any]:
        """Initialize state for new user"""
        pass
    
    def cleanup_inactive_users(self, inactive_threshold: float = 3600) -> int:
        """
        Remove data for inactive users.
        Thread-safe but uses global lock (called infrequently).
        
        Returns:
            Number of users cleaned up
        """
        with self._global_lock:
            current_time = time()
            inactive_users = []
            
            for user_id, state in list(self.user_data.items()):
                last_activity = state.get('last_activity', 0)
                if (current_time - last_activity) > inactive_threshold:
                    inactive_users.append(user_id)
            
            for user_id in inactive_users:
                del self.user_data[user_id]
                if user_id in self.user_locks:
                    del self.user_locks[user_id]
            
            if inactive_users:
                logger.info(f"Cleaned up {len(inactive_users)} inactive users")
            
            return len(inactive_users)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get global statistics"""
        with self._global_lock:
            return {
                'total_users': len(self.user_data),
                'total_requests': self.total_requests,
                'total_allowed': self.total_allowed,
                'total_denied': self.total_denied,
                'rejection_rate': self.total_denied / max(self.total_requests, 1)
            }
    
    def reset_user(self, user_id: str):
        """Reset rate limit for specific user"""
        user_lock = self._get_user_lock(user_id)
        with user_lock:
            if user_id in self.user_data:
                del self.user_data[user_id]


# ============================================================================
# Algorithm Implementations
# ============================================================================

class FixedWindowFineLock(BaseFineLockRateLimiter):
    """Fixed window algorithm with fine-grained locking"""
    
    def _init_user_state(self) -> Dict[str, Any]:
        current_time = time()
        return {
            'request_count': 0,
            'window_start': current_time,
            'last_activity': current_time
        }
    
    def _check_limit_logic(self, user_id: str, user_state: Dict[str, Any], 
                          cost: int) -> Tuple[bool, Dict[str, Any]]:
        current_time = time()
        user_state['last_activity'] = current_time
        
        # Check if window expired
        time_since_window_start = current_time - user_state['window_start']
        if time_since_window_start >= self.config.window_seconds:
            # Reset window
            user_state['window_start'] = current_time
            user_state['request_count'] = 0
        
        # Check limit
        remaining = max(0, self.config.max_requests - user_state['request_count'] - cost)
        reset_time = user_state['window_start'] + self.config.window_seconds
        
        metadata = {
            'remaining': remaining,
            'reset_time': reset_time,
            'retry_after': 0 if remaining >= 0 else (reset_time - current_time)
        }
        
        if user_state['request_count'] + cost <= self.config.max_requests:
            user_state['request_count'] += cost
            logger.debug(f"[{user_id}] Fixed Window: Allowed. Count: {user_state['request_count']}/{self.config.max_requests}")
            return True, metadata
        
        logger.warning(f"[{user_id}] Fixed Window: Denied. Count: {user_state['request_count']}/{self.config.max_requests}")
        return False, metadata


class SlidingWindowFineLock(BaseFineLockRateLimiter):
    """Sliding window algorithm with fine-grained locking"""
    
    def _init_user_state(self) -> Dict[str, Any]:
        return {
            'requests': deque(),  # Queue of (timestamp, cost) tuples
            'last_activity': time()
        }
    
    def _check_limit_logic(self, user_id: str, user_state: Dict[str, Any], 
                          cost: int) -> Tuple[bool, Dict[str, Any]]:
        current_time = time()
        user_state['last_activity'] = current_time
        
        window_start = current_time - self.config.window_seconds
        requests = user_state['requests']
        
        # Remove expired requests
        while requests and requests[0][0] < window_start:
            requests.popleft()
        
        # Count current requests
        current_count = sum(c for _, c in requests)
        remaining = max(0, self.config.max_requests - current_count - cost)
        
        metadata = {
            'remaining': remaining,
            'reset_time': current_time + self.config.window_seconds,
            'retry_after': 0 if remaining >= 0 else self.config.window_seconds
        }
        
        if current_count + cost <= self.config.max_requests:
            requests.append((current_time, cost))
            logger.debug(f"[{user_id}] Sliding Window: Allowed. Count: {current_count + cost}/{self.config.max_requests}")
            return True, metadata
        
        logger.warning(f"[{user_id}] Sliding Window: Denied. Count: {current_count}/{self.config.max_requests}")
        return False, metadata


class TokenBucketFineLock(BaseFineLockRateLimiter):
    """Token bucket algorithm with fine-grained locking"""
    
    def _init_user_state(self) -> Dict[str, Any]:
        return {
            'tokens': self.config.max_requests,  # Start with full bucket
            'last_refill': time(),
            'last_activity': time()
        }
    
    def _check_limit_logic(self, user_id: str, user_state: Dict[str, Any], 
                          cost: int) -> Tuple[bool, Dict[str, Any]]:
        current_time = time()
        user_state['last_activity'] = current_time
        
        # Calculate token refill
        elapsed = current_time - user_state['last_refill']
        refill_rate = self.config.max_requests / self.config.window_seconds
        tokens_to_add = elapsed * refill_rate
        
        # Refill tokens (capped at max)
        user_state['tokens'] = min(
            self.config.max_requests,
            user_state['tokens'] + tokens_to_add
        )
        user_state['last_refill'] = current_time
        
        remaining = max(0, int(user_state['tokens']) - cost)
        
        metadata = {
            'remaining': remaining,
            'reset_time': current_time + self.config.window_seconds,
            'retry_after': 0 if user_state['tokens'] >= cost else (cost - user_state['tokens']) / refill_rate
        }
        
        if user_state['tokens'] >= cost:
            user_state['tokens'] -= cost
            logger.debug(f"[{user_id}] Token Bucket: Allowed. Tokens: {user_state['tokens']:.2f}/{self.config.max_requests}")
            return True, metadata
        
        logger.warning(f"[{user_id}] Token Bucket: Denied. Tokens: {user_state['tokens']:.2f}/{self.config.max_requests}")
        return False, metadata


class LeakyBucketFineLock(BaseFineLockRateLimiter):
    """Leaky bucket algorithm with fine-grained locking"""
    
    def _init_user_state(self) -> Dict[str, Any]:
        return {
            'queue_size': 0,
            'last_leak': time(),
            'last_activity': time()
        }
    
    def _check_limit_logic(self, user_id: str, user_state: Dict[str, Any], 
                          cost: int) -> Tuple[bool, Dict[str, Any]]:
        current_time = time()
        user_state['last_activity'] = current_time
        
        # Calculate leakage
        elapsed = current_time - user_state['last_leak']
        leak_rate = self.config.max_requests / self.config.window_seconds
        leaked = elapsed * leak_rate
        
        # Apply leakage
        user_state['queue_size'] = max(0, user_state['queue_size'] - leaked)
        user_state['last_leak'] = current_time
        
        remaining = max(0, int(self.config.max_requests - user_state['queue_size'] - cost))
        
        metadata = {
            'remaining': remaining,
            'reset_time': current_time + (user_state['queue_size'] / leak_rate),
            'retry_after': 0 if remaining >= 0 else ((user_state['queue_size'] + cost - self.config.max_requests) / leak_rate)
        }
        
        if user_state['queue_size'] + cost <= self.config.max_requests:
            user_state['queue_size'] += cost
            logger.debug(f"[{user_id}] Leaky Bucket: Allowed. Queue: {user_state['queue_size']:.2f}/{self.config.max_requests}")
            return True, metadata
        
        logger.warning(f"[{user_id}] Leaky Bucket: Denied. Queue: {user_state['queue_size']:.2f}/{self.config.max_requests}")
        return False, metadata


# ============================================================================
# Multi-Tenant Manager with Premium User Support
# ============================================================================

class MultiTenantRateLimiter:
    """
    Manages rate limiting across multiple users/tenants with:
    - Per-user/IP rate limiting
    - Tiered limits (Free, Premium, Enterprise)
    - Custom limits for specific users
    - Different costs for different operations
    """
    
    # Default configs per tier
    TIER_CONFIGS = {
        UserTier.FREE: RateLimitConfig(
            max_requests=10,
            window_seconds=60,
            burst_multiplier=1.0
        ),
        UserTier.PREMIUM: RateLimitConfig(
            max_requests=100,
            window_seconds=60,
            burst_multiplier=1.5  # Allow 50% burst
        ),
        UserTier.ENTERPRISE: RateLimitConfig(
            max_requests=1000,
            window_seconds=60,
            burst_multiplier=2.0  # Allow 100% burst
        )
    }
    
    def __init__(self, algorithm_class=SlidingWindowFineLock):
        """
        Args:
            algorithm_class: Rate limiting algorithm to use
        """
        self.algorithm_class = algorithm_class
        
        # Limiter per (tier, config) combination
        self.limiters: Dict[Tuple, BaseFineLockRateLimiter] = {}
        
        # Custom configs for specific users
        self.custom_configs: Dict[str, RateLimitConfig] = {}
        
        # User tier mapping
        self.user_tiers: Dict[str, UserTier] = {}
        
        self._lock = threading.RLock()
    
    def set_user_tier(self, user_id: str, tier: UserTier):
        """Set tier for a user"""
        with self._lock:
            self.user_tiers[user_id] = tier
    
    def set_custom_limit(self, user_id: str, config: RateLimitConfig):
        """Set custom rate limit for specific user (e.g., VIP users)"""
        with self._lock:
            self.custom_configs[user_id] = config
    
    def get_config(self, user_id: str) -> Tuple[RateLimitConfig, str]:
        """Get rate limit config for user"""
        # Check custom config first
        if user_id in self.custom_configs:
            return self.custom_configs[user_id], 'custom'
        
        # Get tier-based config
        tier = self.user_tiers.get(user_id, UserTier.FREE)
        return self.TIER_CONFIGS[tier], tier.value
    
    def get_limiter(self, user_id: str) -> BaseFineLockRateLimiter:
        """Get or create rate limiter for user's config"""
        config, config_type = self.get_config(user_id)
        
        # Use config as key (same config = same limiter instance)
        key = (
            config_type,
            config.max_requests,
            config.window_seconds,
            config.burst_multiplier
        )
        
        if key not in self.limiters:
            with self._lock:
                if key not in self.limiters:
                    self.limiters[key] = self.algorithm_class(config)
        
        return self.limiters[key]
    
    def check_if_request_is_allowed(
        self,
        user_id: str,
        tier: Optional[UserTier] = None,
        cost: int = 1
    ) -> RateLimitResult:
        """
        Check if request is allowed for user.
        
        Args:
            user_id: User ID, IP address, or API key
            tier: User tier (if not set via set_user_tier)
            cost: Cost of operation (heavy operations can cost more)
        """
        # Set tier if provided
        if tier is not None:
            self.set_user_tier(user_id, tier)
        
        limiter = self.get_limiter(user_id)
        return limiter.check_if_request_is_allowed(user_id, cost)
    
    def cleanup(self, inactive_threshold: float = 3600):
        """Cleanup inactive users from all limiters"""
        total_cleaned = 0
        for limiter in self.limiters.values():
            total_cleaned += limiter.cleanup_inactive_users(inactive_threshold)
        logger.info(f"Total users cleaned across all limiters: {total_cleaned}")
    
    def get_global_stats(self) -> Dict[str, Any]:
        """Get statistics across all limiters"""
        stats = {
            'total_limiters': len(self.limiters),
            'total_users': sum(len(l.user_data) for l in self.limiters.values()),
            'custom_limits': len(self.custom_configs),
            'per_limiter': {}
        }
        
        for key, limiter in self.limiters.items():
            stats['per_limiter'][str(key)] = limiter.get_stats()
        
        return stats


# ============================================================================
# Example Usage and Testing
# ============================================================================

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("=" * 70)
    print("MULTI-TENANT RATE LIMITER WITH FINE-GRAINED LOCKING")
    print("=" * 70)
    print()
    
    # Create multi-tenant rate limiter with sliding window algorithm
    rate_limiter = MultiTenantRateLimiter(algorithm_class=SlidingWindowFineLock)
    
    print("1. Testing FREE tier user:")
    print("-" * 70)
    user_id = "user_free_123"
    for i in range(12):
        result = rate_limiter.check_if_request_is_allowed(user_id, UserTier.FREE)
        print(f"  Request {i+1}: {'✅ Allowed' if result.allowed else '❌ Denied'} "
              f"(Remaining: {result.remaining}, Retry after: {result.retry_after:.2f}s)")
    
    print()
    print("2. Testing PREMIUM tier user:")
    print("-" * 70)
    premium_user = "user_premium_456"
    for i in range(5):
        result = rate_limiter.check_if_request_is_allowed(premium_user, UserTier.PREMIUM)
        print(f"  Request {i+1}: {'✅ Allowed' if result.allowed else '❌ Denied'} "
              f"(Remaining: {result.remaining})")
    
    print()
    print("3. Testing custom limit (VIP user):")
    print("-" * 70)
    vip_user = "user_vip_789"
    vip_config = RateLimitConfig(max_requests=5, window_seconds=10)
    rate_limiter.set_custom_limit(vip_user, vip_config)
    
    for i in range(7):
        result = rate_limiter.check_if_request_is_allowed(vip_user)
        print(f"  Request {i+1}: {'✅ Allowed' if result.allowed else '❌ Denied'} "
              f"(Remaining: {result.remaining})")
    
    print()
    print("4. Testing different operation costs:")
    print("-" * 70)
    api_user = "user_api_999"
    print("  Light operation (cost=1):")
    result = rate_limiter.check_if_request_is_allowed(api_user, UserTier.FREE, cost=1)
    print(f"    {'✅ Allowed' if result.allowed else '❌ Denied'} (Remaining: {result.remaining})")
    
    print("  Heavy operation (cost=5):")
    result = rate_limiter.check_if_request_is_allowed(api_user, UserTier.FREE, cost=5)
    print(f"    {'✅ Allowed' if result.allowed else '❌ Denied'} (Remaining: {result.remaining})")
    
    print()
    print("5. Global Statistics:")
    print("-" * 70)
    stats = rate_limiter.get_global_stats()
    print(f"  Total limiters: {stats['total_limiters']}")
    print(f"  Total users tracked: {stats['total_users']}")
    print(f"  Custom limits configured: {stats['custom_limits']}")
    
    print()
    print("=" * 70)
    print("✅ All tests completed!")
    print("=" * 70)

