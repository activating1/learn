# Stripe VO: Currency Exchange Rate Service Design

**Source:**
- https://programhelp.net/en/vo/stripe-vo-experience-from-accountant-to-stripe-offer/

**Round Type:** API Integration / System Design

---

## Problem Description

### Background
Stripe handles global payments and money movement, requiring accurate, 
near-real-time currency exchange rates. This data comes from external 
third-party APIs.

### External API Characteristics
- Provides a `GET /rates?from=X&to=Y` endpoint
- Returns: `{ "rate": ..., "timestamp": ... }`
- Has strict rate limits
- Each currency pair requires a separate API call
- Can be unstable or return errors

### Your Task
Design a critical internal service component responsible for:
1. Interacting with the external API
2. Providing stable, reliable, up-to-date exchange rate data
3. Serving other internal Stripe services

---

## Design Considerations

### 1. Caching Strategy

```python
from datetime import datetime, timedelta
from typing import Optional

class ExchangeRateCache:
    def __init__(self, ttl_seconds: int = 300):
        self.cache: dict[tuple[str, str], tuple[float, datetime]] = {}
        self.ttl = timedelta(seconds=ttl_seconds)
    
    def get(self, from_currency: str, to_currency: str) -> Optional[float]:
        key = (from_currency, to_currency)
        if key in self.cache:
            rate, timestamp = self.cache[key]
            if datetime.now() - timestamp < self.ttl:
                return rate
            del self.cache[key]
        return None
    
    def set(self, from_currency: str, to_currency: str, rate: float):
        key = (from_currency, to_currency)
        self.cache[key] = (rate, datetime.now())
```

### 2. Rate Limiting

```python
import time
from collections import deque

class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = deque()
    
    def can_make_request(self) -> bool:
        now = time.time()
        # Remove old requests outside window
        while self.requests and self.requests[0] < now - self.window_seconds:
            self.requests.popleft()
        return len(self.requests) < self.max_requests
    
    def record_request(self):
        self.requests.append(time.time())
    
    def wait_if_needed(self):
        while not self.can_make_request():
            time.sleep(0.1)
        self.record_request()
```

### 3. Retry with Exponential Backoff

```python
import time
import random
from typing import Callable, TypeVar

T = TypeVar('T')

def retry_with_backoff(
    func: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.0
) -> T:
    """Retry function with exponential backoff and jitter"""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
            time.sleep(delay)
```

### 4. Circuit Breaker

```python
from enum import Enum
from datetime import datetime, timedelta

class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered

class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 30
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = timedelta(seconds=recovery_timeout)
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time: Optional[datetime] = None
    
    def can_execute(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            if datetime.now() - self.last_failure_time > self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        return True  # HALF_OPEN allows one request
    
    def record_success(self):
        self.failure_count = 0
        self.state = CircuitState.CLOSED
    
    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
```

---

## Complete Service Implementation

```python
import requests
from dataclasses import dataclass
from typing import Optional
from datetime import datetime
import logging

@dataclass
class ExchangeRate:
    from_currency: str
    to_currency: str
    rate: float
    timestamp: datetime

class CurrencyExchangeService:
    """
    Reliable currency exchange rate service.
    
    Features:
    - Caching with TTL
    - Rate limiting
    - Retry with exponential backoff
    - Circuit breaker for fault tolerance
    - Fallback to stale cache on failure
    """
    
    def __init__(
        self,
        api_base_url: str,
        cache_ttl_seconds: int = 300,
        rate_limit_requests: int = 100,
        rate_limit_window: int = 60
    ):
        self.api_base_url = api_base_url
        self.cache = ExchangeRateCache(cache_ttl_seconds)
        self.stale_cache = {}  # Fallback when API fails
        self.rate_limiter = RateLimiter(rate_limit_requests, rate_limit_window)
        self.circuit_breaker = CircuitBreaker()
        self.logger = logging.getLogger(__name__)
    
    def get_rate(
        self,
        from_currency: str,
        to_currency: str
    ) -> Optional[ExchangeRate]:
        """
        Get exchange rate with full reliability features.
        """
        # 1. Check cache first
        cached_rate = self.cache.get(from_currency, to_currency)
        if cached_rate is not None:
            return ExchangeRate(
                from_currency=from_currency,
                to_currency=to_currency,
                rate=cached_rate,
                timestamp=datetime.now()
            )
        
        # 2. Check circuit breaker
        if not self.circuit_breaker.can_execute():
            self.logger.warning("Circuit breaker open, using stale cache")
            return self._get_stale_rate(from_currency, to_currency)
        
        # 3. Fetch from API with rate limiting and retry
        try:
            self.rate_limiter.wait_if_needed()
            rate_data = retry_with_backoff(
                lambda: self._fetch_rate(from_currency, to_currency)
            )
            
            # Update caches
            self.cache.set(from_currency, to_currency, rate_data['rate'])
            self.stale_cache[(from_currency, to_currency)] = rate_data['rate']
            self.circuit_breaker.record_success()
            
            return ExchangeRate(
                from_currency=from_currency,
                to_currency=to_currency,
                rate=rate_data['rate'],
                timestamp=datetime.fromisoformat(rate_data['timestamp'])
            )
            
        except Exception as e:
            self.logger.error(f"Failed to fetch rate: {e}")
            self.circuit_breaker.record_failure()
            return self._get_stale_rate(from_currency, to_currency)
    
    def _fetch_rate(self, from_currency: str, to_currency: str) -> dict:
        """Make actual API call"""
        url = f"{self.api_base_url}/rates"
        params = {"from": from_currency, "to": to_currency}
        
        response = requests.get(url, params=params, timeout=5)
        response.raise_for_status()
        return response.json()
    
    def _get_stale_rate(
        self,
        from_currency: str,
        to_currency: str
    ) -> Optional[ExchangeRate]:
        """Fallback to stale cache"""
        key = (from_currency, to_currency)
        if key in self.stale_cache:
            return ExchangeRate(
                from_currency=from_currency,
                to_currency=to_currency,
                rate=self.stale_cache[key],
                timestamp=datetime.now()  # Note: stale data
            )
        return None
```

---

## Interview Discussion Points

### Trade-offs

1. **Cache TTL vs Freshness**
   - Short TTL: More API calls, fresher data
   - Long TTL: Fewer calls, stale data risk

2. **Rate Limiting Strategy**
   - Token bucket vs sliding window
   - Client-side vs server-side enforcement

3. **Circuit Breaker Thresholds**
   - Too sensitive: Frequent unnecessary trips
   - Too lenient: Prolonged failure impact

4. **Consistency vs Availability**
   - Stale cache provides availability
   - May sacrifice consistency during outages

### Scaling Considerations

- **Distributed caching** (Redis) for multi-instance
- **Pre-warming cache** for popular currency pairs
- **Async batch fetching** to reduce API calls
- **Multiple providers** for redundancy

---

## Key Questions to Ask

1. Which currency pairs are most commonly used?
2. What's the acceptable staleness for rates?
3. What's the API's SLA and rate limits?
4. How critical is consistency vs availability?
5. Do we need audit logging for rate lookups?











