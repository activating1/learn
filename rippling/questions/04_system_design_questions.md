# Rippling System Design Questions

High-level system design questions asked in Rippling interviews with structured approaches.

---

## System Design Framework

For all design questions, follow this structure:

1. **Clarify Requirements** (5 min)
   - Functional requirements
   - Non-functional requirements (scale, latency, availability)
   - Constraints and assumptions

2. **Estimate Scale** (5 min)
   - Users, requests/second
   - Storage needs
   - Bandwidth

3. **High-Level Design** (10 min)
   - Core components
   - Data flow
   - API design

4. **Deep Dive** (15 min)
   - Database schema
   - Key algorithms
   - Trade-offs

5. **Address Non-Functional Requirements** (10 min)
   - Scalability
   - Reliability
   - Monitoring

---

## 1. Design Instagram Clone

### Requirements

**Functional:**
- Post photos/videos
- Follow users
- News feed (timeline)
- Like/comment on posts
- Search users/hashtags

**Non-Functional:**
- High availability (99.9%)
- Low latency for feed (<200ms)
- Eventually consistent (feed can be slightly delayed)
- Scale: 500M DAU, 1B+ posts

### High-Level Design

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Clients   │────▶│ Load Balancer│────▶│   API Gateway   │
└─────────────┘     └──────────────┘     └─────────────────┘
                                                  │
                    ┌─────────────────────────────┼─────────────────────────────┐
                    │                             │                             │
                    ▼                             ▼                             ▼
            ┌──────────────┐              ┌──────────────┐              ┌──────────────┐
            │ User Service │              │ Post Service │              │ Feed Service │
            └──────────────┘              └──────────────┘              └──────────────┘
                    │                             │                             │
                    ▼                             ▼                             ▼
            ┌──────────────┐              ┌──────────────┐              ┌──────────────┐
            │   User DB    │              │   Post DB    │              │   Feed Cache │
            │  (Postgres)  │              │ (Cassandra)  │              │   (Redis)    │
            └──────────────┘              └──────────────┘              └──────────────┘
```

### Key Components

**1. User Service:**
- User registration/authentication
- Profile management
- Follow/unfollow

**2. Post Service:**
- Upload media to CDN/S3
- Store post metadata
- Handle likes/comments

**3. Feed Service:**
- Generate personalized feed
- Fan-out on write vs read

### Feed Generation Strategies

**Fan-out on Write (Push Model):**
- When user posts, push to all followers' feeds
- Fast read, slow write
- Good for users with few followers

**Fan-out on Read (Pull Model):**
- Compute feed at read time
- Fast write, slow read
- Good for celebrities with millions of followers

**Hybrid Approach:**
- Push for normal users
- Pull for celebrities (>10K followers)

### Database Schema

```sql
-- Users
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    username VARCHAR(50) UNIQUE,
    email VARCHAR(100),
    created_at TIMESTAMP
);

-- Follows (Graph - use specialized DB like Neo4j for scale)
CREATE TABLE follows (
    follower_id BIGINT,
    followee_id BIGINT,
    created_at TIMESTAMP,
    PRIMARY KEY (follower_id, followee_id)
);

-- Posts (Cassandra for scale)
-- Partition by user_id for efficient writes
-- CREATE TABLE posts (
--     user_id BIGINT,
--     post_id TIMEUUID,
--     media_url TEXT,
--     caption TEXT,
--     created_at TIMESTAMP,
--     PRIMARY KEY (user_id, post_id)
-- ) WITH CLUSTERING ORDER BY (post_id DESC);
```

### Scaling Considerations
- CDN for media delivery
- Sharding: User-based sharding for posts
- Caching: Redis for hot posts and feeds
- Message Queue: Kafka for async feed updates

---

## 2. Design News Aggregator (news.google.com)

### Requirements

**Functional:**
- Aggregate news from multiple sources
- Personalized feed based on interests
- Topic clustering (group related articles)
- Real-time updates
- Search functionality

**Non-Functional:**
- Fresh content (<5 min delay)
- High availability
- Handle 100M+ daily users

### High-Level Design

```
┌─────────────────┐
│  News Sources   │
│ (RSS, APIs)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│   Crawler       │────▶│  Message Queue  │
│   Service       │     │    (Kafka)      │
└─────────────────┘     └────────┬────────┘
                                 │
         ┌───────────────────────┼───────────────────────┐
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Indexer       │     │   ML Pipeline   │     │  Deduplication  │
│   Service       │     │  (Clustering)   │     │    Service      │
└────────┬────────┘     └────────┬────────┘     └────────┬────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                                 ▼
                        ┌─────────────────┐
                        │ Elasticsearch   │
                        │   + Redis       │
                        └────────┬────────┘
                                 │
                                 ▼
                        ┌─────────────────┐
                        │   Feed Service  │
                        └────────┬────────┘
                                 │
                                 ▼
                        ┌─────────────────┐
                        │     Clients     │
                        └─────────────────┘
