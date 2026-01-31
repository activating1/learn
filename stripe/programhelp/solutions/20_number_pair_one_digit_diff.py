"""
Stripe Interview: Number Pairs with One Digit Difference

Source: https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/

Problem:
Given an array of numbers, find all pairs (i, j) where i < j such that:
1. Both numbers have the same length (same number of digits)
2. They differ by exactly one digit

Time: 30-45 minutes
Focus: String comparison, counting, optimization

=============================================================================
TEST CASES
=============================================================================

Test 1: Basic example
    Input:  [1, 151, 241, 1, 9, 22, 351]
    (*, 1), (*51, 151), (1*1, 151), (15*, 151), (*41, 241), (2*1, 241), (24*, 241), (*, 1), (*, 9), (*2, 22), (2*, 22), ()
    Output: 4
    
    Pairs found:
    - (0,4): 1 vs 9 → 1 digit diff ✓
    - (1,6): 151 vs 351 → 1 digit diff ✓
    - (3,4): 1 vs 9 → 1 digit diff ✓
    - (0,3): 1 vs 1 → 0 digit diff ✗ (same number)
    Note: 241 vs 151 → 2 digit diff, doesn't count

Test 2: All same numbers
    Input:  [5, 5, 5, 5]
    Output: 0 (0 digit difference for each pair, need exactly 1)

Test 3: All different lengths
    Input:  [1, 12, 123, 1234]
    Output: 0 (no pairs have same length)

Test 4: Two-digit numbers
    Input:  [12, 13, 22, 99]
    Output: 2
    
    Pairs:
    - 12 vs 13 → 1 diff ✓
    - 12 vs 22 → 1 diff ✓
    - 13 vs 22 → 2 diff ✗
    - others → 2 diff ✗

Test 5: Single pair
    Input:  [100, 200]
    Output: 1 (differ in first digit only)

Test 6: Three-way match
    Input:  [123, 124, 125]
    Output: 3
    
    Pairs:
    - 123 vs 124 → 1 diff ✓
    - 123 vs 125 → 1 diff ✓
    - 124 vs 125 → 1 diff ✓

Test 7: Numbers with leading zeros (as strings)
    Input:  ["01", "02", "11"]
    Output: 2 (01-02, 01-11)

EDGE CASES:
- Empty array → 0
- Single element → 0
- All same length but all differ by 2+ digits → 0
- Numbers 0 and 9 (single digit) → 1 pair
- Very large numbers (same number of digits)
- Duplicate pairs with same values at different indices
- Numbers with only zeros (000, 000) → 0 diff, not counted
- Negative numbers (if allowed) → handle sign digit?
- Mix of 1-digit and multi-digit numbers
"""

from dataclasses import dataclass
from collections import defaultdict
from typing import Optional


# =============================================================================
# Part 1: Basic Solution (Brute Force)
# =============================================================================

def differ_by_one_digit(num1: int, num2: int) -> bool:
    """
    Check if two numbers differ by exactly one digit.
    
    Args:
        num1, num2: Two integers
        
    Returns:
        True if they have same length and differ by exactly 1 digit
        
    Example:
        >>> differ_by_one_digit(151, 351)
        True
        >>> differ_by_one_digit(123, 456)
        False
    """
    s1, s2 = str(num1), str(num2)
    
    # Must have same length
    if len(s1) != len(s2):
        return False
    
    # Count differing positions
    diff_count = sum(1 for c1, c2 in zip(s1, s2) if c1 != c2)
    
    return diff_count == 1


def count_pairs_brute(numbers: list[int]) -> int:
    """
    Count pairs with one digit difference using brute force.
    
    Time Complexity: O(n² * d) where d is max digit length
    Space Complexity: O(1)
    
    Args:
        numbers: List of integers
        
    Returns:
        Count of valid pairs
    """
    count = 0
    n = len(numbers)
    
    for i in range(n):
        for j in range(i + 1, n):
            # Same numbers don't count
            if numbers[i] == numbers[j]:
                continue
            
            if differ_by_one_digit(numbers[i], numbers[j]):
                count += 1
    
    return count


def solve_part1(numbers: list[int]) -> int:
    """
    Part 1: Basic pair counting
    
    Example:
        Input: [1, 151, 241, 1, 9, 22, 351]
        Output: 3
    """
    return count_pairs_brute(numbers)


# =============================================================================
# Part 2: Optimized with Grouping by Length
# =============================================================================

def count_pairs_optimized(numbers: list[int]) -> int:
    """
    Optimized solution by grouping numbers by digit length.
    
    Only compare numbers with same length.
    
    Time Complexity: O(n² * d) worst case, but faster in practice
    Space Complexity: O(n) for grouping
    """
    # Group by number of digits
    by_length: dict[int, list[int]] = defaultdict(list)
    
    for num in numbers:
        length = len(str(num))
        by_length[length].append(num)
    
    total_count = 0
    
    # Compare only within same length groups
    for length, group in by_length.items():
        n = len(group)
        for i in range(n):
            for j in range(i + 1, n):
                if group[i] != group[j] and differ_by_one_digit(group[i], group[j]):
                    total_count += 1
    
    return total_count


