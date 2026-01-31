"""
Stripe Interview: Store Closing Time Penalty

Source: https://programhelp.net/en/oa/stripe-oa-interview-questions-experience/

Problem:
Given a customer visit log for a store, find the optimal closing time to minimize penalty.

Part 1: Compute Penalty
    - Input: log string like "N Y Y N Y" (Y=customer came, N=no customer)
    - Input: closing_time (hour index when store closes)
    - Penalty rules:
        * If N (no customer) when store is OPEN → +1 (wasted operating cost)
        * If Y (customer comes) when store is CLOSED → +1 (missed customer)
    
    Example: log="Y Y N Y", closing_time=2
        - Hours 0,1 are OPEN: log[0]='Y'(ok), log[1]='Y'(ok) → 0 penalty
        - Hours 2,3 are CLOSED: log[2]='N'(ok), log[3]='Y'(missed!) → 1 penalty
        - Total: 1

Part 2: Find Minimum Penalty Closing Time
    - Given log, find closing_time that minimizes penalty
    - Try all closing times from 0 to len(log)

Part 3: Nested Stores (Multiple Logs)
    - Input: "BEGIN BEGIN Y N END Y Y END" (nested BEGIN/END blocks)
    - Parse using stack, find optimal closing for each store
    - Return list of closing times

=============================================================================
TEST CASES - Part 1 (Compute Penalty)
=============================================================================

Test 1: Basic
    log = "Y Y N Y", closing_time = 2
    OPEN hours (0-1): Y, Y → 0 N's → 0 penalty
    CLOSED hours (2-3): N, Y → 1 Y → 1 penalty
    Total: 1

Test 2: Close immediately (closing_time = 0)
    log = "Y Y N Y", closing_time = 0
    OPEN hours: none
    CLOSED hours (0-3): Y, Y, N, Y → 3 Y's → 3 penalty
    Total: 3

Test 3: Never close (closing_time = 4)
    log = "Y Y N Y", closing_time = 4
    OPEN hours (0-3): Y, Y, N, Y → 1 N → 1 penalty
    CLOSED hours: none
    Total: 1

Test 4: All customers come
    log = "Y Y Y Y", closing_time = 2
    OPEN (0-1): 0 N's → 0
    CLOSED (2-3): 2 Y's → 2
    Total: 2

Test 5: No customers
    log = "N N N N", closing_time = 2
    OPEN (0-1): 2 N's → 2
    CLOSED (2-3): 0 Y's → 0
    Total: 2

=============================================================================
TEST CASES - Part 2 (Optimal Closing Time)
=============================================================================

Test 1: log = "Y Y N Y"
    closing=0: 3 (Y Y _ Y all closed)
    closing=1: 2 (Y open, Y N Y closed → 2 Y's)
    closing=2: 1 (Y Y open with 0 N, N Y closed → 1 Y)
    closing=3: 2 (Y Y N open → 1 N, Y closed → 1 Y) 
    closing=4: 1 (Y Y N Y all open → 1 N)
    Minimum: 1 at closing=2 or closing=4

Test 2: log = "N N N N"
    Best: close at 0 (all closed, no Y's missed)
    Penalty: 0

Test 3: log = "Y Y Y Y"  
    Best: close at 4 (all open, no N's)
    Penalty: 0

=============================================================================
TEST CASES - Part 3 (Nested Stores)
=============================================================================

Test 1: "BEGIN Y N Y END"
    One store with log "Y N Y"
    Optimal closing: ?

Test 2: "BEGIN BEGIN Y N END Y Y END"
    Inner store: "Y N" → optimal closing
    Outer store: "Y Y" → optimal closing

Test 3: "BEGIN BEGIN BEGIN Y Y N Y END Y Y N N END Y N Y N END"
    Three nested stores, parse with stack

EDGE CASES:
- Empty log → closing_time = 0, penalty = 0
- Single character log
- All Y's → close at end
- All N's → close at start
- Closing time = 0 (store never opens)
- Closing time = len (store never closes)

NOTE ON "PERIODIC" CLOSING:
If the log represents multiple days (e.g., a week), the store opens and closes
EACH day, not just once. For example, "Y N Y N Y N Y N" for 4 two-hour days.
The closing time would apply to each day. For the basic problem, we assume
a single period. For periodic, you'd compute penalty for each day cycle.

Time: 45-60 minutes
Focus: String parsing, prefix sums, stack for nested parsing
Sources: Stripe interview reports
"""

