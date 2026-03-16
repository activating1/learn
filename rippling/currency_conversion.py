"""
═══════════════════════════════════════════════════════════════════════════════
CURRENCY CONVERSION (Google Phone Interview)
═══════════════════════════════════════════════════════════════════════════════

Problem:
--------
Given an array of currency conversion rates and a query (from, to), find the
conversion rate from the 'from' currency to the 'to' currency.

Example:
--------
Rates: ['USD', 'JPY', 110], ['USD', 'AUD', 1.45], ['JPY', 'GBP', 0.0070]
Query: ['GBP', 'AUD']
Result: 1.89

Explanation:
- GBP → JPY = 1/0.0070 = 142.857
- JPY → USD = 1/110 = 0.00909
- USD → AUD = 1.45
- GBP → AUD = 142.857 * 0.00909 * 1.45 ≈ 1.89

Approach:
---------
This is a GRAPH problem:
- Each currency is a NODE
- Each rate [A, B, r] creates TWO EDGES:
  - A → B with weight r
  - B → A with weight 1/r
- Use BFS/DFS to find path and multiply weights

Related: LeetCode 399 - Evaluate Division

═══════════════════════════════════════════════════════════════════════════════
"""

from collections import defaultdict, deque
from typing import Optional

def best_convert(self, from_currency: str, to_currency: str) -> Optional[float]:
    if from_currency not in self.graph or to_currency not in self.graph:
        return None
    if from_currency == to_currency:
        return 1.0

    # best_rate[node] = maximum product rate from source to node
    best_rate: dict[str, float] = defaultdict(lambda: 0.0)
    best_rate[from_currency] = 1.0

    # Collect all edges
    edges = []
    for u in self.graph:
        for v, rate in self.graph[u]:
            edges.append((u, v, rate))

    # Relax V-1 times
    num_currencies = len(self.graph)
    for _ in range(num_currencies - 1):
        updated = False
        for u, v, rate in edges:
            if best_rate[u] * rate > best_rate[v]:
                best_rate[v] = best_rate[u] * rate
                updated = True
        if not updated:
            break  # early exit, no more improvements

    return best_rate[to_currency] if best_rate[to_currency] > 0 else None

class CurrencyConverter:
    """
    Graph-based currency conversion system.
    
    Time Complexity:
        - add_rate: O(1)
        - convert: O(V + E) where V = currencies, E = rates
    
    Space Complexity: O(V + E) for the adjacency list
    """
    
    def __init__(self):
        # Adjacency list: currency -> [(neighbor_currency, rate), ...]
        self.graph: dict[str, list[tuple[str, float]]] = defaultdict(list)
    
    def add_rate(self, from_currency: str, to_currency: str, rate: float) -> None:
        """
        Add a conversion rate. Automatically adds the inverse rate.
        
        Example: add_rate('USD', 'GBP', 0.77)
                 → USD to GBP = 0.77
                 → GBP to USD = 1/0.77 = 1.299
        """
        self.graph[from_currency].append((to_currency, rate))
        self.graph[to_currency].append((from_currency, 1.0 / rate))
    
    def convert(self, from_currency: str, to_currency: str) -> Optional[float]:
        """
        Find the conversion rate from one currency to another.
        Returns None if no conversion path exists.
        
        Uses BFS to find the shortest path and multiplies rates along the way.
        """
        # Edge cases
        if from_currency not in self.graph or to_currency not in self.graph:
            return None
        
        if from_currency == to_currency:
            return 1.0
        
        # BFS: (current_currency, accumulated_rate)
        queue = deque([(from_currency, 1.0)])
        visited = {from_currency}
        
        while queue:
            current, rate = queue.popleft()
            
            for neighbor, edge_rate in self.graph[current]:
                if neighbor == to_currency:
                    return rate * edge_rate
                
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, rate * edge_rate))
        
        return None  # No path found


# ═══════════════════════════════════════════════════════════════════════════════
# ALTERNATIVE: Functional Approach (Single Function)
# ═══════════════════════════════════════════════════════════════════════════════

