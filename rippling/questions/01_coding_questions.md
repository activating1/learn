# Rippling Coding Questions

A consolidated list of coding/DSA questions asked in Rippling interviews with clean solutions.

---

## 1. Two Sum

**Problem:** Given an array of integers and a target sum, find two numbers that add up to the target.

### Approach
1. Use a hash map to store numbers we've seen and their indices
2. For each number, check if `target - num` exists in the map
3. If found, return both indices; otherwise, add current number to map

### Why This Works
- We need pairs that sum to target, so for each number `x`, we look for `target - x`
- Hash map gives O(1) lookup, making overall solution O(n)

### Test Case Walkthrough
```
Input: nums = [2, 7, 11, 15], target = 9

Step 1: num = 2, complement = 9 - 2 = 7
        - 7 not in seen → add {2: 0}
        
Step 2: num = 7, complement = 9 - 7 = 2
        - 2 IS in seen at index 0 → return (0, 1)

Output: (0, 1) because nums[0] + nums[1] = 2 + 7 = 9 ✓
```

```python
from typing import List, Optional, Tuple


def two_sum(nums: List[int], target: int) -> Optional[Tuple[int, int]]:
    """
    Find two numbers that add up to target.
    Time: O(n), Space: O(n)
    """
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return (seen[complement], i)
        seen[num] = i
    return None


# Example
nums = [2, 7, 11, 15]
target = 9
print(two_sum(nums, target))  # (0, 1)
```

### Edge Cases
- Empty array → return None
- No valid pair exists → return None
- Duplicate numbers: `[3, 3], target=6` → works because we check before adding

---

## 2. Three Sum

**Problem:** Find all unique triplets in the array that sum to zero.

### Approach
1. Sort the array first (enables two-pointer technique)
2. Fix one element, then use two-pointer for remaining two
3. Skip duplicates to avoid duplicate triplets

### Why This Works
- After sorting, we can use two pointers from both ends
- If sum < 0, move left pointer right (need larger values)
- If sum > 0, move right pointer left (need smaller values)

### Test Case Walkthrough
```
Input: nums = [-1, 0, 1, 2, -1, -4]

After sorting: [-4, -1, -1, 0, 1, 2]

i=0: Fix -4, left=1, right=5
     -4 + (-1) + 2 = -3 < 0 → move left++
     -4 + (-1) + 2 = -3 < 0 → move left++
     ... no valid triplet with -4

i=1: Fix -1, left=2, right=5
     -1 + (-1) + 2 = 0 ✓ → Found [-1, -1, 2]
     Skip duplicates, move both pointers
     -1 + 0 + 1 = 0 ✓ → Found [-1, 0, 1]

i=2: Skip (duplicate of nums[1])

Output: [[-1, -1, 2], [-1, 0, 1]]
```

```python
from typing import List


def three_sum(nums: List[int]) -> List[List[int]]:
    """
    Find all unique triplets that sum to zero.
    Time: O(n²), Space: O(1) excluding output
    """
    nums.sort()
    result = []
    n = len(nums)
    
    for i in range(n - 2):
        # Skip duplicates for first element
        if i > 0 and nums[i] == nums[i - 1]:
            continue
        
        left, right = i + 1, n - 1
        
        while left < right:
            total = nums[i] + nums[left] + nums[right]
            
            if total == 0:
                result.append([nums[i], nums[left], nums[right]])
                # Skip duplicates
                while left < right and nums[left] == nums[left + 1]:
                    left += 1
                while left < right and nums[right] == nums[right - 1]:
                    right -= 1
                left += 1
                right -= 1
            elif total < 0:
                left += 1
            else:
                right -= 1
    
    return result


# Example
nums = [-1, 0, 1, 2, -1, -4]
print(three_sum(nums))  # [[-1, -1, 2], [-1, 0, 1]]
```

### Edge Cases
- Array with < 3 elements → return []
- All zeros: `[0, 0, 0]` → `[[0, 0, 0]]`
- No valid triplet → return []

---

## 3. Merge K Sorted Arrays

**Problem:** Merge k sorted arrays into one sorted array.

### Approach
1. Use a min-heap to track the smallest unprocessed element from each array
2. Always pop the minimum, then push the next element from that array
3. Heap stores tuples: (value, array_index, element_index)

### Why This Works
- Min-heap always gives us the globally smallest element in O(log k)
- We process each element exactly once
- Total: O(N log k) where N = total elements, k = number of arrays

### Test Case Walkthrough
```
Input: arrays = [[1, 4, 7], [2, 5, 8], [3, 6, 9]]

Initial heap (value, array_idx, elem_idx):
  [(1, 0, 0), (2, 1, 0), (3, 2, 0)]

Step 1: Pop (1, 0, 0) → result = [1]
        Push (4, 0, 1) → heap = [(2, 1, 0), (3, 2, 0), (4, 0, 1)]

Step 2: Pop (2, 1, 0) → result = [1, 2]
        Push (5, 1, 1) → heap = [(3, 2, 0), (4, 0, 1), (5, 1, 1)]

Step 3: Pop (3, 2, 0) → result = [1, 2, 3]
        Push (6, 2, 1) → heap = [(4, 0, 1), (5, 1, 1), (6, 2, 1)]

... continue until heap is empty

Output: [1, 2, 3, 4, 5, 6, 7, 8, 9]
```

```python
import heapq
from typing import List


def merge_k_sorted_arrays(arrays: List[List[int]]) -> List[int]:
    """
    Merge k sorted arrays using min-heap.
    Time: O(N log k) where N = total elements, k = number of arrays
    Space: O(k) for heap
    """
    result = []
    min_heap = []
    
    # Initialize heap with first element of each array
    # (value, array_index, element_index)
    for i, arr in enumerate(arrays):
        if arr:
            heapq.heappush(min_heap, (arr[0], i, 0))
    
    while min_heap:
        val, arr_idx, elem_idx = heapq.heappop(min_heap)
        result.append(val)
        
        # Push next element from same array if exists
        if elem_idx + 1 < len(arrays[arr_idx]):
            next_val = arrays[arr_idx][elem_idx + 1]
            heapq.heappush(min_heap, (next_val, arr_idx, elem_idx + 1))
    
    return result


# Example
arrays = [[1, 4, 7], [2, 5, 8], [3, 6, 9]]
print(merge_k_sorted_arrays(arrays))  # [1, 2, 3, 4, 5, 6, 7, 8, 9]
```

### Edge Cases
- Empty arrays list → return []
- Some arrays are empty → skip them in initialization
- Single array → return that array as-is

---

## 4. Find Median of Two Sorted Arrays

**Problem:** Find the median of two sorted arrays.

### Approach
1. Use binary search on the smaller array
2. Find partition where left elements ≤ right elements
3. Median is at the partition boundary

### Why This Works
- We need to split both arrays so left half has all smaller elements
- If we partition array1 at i, array2 must be partitioned at (total/2 - i)
- Valid partition: max(left) ≤ min(right) for both arrays