from dataclasses import dataclass


# =============================================================================
# Part 1: Compute Penalty for Given Closing Time
# =============================================================================

def compute_penalty(log: str, closing_time: int) -> int:
    """
    Compute penalty for a given closing time.
    
    Args:
        log: Space-separated string of Y/N (or just "YNNY" format)
        closing_time: Hour index at which store closes (0 to len)
            - Hours [0, closing_time) are OPEN
            - Hours [closing_time, len) are CLOSED
    
    Returns:
        Total penalty (N's while open + Y's while closed)
    
    Time: O(n)
    Space: O(n) for parsing, O(1) for counting
    """
    # Parse log - handle both "Y Y N Y" and "YNNY" formats
    if ' ' in log:
        entries = log.split()
    else:
        entries = list(log)
    
    n = len(entries)
    
    # Validate closing_time
    if closing_time < 0:
        closing_time = 0
    if closing_time > n:
        closing_time = n
    
    penalty = 0
    
    # Count N's in OPEN hours [0, closing_time)
    for i in range(closing_time):
        if entries[i] == 'N':
            penalty += 1
    
    # Count Y's in CLOSED hours [closing_time, n)
    for i in range(closing_time, n):
        if entries[i] == 'Y':
            penalty += 1
    
    return penalty


# =============================================================================
# Part 2: Find Optimal Closing Time (Brute Force)
# =============================================================================

def get_closing_with_min_penalty_bruteforce(log: str) -> int:
    """
    Find closing time with minimum penalty using brute force.
    
    Try all possible closing times [0, n] and return the one with minimum penalty.
    
    Time: O(n²) - n closing times × O(n) penalty computation
    Space: O(n)
    """
    if ' ' in log:
        entries = log.split()
    else:
        entries = list(log)
    
    n = len(entries)
    
    if n == 0:
        return 0
    
    min_penalty = float('inf')
    best_closing = 0
    
    # Try closing at each hour from 0 to n (inclusive)
    for closing_time in range(n + 1):
        penalty = compute_penalty(log, closing_time)
        if penalty < min_penalty:
            min_penalty = penalty
            best_closing = closing_time
    
    return best_closing


# =============================================================================
# Part 2: Optimized with Prefix Sums
# =============================================================================

def get_closing_with_min_penalty(log: str) -> int:
    """
    Find optimal closing time using prefix sums.
    
    Key insight:
    - penalty(t) = N's in [0,t) + Y's in [t,n)
    - penalty(t) = prefix_N[t] + (total_Y - prefix_Y[t])
    
    We can compute this incrementally:
    - penalty(0) = 0 + total_Y = total_Y
    - penalty(t+1) = penalty(t) + (1 if log[t]=='N' else 0) - (1 if log[t]=='Y' else 0)
                   = penalty(t) + (1 if N else -1 if Y)
    
    Time: O(n)
    Space: O(n) for parsing
    """
    if ' ' in log:
        entries = log.split()
    else:
        entries = list(log)
    
    n = len(entries)
    
    if n == 0:
        return 0
    
    # Initial penalty at closing_time=0: all hours closed, count all Y's
    penalty = sum(1 for e in entries if e == 'Y')
    
    min_penalty = penalty
    best_closing = 0
    
    # Incrementally compute penalty for each closing time
    for t in range(n):
        # Moving closing from t to t+1:
        # - Hour t changes from CLOSED to OPEN
        # - If entries[t] == 'Y': we no longer miss them (-1)
        # - If entries[t] == 'N': we now have empty open hour (+1)
        if entries[t] == 'Y':
            penalty -= 1
        else:  # 'N'
            penalty += 1
        
        if penalty < min_penalty:
            min_penalty = penalty
            best_closing = t + 1
    
    return best_closing