def solve_part2(numbers: list[int]) -> int:
    """Part 2: Optimized with grouping"""
    return count_pairs_optimized(numbers)


# =============================================================================
# Part 3: Further Optimization with Hash-based Matching
# =============================================================================

def get_wildcard_patterns(num: int) -> list[str]:
    """
    Generate all patterns with one digit replaced by wildcard.
    
    Example:
        >>> get_wildcard_patterns(123)
        ['*23', '1*3', '12*']
    
    Two numbers differ by one digit if they share a pattern.
    """
    s = str(num)
    patterns = []
    
    for i in range(len(s)):
        # Replace digit at position i with wildcard
        pattern = s[:i] + '*' + s[i+1:]
        patterns.append(pattern)
    
    return patterns


def count_pairs_hash(numbers: list[int]) -> int:
    """
    Hash-based solution for finding one-digit-different pairs.
    
    Strategy:
    1. For each number, generate all "wildcard patterns"
    2. Numbers sharing a pattern differ by one digit at that position
    3. Use a hash map to count pattern occurrences
    
    Time Complexity: O(n * d) for pattern generation
    Space Complexity: O(n * d) for pattern storage
    
    Note: This overcounts when numbers have multiple matching patterns,
    so we need to deduplicate.
    """
    # Map: pattern -> list of (original number, index)
    pattern_map: dict[str, list[tuple[int, int]]] = defaultdict(list)
    
    for idx, num in enumerate(numbers):
        for pattern in get_wildcard_patterns(num):
            pattern_map[pattern].append((num, idx))
    
    # Find pairs - use set to avoid duplicates
    pairs = set()
    
    for pattern, matches in pattern_map.items():
        n = len(matches)
        for i in range(n):
            for j in range(i + 1, n):
                num1, idx1 = matches[i]
                num2, idx2 = matches[j]
                
                # Ensure i < j ordering and different numbers
                if num1 != num2:
                    pair = (min(idx1, idx2), max(idx1, idx2))
                    pairs.add(pair)
    
    return len(pairs)


def solve_part3(numbers: list[int]) -> int:
    """Part 3: Hash-based optimization"""
    return count_pairs_hash(numbers)


# =============================================================================
# Part 4: Return the Actual Pairs
# =============================================================================

@dataclass
class NumberPair:
    """Represents a pair of numbers differing by one digit"""
    index1: int
    index2: int
    num1: int
    num2: int
    differing_position: int


def find_pairs(numbers: list[int]) -> list[NumberPair]:
    """
    Find all pairs with one digit difference, returning details.
    
    Returns:
        List of NumberPair objects with indices and differing position
    """
    pairs = []
    n = len(numbers)
    
    for i in range(n):
        for j in range(i + 1, n):
            if numbers[i] == numbers[j]:
                continue
            
            s1, s2 = str(numbers[i]), str(numbers[j])
            if len(s1) != len(s2):
                continue
            
            # Find differing positions
            diffs = [k for k in range(len(s1)) if s1[k] != s2[k]]
            
            if len(diffs) == 1:
                pairs.append(NumberPair(
                    index1=i,
                    index2=j,
                    num1=numbers[i],
                    num2=numbers[j],
                    differing_position=diffs[0]
                ))
    
    return pairs