### Test Case Walkthrough
```
Input: nums1 = [1, 3], nums2 = [2]

total = 3 (odd), half = 1
Binary search on nums1 (smaller array):

i = 1 (partition in nums1 after index 0)
j = half - i = 1 - 1 = 0 (partition in nums2 at start)

left1 = nums1[0] = 1,  right1 = nums1[1] = 3
left2 = -inf,          right2 = nums2[0] = 2

Check: left1(1) ≤ right2(2)? YES
       left2(-inf) ≤ right1(3)? YES

Valid partition! Total is odd, so median = min(right1, right2) = min(3, 2) = 2

Output: 2.0
```

```python
from typing import List


def find_median_sorted_arrays(nums1: List[int], nums2: List[int]) -> float:
    """
    Find median of two sorted arrays using binary search.
    Time: O(log(min(m, n))), Space: O(1)
    """
    # Ensure nums1 is the smaller array
    if len(nums1) > len(nums2):
        nums1, nums2 = nums2, nums1
    
    m, n = len(nums1), len(nums2)
    total = m + n
    half = total // 2
    
    left, right = 0, m
    
    while left <= right:
        i = (left + right) // 2  # Partition in nums1
        j = half - i  # Partition in nums2
        
        # Get partition values (use inf for out of bounds)
        left1 = nums1[i - 1] if i > 0 else float('-inf')
        right1 = nums1[i] if i < m else float('inf')
        left2 = nums2[j - 1] if j > 0 else float('-inf')
        right2 = nums2[j] if j < n else float('inf')
        
        if left1 <= right2 and left2 <= right1:
            # Found correct partition
            if total % 2 == 1:
                return min(right1, right2)
            return (max(left1, left2) + min(right1, right2)) / 2
        elif left1 > right2:
            right = i - 1
        else:
            left = i + 1
    
    return 0.0


# Example
nums1 = [1, 3]
nums2 = [2]
print(find_median_sorted_arrays(nums1, nums2))  # 2.0

# Even total example
nums1 = [1, 2]
nums2 = [3, 4]
print(find_median_sorted_arrays(nums1, nums2))  # 2.5
```

### Edge Cases
- One array empty → median of the other
- Arrays don't overlap: `[1,2]` and `[3,4]` → 2.5
- Same elements: `[1,1]` and `[1,1]` → 1.0

**Follow-up:** Extend to N arrays - use heap approach similar to Merge K Sorted Arrays.

---

## 5. Currency Conversion (Graph BFS/DFS)

**Problem:** Given currency conversion rates, find the conversion rate between any two currencies.

### Approach
1. Build a graph where currencies are nodes, edges have conversion rates
2. Add both directions: USD→GBP and GBP→USD (with reciprocal rate)
3. Use BFS/DFS to find path and multiply rates along the way

### Why This Works
- Currency conversion is transitive: USD→GBP→EUR = USD→EUR
- Graph traversal finds any valid path between currencies
- Multiply edge weights along the path for final rate

### Test Case Walkthrough
```
Input: 
  rates = [('USD', 'JPY', 110), ('USD', 'AUD', 1.45), ('JPY', 'GBP', 0.0070)]
  query = ('GBP', 'AUD')

Build graph (bidirectional edges):
  USD: [(JPY, 110), (AUD, 1.45)]
  JPY: [(USD, 1/110), (GBP, 0.0070)]
  AUD: [(USD, 1/1.45)]
  GBP: [(JPY, 1/0.0070)]

BFS from GBP to AUD:
  Start: (GBP, rate=1.0)
  
  Visit GBP neighbors:
    → JPY: rate = 1.0 × (1/0.0070) = 142.86
  
  Visit JPY neighbors:
    → USD: rate = 142.86 × (1/110) = 1.299
  
  Visit USD neighbors:
    → AUD: rate = 1.299 × 1.45 = 1.88 ✓

Output: ~1.88
```

```python
from collections import defaultdict, deque
from typing import List, Tuple, Optional


class CurrencyConverter:
    """
    Build a graph of currency rates and find conversion paths.
    Time: O(V + E) for query, O(E) for building
    """
    
    def __init__(self):
        self.graph = defaultdict(list)  # currency -> [(to_currency, rate)]
    
    def add_rate(self, from_curr: str, to_curr: str, rate: float) -> None:
        """Add bidirectional conversion rate."""
        self.graph[from_curr].append((to_curr, rate))
        self.graph[to_curr].append((from_curr, 1 / rate))
    
    def convert(self, from_curr: str, to_curr: str) -> Optional[float]:
        """Find conversion rate using BFS."""
        if from_curr == to_curr:
            return 1.0
        
        if from_curr not in self.graph or to_curr not in self.graph:
            return None
        
        visited = set([from_curr])
        queue = deque([(from_curr, 1.0)])  # (currency, accumulated_rate)
        
        while queue:
            curr, rate = queue.popleft()
            
            for neighbor, edge_rate in self.graph[curr]:
                if neighbor == to_curr:
                    return rate * edge_rate
                
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, rate * edge_rate))
        
        return None


# Example
converter = CurrencyConverter()
converter.add_rate('USD', 'JPY', 110)
converter.add_rate('USD', 'AUD', 1.45)
converter.add_rate('JPY', 'GBP', 0.0070)

print(f"GBP to AUD: {converter.convert('GBP', 'AUD'):.2f}")  # ~1.88
print(f"USD to GBP: {converter.convert('USD', 'GBP'):.4f}")  # 0.77
```

### Edge Cases
- Same currency query → return 1.0
- No path exists → return None
- Disconnected currency → return None

---

## 6. Dijkstra's Algorithm

**Problem:** Implement Dijkstra's shortest path algorithm for weighted graphs.

### Approach
1. Use min-heap to always process the node with smallest known distance
2. Maintain distances dict, initialize start=0, others=infinity
3. For each node, update neighbors if shorter path found

### Why This Works
- Greedy approach: always expand the closest unvisited node
- Once a node is visited, we've found the shortest path to it
- Works for non-negative edge weights

### Test Case Walkthrough
```
Input: graph = {
    'A': [('B', 1), ('C', 4)],
    'B': [('C', 2), ('D', 5)],
    'C': [('D', 1)],
    'D': []
}
Start: 'A'

Initial: distances = {A: 0}, heap = [(0, A)]

Pop (0, A):
  - Visit A, neighbors: B(1), C(4)
  - Update: distances = {A: 0, B: 1, C: 4}
  - Push: heap = [(1, B), (4, C)]

Pop (1, B):
  - Visit B, neighbors: C(2), D(5)
  - C: 1 + 2 = 3 < 4 → update distances[C] = 3
  - D: 1 + 5 = 6 → distances[D] = 6
  - heap = [(3, C), (4, C), (6, D)]

Pop (3, C):
  - Visit C, neighbors: D(1)
  - D: 3 + 1 = 4 < 6 → update distances[D] = 4

Pop (4, C): Already visited, skip
Pop (4, D): Visit D, no neighbors

Output: {A: 0, B: 1, C: 3, D: 4}
```