```

### Key Components

**1. Crawler Service:**
- Pull from RSS feeds, APIs
- Rate limiting per source
- Handle failures gracefully

**2. Deduplication:**
- Detect duplicate/similar articles
- Use simhash or minhash for similarity
- Keep only canonical version

**3. Topic Clustering (ML):**
- NLP to extract keywords/entities
- Cluster similar stories
- Generate topic labels

**4. Personalization:**
- User interest model
- Click history
- Collaborative filtering

### Data Storage

```
News Article:
{
  "article_id": "uuid",
  "source_id": "cnn",
  "url": "https://...",
  "title": "...",
  "content": "...",
  "published_at": "2024-01-15T10:00:00Z",
  "topics": ["technology", "ai"],
  "cluster_id": "uuid",
  "embedding": [0.1, 0.2, ...],  // For similarity
  "freshness_score": 0.95
}
```

### Freshness & Ranking

**Ranking Factors:**
1. Recency (decay over time)
2. Source authority
3. User interests match
4. Engagement signals
5. Geographic relevance

---

## 3. Design Web Crawler

### Requirements

**Functional:**
- Crawl web pages starting from seed URLs
- Extract links and content
- Store page data
- Handle robots.txt

**Non-Functional:**
- Politeness (don't overload sites)
- Scale to billions of pages
- Handle failures gracefully
- Freshness (re-crawl important pages)

### High-Level Design

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ Seed URLs   │────▶│ URL Frontier│────▶│  Fetchers   │
└─────────────┘     │   (Queue)   │     │  (Workers)  │
                    └─────────────┘     └──────┬──────┘
                           ▲                   │
                           │                   ▼
                    ┌──────┴──────┐     ┌─────────────┐
                    │  URL Filter │◀────│   Parser    │
                    │ (Dedup/Seen)│     └──────┬──────┘
                    └─────────────┘            │
                                               ▼
                                        ┌─────────────┐
                                        │  Content    │
                                        │   Store     │
                                        └─────────────┘
```

### Key Components

**1. URL Frontier:**
- Priority queue for URLs to crawl
- Prioritize by: freshness, importance, domain
- Per-domain queues (politeness)

**2. Fetcher Workers:**
- HTTP clients
- Handle redirects, retries
- Respect robots.txt
- Rate limiting per domain

**3. Parser:**
- Extract links
- Extract content
- Handle different formats (HTML, PDF, etc.)

**4. Deduplication:**
- URL normalization
- Content fingerprinting (avoid duplicate content)

### Politeness

```python
class PolitenessController:
    def __init__(self):
        self.last_access = {}  # domain -> timestamp
        self.default_delay = 1.0  # seconds between requests
    
    def can_fetch(self, domain: str) -> bool:
        last = self.last_access.get(domain, 0)
        return time.time() - last >= self.default_delay
    
    def record_fetch(self, domain: str):
        self.last_access[domain] = time.time()
```

### Scaling

- Distribute fetchers across machines
- Shard URL frontier by domain hash
- Use consistent hashing for domain assignment
- Message queue (Kafka) for coordination

---

## 4. Design Event Tracking System

### Requirements

**Functional:**
- Receive events from mobile/web clients
- Store events reliably
- Query: clicks per hour for last 24 hours
- Support various event types

**Non-Functional:**
- High throughput (millions of events/second)
- Low latency ingestion
- Fault tolerant
- Eventually consistent queries OK

### Follow-ups:
- Design client SDK for reliability
- Handle server unreachability
- Handle traffic spikes

### High-Level Design

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Clients   │────▶│   API GW /  │────▶│   Kafka     │
│ (Mobile/Web)│     │   Ingestion │     │  (Buffer)   │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                    ┌──────────────────────────┼──────────────────────────┐
                    │                          │                          │
                    ▼                          ▼                          ▼
            ┌──────────────┐           ┌──────────────┐           ┌──────────────┐
            │ Stream Proc  │           │  Batch Proc  │           │   Raw Data   │
            │ (Flink/Spark)│           │   (Spark)    │           │    (S3)      │
            └──────┬───────┘           └──────┬───────┘           └──────────────┘
                   │                          │
                   ▼                          ▼
            ┌──────────────┐           ┌──────────────┐
            │  Real-time   │           │   Analytics  │
            │   Metrics    │           │      DB      │
            │   (Redis)    │           │   (ClickHouse)│
            └──────────────┘           └──────────────┘
