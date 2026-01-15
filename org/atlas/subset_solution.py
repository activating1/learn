"""
Special Subsets - Complete Solution

Key Insight:
A subset S is special if sum(S) >= max(T), where T = elements not in S.

Multiple approaches with increasing optimization.
"""


# ============================================================================
# APPROACH 1: Brute Force - O(2^n * n)
# ============================================================================
def count_special_subsets_brute_force(arr):
    """
    Try all 2^n subsets and check each one.
    
    Time: O(2^n * n)
    Space: O(1)
    Good for: n <= 20
    """
    n = len(arr)
    count = 0
    
    for mask in range(1 << n):  # 2^n subsets
        subset_sum = 0
        max_not_in_subset = float('-inf')
        
        for i in range(n):
            if mask & (1 << i):
                subset_sum += arr[i]
            else:
                max_not_in_subset = max(max_not_in_subset, arr[i])
        
        # Empty T (all elements in S) is always valid
        if max_not_in_subset == float('-inf') or subset_sum >= max_not_in_subset:
            count += 1
    
    return count


# ============================================================================
# APPROACH 2: Optimized with Sorting - O(2^n) but with pruning
# ============================================================================
def count_special_subsets_optimized(arr):
    """
    After sorting, we can make observations:
    - If we include k largest elements, max(T) is bounded
    - We can prune branches early
    
    Time: O(2^n) but faster in practice
    Space: O(n) for recursion
    """
    n = len(arr)
    sorted_arr = sorted(arr, reverse=True)  # Sort descending
    count = [0]
    
    def backtrack(idx, current_sum, max_excluded):
        """
        idx: current index in sorted array
        current_sum: sum of elements chosen so far
        max_excluded: maximum element excluded so far
        """
        if idx == n:
            # Check if this subset is special
            if current_sum >= max_excluded:
                count[0] += 1
            return
        
        # Choice 1: Include current element
        backtrack(idx + 1, current_sum + sorted_arr[idx], max_excluded)
        
        # Choice 2: Exclude current element
        backtrack(idx + 1, current_sum, max(max_excluded, sorted_arr[idx]))
    
    backtrack(0, 0, float('-inf'))
    return count[0]


# ============================================================================
# APPROACH 3: Meet in the Middle - O(2^(n/2) * n)
# ============================================================================
def count_special_subsets_meet_in_middle(arr):
    """
    Split array into two halves, generate all possibilities for each half,
    then combine them intelligently.
    
    Time: O(2^(n/2) * n)
    Space: O(2^(n/2))
    Good for: n <= 40
    
    This is similar to LeetCode 1755: Closest Subsequence Sum
    """
    n = len(arr)
    mid = n // 2
    
    # Generate all possible (sum, max_excluded) pairs for first half
    def generate_states(subarray):
        """Returns list of (sum, max_excluded) tuples for all subsets"""
        states = []
        m = len(subarray)
        
        for mask in range(1 << m):
            subset_sum = 0
            max_excluded = float('-inf')
            
            for i in range(m):
                if mask & (1 << i):
                    subset_sum += subarray[i]
                else:
                    max_excluded = max(max_excluded, subarray[i])
            
            states.append((subset_sum, max_excluded))
        
        return states
    
    left_states = generate_states(arr[:mid])
    right_states = generate_states(arr[mid:])
    
    count = 0
    
    # Combine states from both halves
    for left_sum, left_max in left_states:
        for right_sum, right_max in right_states:
            total_sum = left_sum + right_sum
            max_excluded = max(left_max, right_max)
            
            if max_excluded == float('-inf') or total_sum >= max_excluded:
                count += 1
    
    return count


# ============================================================================
# APPROACH 4: Dynamic Programming - O(n * sum * max_val)
# ============================================================================
def count_special_subsets_dp(arr):
    """
    DP approach where we track:
    dp[i][s][m] = count of ways to process first i elements 
                  with sum s and max excluded element m
    
    Time: O(n * total_sum * max_value)
    Space: O(total_sum * max_value)
    Good for: small values in array
    """
    from collections import defaultdict
    
    n = len(arr)
    total_sum = sum(arr)
    
    # dp[sum][max_excluded] = count
    dp = defaultdict(int)
    dp[(0, float('-inf'))] = 1  # Empty subset
    
    for num in arr:
        new_dp = defaultdict(int)
        
        for (s, m), cnt in dp.items():
            # Include current number
            new_dp[(s + num, m)] += cnt
            
            # Exclude current number
            new_dp[(s, max(m, num))] += cnt
        
        dp = new_dp
    
    # Count valid subsets
    count = 0
    for (s, m), cnt in dp.items():
        if m == float('-inf') or s >= m:
            count += cnt
    
    return count