```python
import heapq
from collections import defaultdict
from typing import Dict, List, Tuple


def dijkstra(graph: Dict[str, List[Tuple[str, int]]], start: str) -> Dict[str, int]:
    """
    Find shortest distances from start to all nodes.
    Time: O((V + E) log V), Space: O(V)
    """
    distances = {start: 0}
    min_heap = [(0, start)]  # (distance, node)
    visited = set()
    
    while min_heap:
        dist, node = heapq.heappop(min_heap)
        
        if node in visited:
            continue
        visited.add(node)
        
        for neighbor, weight in graph[node]:
            if neighbor not in visited:
                new_dist = dist + weight
                if neighbor not in distances or new_dist < distances[neighbor]:
                    distances[neighbor] = new_dist
                    heapq.heappush(min_heap, (new_dist, neighbor))
    
    return distances


# Example
graph = {
    'A': [('B', 1), ('C', 4)],
    'B': [('C', 2), ('D', 5)],
    'C': [('D', 1)],
    'D': []
}
print(dijkstra(graph, 'A'))  # {'A': 0, 'B': 1, 'C': 3, 'D': 4}
```

### Edge Cases
- Single node graph → {start: 0}
- Disconnected nodes → not in distances dict
- Negative weights → Dijkstra doesn't work! Use Bellman-Ford

---

## 7. Topological Sort (Alien Dictionary)

**Problem:** Given a sorted dictionary of an alien language, find the order of characters.

### Approach
1. Compare adjacent words to find character ordering rules
2. Build directed graph: if char A comes before B, add edge A→B
3. Topological sort using Kahn's algorithm (BFS with in-degree)

### Why This Works
- Adjacent words reveal relative order of first differing character
- Topological sort gives valid ordering respecting all constraints
- Cycle detection: if we can't process all chars, there's a contradiction

### Test Case Walkthrough
```
Input: words = ["wrt", "wrf", "er", "ett", "rftt"]

Compare adjacent pairs:
  "wrt" vs "wrf": t < f (first difference at index 2)
  "wrf" vs "er":  w < e (first difference at index 0)
  "er" vs "ett":  r < t (first difference at index 1)
  "ett" vs "rftt": e < r (first difference at index 0)

Build graph (edges):
  t → f
  w → e
  r → t
  e → r

In-degrees: {w:0, e:1, r:1, t:1, f:1}

Kahn's algorithm:
  Start with in-degree 0: [w]
  
  Pop w: result = "w"
    → e: in_degree[e] = 0, add to queue
  
  Pop e: result = "we"
    → r: in_degree[r] = 0, add to queue
  
  Pop r: result = "wer"
    → t: in_degree[t] = 0, add to queue
  
  Pop t: result = "wert"
    → f: in_degree[f] = 0, add to queue
  
  Pop f: result = "wertf"

Output: "wertf"
```

```python
from collections import defaultdict, deque
from typing import List, Optional


def alien_order(words: List[str]) -> Optional[str]:
    """
    Find character order using topological sort.
    Time: O(C) where C = total characters, Space: O(U) unique chars
    """
    # Build graph
    graph = defaultdict(set)
    in_degree = {c: 0 for word in words for c in word}
    
    for i in range(len(words) - 1):
        w1, w2 = words[i], words[i + 1]
        min_len = min(len(w1), len(w2))
        
        # Invalid case: longer word comes before shorter prefix
        if len(w1) > len(w2) and w1[:min_len] == w2[:min_len]:
            return None
        
        for j in range(min_len):
            if w1[j] != w2[j]:
                if w2[j] not in graph[w1[j]]:
                    graph[w1[j]].add(w2[j])
                    in_degree[w2[j]] += 1
                break
    
    # Topological sort using Kahn's algorithm
    queue = deque([c for c in in_degree if in_degree[c] == 0])
    result = []
    
    while queue:
        char = queue.popleft()
        result.append(char)
        
        for neighbor in graph[char]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    if len(result) != len(in_degree):
        return None  # Cycle detected
    
    return ''.join(result)


# Example
words = ["wrt", "wrf", "er", "ett", "rftt"]
print(alien_order(words))  # "wertf"
```

### Edge Cases
- Single word → return its chars in any order
- Invalid prefix ordering: `["abc", "ab"]` → return None
- Cycle in ordering → return None

---

## 8. Game of Life

**Problem:** Given a matrix of 0s and 1s, apply Game of Life rules to compute next state.

### Rules
- Live cell (1) with 2-3 neighbors → stays alive
- Live cell with <2 or >3 neighbors → dies
- Dead cell (0) with exactly 3 neighbors → becomes alive

### Approach
1. Use bit manipulation to store current AND next state in same cell
2. Encode: 0→0=0, 1→0=1, 0→1=2, 1→1=3
3. First pass: encode transitions; Second pass: decode final state

### Why This Works
- We need to calculate based on ORIGINAL state, not updated state
- Encoding trick: value % 2 gives original, value // 2 gives next
- In-place with O(1) extra space

### Test Case Walkthrough
```
Input: board = [
    [0, 1, 0],
    [0, 0, 1],
    [1, 1, 1],
    [0, 0, 0]
]

Count neighbors for each cell:
    (0,0): 1 neighbor (the 1 at (0,1))  → dead stays dead = 0
    (0,1): 1 neighbor                    → live dies = 1
    (0,2): 2 neighbors                   → dead stays dead = 0
    (1,0): 3 neighbors                   → dead becomes alive = 2
    (1,1): 5 neighbors                   → dead stays dead = 0
    (1,2): 3 neighbors                   → live stays alive = 3
    (2,0): 1 neighbor                    → live dies = 1
    (2,1): 3 neighbors                   → live stays alive = 3
    (2,2): 2 neighbors                   → live stays alive = 3
    (3,0): 2 neighbors                   → dead stays dead = 0
    (3,1): 3 neighbors                   → dead becomes alive = 2
    (3,2): 2 neighbors                   → dead stays dead = 0

After first pass (encoded):
    [0, 1, 0]
    [2, 0, 3]
    [1, 3, 3]
    [0, 2, 0]

After second pass (decode: >= 2 becomes 1):
    [0, 0, 0]
    [1, 0, 1]
    [0, 1, 1]
    [0, 1, 0]

Output: [[0,0,0], [1,0,1], [0,1,1], [0,1,0]]
```