def find_conversion_rate(
    rates: list[tuple[str, str, float]], 
    from_currency: str, 
    to_currency: str
) -> Optional[float]:
    """
    Find conversion rate given a list of rates.
    
    Args:
        rates: List of (from, to, rate) tuples
        from_currency: Source currency
        to_currency: Target currency
    
    Returns:
        Conversion rate or None if not possible
    
    Example:
        rates = [('USD', 'JPY', 110), ('USD', 'AUD', 1.45), ('JPY', 'GBP', 0.0070)]
        find_conversion_rate(rates, 'GBP', 'AUD')  # Returns ~1.89
    """
    # Build graph
    graph: dict[str, list[tuple[str, float]]] = defaultdict(list)
    
    for src, dst, rate in rates:
        graph[src].append((dst, rate))
        graph[dst].append((src, 1.0 / rate))
    
    # Edge cases
    if from_currency not in graph or to_currency not in graph:
        return None
    
    if from_currency == to_currency:
        return 1.0
    
    # BFS
    queue = deque([(from_currency, 1.0)])
    visited = {from_currency}
    
    while queue:
        current, accumulated_rate = queue.popleft()
        
        for neighbor, edge_rate in graph[current]:
            new_rate = accumulated_rate * edge_rate
            
            if neighbor == to_currency:
                return new_rate
            
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, new_rate))
    
    return None


# ═══════════════════════════════════════════════════════════════════════════════
# ALTERNATIVE: DFS Approach (Recursive)
# ═══════════════════════════════════════════════════════════════════════════════

def find_conversion_rate_dfs(
    rates: list[tuple[str, str, float]], 
    from_currency: str, 
    to_currency: str
) -> Optional[float]:
    """DFS-based solution using recursion."""
    
    # Build graph
    graph: dict[str, list[tuple[str, float]]] = defaultdict(list)
    
    for src, dst, rate in rates:
        graph[src].append((dst, rate))
        graph[dst].append((src, 1.0 / rate))
    
    if from_currency not in graph or to_currency not in graph:
        return None
    
    if from_currency == to_currency:
        return 1.0
    
    def dfs(current: str, target: str, visited: set, rate: float) -> Optional[float]:
        if current == target:
            return rate
        
        visited.add(current)
        
        for neighbor, edge_rate in graph[current]:
            if neighbor not in visited:
                result = dfs(neighbor, target, visited, rate * edge_rate)
                if result is not None:
                    return result
        
        return None
    
    return dfs(from_currency, to_currency, set(), 1.0)


# ═══════════════════════════════════════════════════════════════════════════════
# ADVANCED: Union-Find with Weighted Edges (Optimal for Multiple Queries)
# ═══════════════════════════════════════════════════════════════════════════════

class CurrencyConverterUnionFind:
    """
    Union-Find based solution - optimal for many queries on same graph.
    
    Idea: Store ratio to root for each currency.
    If A/root = x and B/root = y, then A/B = x/y
    
    Time Complexity:
        - add_rate: O(α(n)) ≈ O(1) amortized
        - convert: O(α(n)) ≈ O(1) amortized
    """
    
    def __init__(self):
        self.parent: dict[str, str] = {}
        self.ratio_to_parent: dict[str, float] = {}  # currency / parent
    
    def find(self, currency: str) -> tuple[str, float]:
        """
        Find root and ratio to root.
        Returns (root, currency/root ratio)
        """
        if currency not in self.parent:
            self.parent[currency] = currency
            self.ratio_to_parent[currency] = 1.0
            return currency, 1.0
        
        if self.parent[currency] == currency:
            return currency, 1.0
        
        # Path compression with ratio update
        original_parent = self.parent[currency]
        root, parent_ratio = self.find(original_parent)
        
        self.parent[currency] = root
        self.ratio_to_parent[currency] *= parent_ratio
        
        return root, self.ratio_to_parent[currency]
    
    def add_rate(self, from_currency: str, to_currency: str, rate: float) -> None:
        """
        Add conversion rate: from_currency / to_currency = rate
        """
        root_from, ratio_from = self.find(from_currency)
        root_to, ratio_to = self.find(to_currency)
        
        if root_from != root_to:
            # Union: connect root_from to root_to
            # from_currency / root_from = ratio_from
            # to_currency / root_to = ratio_to
            # from_currency / to_currency = rate
            # 
            # root_from / root_to = (from_currency / ratio_from) / (to_currency / ratio_to) * (to_currency / from_currency)
            # = (to_currency * ratio_to) / (from_currency * ratio_from) * (from_currency / to_currency)
            # = ratio_to / ratio_from * rate^(-1)? Let me recalculate...
            #
            # Actually: from/to = rate => from = to * rate
            # from/root_from = ratio_from => from = root_from * ratio_from
            # to/root_to = ratio_to => to = root_to * ratio_to
            # 
            # root_from * ratio_from = root_to * ratio_to * rate
            # root_from / root_to = ratio_to * rate / ratio_from
            
            self.parent[root_from] = root_to
            self.ratio_to_parent[root_from] = ratio_to * rate / ratio_from
    
    def convert(self, from_currency: str, to_currency: str) -> Optional[float]:
        """
        Get conversion rate: from_currency / to_currency
        """
        if from_currency not in self.parent or to_currency not in self.parent:
            return None
        
        if from_currency == to_currency:
            return 1.0
        
        root_from, ratio_from = self.find(from_currency)
        root_to, ratio_to = self.find(to_currency)
        
        if root_from != root_to:
            return None  # Not connected
        
        # from / root = ratio_from
        # to / root = ratio_to
        # from / to = ratio_from / ratio_to
        return ratio_from / ratio_to