def get_min_penalty(log: str) -> tuple[int, int]:
    """
    Return both the optimal closing time and the minimum penalty.
    
    Returns:
        (closing_time, min_penalty)
    """
    if ' ' in log:
        entries = log.split()
    else:
        entries = list(log)
    
    n = len(entries)
    
    if n == 0:
        return 0, 0
    
    # Initial penalty at closing_time=0
    penalty = sum(1 for e in entries if e == 'Y')
    
    min_penalty = penalty
    best_closing = 0
    
    for t in range(n):
        if entries[t] == 'Y':
            penalty -= 1
        else:
            penalty += 1
        
        if penalty < min_penalty:
            min_penalty = penalty
            best_closing = t + 1
    
    return best_closing, min_penalty


# =============================================================================
# Part 3: Multiple Nested Stores (Stack-based Parsing)
# =============================================================================

def get_all_closings(log: str) -> list[int]:
    """
    Parse nested store logs and find optimal closing time for each.
    
    Input format: "BEGIN BEGIN Y N Y END Y Y END"
    - BEGIN starts a new store's log
    - END closes the current store's log
    - Stores can be nested
    
    Uses a stack to handle nesting.
    
    Time: O(n * m) where n is total tokens, m is max nesting depth
    Space: O(m) for stack
    
    Returns:
        List of closing times in order they complete (innermost first)
    """
    tokens = log.split()
    
    stack = []  # Stack of log lists for each nested store
    results = []  # Closing times in completion order
    
    for token in tokens:
        if token == 'BEGIN':
            # Start a new store log
            stack.append([])
        elif token == 'END':
            # Complete current store, compute optimal closing
            if stack:
                store_log = stack.pop()
                log_str = ' '.join(store_log)
                closing_time = get_closing_with_min_penalty(log_str)
                results.append(closing_time)
        else:
            # Y or N - add to current store's log
            if stack:
                stack[-1].append(token)
    
    return results


def get_all_closings_with_details(log: str) -> list[tuple[str, int, int]]:
    """
    Parse nested stores and return details for each.
    
    Returns:
        List of (log_string, closing_time, penalty) for each store
    """
    tokens = log.split()
    
    stack = []
    results = []
    
    for token in tokens:
        if token == 'BEGIN':
            stack.append([])
        elif token == 'END':
            if stack:
                store_log = stack.pop()
                log_str = ' '.join(store_log)
                closing_time, penalty = get_min_penalty(log_str)
                results.append((log_str, closing_time, penalty))
        else:
            if stack:
                stack[-1].append(token)
    
    return results


# =============================================================================
# Bonus: Periodic Closing (Multi-day)
# =============================================================================

def compute_periodic_penalty(log: str, closing_time: int, hours_per_day: int) -> int:
    """
    Compute penalty when the store opens/closes EACH day.
    
    If log represents multiple days, the store closes at `closing_time` each day
    and reopens the next day.
    
    Args:
        log: Customer visit log
        closing_time: Hour within each day when store closes (0 to hours_per_day)
        hours_per_day: Number of hours in each day cycle
        
    Returns:
        Total penalty across all days
    """
    if ' ' in log:
        entries = log.split()
    else:
        entries = list(log)
    
    n = len(entries)
    
    if hours_per_day <= 0:
        return 0
    
    total_penalty = 0
    
    for i, entry in enumerate(entries):
        hour_of_day = i % hours_per_day
        is_open = hour_of_day < closing_time
        
        if is_open and entry == 'N':
            total_penalty += 1  # Empty open hour
        elif not is_open and entry == 'Y':
            total_penalty += 1  # Missed customer
    
    return total_penalty


def get_optimal_periodic_closing(log: str, hours_per_day: int) -> int:
    """
    Find optimal closing time for periodic (multi-day) schedule.
    """
    min_penalty = float('inf')
    best_closing = 0
    
    for closing in range(hours_per_day + 1):
        penalty = compute_periodic_penalty(log, closing, hours_per_day)
        if penalty < min_penalty:
            min_penalty = penalty
            best_closing = closing
    
    return best_closing


# =============================================================================
# Test Cases
# =============================================================================