```

### Client SDK Design

```python
class EventSDK:
    """
    Client SDK with reliability features:
    - Batching
    - Retry with backoff
    - Local persistence during outages
    """
    
    def __init__(self, api_endpoint: str):
        self.endpoint = api_endpoint
        self.buffer = []
        self.buffer_size = 100
        self.local_storage = LocalStorage()  # SQLite or similar
        self.retry_queue = []
    
    def track(self, event_type: str, properties: dict):
        event = {
            "type": event_type,
            "properties": properties,
            "timestamp": time.time(),
            "device_id": self.device_id
        }
        
        self.buffer.append(event)
        
        if len(self.buffer) >= self.buffer_size:
            self._flush()
    
    def _flush(self):
        events = self.buffer
        self.buffer = []
        
        try:
            self._send(events)
        except ConnectionError:
            # Persist locally for later retry
            self.local_storage.save(events)
            self._schedule_retry()
    
    def _send(self, events: list):
        # Exponential backoff retry
        for attempt in range(3):
            try:
                response = requests.post(
                    self.endpoint,
                    json={"events": events},
                    timeout=5
                )
                if response.status_code == 200:
                    return
            except Exception:
                time.sleep(2 ** attempt)
        
        raise ConnectionError("Failed to send events")
    
    def _sync_offline_events(self):
        """Called when connectivity restored."""
        events = self.local_storage.get_pending()
        for batch in chunks(events, 100):
            self._send(batch)
            self.local_storage.mark_sent(batch)
```

### Aggregation for Hourly Metrics

```python
# Stream processing (Flink/Spark Streaming)
class ClickAggregator:
    """
    Aggregate clicks into hourly buckets.
    Use tumbling windows.
    """
    
    def process(self, event_stream):
        return (
            event_stream
            .filter(lambda e: e['type'] == 'click')
            .window(TumblingEventTimeWindows.of(Time.hours(1)))
            .aggregate(CountAggregator())
            .sink(RedisTimeSeries())
        )
```

---

## 5. Design ATM System

### Requirements

**Functional:**
- Withdraw cash
- Check balance
- Deposit cash
- Transfer between accounts

**Non-Functional:**
- High availability
- Consistency (no double spending)
- Security
- Handle network partitions

### High-Level Design

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│    ATM      │────▶│    Bank     │────▶│  Core Bank  │
│  Terminal   │◀────│   Gateway   │◀────│   System    │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                                        ┌──────┴──────┐
                                        │  Account DB │
                                        │ (Postgres)  │
                                        └─────────────┘
```

### Transaction Flow

```python
class ATMService:
    def withdraw(self, account_id: str, amount: Decimal, atm_id: str) -> WithdrawalResult:
        """
        Withdraw money with proper transaction handling.
        """
        # 1. Authenticate and authorize
        account = self.get_account(account_id)
        if not self.verify_pin(account):
            return WithdrawalResult.INVALID_PIN
        
        # 2. Check balance (with lock)
        with self.db.transaction():
            balance = self.get_balance_for_update(account_id)  # SELECT FOR UPDATE
            
            if balance < amount:
                return WithdrawalResult.INSUFFICIENT_FUNDS
            
            # 3. Deduct balance
            new_balance = balance - amount
            self.update_balance(account_id, new_balance)
            
            # 4. Record transaction
            self.record_transaction(
                account_id=account_id,
                type="WITHDRAWAL",
                amount=amount,
                atm_id=atm_id
            )
        
        # 5. Dispense cash (hardware interaction)
        self.dispense_cash(atm_id, amount)
        
        return WithdrawalResult.SUCCESS
```

### Handling Edge Cases

**1. Network Partition:**
- Use 2PC or saga pattern
- Store-and-forward for offline ATMs
- Reconciliation process

**2. Cash Dispenser Failure:**
- Transaction should be atomic with dispensing
- Compensating transaction if dispense fails
- Audit log for disputes

**3. Idempotency:**
- Transaction ID for deduplication
- Retry-safe operations

---

## 6. Design Bank Account Service

### Requirements

**Functional:**
- Open/close accounts
- Deposit/withdraw
- Transfer between accounts
- Transaction history

**Non-Functional:**
- ACID transactions
- Audit logging
- High availability

### Clean OOP Design

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime
from enum import Enum
from typing import List, Optional
import threading


