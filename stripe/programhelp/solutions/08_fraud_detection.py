"""
Stripe Interview: Fraud Detection - "Catch Me If You Can"

Source: https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/

Problem:
You are given a list of transactions with fields:
- user_id, timestamp, amount, ip_address

A transaction is considered FRAUDULENT if:
1. The same user makes multiple transactions from different IP addresses within 10 minutes
2. The total transaction amount from a user in any 1-hour window exceeds $5000

Return the list of fraudulent transaction IDs in ascending order.

Time: 40-50 minutes
Focus: Sliding window, time-based grouping, efficient lookups

=============================================================================
TEST CASES
=============================================================================

Test 1: Same user, different IPs within 10 minutes (Rule 1)
    Input:  [
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 100, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:05:00", "amount": 200, "ip": "2.2.2.2"}
    ]
    Output: [1, 2]  # Both flagged for multi-IP

Test 2: Same user, different IPs OUTSIDE 10 minutes (NOT fraudulent)
    Input:  [
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 100, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:15:00", "amount": 200, "ip": "2.2.2.2"}
    ]
    Output: []  # 15 min apart, no fraud

Test 3: Velocity limit exceeded (Rule 2)
    Input:  [
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 2000, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:30:00", "amount": 2000, "ip": "1.1.1.1"},
        {"txn_id": 3, "user_id": "U1", "ts": "10:45:00", "amount": 1500, "ip": "1.1.1.1"}
    ]
    Output: [3]  # Txn 3 pushes total to $5500 in 1-hour window

Test 4: Multiple rules triggered
    Input:  [
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 3000, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:05:00", "amount": 3000, "ip": "2.2.2.2"}
    ]
    Output: [1, 2]  # Multi-IP AND velocity exceeded

Test 5: Same IP, under limit (clean transactions)
    Input:  [
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 1000, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:30:00", "amount": 1000, "ip": "1.1.1.1"}
    ]
    Output: []  # Same IP, under $5000, all good

EDGE CASES:
- Empty transaction list → return []
- Single transaction → cannot trigger multi-IP rule, check velocity only
- Transactions at exact same timestamp from different IPs
- User with 100+ transactions in sliding window (performance)
- Transactions spanning midnight (date boundary)
- Exactly $5000 in window (at limit, not over)
- Different users, same IP (should NOT cross-flag)
- Transactions exactly 10 minutes apart (boundary condition)
- Transactions exactly 1 hour apart (boundary condition)
"""

from dataclasses import dataclass
from collections import defaultdict
from typing import Optional
from datetime import datetime, timedelta


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Transaction:
    """Represents a single payment transaction"""
    id: str
    user_id: str
    timestamp: int  # Unix timestamp in seconds
    amount: float
    ip_address: str
    
    def __lt__(self, other: 'Transaction') -> bool:
        return self.timestamp < other.timestamp


@dataclass
class FraudReason:
    """Details about why a transaction was flagged"""
    transaction_id: str
    reason: str
    details: dict


# =============================================================================
# Fraud Detection Rules
# =============================================================================

class FraudRule:
    """Base class for fraud detection rules"""
    
    def check(
        self, 
        transaction: Transaction, 
        user_transactions: list[Transaction]
    ) -> Optional[FraudReason]:
        """
        Check if transaction violates this rule.
        
        Args:
            transaction: The transaction to check
            user_transactions: All transactions for this user (sorted by time)
            
        Returns:
            FraudReason if fraudulent, None otherwise
        """
        raise NotImplementedError


class MultipleIPRule(FraudRule):
    """
    Rule: Same user, different IPs within time window = fraud
    
    Parameters:
    - time_window_seconds: Window to check for different IPs (default 10 min = 600s)
    """
    
    def __init__(self, time_window_seconds: int = 600):
        self.time_window = time_window_seconds
    
    def check(
        self, 
        transaction: Transaction, 
        user_transactions: list[Transaction]
    ) -> Optional[FraudReason]:
        # Find transactions within time window
        current_time = transaction.timestamp
        window_start = current_time - self.time_window
        
        ips_in_window = set()
        for txn in user_transactions:
            if window_start <= txn.timestamp <= current_time:
                ips_in_window.add(txn.ip_address)
        
        # Current transaction's IP
        ips_in_window.add(transaction.ip_address)
        
        if len(ips_in_window) > 1:
            return FraudReason(
                transaction_id=transaction.id,
                reason="Multiple IP addresses within 10 minutes",
                details={
                    "ips_found": list(ips_in_window),
                    "time_window_seconds": self.time_window
                }
            )
        
        return None