```python
from typing import List


def game_of_life(board: List[List[int]]) -> None:
    """
    Apply Game of Life rules in-place.
    Rules:
    - Live cell with 2-3 neighbors survives
    - Dead cell with exactly 3 neighbors becomes alive
    Time: O(m*n), Space: O(1)
    """
    if not board or not board[0]:
        return
    
    rows, cols = len(board), len(board[0])
    
    # States: 0→0: 0, 1→0: 1, 0→1: 2, 1→1: 3
    def count_neighbors(r: int, c: int) -> int:
        count = 0
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    # Check original state (value % 2 or value in [1, 3])
                    if board[nr][nc] in [1, 3]:
                        count += 1
        return count
    
    # First pass: encode state transitions
    for r in range(rows):
        for c in range(cols):
            neighbors = count_neighbors(r, c)
            
            if board[r][c] == 1:  # Currently alive
                if neighbors in [2, 3]:
                    board[r][c] = 3  # Stays alive (1→1)
                # else stays 1 (will become 0 after decode)
            else:  # Currently dead
                if neighbors == 3:
                    board[r][c] = 2  # Becomes alive (0→1)
    
    # Second pass: decode to final state
    for r in range(rows):
        for c in range(cols):
            board[r][c] = 1 if board[r][c] >= 2 else 0


# Example
board = [[0, 1, 0], [0, 0, 1], [1, 1, 1], [0, 0, 0]]
game_of_life(board)
print(board)  # [[0, 0, 0], [1, 0, 1], [0, 1, 1], [0, 1, 0]]
```

### Edge Cases
- Empty board → return
- Single cell → always dies (no neighbors)
- All 1s in small grid → depends on grid size

---

## 9. Find Largest Diamond/Rhombus in Binary Matrix

**Problem:** Find the largest diamond shape of 1s in a binary matrix.

### Solution 1: Brute Force (Simple but Slower)

**Approach:**
1. For each cell as potential center, try increasing diamond sizes
2. Check all 4 edges of the diamond for 1s
3. Track maximum diagonal length found

**Time: O(m × n × min(m,n)²)**, Space: O(1)

```python
def largest_diamond_brute(matrix: list) -> int:
    if not matrix or not matrix[0]:
        return 0
    
    rows, cols = len(matrix), len(matrix[0])
    max_diagonal = 0
    
    def check_diamond(cr: int, cc: int, size: int) -> bool:
        for d in range(size + 1):
            positions = [
                (cr - size + d, cc + d),
                (cr + d, cc + size - d),
                (cr + size - d, cc - d),
                (cr - d, cc - size + d),
            ]
            for r, c in positions:
                if not (0 <= r < rows and 0 <= c < cols and matrix[r][c] == 1):
                    return False
        return True
    
    for r in range(rows):
        for c in range(cols):
            if matrix[r][c] == 1:
                max_diagonal = max(max_diagonal, 1)
                size = 1
                while check_diamond(r, c, size):
                    max_diagonal = max(max_diagonal, 2 * size + 1)
                    size += 1
    
    return max_diagonal
```

---

### Solution 2: Dynamic Programming (Optimal)

**Key Insight:** Precompute how far we can extend in each diagonal direction, then the diamond size at any center is limited by the minimum of all 4 directions.

**Approach:**
1. Create 4 DP arrays for each diagonal direction:
   - `up_left[r][c]`: consecutive 1s going up-left (↖)
   - `up_right[r][c]`: consecutive 1s going up-right (↗)
   - `down_left[r][c]`: consecutive 1s going down-left (↙)
   - `down_right[r][c]`: consecutive 1s going down-right (↘)

2. For each cell, max diamond size = min(all 4 directions)

3. Binary search or iterate to find largest valid diamond

**Time: O(m × n)**, Space: O(m × n)

### Why This Works
```
For a diamond of size k centered at (r, c):

        ↗ (up_right)
       /\
      /  \
     /    \
↖  *      * ↘
     \    /
      \  /
       \/
        ↙ (down_left)

We need at least k cells in each diagonal direction.
The limiting factor is the smallest of the 4 directions.
```

### Test Case Walkthrough
```
Input: matrix = [
    [0, 0, 1, 0, 0],
    [0, 1, 1, 1, 0],
    [1, 1, 1, 1, 1],
    [0, 1, 1, 1, 0],
    [0, 0, 1, 0, 0]
]

This is a perfect diamond of size 2 (diagonal = 5) centered at (2,2).

Step 1: Compute up_left DP (scan top-left to bottom-right)
        [0, 0, 1, 0, 0]
        [0, 1, 1, 1, 0]
        [1, 1, 2, 1, 1]
        [0, 1, 1, 2, 0]
        [0, 0, 1, 0, 0]

Step 2: Compute up_right DP (scan top-right to bottom-left)
        [0, 0, 1, 0, 0]
        [0, 1, 1, 1, 0]
        [1, 1, 2, 1, 1]
        [0, 2, 1, 1, 0]
        [0, 0, 1, 0, 0]

Step 3: Compute down_left and down_right similarly

Step 4: For center (2,2):
        up_left = 2, up_right = 2, down_left = 2, down_right = 2
        min = 2 → diamond size = 2 → diagonal = 2*2+1 = 5

Output: 5
```

```python
from typing import List


def largest_diamond(matrix: List[List[int]]) -> int:
    """
    Find largest diamond in binary matrix using DP.
    Time: O(m * n), Space: O(m * n)
    """
    if not matrix or not matrix[0]:
        return 0
    
    rows, cols = len(matrix), len(matrix[0])
    
    # DP arrays for 4 diagonal directions
    # Each stores: how many consecutive 1s in that direction (including self)
    up_left = [[0] * cols for _ in range(rows)]
    up_right = [[0] * cols for _ in range(rows)]
    down_left = [[0] * cols for _ in range(rows)]
    down_right = [[0] * cols for _ in range(rows)]
    
    # Fill up_left and up_right (top to bottom)
    for r in range(rows):
        for c in range(cols):
            if matrix[r][c] == 1:
                up_left[r][c] = 1
                up_right[r][c] = 1
                if r > 0 and c > 0:
                    up_left[r][c] += up_left[r-1][c-1]
                if r > 0 and c < cols - 1:
                    up_right[r][c] += up_right[r-1][c+1]
    
    # Fill down_left and down_right (bottom to top)
    for r in range(rows - 1, -1, -1):
        for c in range(cols):
            if matrix[r][c] == 1:
                down_left[r][c] = 1
                down_right[r][c] = 1
                if r < rows - 1 and c > 0:
                    down_left[r][c] += down_left[r+1][c-1]
                if r < rows - 1 and c < cols - 1:
                    down_right[r][c] += down_right[r+1][c+1]
    
    # Find maximum diamond
    max_diagonal = 0
    
    for r in range(rows):
        for c in range(cols):
            if matrix[r][c] == 1:
                # Maximum possible diamond size at this center
                # is limited by the minimum reach in all 4 directions
                max_size = min(
                    up_left[r][c],
                    up_right[r][c],
                    down_left[r][c],
                    down_right[r][c]
                )
                # Diamond of size k needs k cells in each direction
                # Diagonal length = 2 * (size - 1) + 1 = 2*size - 1
                diagonal = 2 * max_size - 1
                max_diagonal = max(max_diagonal, diagonal)
    
    return max_diagonal


# Example 1: Small diamond
matrix1 = [
    [0, 1, 0, 0, 0],
    [1, 1, 1, 0, 0],
    [0, 1, 0, 0, 0],
    [0, 0, 0, 0, 0]
]
print(f"Example 1: {largest_diamond(matrix1)}")  # 3

# Example 2: Large diamond
matrix2 = [
    [0, 0, 1, 0, 0],
    [0, 1, 1, 1, 0],
    [1, 1, 1, 1, 1],
    [0, 1, 1, 1, 0],
    [0, 0, 1, 0, 0]
]
print(f"Example 2: {largest_diamond(matrix2)}")  # 5

# Example 3: No diamond (single cells only)
matrix3 = [
    [1, 0, 1],
    [0, 0, 0],
    [1, 0, 1]
]
print(f"Example 3: {largest_diamond(matrix3)}")  # 1
```