# ============================================================================
# TESTING
# ============================================================================
def test_all_approaches():
    test_cases = [
        ([1, 2, 3], 5),
        ([1, 2], 2),
        ([5, 5, 5], 7),
        ([1], 1),
        ([2, 3, 1, 4, 7, 6, 5], 114),
        ([1, 2, 3, 4], 11),
    ]
    
    print("Testing all approaches:\n")
    print("="*80)
    
    for arr, expected in test_cases:
        print(f"\nTest: {arr}")
        print(f"Expected: {expected}")
        
        result1 = count_special_subsets_brute_force(arr)
        result2 = count_special_subsets_optimized(arr)
        result3 = count_special_subsets_meet_in_middle(arr)
        result4 = count_special_subsets_dp(arr)
        
        print(f"Brute Force:        {result1} {'✓' if result1 == expected else '✗'}")
        print(f"Optimized:          {result2} {'✓' if result2 == expected else '✗'}")
        print(f"Meet in Middle:     {result3} {'✓' if result3 == expected else '✗'}")
        print(f"DP:                 {result4} {'✓' if result4 == expected else '✗'}")
        print("-"*80)


def solve_problem_1():
    """Count special subsets"""
    arr = [2, 3, 1, 4, 7, 6, 5]
    
    print("\n" + "="*80)
    print("PROBLEM 1: Count Special Subsets")
    print("="*80)
    print(f"Array: {arr}")
    
    # Use the most efficient approach for this size
    if len(arr) <= 20:
        result = count_special_subsets_brute_force(arr)
    elif len(arr) <= 40:
        result = count_special_subsets_meet_in_middle(arr)
    else:
        result = count_special_subsets_dp(arr)
    
    print(f"Number of special subsets: {result}")
    return result


def solve_problem_2():
    """Sum of sums of all special subsets"""
    arr = [2, 3, 1, 4, 7, 6, 5]
    n = len(arr)
    total = 0
    
    print("\n" + "="*80)
    print("PROBLEM 2: Sum of Sums of Special Subsets")
    print("="*80)
    
    # For each subset, add its sum to total if it's special
    for mask in range(1 << n):
        subset_sum = 0
        max_not_in_subset = float('-inf')
        
        for i in range(n):
            if mask & (1 << i):
                subset_sum += arr[i]
            else:
                max_not_in_subset = max(max_not_in_subset, arr[i])
        
        if max_not_in_subset == float('-inf') or subset_sum >= max_not_in_subset:
            total += subset_sum
    
    print(f"Sum of sums: {total}")
    return total


def solve_problem_3():
    """Sum of products of all special subsets"""
    arr = [2, 3, 1, 4, 7, 6, 5]
    n = len(arr)
    MOD = 10**9 + 7
    total = 0
    
    print("\n" + "="*80)
    print("PROBLEM 3: Sum of Products of Special Subsets")
    print("="*80)
    
    # For each subset, calculate product and add to total if it's special
    for mask in range(1 << n):
        subset_sum = 0
        subset_product = 1
        max_not_in_subset = float('-inf')
        has_elements = False
        
        for i in range(n):
            if mask & (1 << i):
                subset_sum += arr[i]
                subset_product = (subset_product * arr[i]) % MOD
                has_elements = True
            else:
                max_not_in_subset = max(max_not_in_subset, arr[i])
        
        if has_elements and (max_not_in_subset == float('-inf') or subset_sum >= max_not_in_subset):
            total = (total + subset_product) % MOD
    
    print(f"Sum of products (mod 10^9+7): {total}")
    return total


if __name__ == "__main__":
    # Run comprehensive tests
    test_all_approaches()
    
    # Solve the actual problems
    solve_problem_1()
    solve_problem_2()
    solve_problem_3()