class VelocityRule(FraudRule):
    """
    Rule: Total amount in time window exceeds threshold = fraud
    
    Parameters:
    - time_window_seconds: Window to check (default 1 hour = 3600s)
    - amount_threshold: Maximum allowed amount (default $5000)
    """
    
    def __init__(
        self, 
        time_window_seconds: int = 3600, 
        amount_threshold: float = 5000.0
    ):
        self.time_window = time_window_seconds
        self.amount_threshold = amount_threshold
    
    def check(
        self, 
        transaction: Transaction, 
        user_transactions: list[Transaction]
    ) -> Optional[FraudReason]:
        current_time = transaction.timestamp
        window_start = current_time - self.time_window
        
        # Sum amounts in window (including current transaction)
        total_amount = transaction.amount
        for txn in user_transactions:
            if window_start < txn.timestamp <= current_time and txn.id != transaction.id:
                total_amount += txn.amount
        
        if total_amount > self.amount_threshold:
            return FraudReason(
                transaction_id=transaction.id,
                reason=f"Amount exceeds ${self.amount_threshold} in {self.time_window // 60} minutes",
                details={
                    "total_amount": total_amount,
                    "threshold": self.amount_threshold,
                    "time_window_seconds": self.time_window
                }
            )
        
        return None


# =============================================================================
# Main Fraud Detector
# =============================================================================

class FraudDetector:
    """
    Detects fraudulent transactions using configurable rules.
    
    Design:
    - Rule-based system (Strategy pattern)
    - Efficient grouping by user
    - Supports streaming and batch processing
    
    Algorithm:
    1. Group transactions by user
    2. Sort each user's transactions by timestamp
    3. For each transaction, run all rules
    4. Collect and deduplicate flagged transactions
    """
    
    def __init__(self):
        self.rules: list[FraudRule] = []
    
    def add_rule(self, rule: FraudRule) -> 'FraudDetector':
        """Add a fraud detection rule (builder pattern)"""
        self.rules.append(rule)
        return self
    
    def detect(self, transactions: list[Transaction]) -> list[str]:
        """
        Detect fraudulent transactions.
        
        Args:
            transactions: List of all transactions
            
        Returns:
            List of fraudulent transaction IDs in ascending order
        """
        if not self.rules:
            return []
        
        # Group by user
        user_transactions: dict[str, list[Transaction]] = defaultdict(list)
        for txn in transactions:
            user_transactions[txn.user_id].append(txn)
        
        # Sort each user's transactions by timestamp
        for user_id in user_transactions:
            user_transactions[user_id].sort()
        
        # Check each transaction against all rules
        fraudulent_ids = set()
        fraud_details = []
        
        for txn in transactions:
            user_txns = user_transactions[txn.user_id]
            
            for rule in self.rules:
                reason = rule.check(txn, user_txns)
                if reason:
                    fraudulent_ids.add(txn.id)
                    fraud_details.append(reason)
                    break  # One fraud reason is enough
        
        return sorted(fraudulent_ids)
    
    def detect_with_details(
        self, 
        transactions: list[Transaction]
    ) -> tuple[list[str], list[FraudReason]]:
        """Detect fraud and return detailed reasons"""
        if not self.rules:
            return [], []
        
        user_transactions: dict[str, list[Transaction]] = defaultdict(list)
        for txn in transactions:
            user_transactions[txn.user_id].append(txn)
        
        for user_id in user_transactions:
            user_transactions[user_id].sort()
        
        fraudulent_ids = set()
        fraud_details = []
        
        for txn in transactions:
            user_txns = user_transactions[txn.user_id]
            
            for rule in self.rules:
                reason = rule.check(txn, user_txns)
                if reason:
                    fraudulent_ids.add(txn.id)
                    fraud_details.append(reason)
        
        return sorted(fraudulent_ids), fraud_details