### Comparison

| Approach | Time | Space | When to Use |
|----------|------|-------|-------------|
| Brute Force | O(m×n×min²) | O(1) | Small matrices, simple code |
| DP | O(m×n) | O(m×n) | Large matrices, optimal performance |

### Edge Cases
- Empty matrix → 0
- All zeros → 0
- Single 1 → 1 (trivial diamond)
- All ones → min(rows, cols) determines max size

---

## 10. Snakes and Ladders (BFS)

**Problem:** Find minimum moves to reach the end in Snakes and Ladders game.

### Approach
1. Model as graph: each square can reach squares +1 to +6
2. Snakes/ladders are edges that teleport to different square
3. BFS gives shortest path (minimum dice rolls)

### Why This Works
- BFS guarantees shortest path in unweighted graph
- Each dice roll = one edge in the graph
- First time we reach square n² = minimum moves

### Test Case Walkthrough
```
Input: 3x3 board (simplified)
Board numbers (boustrophedon):
  [7] [8] [9]
  [6] [5] [4]
  [1] [2] [3]

With ladder: square 2 → 8

BFS from square 1:
  Level 0: [1] (start)
  
  Level 1 (roll 1-6 from 1):
    → 2: has ladder to 8 → actually go to 8
    → 3, 4, 5, 6, 7
    Reachable: {3, 4, 5, 6, 7, 8}
  
  Level 2 (from each reachable square):
    From 8: can reach 9 with roll of 1!
    
Output: 2 moves (1 → 2/ladder → 8 → 9)
```

```python
from collections import deque
from typing import List


def snakes_and_ladders(board: List[List[int]]) -> int:
    """
    Find minimum moves to reach end using BFS.
    Board is n x n, numbered 1 to n² in boustrophedon style.
    -1 means no snake/ladder, otherwise destination square.
    Time: O(n²), Space: O(n²)
    """
    n = len(board)
    target = n * n
    
    def get_position(square: int) -> tuple:
        """Convert square number to (row, col)."""
        square -= 1  # 0-indexed
        row = n - 1 - (square // n)
        col = square % n if (n - 1 - row) % 2 == 0 else n - 1 - (square % n)
        return row, col
    
    visited = set([1])
    queue = deque([(1, 0)])  # (square, moves)
    
    while queue:
        square, moves = queue.popleft()
        
        for dice in range(1, 7):
            next_square = square + dice
            if next_square > target:
                continue
            
            r, c = get_position(next_square)
            if board[r][c] != -1:
                next_square = board[r][c]  # Take snake/ladder
            
            if next_square == target:
                return moves + 1
            
            if next_square not in visited:
                visited.add(next_square)
                queue.append((next_square, moves + 1))
    
    return -1  # Can't reach end


# Example with a 6x6 board
board = [
    [-1,-1,-1,-1,-1,-1],
    [-1,-1,-1,-1,-1,-1],
    [-1,-1,-1,-1,-1,-1],
    [-1,35,-1,-1,13,-1],
    [-1,-1,-1,-1,-1,-1],
    [-1,15,-1,-1,-1,-1]
]
print(snakes_and_ladders(board))  # 4
```

### Edge Cases
- Already at end → 0 moves
- Impossible to reach → return -1
- Chain of snakes/ladders → BFS handles correctly

---

## 11. Rate Limiter / Token Bucket

**Problem:** Implement a rate limiter using token bucket algorithm.

### Approach
1. Each user has a bucket with capacity K tokens
2. Requests consume tokens; denied if bucket empty
3. Tokens refill at rate R per second

### Why This Works
- Allows burst up to capacity
- Sustained rate = refill rate
- Fair per-user limiting

### Test Case Walkthrough
```
Config: capacity=5, refill_rate=1.0 tokens/sec

t=0: Bucket has 5 tokens
     Request 1: allowed (4 tokens left)
     Request 2: allowed (3 tokens left)
     Request 3: allowed (2 tokens left)
     Request 4: allowed (1 token left)
     Request 5: allowed (0 tokens left)
     Request 6: DENIED (no tokens)

t=1: 1 second passed, refill 1 token
     Bucket now has 1 token
     Request 7: allowed (0 tokens left)
     Request 8: DENIED

t=5: 4 more seconds passed
     Bucket now has 4 tokens (capped at capacity=5)
```

```python
import time
from threading import Lock
from collections import defaultdict
from typing import List


class TokenBucketRateLimiter:
    """
    Rate limiter using token bucket algorithm.
    Thread-safe implementation.
    """
    
    def __init__(self, capacity: int, refill_rate: float):
        """
        Args:
            capacity: Maximum tokens in bucket
            refill_rate: Tokens added per second
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.buckets = defaultdict(lambda: {
            'tokens': capacity,
            'last_refill': time.time()
        })
        self.lock = Lock()
    
    def _refill(self, user_id: str) -> None:
        """Refill tokens based on elapsed time."""
        bucket = self.buckets[user_id]
        now = time.time()
        elapsed = now - bucket['last_refill']
        tokens_to_add = elapsed * self.refill_rate
        bucket['tokens'] = min(self.capacity, bucket['tokens'] + tokens_to_add)
        bucket['last_refill'] = now
    
    def allow_request(self, user_id: str, tokens_needed: int = 1) -> bool:
        """Check if request is allowed and consume tokens."""
        with self.lock:
            self._refill(user_id)
            bucket = self.buckets[user_id]
            
            if bucket['tokens'] >= tokens_needed:
                bucket['tokens'] -= tokens_needed
                return True
            return False


# Example usage
limiter = TokenBucketRateLimiter(capacity=10, refill_rate=1.0)

print("Rapid requests (burst):")
for i in range(15):
    allowed = limiter.allow_request("user_1")
    print(f"Request {i + 1}: {'✓ Allowed' if allowed else '✗ Denied'}")
```

### Edge Cases
- First request from new user → full bucket available
- Very high refill rate → almost always allowed
- tokens_needed > capacity → always denied

---

## 12. Sliding Window - Smallest Difference Pair in Stream

**Problem:** Given a stream of integers, maintain last K and find smallest difference pair.

### Approach
1. Use deque to maintain insertion order (for removing oldest)
2. Use SortedList to maintain sorted order efficiently
3. Smallest difference is always between adjacent elements in sorted order