def run_tests():
    print("=" * 70)
    print("STORE CLOSING TIME PENALTY")
    print("=" * 70)
    
    # -------------------------------------------------------------------------
    # Part 1 Tests: Compute Penalty
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("PART 1: COMPUTE PENALTY")
    print("=" * 70)
    
    # Test 1.1: Basic case
    print("\n--- Test 1.1: Basic Case ---")
    log = "Y Y N Y"
    closing = 2
    penalty = compute_penalty(log, closing)
    print(f"Log: {log}, Closing: {closing}")
    print(f"OPEN [0,1]: Y Y → 0 N's")
    print(f"CLOSED [2,3]: N Y → 1 Y")
    print(f"Penalty: {penalty}")
    assert penalty == 1, f"Expected 1, got {penalty}"
    print("✓ Passed")
    
    # Test 1.2: Close immediately
    print("\n--- Test 1.2: Close Immediately (closing=0) ---")
    log = "Y Y N Y"
    penalty = compute_penalty(log, 0)
    print(f"Log: {log}, Closing: 0")
    print(f"All CLOSED → 3 Y's missed")
    print(f"Penalty: {penalty}")
    assert penalty == 3, f"Expected 3, got {penalty}"
    print("✓ Passed")
    
    # Test 1.3: Never close
    print("\n--- Test 1.3: Never Close (closing=4) ---")
    log = "Y Y N Y"
    penalty = compute_penalty(log, 4)
    print(f"Log: {log}, Closing: 4")
    print(f"All OPEN → 1 N (wasted)")
    print(f"Penalty: {penalty}")
    assert penalty == 1, f"Expected 1, got {penalty}"
    print("✓ Passed")
    
    # Test 1.4: All Y's
    print("\n--- Test 1.4: All Customers Come ---")
    log = "Y Y Y Y"
    penalty = compute_penalty(log, 2)
    print(f"Log: {log}, Closing: 2")
    print(f"OPEN: Y Y → 0 penalty, CLOSED: Y Y → 2 penalty")
    print(f"Penalty: {penalty}")
    assert penalty == 2, f"Expected 2, got {penalty}"
    print("✓ Passed")
    
    # Test 1.5: All N's
    print("\n--- Test 1.5: No Customers ---")
    log = "N N N N"
    penalty = compute_penalty(log, 2)
    print(f"Log: {log}, Closing: 2")
    print(f"OPEN: N N → 2 penalty, CLOSED: N N → 0 penalty")
    print(f"Penalty: {penalty}")
    assert penalty == 2, f"Expected 2, got {penalty}"
    print("✓ Passed")
    
    # Test 1.6: No spaces format
    print("\n--- Test 1.6: No Spaces Format ---")
    log = "YYNY"
    penalty = compute_penalty(log, 2)
    print(f"Log: {log}, Closing: 2")
    print(f"Penalty: {penalty}")
    assert penalty == 1, f"Expected 1, got {penalty}"
    print("✓ Passed")
    
    # -------------------------------------------------------------------------
    # Part 2 Tests: Optimal Closing Time
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("PART 2: FIND OPTIMAL CLOSING TIME")
    print("=" * 70)
    
    # Test 2.1: Basic
    print("\n--- Test 2.1: Basic Case ---")
    log = "Y Y N Y"
    print(f"Log: {log}")
    print("Penalties by closing time:")
    for t in range(5):
        p = compute_penalty(log, t)
        print(f"  closing={t}: penalty={p}")
    
    closing = get_closing_with_min_penalty(log)
    _, min_pen = get_min_penalty(log)
    print(f"Optimal closing: {closing}, Min penalty: {min_pen}")
    assert min_pen == 1
    assert closing in [2, 4]  # Both give penalty 1
    print("✓ Passed")
    
    # Test 2.2: All N's - close immediately
    print("\n--- Test 2.2: All N's ---")
    log = "N N N N"
    closing = get_closing_with_min_penalty(log)
    _, min_pen = get_min_penalty(log)
    print(f"Log: {log}")
    print(f"Optimal closing: {closing}, Min penalty: {min_pen}")
    assert closing == 0 and min_pen == 0
    print("✓ Passed")
    
    # Test 2.3: All Y's - never close
    print("\n--- Test 2.3: All Y's ---")
    log = "Y Y Y Y"
    closing = get_closing_with_min_penalty(log)
    _, min_pen = get_min_penalty(log)
    print(f"Log: {log}")
    print(f"Optimal closing: {closing}, Min penalty: {min_pen}")
    assert closing == 4 and min_pen == 0
    print("✓ Passed")
    
    # Test 2.4: Empty log
    print("\n--- Test 2.4: Empty Log ---")
    log = ""
    closing = get_closing_with_min_penalty(log)
    print(f"Log: '{log}'")
    print(f"Optimal closing: {closing}")
    assert closing == 0
    print("✓ Passed")
    
    # Test 2.5: Compare brute force vs optimized
    print("\n--- Test 2.5: Verify Optimization ---")
    log = "Y N Y N Y N Y N"
    bf_closing = get_closing_with_min_penalty_bruteforce(log)
    opt_closing = get_closing_with_min_penalty(log)
    bf_penalty = compute_penalty(log, bf_closing)
    opt_penalty = compute_penalty(log, opt_closing)
    print(f"Log: {log}")
    print(f"Brute force: closing={bf_closing}, penalty={bf_penalty}")
    print(f"Optimized: closing={opt_closing}, penalty={opt_penalty}")
    assert bf_penalty == opt_penalty
    print("✓ Passed (same minimum penalty)")
    
    # -------------------------------------------------------------------------
    # Part 3 Tests: Nested Stores
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("PART 3: NESTED STORES")
    print("=" * 70)
    
    # Test 3.1: Single store
    print("\n--- Test 3.1: Single Store ---")
    log = "BEGIN Y N Y END"
    closings = get_all_closings(log)
    details = get_all_closings_with_details(log)
    print(f"Input: {log}")
    print(f"Parsed stores: {details}")
    print(f"Closing times: {closings}")
    assert len(closings) == 1
    print("✓ Passed")
    
    # Test 3.2: Two sequential stores
    print("\n--- Test 3.2: Sequential Stores ---")
    log = "BEGIN Y Y END BEGIN N N END"
    closings = get_all_closings(log)
    details = get_all_closings_with_details(log)
    print(f"Input: {log}")
    for d in details:
        print(f"  Store '{d[0]}': closing={d[1]}, penalty={d[2]}")
    print(f"Closing times: {closings}")
    assert len(closings) == 2
    print("✓ Passed")
    
    # Test 3.3: Nested stores
    print("\n--- Test 3.3: Nested Stores ---")
    log = "BEGIN BEGIN Y N END Y Y END"
    closings = get_all_closings(log)
    details = get_all_closings_with_details(log)
    print(f"Input: {log}")
    print("Stores (innermost first):")
    for i, d in enumerate(details):
        print(f"  {i+1}. Store '{d[0]}': closing={d[1]}, penalty={d[2]}")
    print(f"Closing times: {closings}")
    assert len(closings) == 2
    print("✓ Passed")
    
    # Test 3.4: Deep nesting
    print("\n--- Test 3.4: Deep Nesting ---")
    log = "BEGIN BEGIN BEGIN Y Y N Y END Y Y N N END Y N Y N END"
    closings = get_all_closings(log)
    details = get_all_closings_with_details(log)
    print(f"Input: {log}")
    print("Stores (innermost first):")
    for i, d in enumerate(details):
        print(f"  {i+1}. Store '{d[0]}': closing={d[1]}, penalty={d[2]}")
    print(f"Closing times: {closings}")
    assert len(closings) == 3
    print("✓ Passed")
    
    # -------------------------------------------------------------------------
    # Bonus: Periodic Closing
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("BONUS: PERIODIC CLOSING (MULTI-DAY)")
    print("=" * 70)
    
    print("\n--- Test: 4 Days, 2 Hours Each ---")
    log = "Y N Y N Y N Y N"  # 4 days × 2 hours
    hours_per_day = 2
    print(f"Log: {log}")
    print(f"Hours per day: {hours_per_day}")
    print("Penalties by closing time:")
    for closing in range(hours_per_day + 1):
        penalty = compute_periodic_penalty(log, closing, hours_per_day)
        print(f"  Close at hour {closing}: penalty={penalty}")
    
    optimal = get_optimal_periodic_closing(log, hours_per_day)
    print(f"Optimal closing: hour {optimal}")
    
    print("\n" + "=" * 70)
    print("ALL TESTS PASSED! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()