class TransactionType(Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"


@dataclass
class Transaction:
    transaction_id: str
    account_id: str
    type: TransactionType
    amount: Decimal
    balance_after: Decimal
    timestamp: datetime
    reference: Optional[str] = None


class InsufficientFundsError(Exception):
    pass


class Account:
    """Bank account with thread-safe operations."""
    
    def __init__(self, account_id: str, owner_id: str, initial_balance: Decimal = Decimal("0")):
        self.account_id = account_id
        self.owner_id = owner_id
        self._balance = initial_balance
        self._transactions: List[Transaction] = []
        self._lock = threading.Lock()
    
    @property
    def balance(self) -> Decimal:
        return self._balance
    
    def deposit(self, amount: Decimal) -> Transaction:
        """Deposit money into account."""
        if amount <= 0:
            raise ValueError("Deposit amount must be positive")
        
        with self._lock:
            self._balance += amount
            txn = self._record_transaction(TransactionType.DEPOSIT, amount)
            return txn
    
    def withdraw(self, amount: Decimal) -> Transaction:
        """Withdraw money from account."""
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive")
        
        with self._lock:
            if self._balance < amount:
                raise InsufficientFundsError(
                    f"Balance {self._balance} insufficient for withdrawal {amount}"
                )
            self._balance -= amount
            txn = self._record_transaction(TransactionType.WITHDRAWAL, amount)
            return txn
    
    def _record_transaction(self, txn_type: TransactionType, amount: Decimal) -> Transaction:
        txn = Transaction(
            transaction_id=f"TXN-{len(self._transactions) + 1}",
            account_id=self.account_id,
            type=txn_type,
            amount=amount,
            balance_after=self._balance,
            timestamp=datetime.now()
        )
        self._transactions.append(txn)
        return txn
    
    def get_statement(self, limit: int = 10) -> List[Transaction]:
        """Get recent transactions."""
        return self._transactions[-limit:]


class BankService:
    """Service for managing bank accounts and transfers."""
    
    def __init__(self):
        self._accounts: dict[str, Account] = {}
        self._transfer_lock = threading.Lock()
    
    def create_account(self, owner_id: str, initial_deposit: Decimal = Decimal("0")) -> Account:
        account_id = f"ACC-{len(self._accounts) + 1:06d}"
        account = Account(account_id, owner_id, initial_deposit)
        self._accounts[account_id] = account
        return account
    
    def get_account(self, account_id: str) -> Optional[Account]:
        return self._accounts.get(account_id)
    
    def transfer(
        self, 
        from_account_id: str, 
        to_account_id: str, 
        amount: Decimal
    ) -> tuple[Transaction, Transaction]:
        """
        Transfer money between accounts atomically.
        Uses lock ordering to prevent deadlock.
        """
        if amount <= 0:
            raise ValueError("Transfer amount must be positive")
        
        from_account = self._accounts.get(from_account_id)
        to_account = self._accounts.get(to_account_id)
        
        if not from_account or not to_account:
            raise ValueError("Account not found")
        
        # Lock ordering to prevent deadlock
        first, second = sorted(
            [from_account, to_account], 
            key=lambda a: a.account_id
        )
        
        with first._lock:
            with second._lock:
                if from_account._balance < amount:
                    raise InsufficientFundsError("Insufficient funds")
                
                from_account._balance -= amount
                to_account._balance += amount
                
                out_txn = from_account._record_transaction(
                    TransactionType.TRANSFER_OUT, amount
                )
                in_txn = to_account._record_transaction(
                    TransactionType.TRANSFER_IN, amount
                )
                
                return out_txn, in_txn
```

---

## Common System Design Patterns

### 1. Rate Limiting
- Token bucket / Leaky bucket
- Sliding window counter
- Distributed rate limiting with Redis

### 2. Caching
- Cache-aside pattern
- Write-through / Write-behind
- Cache invalidation strategies

### 3. Load Balancing
- Round-robin
- Least connections
- Consistent hashing

### 4. Database Scaling
- Read replicas
- Sharding strategies
- Connection pooling

### 5. Message Queues
- Event-driven architecture
- Async processing
- Dead letter queues

### 6. Consistency Patterns
- Strong consistency: 2PC, Paxos, Raft
- Eventual consistency: SAGA, outbox pattern
- Optimistic concurrency control

---

## Tips for System Design Interviews

1. **Ask clarifying questions** - Don't assume requirements
2. **Start with high-level design** - Don't dive into details too early
3. **Make trade-offs explicit** - Explain why you chose certain approaches
4. **Consider scale** - Think about what happens at 10x, 100x scale
5. **Address failures** - How does the system handle failures?
6. **Be practical** - Mention real technologies you'd use
7. **Iterate** - Refine your design as you discuss