### Why This Works
- Adjacent elements in sorted order have minimum difference
- O(log K) insert/remove in SortedList
- O(K) to scan for minimum difference (can optimize further)

### Test Case Walkthrough
```
k = 5, stream = [10, 3, 7, 15, 8, 12]

Add 10: window = [10], sorted = [10]
        No pair yet

Add 3:  window = [10, 3], sorted = [3, 10]
        Pairs: (3, 10) diff=7 → result = (3, 10)

Add 7:  window = [10, 3, 7], sorted = [3, 7, 10]
        Pairs: (3,7)=4, (7,10)=3 → result = (7, 10)

Add 15: window = [10, 3, 7, 15], sorted = [3, 7, 10, 15]
        Min diff = (7,10)=3 → result = (7, 10)

Add 8:  window = [10, 3, 7, 15, 8], sorted = [3, 7, 8, 10, 15]
        Min diff = (7,8)=1 → result = (7, 8)

Add 12: window full, remove oldest (10)
        window = [3, 7, 15, 8, 12], sorted = [3, 7, 8, 12, 15]
        Min diff = (7,8)=1 → result = (7, 8)
```

```python
from sortedcontainers import SortedList
from collections import deque
from typing import Optional, Tuple


class StreamProcessor:
    """
    Process stream of integers, maintaining last K elements.
    Find smallest difference pair efficiently.
    """
    
    def __init__(self, k: int):
        self.k = k
        self.window = deque()  # Maintain insertion order
        self.sorted_window = SortedList()  # Maintain sorted order
    
    def add(self, num: int) -> Optional[Tuple[int, int]]:
        """
        Add number to stream and return smallest difference pair.
        Time: O(K) for finding min diff, O(log K) for add/remove
        """
        # Remove oldest if window full
        if len(self.window) >= self.k:
            old = self.window.popleft()
            self.sorted_window.remove(old)
        
        # Add new element
        self.window.append(num)
        self.sorted_window.add(num)
        
        # Find smallest difference (consecutive elements in sorted order)
        if len(self.sorted_window) < 2:
            return None
        
        min_diff = float('inf')
        result = None
        
        for i in range(len(self.sorted_window) - 1):
            diff = self.sorted_window[i + 1] - self.sorted_window[i]
            if diff < min_diff:
                min_diff = diff
                result = (self.sorted_window[i], self.sorted_window[i + 1])
        
        return result


# Example
processor = StreamProcessor(k=5)
stream = [10, 3, 7, 15, 8, 12]

for num in stream:
    result = processor.add(num)
    print(f"Added {num}, smallest diff pair: {result}")
```

---

## 13. BFS Tree / Connected Graph Problems

**Problem:** Find connected components or shortest path in graph.

### Approach - Connected Components
1. Iterate through all nodes
2. For each unvisited node, BFS/DFS to mark all connected nodes
3. Each BFS start = new component

### Test Case Walkthrough
```
Input: n=5, edges=[[0,1], [1,2], [3,4]]

Graph:
  0 — 1 — 2     3 — 4
  (component 1) (component 2)

BFS from node 0:
  Visit 0, 1, 2 → mark all visited
  Component count = 1

Node 1, 2: already visited, skip

BFS from node 3:
  Visit 3, 4 → mark visited
  Component count = 2

Output: 2 components
```

```python
from collections import deque, defaultdict
from typing import List


def count_connected_components(n: int, edges: List[List[int]]) -> int:
    """
    Count connected components using BFS.
    Time: O(V + E), Space: O(V + E)
    """
    graph = defaultdict(list)
    for u, v in edges:
        graph[u].append(v)
        graph[v].append(u)
    
    visited = set()
    components = 0
    
    for node in range(n):
        if node not in visited:
            components += 1
            # BFS to mark all connected nodes
            queue = deque([node])
            visited.add(node)
            
            while queue:
                curr = queue.popleft()
                for neighbor in graph[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
    
    return components


def shortest_path_bfs(graph: dict, start: int, end: int) -> int:
    """Find shortest path using BFS (unweighted graph)."""
    if start == end:
        return 0
    
    visited = set([start])
    queue = deque([(start, 0)])
    
    while queue:
        node, dist = queue.popleft()
        
        for neighbor in graph[node]:
            if neighbor == end:
                return dist + 1
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, dist + 1))
    
    return -1  # No path found


# Examples
print(count_connected_components(5, [[0,1], [1,2], [3,4]]))  # 2
print(count_connected_components(4, [[0,1], [1,2], [2,3]]))  # 1
```

---

## 14. API Counter

**Problem:** Implement an API call counter that tracks calls per time window.

### Approach
1. Store timestamps of all calls in a deque
2. Cleanup old timestamps outside window on each query
3. Length of deque = count in window

### Why This Works
- Deque allows O(1) append and popleft
- Timestamps are ordered, so cleanup is O(expired count)
- Get count is O(1) after cleanup

### Test Case Walkthrough
```
Window = 60 seconds

t=0:   record_call() → timestamps = [0]
t=1:   record_call() → timestamps = [0, 1]
...
t=30:  record_call() → timestamps = [0, 1, ..., 30]
       get_count() → 31 calls

t=65:  record_call() → cleanup removes t < 5
       timestamps = [5, 6, ..., 30, 65]
       get_count() → 27 calls (only last 60 seconds)
```

```python
import time
from collections import deque
from threading import Lock
from typing import List


class APICounter:
    """
    Count API calls in sliding time windows.
    Thread-safe implementation.
    """
    
    def __init__(self, window_seconds: int = 60):
        self.window_seconds = window_seconds
        self.timestamps = deque()
        self.lock = Lock()
    
    def record_call(self) -> None:
        """Record an API call. O(1) amortized."""
        with self.lock:
            now = time.time()
            self.timestamps.append(now)
            self._cleanup(now)
    
    def _cleanup(self, now: float) -> None:
        """Remove timestamps outside window. O(expired count)."""
        cutoff = now - self.window_seconds
        while self.timestamps and self.timestamps[0] < cutoff:
            self.timestamps.popleft()
    
    def get_count(self) -> int:
        """Get count of calls in current window. O(1) after cleanup."""
        with self.lock:
            self._cleanup(time.time())
            return len(self.timestamps)
    
    def get_count_per_hour(self, hours: int = 24) -> List[int]:
        """Get hourly counts for last N hours."""
        with self.lock:
            now = time.time()
            counts = [0] * hours
            
            for ts in self.timestamps:
                hours_ago = int((now - ts) / 3600)
                if 0 <= hours_ago < hours:
                    counts[hours_ago] += 1
            
            return counts


# Example
counter = APICounter(window_seconds=60)
for _ in range(100):
    counter.record_call()
print(f"Calls in last minute: {counter.get_count()}")  # 100
```

### Edge Cases
- No calls recorded → return 0
- All calls outside window → return 0
- Very high call rate → consider bucketing by second

---

## 15. Org Tree Height & Restructuring (Tree/Greedy)