# ═══════════════════════════════════════════════════════════════════════════════
# TEST CASES
# ═══════════════════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 70)
    print("CURRENCY CONVERSION TESTS")
    print("=" * 70)
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 1: Original Problem Example
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 1: Original Problem (GBP → AUD)")
    print("-" * 50)
    
    rates = [
        ('USD', 'JPY', 110),
        ('USD', 'AUD', 1.45),
        ('JPY', 'GBP', 0.0070)
    ]
    
    # Manual calculation:
    # GBP → JPY = 1/0.0070 = 142.857
    # JPY → USD = 1/110 = 0.00909
    # USD → AUD = 1.45
    # GBP → AUD = 142.857 * 0.00909 * 1.45 = 1.883
    
    result = find_conversion_rate(rates, 'GBP', 'AUD')
    print(f"Rates: {rates}")
    print(f"Query: GBP → AUD")
    print(f"Result: {result:.4f}")
    print(f"Expected: ~1.89")
    assert abs(result - 1.883) < 0.01, f"Expected ~1.89, got {result}"
    print("✓ Test 1 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 2: Direct Rate
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 2: Direct Rate (USD → GBP)")
    print("-" * 50)
    
    rates = [('USD', 'GBP', 0.77)]
    
    result = find_conversion_rate(rates, 'USD', 'GBP')
    print(f"Result: {result}")
    assert result == 0.77
    print("✓ Test 2 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 3: Inverse Rate
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 3: Inverse Rate (GBP → USD)")
    print("-" * 50)
    
    result = find_conversion_rate(rates, 'GBP', 'USD')
    expected = 1 / 0.77
    print(f"Result: {result:.4f}")
    print(f"Expected: {expected:.4f}")
    assert abs(result - expected) < 0.0001
    print("✓ Test 3 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 4: Same Currency
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 4: Same Currency (USD → USD)")
    print("-" * 50)
    
    result = find_conversion_rate(rates, 'USD', 'USD')
    print(f"Result: {result}")
    assert result == 1.0
    print("✓ Test 4 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 5: No Path
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 5: No Path (USD → EUR when EUR not in graph)")
    print("-" * 50)
    
    result = find_conversion_rate(rates, 'USD', 'EUR')
    print(f"Result: {result}")
    assert result is None
    print("✓ Test 5 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 6: Multiple Hops
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 6: Multiple Hops (A → D)")
    print("-" * 50)
    
    rates = [
        ('A', 'B', 2.0),   # A = 2B
        ('B', 'C', 3.0),   # B = 3C  → A = 6C
        ('C', 'D', 4.0),   # C = 4D  → A = 24D
    ]
    
    result = find_conversion_rate(rates, 'A', 'D')
    print(f"Rates: A→B=2, B→C=3, C→D=4")
    print(f"Result: {result}")
    print(f"Expected: 24 (2 * 3 * 4)")
    assert result == 24.0
    print("✓ Test 6 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 7: Cycle in Graph
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 7: Graph with Cycle")
    print("-" * 50)
    
    rates = [
        ('USD', 'EUR', 0.9),
        ('EUR', 'GBP', 0.85),
        ('GBP', 'USD', 1.3),  # Creates a cycle
        ('USD', 'JPY', 110),
    ]
    
    # USD → GBP has two paths:
    # Path 1: USD → EUR → GBP = 0.9 * 0.85 = 0.765
    # Path 2: USD → GBP (inverse of GBP→USD) = 1/1.3 = 0.769
    # BFS finds shortest path (fewer hops), so it uses Path 2
    result = find_conversion_rate(rates, 'USD', 'GBP')
    print(f"USD → GBP: {result:.4f}")
    print(f"(BFS finds shortest path: inverse of GBP→USD = 1/1.3)")
    expected = 1 / 1.3  # Direct inverse path
    assert abs(result - expected) < 0.001
    print("✓ Test 7 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 8: Class-based Converter
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 8: Class-based CurrencyConverter")
    print("-" * 50)
    
    converter = CurrencyConverter()
    converter.add_rate('USD', 'JPY', 110)
    converter.add_rate('USD', 'AUD', 1.45)
    converter.add_rate('JPY', 'GBP', 0.0070)
    
    result = converter.convert('GBP', 'AUD')
    print(f"GBP → AUD: {result:.4f}")
    assert abs(result - 1.883) < 0.01
    print("✓ Test 8 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 9: DFS Solution
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 9: DFS Solution")
    print("-" * 50)
    
    rates = [
        ('USD', 'JPY', 110),
        ('USD', 'AUD', 1.45),
        ('JPY', 'GBP', 0.0070)
    ]
    
    result = find_conversion_rate_dfs(rates, 'GBP', 'AUD')
    print(f"GBP → AUD (DFS): {result:.4f}")
    assert abs(result - 1.883) < 0.01
    print("✓ Test 9 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 10: Union-Find Solution
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 10: Union-Find Solution (Optimal for many queries)")
    print("-" * 50)
    
    uf_converter = CurrencyConverterUnionFind()
    uf_converter.add_rate('USD', 'JPY', 110)
    uf_converter.add_rate('USD', 'AUD', 1.45)
    uf_converter.add_rate('JPY', 'GBP', 0.0070)
    
    result = uf_converter.convert('GBP', 'AUD')
    print(f"GBP → AUD (Union-Find): {result:.4f}")
    assert abs(result - 1.883) < 0.01
    
    # Test multiple queries (Union-Find shines here)
    print("\nMultiple queries with Union-Find:")
    queries = [
        ('USD', 'GBP'),
        ('GBP', 'USD'),
        ('JPY', 'AUD'),
        ('AUD', 'JPY'),
    ]
    
    for src, dst in queries:
        rate = uf_converter.convert(src, dst)
        print(f"  {src} → {dst}: {rate:.4f}")
    
    print("✓ Test 10 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 11: Disconnected Components
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 11: Disconnected Components")
    print("-" * 50)
    
    rates = [
        ('USD', 'EUR', 0.9),   # Component 1
        ('JPY', 'CNY', 0.06),  # Component 2 (disconnected)
    ]
    
    # Within component - should work
    result = find_conversion_rate(rates, 'USD', 'EUR')
    assert result == 0.9
    print(f"USD → EUR: {result}")
    
    # Across components - should fail
    result = find_conversion_rate(rates, 'USD', 'JPY')
    assert result is None
    print(f"USD → JPY: {result} (no path)")
    print("✓ Test 11 passed")
    
    # ─────────────────────────────────────────────────────────────────────────
    # Test 12: Large Graph Performance
    # ─────────────────────────────────────────────────────────────────────────
    print("\nTest 12: Large Graph (100 currencies, chain)")
    print("-" * 50)
    
    import time
    
    # Create a chain: C0 → C1 → C2 → ... → C99
    rates = [(f"C{i}", f"C{i+1}", 1.01) for i in range(99)]
    
    start = time.time()
    result = find_conversion_rate(rates, 'C0', 'C99')
    elapsed = time.time() - start
    
    expected = 1.01 ** 99
    print(f"C0 → C99: {result:.4f}")
    print(f"Expected: {expected:.4f}")
    print(f"Time: {elapsed*1000:.2f}ms")
    assert abs(result - expected) < 0.01
    print("✓ Test 12 passed")
    
    print("\n" + "=" * 70)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 70)


# ═══════════════════════════════════════════════════════════════════════════════
# COMPLEXITY ANALYSIS
# ═══════════════════════════════════════════════════════════════════════════════

"""
APPROACH COMPARISON
─────────────────────────────────────────────────────────────────────────────────

┌───────────────────┬─────────────────────┬─────────────────────┬───────────────┐
│ Approach          │ Build Graph         │ Single Query        │ Best For      │
├───────────────────┼─────────────────────┼─────────────────────┼───────────────┤
│ BFS               │ O(E)                │ O(V + E)            │ Single query  │
├───────────────────┼─────────────────────┼─────────────────────┼───────────────┤
│ DFS               │ O(E)                │ O(V + E)            │ Single query  │
├───────────────────┼─────────────────────┼─────────────────────┼───────────────┤
│ Union-Find        │ O(E × α(V))         │ O(α(V)) ≈ O(1)      │ Many queries  │
├───────────────────┼─────────────────────┼─────────────────────┼───────────────┤
│ Floyd-Warshall    │ O(V³)               │ O(1)                │ All pairs     │
└───────────────────┴─────────────────────┴─────────────────────┴───────────────┘

Where:
- V = number of currencies
- E = number of rate entries
- α(V) = inverse Ackermann function (practically constant)

INTERVIEW TIPS:
1. Start with BFS/DFS - easy to explain and implement
2. Mention Union-Find optimization for follow-up on "many queries"
3. Clarify edge cases: same currency, missing currency, disconnected graphs
"""


if __name__ == "__main__":
    run_tests()