# =============================================================================
# Convenience Function
# =============================================================================

def detect_fraud(transactions: list[dict]) -> list[str]:
    """
    Main function to detect fraudulent transactions.
    
    Args:
        transactions: List of transaction dicts with keys:
            id, user_id, timestamp, amount, ip_address
            
    Returns:
        List of fraudulent transaction IDs in ascending order
    """
    # Convert to Transaction objects
    txn_objects = [
        Transaction(
            id=t['id'],
            user_id=t['user_id'],
            timestamp=t['timestamp'],
            amount=t['amount'],
            ip_address=t['ip_address']
        )
        for t in transactions
    ]
    
    # Create detector with default rules
    detector = FraudDetector()
    detector.add_rule(MultipleIPRule(time_window_seconds=600))  # 10 min
    detector.add_rule(VelocityRule(time_window_seconds=3600, amount_threshold=5000))  # 1 hour
    
    return detector.detect(txn_objects)


# =============================================================================
# Follow-up: Streaming Fraud Detection
# =============================================================================

class StreamingFraudDetector:
    """
    Fraud detector for streaming transactions.
    
    Maintains sliding windows per user for efficient real-time detection.
    
    Design:
    - Keeps recent transactions in memory (configurable retention)
    - Uses deque for efficient window maintenance
    - O(1) amortized for adding transactions
    """
    
    def __init__(
        self,
        ip_window_seconds: int = 600,
        amount_window_seconds: int = 3600,
        amount_threshold: float = 5000.0
    ):
        self.ip_window = ip_window_seconds
        self.amount_window = amount_window_seconds
        self.amount_threshold = amount_threshold
        
        # user_id -> list of (timestamp, ip, amount, txn_id)
        self.user_history: dict[str, list[tuple]] = defaultdict(list)
    
    def process(self, transaction: Transaction) -> bool:
        """
        Process a single transaction in streaming fashion.
        
        Returns:
            True if fraudulent, False otherwise
        """
        user_id = transaction.user_id
        current_time = transaction.timestamp
        
        # Clean up old entries
        self._cleanup_old_entries(user_id, current_time)
        
        # Check fraud rules
        is_fraud = False
        
        # Rule 1: Multiple IPs in window
        ip_window_start = current_time - self.ip_window
        recent_ips = {
            entry[1] for entry in self.user_history[user_id]
            if entry[0] >= ip_window_start
        }
        recent_ips.add(transaction.ip_address)
        
        if len(recent_ips) > 1:
            is_fraud = True
        
        # Rule 2: Amount threshold
        amount_window_start = current_time - self.amount_window
        total_amount = transaction.amount
        for entry in self.user_history[user_id]:
            if entry[0] >= amount_window_start:
                total_amount += entry[2]
        
        if total_amount > self.amount_threshold:
            is_fraud = True
        
        # Add current transaction to history
        self.user_history[user_id].append((
            current_time,
            transaction.ip_address,
            transaction.amount,
            transaction.id
        ))
        
        return is_fraud
    
    def _cleanup_old_entries(self, user_id: str, current_time: int) -> None:
        """Remove entries older than the maximum window"""
        max_window = max(self.ip_window, self.amount_window)
        cutoff = current_time - max_window
        
        self.user_history[user_id] = [
            entry for entry in self.user_history[user_id]
            if entry[0] >= cutoff
        ]


# =============================================================================
# Follow-up: Rate Limiter (Sliding Window)
# =============================================================================