**Problem:** Given two arrays `managers` and `reportees` where `managers[i]` is the manager of `reportees[i]` (1 <= values <= n), with CEO always being 1:

**Part 1:** Find the level of the farthest employee from CEO (height of org tree).

**Part 2 (Follow-up):** Restructure the tree so height ≤ h by moving some employees to report directly to CEO. Minimize the number of direct reportees to CEO. Subtrees of moved employees remain intact.

### Why This is Tricky
- Simple approach: Move everyone at level > h to CEO → Too many CEO reportees
- Optimal: Move nodes strategically so their entire subtrees come along
- Key insight: Move nodes as deep as possible whose subtree depth ≤ h-1

### Visual Example
```
Original Tree (height = 6):        h = 3 required
        1 (CEO)
        |
        2           
        |
        3           
        |
        4           
        |
        5   ← subtree_depth[5] = 2, can fit at CEO (1 + 2 = 3 ≤ h)
        |
        6
        |
        7

After moving node 5 to CEO:

        1 (CEO)
       / \
      2   5     ← 5 moved to CEO with its subtree
      |   |
      3   6
      |   |
      4   7

Height = max(3, 3) = 3 ✓
CEO direct reports = {2, 5} (only 1 move!)
```

### Approach
1. Build tree from manager/reportee arrays
2. Compute `subtree_depth[v]` for each node (post-order DFS)
3. Traverse tree, for each node v at level L:
   - If `L + subtree_depth[v] ≤ h`: subtree fits, no cuts needed
   - Elif `1 + subtree_depth[v] ≤ h`: move v to CEO
   - Else: recursively cut within v's subtree first, then move v

### Part 1: Find Tree Height (Simple BFS)

```python
from collections import defaultdict, deque
from typing import List, Tuple, Set


def find_org_tree_height(managers: List[int], reportees: List[int]) -> int:
    """
    Find the height of the org tree (max level from CEO).
    CEO is node 1.
    
    Time: O(n), Space: O(n)
    """
    # Build adjacency list (parent -> children)
    children = defaultdict(list)
    for m, r in zip(managers, reportees):
        children[m].append(r)
    
    # BFS from CEO
    max_level = 0
    queue = deque([(1, 0)])  # (node, level)
    
    while queue:
        node, level = queue.popleft()
        max_level = max(max_level, level)
        for child in children[node]:
            queue.append((child, level + 1))
    
    return max_level


# Example: Chain 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7
managers = [1, 2, 3, 4, 5, 6]
reportees = [2, 3, 4, 5, 6, 7]
print(f"Tree height: {find_org_tree_height(managers, reportees)}")  # 6
```

### Part 2: Optimal Restructuring (Greedy on Tree)

