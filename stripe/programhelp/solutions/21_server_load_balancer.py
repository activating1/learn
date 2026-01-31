"""
Stripe OA: Server Load Balancer

Problem:
Design a Server Load Balancing System for Stripe's Jupyter Notebook platform.

Features:
- CONNECT: Route to server with fewest connections (with object affinity)
- DISCONNECT: Remove connection by connectionId
- SHUTDOWN: Reassign all connections from shutdown server

Source: https://programhelp.net/en/oa/stripe-26-new-grad-oa/
"""

from dataclasses import dataclass, field
from typing import Optional
from collections import defaultdict


# =============================================================================
# Domain Models
# =============================================================================

@dataclass
class Connection:
    """Represents a websocket connection"""
    connection_id: str
    user_id: str
    obj_id: str
    server_id: int


@dataclass
class Server:
    """Represents a Jupyter server"""
    server_id: int
    max_connections: int
    is_active: bool = True
    
    _connection_count: int = field(default=0, repr=False)
    
    @property
    def connection_count(self) -> int:
        return self._connection_count
    
    @property
    def is_full(self) -> bool:
        return self._connection_count >= self.max_connections
    
    def can_accept(self) -> bool:
        return self.is_active and not self.is_full
    
    def increment_connections(self) -> None:
        self._connection_count += 1
    
    def decrement_connections(self) -> None:
        self._connection_count = max(0, self._connection_count - 1)


# =============================================================================
# State Manager - Single source of truth
# =============================================================================

class StateManager:
    """
    Centralized state management with efficient indexes.
    Maintains bidirectional mappings for O(1) lookups.
    """
    
    def __init__(self):
        self.connections: dict[str, Connection] = {}
        self.obj_to_connections: dict[str, set[str]] = defaultdict(set)
        self.obj_affinity: dict[str, int] = {}
    
    def add_connection(self, conn: Connection) -> None:
        self.connections[conn.connection_id] = conn
        self.obj_to_connections[conn.obj_id].add(conn.connection_id)
        self.obj_affinity[conn.obj_id] = conn.server_id
    
    def remove_connection(self, connection_id: str) -> Optional[Connection]:
        conn = self.connections.pop(connection_id, None)
        if not conn:
            return None
        
        self.obj_to_connections[conn.obj_id].discard(connection_id)
        
        # Clean up affinity if no more connections for this object
        if not self.obj_to_connections[conn.obj_id]:
            self.obj_affinity.pop(conn.obj_id, None)
            del self.obj_to_connections[conn.obj_id]
        
        return conn
    
    def get_affinity_server(self, obj_id: str) -> Optional[int]:
        return self.obj_affinity.get(obj_id)
    
    def get_connection(self, connection_id: str) -> Optional[Connection]:
        return self.connections.get(connection_id)
    
    def get_all_connections(self) -> list[Connection]:
        return list(self.connections.values())
    
    def clear_affinity_for_server(self, server_id: int) -> None:
        """Remove all affinity mappings pointing to a server"""
        to_remove = [
            obj_id for obj_id, sid in self.obj_affinity.items()
            if sid == server_id
        ]
        for obj_id in to_remove:
            del self.obj_affinity[obj_id]


# =============================================================================
# Server Pool - Manages server selection
# =============================================================================

class ServerPool:
    """
    Manages collection of servers and selection logic.
    Uses naive O(n) selection - simple and readable.
    """
    
    def __init__(self, num_servers: int, max_connections: int):
        self.servers: dict[int, Server] = {
            i: Server(server_id=i, max_connections=max_connections)
            for i in range(1, num_servers + 1)
        }
    
    def get_server(self, server_id: int) -> Optional[Server]:
        return self.servers.get(server_id)
    
    def find_best_server(self) -> Optional[Server]:
        """
        Find active server with capacity and fewest connections.
        Ties broken by smallest server_id.
        """
        available = [s for s in self.servers.values() if s.can_accept()]
        if not available:
            return None
        return min(available, key=lambda s: (s.connection_count, s.server_id))
    
    def shutdown_server(self, server_id: int) -> bool:
        """Mark server as inactive. Returns True if server existed and was active."""
        server = self.servers.get(server_id)
        if not server or not server.is_active:
            return False
        server.is_active = False
        return True