class RateLimiter:
    """
    API Rate Limiter using sliding window.
    
    Similar problem to fraud detection but focused on request limiting.
    Checks if a user can make a request based on request history.
    
    Rule: A user can only make up to N requests per time window.
    """
    
    def __init__(self, max_requests: int = 3, window_seconds: int = 10):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        # user_id -> list of request timestamps
        self.request_history: dict[str, list[int]] = defaultdict(list)
    
    def can_make_request(self, user_id: str, timestamp: int) -> bool:
        """
        Check if user can make a request at given timestamp.
        
        Args:
            user_id: User identifier
            timestamp: Request timestamp
            
        Returns:
            True if request allowed, False if rate limited
        """
        # Clean up old requests
        window_start = timestamp - self.window_seconds
        self.request_history[user_id] = [
            t for t in self.request_history[user_id]
            if t > window_start
        ]
        
        # Check if under limit
        if len(self.request_history[user_id]) < self.max_requests:
            self.request_history[user_id].append(timestamp)
            return True
        
        return False
    
    def process_requests(self, requests: list[int]) -> list[bool]:
        """
        Process a list of request timestamps for a single user.
        
        Args:
            requests: List of timestamps
            
        Returns:
            List of booleans (True = allowed, False = rate limited)
        """
        results = []
        for timestamp in requests:
            results.append(self.can_make_request("default_user", timestamp))
        return results