**Key Insight:** When we move a node to CEO:
1. The node becomes level 1 (CEO's direct report)
2. Its entire subtree moves with it (relative structure preserved)
3. For subtree to fit: `1 + subtree_depth[node] ≤ h`

**Greedy Strategy:** Move nodes as **deep** as possible that satisfy the constraint. This minimizes CEO's direct reports because each moved node "covers" its entire subtree.

```python
from collections import defaultdict
from typing import List, Tuple, Set, Dict


def restructure_org_tree(
    managers: List[int], 
    reportees: List[int], 
    h: int
) -> Tuple[int, List[int]]:
    """
    Restructure org tree so height ≤ h, minimizing CEO's direct reports.
    
    Args:
        managers: managers[i] is manager of reportees[i]
        reportees: reportees[i] reports to managers[i]
        h: maximum allowed height
    
    Returns:
        (original_height, list_of_nodes_to_move_to_CEO)
    
    Time: O(n), Space: O(n)
    """
    # Build tree
    children: Dict[int, List[int]] = defaultdict(list)
    for m, r in zip(managers, reportees):
        children[m].append(r)
    
    # Find all nodes
    all_nodes = set(managers) | set(reportees)
    
    # Compute subtree depth for each node (post-order DFS)
    subtree_depth: Dict[int, int] = {}
    
    def compute_subtree_depth(node: int) -> int:
        """Height of subtree rooted at node."""
        if not children[node]:
            subtree_depth[node] = 0
            return 0
        
        max_child_depth = 0
        for child in children[node]:
            child_depth = compute_subtree_depth(child)
            max_child_depth = max(max_child_depth, child_depth + 1)
        
        subtree_depth[node] = max_child_depth
        return max_child_depth
    
    original_height = compute_subtree_depth(1)  # Start from CEO
    
    # If already within limit, no restructuring needed
    if original_height <= h:
        return original_height, []
    
    # Find optimal nodes to move to CEO
    def find_optimal_cuts(node: int, level: int) -> Tuple[int, List[int]]:
        """
        Find optimal cuts in subtree rooted at node.
        
        Args:
            node: current node
            level: current level of node (CEO is 0)
        
        Returns:
            (updated_subtree_depth, list_of_nodes_to_move)
        """
        if not children[node]:
            return 0, []
        
        all_moves = []
        max_remaining_depth = 0
        
        for child in children[node]:
            child_level = level + 1
            child_orig_depth = subtree_depth[child]
            
            # Case 1: Child's subtree fits at current position
            if child_level + child_orig_depth <= h:
                max_remaining_depth = max(max_remaining_depth, child_orig_depth + 1)
            
            # Case 2: Child's subtree would fit if moved to CEO (level 1)
            elif 1 + child_orig_depth <= h:
                all_moves.append(child)
                # Child no longer contributes to this subtree
            
            # Case 3: Child's subtree is too deep even for CEO
            else:
                # Recursively find cuts within child's subtree
                # (as if child will be at level 1 after moving)
                child_new_depth, child_moves = find_optimal_cuts(child, 1)
                all_moves.extend(child_moves)
                
                # After internal cuts, check if child still needs to be moved
                if child_level + child_new_depth > h:
                    # Still doesn't fit at current position, move child
                    if 1 + child_new_depth <= h:
                        all_moves.append(child)
                    # else: shouldn't happen if recursion is correct
                else:
                    # After cuts, child's subtree now fits here
                    max_remaining_depth = max(max_remaining_depth, child_new_depth + 1)
        
        return max_remaining_depth, all_moves
    
    new_height, nodes_to_move = find_optimal_cuts(1, 0)
    
    return original_height, nodes_to_move


def verify_restructuring(
    managers: List[int], 
    reportees: List[int], 
    h: int,
    moves: List[int]
) -> Tuple[bool, int, Set[int]]:
    """
    Verify that the restructuring is valid.
    Returns (is_valid, new_height, ceo_direct_reports)
    """
    # Build original tree
    original_parent = {}
    children = defaultdict(list)
    for m, r in zip(managers, reportees):
        original_parent[r] = m
        children[m].append(r)
    
    # Apply moves: each moved node now reports to CEO (1)
    moved_set = set(moves)
    new_children = defaultdict(list)
    
    for m, r in zip(managers, reportees):
        if r in moved_set:
            new_children[1].append(r)  # Report to CEO
        else:
            # Check if any ancestor is moved
            ancestor = m
            while ancestor != 1 and ancestor not in moved_set:
                ancestor = original_parent.get(ancestor, 1)
            
            if ancestor in moved_set:
                # Parent's tree is moved, keep original relationship
                new_children[m].append(r)
            else:
                new_children[m].append(r)
    
    # Calculate new height
    from collections import deque
    max_level = 0
    queue = deque([(1, 0)])
    visited = {1}
    
    while queue:
        node, level = queue.popleft()
        max_level = max(max_level, level)
        for child in new_children[node]:
            if child not in visited:
                visited.add(child)
                queue.append((child, level + 1))
    
    ceo_reports = set(new_children[1])
    return max_level <= h, max_level, ceo_reports


# ============================================================
# Example Usage and Test Cases
# ============================================================

if __name__ == "__main__":
    print("=" * 70)
    print("Org Tree Restructuring - Optimal Solution")
    print("=" * 70)
    
    # Test Case 1: Simple chain
    print("\n" + "=" * 70)
    print("Test 1: Chain 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7, h = 3")
    print("=" * 70)
    
    managers1 = [1, 2, 3, 4, 5, 6]
    reportees1 = [2, 3, 4, 5, 6, 7]
    h1 = 3
    
    height1, moves1 = restructure_org_tree(managers1, reportees1, h1)
    print(f"Original height: {height1}")
    print(f"Nodes to move to CEO: {moves1}")
    print(f"Number of moves: {len(moves1)}")
    
    # Verify
    valid, new_h, ceo_reps = verify_restructuring(managers1, reportees1, h1, moves1)
    print(f"Valid: {valid}, New height: {new_h}, CEO reports: {ceo_reps}")
    
    # Trace through:
    print("\nTrace:")
    print("  subtree_depth = {1:6, 2:5, 3:4, 4:3, 5:2, 6:1, 7:0}")
    print("  At node 4 (level 3): child 5 has depth 2")
    print("  1 + 2 = 3 ≤ h=3, so move 5 to CEO")
    print("  5's subtree (5->6->7) moves with it")
    print("  Result: CEO -> {2, 5}, max height = 3 ✓")
    
    # Test Case 2: Wider tree
    print("\n" + "=" * 70)
    print("Test 2: Tree with multiple branches")
    print("=" * 70)
    
    #        1
    #      / | \
    #     2  3  4
    #     |     |
    #     5     6
    #     |     |
    #     7     8
    #     |
    #     9
    
    managers2 = [1, 1, 1, 2, 4, 5, 6, 7]
    reportees2 = [2, 3, 4, 5, 6, 7, 8, 9]
    h2 = 3
    
    height2, moves2 = restructure_org_tree(managers2, reportees2, h2)
    print(f"Original height: {height2}")
    print(f"Nodes to move to CEO: {moves2}")
    print(f"Number of moves: {len(moves2)}")
    
    # Test Case 3: Already valid tree
    print("\n" + "=" * 70)
    print("Test 3: Tree already within height limit")
    print("=" * 70)
    
    managers3 = [1, 1, 2, 2]
    reportees3 = [2, 3, 4, 5]
    h3 = 3
    
    height3, moves3 = restructure_org_tree(managers3, reportees3, h3)
    print(f"Original height: {height3}")
    print(f"Nodes to move to CEO: {moves3}")
    print(f"Number of moves: {len(moves3)}")
    
    # Test Case 4: Deep chain requiring multiple cuts
    print("\n" + "=" * 70)
    print("Test 4: Very long chain (1->2->...->10), h = 3")
    print("=" * 70)
    
    managers4 = list(range(1, 10))
    reportees4 = list(range(2, 11))
    h4 = 3
    
    height4, moves4 = restructure_org_tree(managers4, reportees4, h4)
    print(f"Original height: {height4}")
    print(f"Nodes to move to CEO: {moves4}")
    print(f"Number of moves: {len(moves4)}")
    
    valid4, new_h4, ceo_reps4 = verify_restructuring(managers4, reportees4, h4, moves4)
    print(f"Valid: {valid4}, New height: {new_h4}")
```

### Test Case Walkthrough (Detailed)

```
Input: managers = [1, 2, 3, 4, 5, 6], reportees = [2, 3, 4, 5, 6, 7]
Tree: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7
h = 3

Step 1: Compute subtree_depth
        Node 7: depth = 0
        Node 6: depth = 1 (has child 7)
        Node 5: depth = 2 (has child 6)
        Node 4: depth = 3
        Node 3: depth = 4
        Node 2: depth = 5
        Node 1: depth = 6 (original height)

Step 2: find_optimal_cuts(1, level=0)
        Child 2 at level 1:
        - 1 + 5 = 6 > h=3 (doesn't fit here)
        - 1 + 5 = 6 > h=3 (doesn't fit at CEO either)
        - Recurse: find_optimal_cuts(2, level=1)

Step 3: find_optimal_cuts(2, level=1) -> ... -> find_optimal_cuts(4, level=1)
        [Treating node 4 as if at level 1 for optimization]
        
        Child 5 at level 2:
        - 2 + 2 = 4 > h=3 (doesn't fit)
        - 1 + 2 = 3 ≤ h=3 (FITS at CEO!) ✓
        - Add 5 to moves
        
        Return: (0, [5])  # depth 0 after moving 5

Step 4: Backtrack
        Node 4's new depth = 0 (child 5 moved)
        Check: 1 + 0 = 1 ≤ 3 ✓ (4 now fits at level 1)
        
        Node 3's new depth = 1
        Check: 1 + 1 = 2 ≤ 3 ✓
        
        Node 2's new depth = 2
        Check: 1 + 2 = 3 ≤ 3 ✓
        
        No additional moves needed!

Result: moves = [5] (only 1 move!)

Verification:
        New tree:
            1 (CEO)
           / \
          2   5
          |   |
          3   6
          |   |
          4   7
        
        Paths: 1-2-3-4 (depth 3), 1-5-6-7 (depth 3)
        Max height = 3 ≤ h ✓
```

### Complexity Analysis

| Operation | Time | Space |
|-----------|------|-------|
| Build tree | O(n) | O(n) |
| Compute subtree depths | O(n) | O(n) |
| Find optimal cuts | O(n) | O(n) |
| **Total** | **O(n)** | **O(n)** |

### Key Observations

1. **Greedy works** because we want to cut as deep as possible
2. **Subtree depth is key**: A node can be moved to CEO only if `subtree_depth ≤ h-1`
3. **No need to recompute depths**: After a cut, we track the new effective depth through recursion
4. **Recursive simulation**: We simulate "what if this node is at level 1" to find optimal internal cuts

### Edge Cases
- Tree already satisfies height ≤ h → return empty list
- CEO has only one direct report → might need to move all descendants
- All nodes at level h+1 → move the one with largest subtree first
- Binary tree vs. chain → chain needs more cuts for same height