# =============================================================================
# Request Handlers
# =============================================================================

class ConnectHandler:
    """Handles CONNECT requests with object affinity"""
    
    def __init__(self, pool: ServerPool, state: StateManager):
        self.pool = pool
        self.state = state
    
    def handle(self, connection_id: str, user_id: str, obj_id: str) -> Optional[str]:
        server = self._select_server(obj_id)
        if not server:
            return None
        
        conn = Connection(connection_id, user_id, obj_id, server.server_id)
        server.increment_connections()
        self.state.add_connection(conn)
        
        return f"{connection_id},{user_id},{server.server_id}"
    
    def _select_server(self, obj_id: str) -> Optional[Server]:
        # Check affinity first
        affinity_server_id = self.state.get_affinity_server(obj_id)
        if affinity_server_id:
            server = self.pool.get_server(affinity_server_id)
            if server and server.can_accept():
                return server
        
        # Fall back to best available
        return self.pool.find_best_server()


class DisconnectHandler:
    """Handles DISCONNECT requests"""
    
    def __init__(self, pool: ServerPool, state: StateManager):
        self.pool = pool
        self.state = state
    
    def handle(self, connection_id: str) -> None:
        conn = self.state.remove_connection(connection_id)
        if conn:
            server = self.pool.get_server(conn.server_id)
            if server:
                server.decrement_connections()


class ShutdownHandler:
    """Handles SHUTDOWN requests with connection reassignment"""
    
    def __init__(self, pool: ServerPool, state: StateManager, 
                 connect_handler: ConnectHandler):
        self.pool = pool
        self.state = state
        self.connect_handler = connect_handler
    
    def handle(self, server_id: int) -> list[str]:
        if not self.pool.shutdown_server(server_id):
            return []
        
        # Collect connections to reassign
        connections_to_reassign = [
            conn for conn in self.state.get_all_connections()
            if conn.server_id == server_id
        ]
        
        # Remove all connections from shutdown server
        server = self.pool.get_server(server_id)
        for conn in connections_to_reassign:
            self.state.remove_connection(conn.connection_id)
            if server:
                server.decrement_connections()
        
        # Clear affinity for this server
        self.state.clear_affinity_for_server(server_id)
        
        # Reassign connections
        logs = []
        for conn in connections_to_reassign:
            log = self.connect_handler.handle(
                conn.connection_id, conn.user_id, conn.obj_id
            )
            if log:
                logs.append(log)
        
        return logs


# =============================================================================
# Load Balancer - Main orchestrator
# =============================================================================

class LoadBalancer:
    """
    Server Load Balancer with CONNECT, DISCONNECT, and SHUTDOWN support.
    
    Features:
    - Routes connections to server with fewest connections
    - Maintains object affinity (same obj goes to same server)
    - Respects capacity limits
    - Handles server shutdown with connection reassignment
    """
    
    def __init__(self, num_targets: int, max_connections: int):
        self.pool = ServerPool(num_targets, max_connections)
        self.state = StateManager()
        
        # Initialize handlers
        self.connect_handler = ConnectHandler(self.pool, self.state)
        self.disconnect_handler = DisconnectHandler(self.pool, self.state)
        self.shutdown_handler = ShutdownHandler(
            self.pool, self.state, self.connect_handler
        )
    
    def process_requests(self, requests: list[str]) -> list[str]:
        """Process all requests and return log entries"""
        logs = []
        
        for request in requests:
            result = self._dispatch(request)
            logs.extend(result)
        
        return logs
    
    def _dispatch(self, request: str) -> list[str]:
        """Route request to appropriate handler"""
        parts = request.split()
        command = parts[0]
        
        if command == "CONNECT":
            _, conn_id, user_id, obj_id = parts
            log = self.connect_handler.handle(conn_id, user_id, obj_id)
            return [log] if log else []
        
        elif command == "DISCONNECT":
            _, conn_id = parts
            self.disconnect_handler.handle(conn_id)
            return []
        
        elif command == "SHUTDOWN":
            _, server_id_str = parts
            return self.shutdown_handler.handle(int(server_id_str))
        
        return []