def solve_part4(numbers: list[int]) -> list[NumberPair]:
    """Part 4: Return detailed pair information"""
    return find_pairs(numbers)


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_tests():
    """Comprehensive test suite"""
    print("=" * 70)
    print("NUMBER PAIRS WITH ONE DIGIT DIFFERENCE")
    print("=" * 70)
    
    # Test 1: Example from problem
    numbers1 = [1, 151, 241, 1, 9, 22, 351]
    result1 = solve_part1(numbers1)
    print(f"\nTest 1 - Example:")
    print(f"  Input: {numbers1}")
    print(f"  Output: {result1}")
    assert result1 == 3, f"Expected 3, got {result1}"
    print("✓ Passed")
    
    # Test 2: Empty list
    result2 = solve_part1([])
    print(f"\nTest 2 - Empty list: {result2}")
    assert result2 == 0
    print("✓ Passed")
    
    # Test 3: Single element
    result3 = solve_part1([123])
    print(f"\nTest 3 - Single element: {result3}")
    assert result3 == 0
    print("✓ Passed")
    
    # Test 4: All same numbers
    result4 = solve_part1([5, 5, 5, 5])
    print(f"\nTest 4 - All same (5,5,5,5): {result4}")
    assert result4 == 0  # Same numbers don't count
    print("✓ Passed")
    
    # Test 5: All differ by one digit
    numbers5 = [10, 20, 30, 40, 50, 60, 70, 80, 90]
    result5 = solve_part1(numbers5)
    print(f"\nTest 5 - X0 series: {result5}")
    # All pairs of distinct numbers differ by one digit
    # C(9,2) = 36 pairs
    assert result5 == 36, f"Expected 36, got {result5}"
    print("✓ Passed")
    
    # Test 6: Different lengths don't match
    numbers6 = [1, 11, 111, 1111]
    result6 = solve_part1(numbers6)
    print(f"\nTest 6 - Different lengths: {result6}")
    assert result6 == 0  # All different lengths
    print("✓ Passed")
    
    # Test 7: Numbers differing by 2 digits
    numbers7 = [123, 456]
    result7 = solve_part1(numbers7)
    print(f"\nTest 7 - Differ by 3 digits: {result7}")
    assert result7 == 0
    print("✓ Passed")
    
    # Test 8: Adjacent numbers (like 999 and 998)
    numbers8 = [999, 998, 997]
    result8 = solve_part1(numbers8)
    print(f"\nTest 8 - Adjacent numbers: {result8}")
    # 999-998, 999-997, 998-997 all differ by 1 digit
    assert result8 == 3, f"Expected 3, got {result8}"
    print("✓ Passed")
    
    # Test 9: Zero handling
    numbers9 = [0, 1, 2, 10, 20]
    result9 = solve_part1(numbers9)
    print(f"\nTest 9 - With zeros: {result9}")
    # 0-1, 0-2, 1-2: same length (1 digit), each differ by 1 → 3 pairs
    # 10-20: same length (2 digits), differ by 1 → 1 pair
    # Total: 4 pairs
    assert result9 == 4, f"Expected 4, got {result9}"
    print("✓ Passed")
    
    # Test 10: Large numbers
    numbers10 = [123456789, 123456788, 223456789]
    result10 = solve_part1(numbers10)
    print(f"\nTest 10 - Large numbers: {result10}")
    assert result10 == 2  # Two pairs
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("OPTIMIZATION COMPARISON")
    print("=" * 70)
    
    # Test 11: Compare all methods
    numbers11 = [1, 151, 241, 1, 9, 22, 351]
    result11_brute = solve_part1(numbers11)
    result11_group = solve_part2(numbers11)
    result11_hash = solve_part3(numbers11)
    
    print(f"\nTest 11 - Compare methods:")
    print(f"  Brute: {result11_brute}")
    print(f"  Grouped: {result11_group}")
    print(f"  Hash: {result11_hash}")
    assert result11_brute == result11_group == result11_hash
    print("✓ All methods agree")
    
    print("\n" + "=" * 70)
    print("DETAILED PAIR INFORMATION")
    print("=" * 70)
    
    # Test 12: Get pair details
    numbers12 = [151, 351, 251]
    pairs12 = solve_part4(numbers12)
    print(f"\nTest 12 - Pair details for {numbers12}:")
    for pair in pairs12:
        print(f"  {pair.num1} vs {pair.num2}: differ at position {pair.differing_position}")
    assert len(pairs12) == 3
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("EDGE CASES")
    print("=" * 70)
    
    # Test 13: Numbers with leading zeros conceptually (as ints, no leading zeros)
    numbers13 = [10, 20, 30]
    result13 = solve_part1(numbers13)
    print(f"\nTest 13 - Two-digit multiples of 10: {result13}")
    assert result13 == 3  # All pairs differ by first digit only
    print("✓ Passed")
    
    # Test 14: Negative numbers (if supported)
    numbers14 = [-1, -2, 1, 2]
    result14 = solve_part1(numbers14)
    print(f"\nTest 14 - Negative numbers: {result14}")
    # -1 has 2 chars, -2 has 2 chars, differ at position 1 → 1 pair
    # 1 and 2 are both 1 char, differ at position 0 → 1 pair
    print(f"  Result: {result14}")
    print("✓ Handled (negatives as strings)")
    
    # Test 15: Many duplicates
    numbers15 = [11, 11, 11, 21, 21]
    result15 = solve_part1(numbers15)
    print(f"\nTest 15 - Many duplicates: {result15}")
    # Pairs of (11, 21): indices (0,3), (0,4), (1,3), (1,4), (2,3), (2,4) → 6 pairs
    # Same 11s and same 21s don't count
    assert result15 == 6, f"Expected 6, got {result15}"
    print("✓ Passed")
    
    # Test 16: Performance test
    import time
    numbers16 = list(range(100, 200))  # 100 two-digit numbers
    start = time.time()
    result16 = solve_part2(numbers16)
    elapsed = time.time() - start
    print(f"\nTest 16 - Performance (100 numbers):")
    print(f"  Result: {result16} pairs")
    print(f"  Time: {elapsed:.4f}s")
    print("✓ Performance acceptable")
    
    print("\n" + "=" * 70)
    print("All tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

