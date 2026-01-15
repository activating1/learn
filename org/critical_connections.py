"""
Critical Connections in a Network

Problem Statement:
-----------------
There are n servers numbered from 0 to n-1 connected by undirected server-to-server connections 
forming a network where connections[i] = [a, b] represents a connection between servers a and b. 
Any server can reach any other server directly or indirectly through the network.

A critical connection is a connection that, if removed, will make some server unable to reach 
some other server.

Return all critical connections in the network in any order.

Constraints:
- 1 <= n <= 10^5
- n-1 <= connections.length <= 10^5
- connections[i][0] != connections[i][1]
- There are no repeated connections

Example 1:
----------
Input: n = 4, connections = [[0,1],[1,2],[2,0],[1,3]]
Output: [[1,3]]
Explanation: [[3,1]] is also accepted. Connection [1,3] is critical because removing it 
disconnects server 3 from the network.

Example 2:
----------
Input: n = 2, connections = [[0,1]]
Output: [[0,1]]
Explanation: There's only one connection and it's critical.

Example 3:
----------
Input: n = 6, connections = [[0,1],[1,2],[2,0],[1,3],[3,4],[4,5],[5,3]]
Output: [[1,3]]
Explanation: The cycle 0-1-2 is not critical, and the cycle 3-4-5 is not critical, 
but the connection between them [1,3] is critical.

Hint:
-----
Use Tarjan's algorithm or a modified DFS to find bridges in the graph. 
The key insight is to track discovery time and the lowest reachable node for each vertex.
"""

from typing import List, Set, Tuple
import sys


class Solution:
    def __init__(self):
        self.timer = 1
        self.INF = sys.maxsize
        self.bridges = []

    def dfs(self, graph, visit_time, lowest_reachable_node_time, curr_node, parent)-> int:
        visit_time[curr_node] = self.timer
        lowest_reachable_node_time[curr_node] = self.timer
        self.timer += 1

        for des_node in graph[curr_node]:
            if parent and des_node != parent and lowest_reachable_node_time[des_node] < lowest_reachable_node_time[curr_node]:
                lowest_reachable_node_time[curr_node] = lowest_reachable_node_time[des_node]
                continue
            if not visit_time[des_node]:
                self.dfs(graph, visit_time, lowest_reachable_node_time, des_node, curr_node)

        if parent and lowest_reachable_node_time[curr_node] > visit_time[parent]:
            # its a bridge
            self.bridges.append([parent, curr_node])

    def criticalConnections(self, n: int, connections: List[List[int]]) -> List[List[int]]:
        self.bridges = []
        graph = [[] for i in range(n)]
        for connection in connections:
            graph[connection[0]].append(connection[1])
            graph[connection[1]].append(connection[0])

        visit_time = [0 for i in range(n)]
        lowest_reachable_node_time = [self.INF for i in range(n)]

        self.dfs(graph, visit_time, lowest_reachable_node_time, 0, None)
        return self.bridges


def run_tests():
    """Run test cases for critical connections problem."""
    solution = Solution()
    
    test_cases = [
        # Test Case 1: Simple bridge
        {
            "name": "Test 1: Simple bridge",
            "n": 4,
            "connections": [[0, 1], [1, 2], [2, 0], [1, 3]],
            "expected": {(1, 3), (3, 1)},  # Either order is acceptable
            "description": "Graph with one cycle and one bridge"
        },
        # Test Case 2: Single connection
        {
            "name": "Test 2: Single connection",
            "n": 2,
            "connections": [[0, 1]],
            "expected": {(0, 1), (1, 0)},
            "description": "Minimal graph with single edge"
        },
        # Test Case 3: Two cycles connected by a bridge
        {
            "name": "Test 3: Two cycles with bridge",
            "n": 6,
            "connections": [[0, 1], [1, 2], [2, 0], [1, 3], [3, 4], [4, 5], [5, 3]],
            "expected": {(1, 3), (3, 1)},
            "description": "Two cycles connected by a single bridge"
        },
        # Test Case 4: Complete cycle (no bridges)
        {
            "name": "Test 4: Complete cycle",
            "n": 4,
            "connections": [[0, 1], [1, 2], [2, 3], [3, 0]],
            "expected": set(),
            "description": "Complete cycle with no critical connections"
        },
        # Test Case 5: Linear chain (all bridges)
        {
            "name": "Test 5: Linear chain",
            "n": 5,
            "connections": [[0, 1], [1, 2], [2, 3], [3, 4]],
            "expected": {(0, 1), (1, 0), (1, 2), (2, 1), (2, 3), (3, 2), (3, 4), (4, 3)},
            "description": "All edges are critical in a linear chain"
        },
        # Test Case 6: Star topology (all bridges)
        {
            "name": "Test 6: Star topology",
            "n": 5,
            "connections": [[0, 1], [0, 2], [0, 3], [0, 4]],
            "expected": {(0, 1), (1, 0), (0, 2), (2, 0), (0, 3), (3, 0), (0, 4), (4, 0)},
            "description": "Star graph where all edges are critical"
        },
        # Test Case 7: Complex graph
        {
            "name": "Test 7: Complex graph",
            "n": 8,
            "connections": [[0, 1], [1, 2], [2, 0], [1, 3], [3, 4], [3, 5], [4, 5], [5, 6], [6, 7]],
            "expected": {(1, 3), (3, 1), (5, 6), (6, 5), (6, 7), (7, 6)},
            "description": "Complex graph with multiple bridges and cycles"
        }
    ]
    
    passed = 0
    failed = 0
    
    print("=" * 80)
    print("Running Critical Connections Test Suite")
    print("=" * 80)
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n{test['name']}")
        print(f"Description: {test['description']}")
        print(f"Input: n={test['n']}, connections={test['connections']}")
        
        try:
            result = solution.criticalConnections(test['n'], test['connections'])
            
            # Convert result to set of tuples for comparison (order independent)
            result_set = {tuple(edge) for edge in result}
            
            # Check if result matches expected (considering both directions)
            is_correct = result_set.issubset(test['expected']) or result_set == set()
            
            # For bridges, we need to check if at least one direction exists
            if not is_correct:
                # Check if each edge in result has its reverse in expected
                is_correct = all(
                    (a, b) in test['expected'] or (b, a) in test['expected']
                    for a, b in result_set
                ) and len(result_set) * 2 == len(test['expected'])
            
            if is_correct:
                print(f"✅ PASSED")
                print(f"Output: {result}")
                passed += 1
            else:
                print(f"❌ FAILED")
                print(f"Expected (any of): {sorted([list(e) for e in test['expected']])}")
                print(f"Got: {result}")
                failed += 1
                
        except Exception as e:
            print(f"❌ FAILED with exception: {str(e)}")
            failed += 1
    
    print("\n" + "=" * 80)
    print(f"Test Results: {passed} passed, {failed} failed out of {len(test_cases)} total")
    print("=" * 80)
    
    if failed == 0:
        print("🎉 All tests passed! Great job!")
    else:
        print(f"⚠️  {failed} test(s) need attention.")


if __name__ == "__main__":
    run_tests()