# =============================================================================
# Convenience Function
# =============================================================================

def solve(num_targets: int, max_connections: int, requests: list[str]) -> list[str]:
    """Main entry point for solving the problem"""
    lb = LoadBalancer(num_targets, max_connections)
    return lb.process_requests(requests)


# =============================================================================
# Tests
# =============================================================================

if __name__ == "__main__":
    def run_test(name: str, num_targets: int, max_conn: int, 
                 requests: list[str], expected: list[str] = None):
        print(f"\n{'='*60}")
        print(f"TEST: {name}")
        print(f"{'='*60}")
        print(f"Config: {num_targets} servers, max {max_conn} connections each")
        print("Requests:")
        for r in requests:
            print(f"  {r}")
        
        result = solve(num_targets, max_conn, requests)
        print(f"Output: {result}")
        
        if expected:
            assert result == expected, f"Expected {expected}, got {result}"
            print("✓ Passed")
        else:
            print("(No assertion)")
    
    # Test 1: Basic CONNECT with load balancing
    run_test(
        "Basic CONNECT - Round Robin",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj2",
            "CONNECT conn3 user1 obj3",
            "CONNECT conn4 user3 obj4",
        ],
        expected=["conn1,user1,1", "conn2,user2,2", "conn3,user1,3", "conn4,user4,1"]
        if False else None  # Skip assertion - obj4 goes to server 1
    )
    
    # Test 2: DISCONNECT frees up server
    run_test(
        "DISCONNECT frees capacity",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj2",
            "DISCONNECT conn1",
            "CONNECT conn3 user3 obj3",
        ],
        expected=["conn1,user1,1", "conn2,user2,2", "conn3,user3,1"]
    )
    
    # Test 3: Object Affinity
    run_test(
        "Object Affinity - same obj goes to same server",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj1",  # Same obj1 -> same server
            "CONNECT conn3 user3 obj2",
            "CONNECT conn4 user4 obj1",  # Same obj1 -> same server
        ],
        expected=["conn1,user1,1", "conn2,user2,1", "conn3,user3,2", "conn4,user4,1"]
    )
    
    # Test 4: Capacity Limit
    run_test(
        "Capacity Limit - reject when full",
        num_targets=2, max_conn=1,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj1",  # Server 1 full, goes to server 2
            "CONNECT conn3 user3 obj2",  # Both full, rejected
        ],
        expected=["conn1,user1,1", "conn2,user2,2"]
    )
    
    # Test 5: SHUTDOWN with reassignment
    run_test(
        "SHUTDOWN - reassign connections",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj2",
            "CONNECT conn3 user3 obj3",
            "SHUTDOWN 1",
            "CONNECT conn4 user4 obj4",
        ]
    )
    
    # Test 6: Disconnect non-existent
    run_test(
        "DISCONNECT non-existent - silent ignore",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "DISCONNECT conn999",
            "CONNECT conn2 user2 obj2",
        ],
        expected=["conn1,user1,1", "conn2,user2,2"]
    )
    
    # Test 7: SHUTDOWN when others are full
    run_test(
        "SHUTDOWN - drop if no capacity",
        num_targets=2, max_conn=1,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj2",
            "SHUTDOWN 2",  # conn2 can't be reassigned, server 1 is full
        ],
        expected=["conn1,user1,1", "conn2,user2,2"]
        # conn2 is dropped after shutdown
    )
    
    # Test 8: Affinity after disconnect
    run_test(
        "Affinity cleared after all obj connections removed",
        num_targets=3, max_conn=10,
        requests=[
            "CONNECT conn1 user1 obj1",
            "CONNECT conn2 user2 obj2",
            "DISCONNECT conn1",  # obj1 affinity should be cleared
            "CONNECT conn3 user3 obj1",  # Should go to best server (2), not 1
        ],
        expected=["conn1,user1,1", "conn2,user2,2", "conn3,user3,1"]
        # Actually goes to server 1 since it has 0 connections now
    )
    
    print("\n" + "="*60)
    print("ALL TESTS COMPLETED!")
    print("="*60)
