"""
2) Shipping Cost Finder (Direct Route + One Stop Route)

📌 Stripe Phone Screen post.

Problem

Input is a single string of edges with costs:

"SRC,DST,CARRIER,COST:SRC,DST,CARRIER,COST:..."

Example:
"US,UK,UPS,5:US,CA,FedEx,3:CA,UK,DHL,7"

Part A

Find cost from X → Y if direct route exists.

Part B

Find min cost from X → Y with at most one intermediate stop (two edges).

Function Signature
def shipping_cost(routes: str, source: str, dest: str) -> int:
def shipping_cost_one_stop(routes: str, source: str, dest: str) -> int:

Sample Input
routes = "US,UK,UPS,5:US,CA,FedEx,3:CA,UK,DHL,7"
source = "US"
dest = "UK"

Output A (direct)
5

Output B (allow one stop)

Routes possible:

US → UK (5)

US → CA → UK (3 + 7 = 10)

So output:

5

Another Test
routes = "US,CA,FedEx,3:CA,UK,DHL,7"
source = "US"
dest = "UK"


Direct not possible, one stop is possible:

10


✅ Follow-up:

Support multiple stops (shortest path → Dijkstra)

Return actual route path (sequence of countries)

"""
from dataclasses import dataclass
from collections import defaultdict
import heapq
from typing import List, Dict, Tuple, Optional


@dataclass(frozen=True)
class RouteEdge:
    src: str
    dst: str
    carrier: str
    cost: int


class ShippingGraph:
    def __init__(self):
        self.graph = defaultdict(list)

    def add_edge(self, edge: RouteEdge):
        self.graph[edge.src].append(edge)


class GraphBuilder:
    @staticmethod
    def build(routes_str: str) -> ShippingGraph:
        g = ShippingGraph()
        for entry in routes_str.split(":"):
            src, dst, carrier, cost = entry.split(",")
            g.add_edge(RouteEdge(src.strip(), dst.strip(), carrier.strip(), int(cost)))
        return g


# ---------------- Strategy (constraints) ----------------

@dataclass
class RoutingConstraint:
    carrier_only: Optional[str] = None
    switch_penalty: int = 0
    max_stops: Optional[int] = None  # 0 direct, 1 one stop, None unlimited


# ---------------- Routing Engine ----------------

class ShippingRouter:
    def __init__(self, graph: ShippingGraph):
        self.graph = graph

    def shortest_path(self, source: str, dest: str, constraint: RoutingConstraint) -> Tuple[int, List[Tuple[str, Optional[str]]]]:
        pq = [(0, source, None, 0, [(source, None)])]
        # cost, node, last_carrier, stops_used, path
        visited = {}

        while pq:
            cost, node, last_carrier, stops, path = heapq.heappop(pq)

            state = (node, last_carrier, stops)
            if state in visited and visited[state] <= cost:
                continue
            visited[state] = cost

            if node == dest:
                return cost, path

            for edge in self.graph.graph[node]:
                if constraint.carrier_only and edge.carrier != constraint.carrier_only:
                    continue

                next_stops = stops + 1
                if constraint.max_stops is not None and next_stops > constraint.max_stops + 1:
                    continue

                next_cost = cost + edge.cost
                if last_carrier and edge.carrier != last_carrier:
                    next_cost += constraint.switch_penalty

                heapq.heappush(
                    pq,
                    (next_cost, edge.dst, edge.carrier, next_stops, path + [(edge.dst, edge.carrier)])
                )

        return -1, []


# ---------------- Service ----------------

class ShippingCostService:
    def __init__(self, routes_str: str):
        graph = GraphBuilder.build(routes_str)
        self.router = ShippingRouter(graph)

    def direct_cost(self, source: str, dest: str, carrier: Optional[str] = None):
        constraint = RoutingConstraint(carrier_only=carrier, max_stops=0)
        return self.router.shortest_path(source, dest, constraint)

    def one_stop_cost(self, source: str, dest: str, carrier: Optional[str] = None):
        constraint = RoutingConstraint(carrier_only=carrier, max_stops=1)
        return self.router.shortest_path(source, dest, constraint)

    def best_cost_any(self, source: str, dest: str, carrier: Optional[str] = None, penalty=0):
        constraint = RoutingConstraint(carrier_only=carrier, switch_penalty=penalty, max_stops=None)
        return self.router.shortest_path(source, dest, constraint)