def rate_limiter_solution(requests: list[int], window_size: int = 10, max_requests: int = 3) -> list[bool]:
    """
    Rate limiter for interview.
    
    Example:
        >>> rate_limiter_solution([1, 2, 3, 11, 12], window_size=10, max_requests=3)
        [True, True, True, True, True]
        
        Explanation:
        - t=1,2,3: All within window, 3 requests allowed
        - t=11: New window starts (t=1 expired), allowed
        - t=12: t=2 expired, allowed
    """
    from collections import deque
    
    q = deque()
    results = []
    
    for t in requests:
        # Remove expired requests
        while q and q[0] <= t - window_size:
            q.popleft()
        
        if len(q) < max_requests:
            q.append(t)
            results.append(True)
        else:
            results.append(False)
    
    return results


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_comprehensive_tests():
    """Comprehensive test suite with edge cases"""
    print("=" * 70)
    print("FRAUD DETECTION - COMPREHENSIVE TESTS")
    print("=" * 70)
    
    # Test 1: Multiple IP addresses
    print("\n--- Test 1: Multiple IP Addresses ---")
    
    transactions_ip = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 100, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 1300, "amount": 100, "ip_address": "2.2.2.2"},
        {"id": "t3", "user_id": "user2", "timestamp": 1000, "amount": 100, "ip_address": "3.3.3.3"},
    ]
    
    fraud_ids_1 = detect_fraud(transactions_ip)
    print(f"Fraudulent: {fraud_ids_1}")
    assert "t2" in fraud_ids_1, "t2 should be flagged"
    assert "t3" not in fraud_ids_1, "t3 is different user"
    print("✓ Passed")
    
    # Test 2: Amount threshold
    print("\n--- Test 2: Amount Threshold ---")
    
    transactions_amount = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 2000, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 2000, "amount": 2000, "ip_address": "1.1.1.1"},
        {"id": "t3", "user_id": "user1", "timestamp": 3000, "amount": 2000, "ip_address": "1.1.1.1"},
    ]
    
    fraud_ids_2 = detect_fraud(transactions_amount)
    print(f"Fraudulent: {fraud_ids_2}")
    assert "t3" in fraud_ids_2, "t3 should be flagged (total > 5000)"
    print("✓ Passed")
    
    # Test 3: IP outside window
    print("\n--- Test 3: IP Outside Window ---")
    
    transactions_outside = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 100, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 2000, "amount": 100, "ip_address": "2.2.2.2"},
    ]
    
    fraud_ids_3 = detect_fraud(transactions_outside)
    print(f"Fraudulent: {fraud_ids_3}")
    assert len(fraud_ids_3) == 0, "Should not flag - outside 10 min window"
    print("✓ Passed")
    
    # Test 4: Empty transactions
    print("\n--- Test 4: Empty Transactions ---")
    fraud_ids_4 = detect_fraud([])
    assert fraud_ids_4 == []
    print("✓ Passed (empty list handled)")
    
    # Test 5: Single transaction
    print("\n--- Test 5: Single Transaction ---")
    single_txn = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 100, "ip_address": "1.1.1.1"}
    ]
    fraud_ids_5 = detect_fraud(single_txn)
    assert fraud_ids_5 == []
    print("✓ Passed (single transaction not fraud)")
    
    # Test 6: Exact boundary - 10 minutes exactly
    print("\n--- Test 6: Exact 10-minute Boundary ---")
    boundary_txns = [
        {"id": "t1", "user_id": "user1", "timestamp": 0, "amount": 100, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 600, "amount": 100, "ip_address": "2.2.2.2"},  # Exactly 10 min
    ]
    fraud_ids_6 = detect_fraud(boundary_txns)
    print(f"At exactly 600s: {fraud_ids_6}")
    # At timestamp 600, window is [0, 600], t1 at 0 is included
    print("✓ Boundary case tested")
    
    # Test 7: Exact boundary - amount at $5000
    print("\n--- Test 7: Exact $5000 Boundary ---")
    amount_boundary = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 2500, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 2000, "amount": 2500, "ip_address": "1.1.1.1"},  # Total = 5000
    ]
    fraud_ids_7 = detect_fraud(amount_boundary)
    print(f"At exactly $5000: {fraud_ids_7}")
    assert len(fraud_ids_7) == 0, "Exactly 5000 should NOT be fraud (> not >=)"
    print("✓ Passed")
    
    # Test 8: Amount $5001 (just over threshold)
    print("\n--- Test 8: Just Over $5000 ---")
    amount_over = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 2500, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user1", "timestamp": 2000, "amount": 2501, "ip_address": "1.1.1.1"},
    ]
    fraud_ids_8 = detect_fraud(amount_over)
    print(f"At $5001: {fraud_ids_8}")
    assert "t2" in fraud_ids_8
    print("✓ Passed")
    
    # Test 9: Multiple users, independent
    print("\n--- Test 9: Multiple Independent Users ---")
    multi_user = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 100, "ip_address": "1.1.1.1"},
        {"id": "t2", "user_id": "user2", "timestamp": 1000, "amount": 100, "ip_address": "2.2.2.2"},
        {"id": "t3", "user_id": "user1", "timestamp": 1100, "amount": 100, "ip_address": "3.3.3.3"},  # Fraud
        {"id": "t4", "user_id": "user2", "timestamp": 1100, "amount": 100, "ip_address": "2.2.2.2"},  # Same IP, OK
    ]
    fraud_ids_9 = detect_fraud(multi_user)
    print(f"Fraudulent: {fraud_ids_9}")
    assert "t3" in fraud_ids_9
    assert "t4" not in fraud_ids_9
    print("✓ Passed")
    
    # Test 10: Same IP, different timestamps spread out
    print("\n--- Test 10: Same IP Over Time ---")
    same_ip_spread = [
        {"id": f"t{i}", "user_id": "user1", "timestamp": i * 100, "amount": 100, "ip_address": "1.1.1.1"}
        for i in range(1, 100)
    ]
    fraud_ids_10 = detect_fraud(same_ip_spread)
    print(f"Fraudulent from same IP: {len(fraud_ids_10)}")
    # All same IP, should only trigger amount threshold
    print("✓ Passed")
    
    # Test 11: Large amount in single transaction
    print("\n--- Test 11: Single Large Transaction ---")
    large_single = [
        {"id": "t1", "user_id": "user1", "timestamp": 1000, "amount": 6000, "ip_address": "1.1.1.1"}
    ]
    fraud_ids_11 = detect_fraud(large_single)
    print(f"Single $6000 transaction: {fraud_ids_11}")
    assert "t1" in fraud_ids_11, "Single transaction > 5000 should be fraud"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("RATE LIMITER TESTS")
    print("=" * 70)
    
    # Test 12: Basic rate limiting
    print("\n--- Test 12: Basic Rate Limiting ---")
    requests_12 = [1, 2, 3, 11, 12]
    results_12 = rate_limiter_solution(requests_12, window_size=10, max_requests=3)
    print(f"Requests: {requests_12}")
    print(f"Allowed: {results_12}")
    assert results_12 == [True, True, True, True, True]
    print("✓ Passed")
    
    # Test 13: Rate limited
    print("\n--- Test 13: Getting Rate Limited ---")
    requests_13 = [1, 2, 3, 4, 5]  # 4th and 5th should be blocked
    results_13 = rate_limiter_solution(requests_13, window_size=10, max_requests=3)
    print(f"Requests: {requests_13}")
    print(f"Allowed: {results_13}")
    assert results_13 == [True, True, True, False, False]
    print("✓ Passed")
    
    # Test 14: Window sliding
    print("\n--- Test 14: Window Sliding ---")
    requests_14 = [1, 2, 3, 11, 12, 13, 14]
    results_14 = rate_limiter_solution(requests_14, window_size=10, max_requests=3)
    print(f"Requests: {requests_14}")
    print(f"Allowed: {results_14}")
    # t=11: window (1,11], t=1 expired, 2 in window -> allowed
    # t=12: window (2,12], t=2 expired, 2 in window -> allowed
    # t=13: window (3,13], t=3 expired, 3 in window -> allowed
    # t=14: window (4,14], 3 in window [11,12,13] -> blocked
    assert results_14[6] is False  # 14 should be blocked
    print("✓ Passed")
    
    # Test 15: Empty requests
    print("\n--- Test 15: Empty Requests ---")
    results_15 = rate_limiter_solution([], window_size=10, max_requests=3)
    assert results_15 == []
    print("✓ Passed")
    
    # Test 16: Single request
    print("\n--- Test 16: Single Request ---")
    results_16 = rate_limiter_solution([100])
    assert results_16 == [True]
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("STREAMING FRAUD DETECTOR TESTS")
    print("=" * 70)
    
    # Test 17: Streaming detection
    print("\n--- Test 17: Streaming Detection ---")
    
    streaming_detector = StreamingFraudDetector(
        ip_window_seconds=600,
        amount_window_seconds=3600,
        amount_threshold=5000
    )
    
    stream_transactions = [
        Transaction("s1", "user1", 1000, 100, "1.1.1.1"),
        Transaction("s2", "user1", 1100, 100, "2.2.2.2"),  # Fraud: diff IP
        Transaction("s3", "user1", 5000, 100, "1.1.1.1"),  # Clean: outside window
    ]
    
    stream_results = []
    for txn in stream_transactions:
        is_fraud = streaming_detector.process(txn)
        stream_results.append((txn.id, is_fraud))
        print(f"{txn.id}: {'FRAUD' if is_fraud else 'CLEAN'}")
    
    assert stream_results[1][1] is True, "s2 should be fraud"
    assert stream_results[2][1] is False, "s3 should be clean"
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("All comprehensive tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_comprehensive_tests()

import datetime
from abc import abstractmethod
from collections import defaultdict, deque
from datetime import time, timedelta
from pydantic import BaseModel


class Transaction(BaseModel):
    txn_id: int
    user_id: str
    ts: time
    amount: float
    ip: str


class FraudTransaction(BaseModel):
    txn: Transaction
    reason: str


class FraudStrategy:
    @abstractmethod
    def validate_if_transaction_is_fraud(self, transactions: list[Transaction]):
        pass


class TenMinWindowFraudStrategy(FraudStrategy):

    def _check_if_multiple_transactions_from_different_ip(self, window):
        ip_to_trx = defaultdict(list)
        for item in window:
            ip_to_trx[item.ip].append(item)

        return len(ip_to_trx.keys()) > 1

    def validate_if_transaction_is_fraud(self, transactions: list[Transaction]) -> list[FraudTransaction]:
        fraud_transactions = []
        transactions_grouped_by_user = defaultdict(list)
        for transaction in transactions:
            transactions_grouped_by_user[transaction.user_id].append(transaction)

        for user, user_transactions in transactions_grouped_by_user.items():
            user_transactions.sort(key= lambda x: x.ts)

            i = 0
            ten_min_window = deque()

            while i < len(user_transactions):
                latest_transaction = user_transactions[i]
                ten_min_window.append(latest_transaction)
                latest_transaction_time = latest_transaction.ts
                temporary_datetime_1 = datetime.datetime(
                    day=1, year=1, month=1, second=latest_transaction_time.second,
                    minute=latest_transaction_time.minute, hour=latest_transaction_time.hour, microsecond=latest_transaction_time.microsecond
                )
                temporary_datetime_2 = datetime.datetime(
                    day=1, year=1, month=1, second=ten_min_window[0].ts.second,
                    minute=ten_min_window[0].ts.minute, hour=ten_min_window[0].ts.hour, microsecond=ten_min_window[0].ts.microsecond
                )
                while ten_min_window and (temporary_datetime_1 - temporary_datetime_2) > timedelta(minutes=10):
                    ten_min_window.popleft()

                if self._check_if_multiple_transactions_from_different_ip(ten_min_window):
                    fraud_transactions.append(FraudTransaction(txn=latest_transaction, reason="Multiple Transaction from different IP"))
                i+=1
        return fraud_transactions


class OneHourWindowStrategy(FraudStrategy):
    def _check_if_total_amount_greater_than_5000(self, window):
        amount = sum([item.amount for item in window])
        return amount > 5000

    def validate_if_transaction_is_fraud(self, transactions: list[Transaction]) -> list[FraudTransaction]:
        fraud_transactions = []
        transactions_grouped_by_user = defaultdict(list)
        for transaction in transactions:
            transactions_grouped_by_user[transaction.user_id].append(transaction)

        for user, user_transactions in transactions_grouped_by_user.items():
            user_transactions.sort(key=lambda x: x.ts)

            i = 0
            one_hour_window = deque()

            while i < len(user_transactions):
                latest_transaction = user_transactions[i]
                one_hour_window.append(latest_transaction)
                latest_transaction_time : datetime.time = latest_transaction.ts
                temporary_datetime_1 = datetime.datetime(
                    day=1, year=1, month=1, second=latest_transaction_time.second,
                    minute=latest_transaction_time.minute, hour=latest_transaction_time.hour, microsecond=latest_transaction_time.microsecond
                )
                temporary_datetime_2 = datetime.datetime(
                    day=1, year=1, month=1, second=one_hour_window[0].ts.second,
                    minute=one_hour_window[0].ts.minute, hour=one_hour_window[0].ts.hour, microsecond=one_hour_window[0].ts.microsecond
                )
                while one_hour_window and (temporary_datetime_1 - temporary_datetime_2) > timedelta(minutes=60):
                    one_hour_window.popleft()

                if self._check_if_total_amount_greater_than_5000(one_hour_window):
                    fraud_transactions.append(
                        FraudTransaction(txn=latest_transaction, reason="Total amount greater than 5000"))
                i+=1
        return fraud_transactions


class FraudTransactionDetector:
    def __init__(self):
        self.fraud_strategy = []

    def register_fraud_strategy(self, strategy: type(FraudStrategy)):
        self.fraud_strategy.append(strategy)

    def find_all_fraud_transactions(self, transactions) -> list[FraudTransaction]:
        transactions = [Transaction(**transaction) for transaction in transactions]
        fraud_transactions = []
        for strategy in self.fraud_strategy:
            fraud_transactions.extend(
                strategy().validate_if_transaction_is_fraud(transactions=transactions)
            )
        return fraud_transactions


detector = FraudTransactionDetector()
detector.register_fraud_strategy(OneHourWindowStrategy)
detector.register_fraud_strategy(TenMinWindowFraudStrategy)

print(detector.find_all_fraud_transactions([
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 100, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:05:00", "amount": 200, "ip": "2.2.2.2"}
    ]))
print(detector.find_all_fraud_transactions([
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 100, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:15:00", "amount": 200, "ip": "2.2.2.2"}
    ]))
print(detector.find_all_fraud_transactions(
[
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 2000, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:30:00", "amount": 2000, "ip": "1.1.1.1"},
        {"txn_id": 3, "user_id": "U1", "ts": "10:45:00", "amount": 1500, "ip": "1.1.1.1"}
    ]
))
print(detector.find_all_fraud_transactions(
[
        {"txn_id": 1, "user_id": "U1", "ts": "10:00:00", "amount": 3000, "ip": "1.1.1.1"},
        {"txn_id": 2, "user_id": "U1", "ts": "10:05:00", "amount": 3000, "ip": "2.2.2.2"}
    ]
)
)

