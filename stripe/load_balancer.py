"""
Load Balancer Problem - Stripe Interview Question

Demonstrates: OOP design, Strategy pattern, Single Responsibility Principle
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Protocol


# =============================================================================
# DOMAIN MODELS
# =============================================================================

@dataclass
class Connection:
    """Represents an active websocket connection."""
    id: int
    user_id: str


@dataclass
class Server:
    """Represents a Jupyter server that can accept connections."""
    id: int
    max_connections: int
    _connections: dict[int, Connection] = field(default_factory=dict)
    _is_shutdown: bool = False
    
    @property
    def connection_count(self) -> int:
        return len(self._connections)
    
    @property
    def is_available(self) -> bool:
        """Server is available if not shutdown and under capacity."""
        return not self._is_shutdown and self.connection_count < self.max_connections

    @property
    def is_shutdown(self) -> bool:
        return self._is_shutdown
    
    def add_connection(self, connection: Connection) -> None:
        """Add a connection to this server."""
        if not self.is_available:
            raise ValueError(f"Server {self.id} cannot accept connections")
        self._connections[connection.id] = connection
    
    def remove_connection(self, connection_id: int) -> bool:
        """Remove a connection. Returns True if found and removed."""
        if connection_id in self._connections:
            del self._connections[connection_id]
            return True
        return False
    
    def shutdown(self) -> None:
        """Mark server as shutdown. Existing connections remain until disconnected."""
        self._is_shutdown = True


# =============================================================================
# ROUTING STRATEGY (Strategy Pattern)
# =============================================================================

class RoutingStrategy(Protocol):
    """Protocol for server selection strategies."""
    
    def select_server(self, servers: list[Server]) -> Server | None:
        """Select a server from available servers. Returns None if no server available."""
        ...


class LeastConnectionsStrategy:
    """
    Select server with fewest active connections.
    Tie-break: prefer server with smaller ID.
    """
    
    def select_server(self, servers: list[Server]) -> Server | None:
        available_servers = [s for s in servers if s.is_available]
        
        if not available_servers:
            return None
        
        # Sort by (connection_count, id) - Python's sort is stable
        return min(available_servers, key=lambda s: (s.connection_count, s.id))


# =============================================================================
# CONNECTION REGISTRY
# =============================================================================

class ConnectionRegistry:
    """
    Tracks which server each connection belongs to.
    Single Responsibility: connection-to-server mapping only.
    """
    
    def __init__(self):
        self._connection_to_server: dict[int, Server] = {}
        self._next_connection_id: int = 1
    
    def generate_connection_id(self) -> int:
        """Generate next connection ID."""
        conn_id = self._next_connection_id
        self._next_connection_id += 1
        return conn_id
    
    def register(self, connection_id: int, server: Server) -> None:
        """Register a connection as belonging to a server."""
        self._connection_to_server[connection_id] = server
    
    def get_server(self, connection_id: int) -> Server | None:
        """Get the server for a connection."""
        return self._connection_to_server.get(connection_id)
    
    def unregister(self, connection_id: int) -> None:
        """Remove connection from registry."""
        self._connection_to_server.pop(connection_id, None)


# =============================================================================
# SERVER POOL
# =============================================================================

class ServerPool:
    """
    Manages a pool of servers.
    Single Responsibility: server lifecycle management.
    """
    
    def __init__(self, num_servers: int, max_connections_per_server: int):
        self._servers: dict[int, Server] = {
            i: Server(id=i, max_connections=max_connections_per_server)
            for i in range(1, num_servers + 1)
        }
    
    def get_all_servers(self) -> list[Server]:
        """Get all servers (ordered by ID for deterministic iteration)."""
        return [self._servers[i] for i in sorted(self._servers.keys())]
    
    def get_server(self, server_id: int) -> Server | None:
        """Get a specific server by ID."""
        return self._servers.get(server_id)
    
    def shutdown_server(self, server_id: int) -> bool:
        """Shutdown a server. Returns True if found."""
        server = self._servers.get(server_id)
        if server:
            server.shutdown()
            return True
        return False


# =============================================================================
# LOAD BALANCER
# =============================================================================

class LoadBalancer:
    """
    Routes connection requests to servers based on routing strategy.
    Coordinates between ServerPool, ConnectionRegistry, and RoutingStrategy.
    """
    
    def __init__(
        self,
        server_pool: ServerPool,
        connection_registry: ConnectionRegistry,
        routing_strategy: RoutingStrategy
    ):
        self._server_pool = server_pool
        self._connection_registry = connection_registry
        self._routing_strategy = routing_strategy
    
    def connect(self, user_id: str) -> tuple[int, int] | None:
        """
        Create a new connection for a user.
        
        Returns:
            (connection_id, server_id) if successful, None if no server available
        """
        servers = self._server_pool.get_all_servers()
        server = self._routing_strategy.select_server(servers)
        
        if server is None:
            return None
        
        # Create and register connection
        connection_id = self._connection_registry.generate_connection_id()
        connection = Connection(id=connection_id, user_id=user_id)

        server.add_connection(connection)
        self._connection_registry.register(connection_id, server)
        
        return (connection_id, server.id)
    
    def disconnect(self, connection_id: int) -> bool:
        """
        Remove a connection.
        
        Returns:
            True if connection was found and removed
        """
        server = self._connection_registry.get_server(connection_id)
        
        if server is None:
            return False
        
        server.remove_connection(connection_id)
        self._connection_registry.unregister(connection_id)
        return True
    
    def shutdown(self, server_id: int) -> bool:
        """
        Shutdown a server (no new connections, existing remain).
        
        Returns:
            True if server was found
        """
        return self._server_pool.shutdown_server(server_id)


# =============================================================================
# REQUEST PARSER
# =============================================================================

@dataclass
class ConnectRequest:
    user_id: str


@dataclass
class DisconnectRequest:
    connection_id: int


@dataclass 
class ShutdownRequest:
    server_id: int


Request = ConnectRequest | DisconnectRequest | ShutdownRequest


class RequestParser:
    """Parses raw request strings into typed request objects."""
    
    def parse(self, raw_request: str) -> Request | None:
        parts = raw_request.strip().split()
        if not parts:
            return None
        
        command = parts[0].upper()
        
        if command == "CONNECT" and len(parts) >= 2:
            return ConnectRequest(user_id=parts[1])
        elif command == "DISCONNECT" and len(parts) >= 2:
            return DisconnectRequest(connection_id=int(parts[1]))
        elif command == "SHUTDOWN" and len(parts) >= 2:
            return ShutdownRequest(server_id=int(parts[1]))
        
        return None


# =============================================================================
# REQUEST PROCESSOR (Orchestrator)
# =============================================================================

class RequestProcessor:
    """
    Processes requests and generates logs.
    Orchestrates parsing and load balancing.
    """
    
    def __init__(self, load_balancer: LoadBalancer, parser: RequestParser):
        self._load_balancer = load_balancer
        self._parser = parser
    
    def process(self, raw_requests: list[str]) -> list[str]:
        """
        Process all requests and return logs for CONNECT requests only.
        
        Returns:
            List of log entries: "connectionId,userId,targetIndex"
        """
        logs: list[str] = []
        
        for raw_request in raw_requests:
            request = self._parser.parse(raw_request)
            
            if request is None:
                continue
            
            log_entry = self._handle_request(request)
            if log_entry:
                logs.append(log_entry)
        
        return logs
    
    def _handle_request(self, request: Request) -> str | None:
        """Handle a single request. Returns log entry for CONNECT, None otherwise."""
        
        if isinstance(request, ConnectRequest):
            result = self._load_balancer.connect(request.user_id)
            if result:
                connection_id, server_id = result
                return f"{connection_id},{request.user_id},{server_id}"
            return None
        
        elif isinstance(request, DisconnectRequest):
            self._load_balancer.disconnect(request.connection_id)
            return None
        
        elif isinstance(request, ShutdownRequest):
            self._load_balancer.shutdown(request.server_id)
            return None
        
        return None


# =============================================================================
# FACTORY / ENTRY POINT
# =============================================================================

def create_load_balancer_system(
    num_targets: int,
    max_connections_per_target: int
) -> RequestProcessor:
    """Factory function to create a fully configured load balancer system."""
    
    server_pool = ServerPool(num_targets, max_connections_per_target)
    connection_registry = ConnectionRegistry()
    routing_strategy = LeastConnectionsStrategy()
    
    load_balancer = LoadBalancer(
        server_pool=server_pool,
        connection_registry=connection_registry,
        routing_strategy=routing_strategy
    )
    
    parser = RequestParser()
    
    return RequestProcessor(load_balancer, parser)


def load_balancer(
    num_targets: int,
    max_connections_per_target: int,
    requests: list[str]
) -> list[str]:
    """
    Main entry point matching the problem's expected function signature.
    
    Args:
        num_targets: Number of Jupyter servers
        max_connections_per_target: Max connections per server
        requests: List of request strings
    
    Returns:
        List of log entries for CONNECT requests: "connectionId,userId,targetIndex"
    """
    processor = create_load_balancer_system(num_targets, max_connections_per_target)
    return processor.process(requests)


# =============================================================================
# TESTS
# =============================================================================

def test_load_balancer():
    """Test the load balancer with various scenarios."""
    
    print("=" * 60)
    print("LOAD BALANCER TESTS")
    print("=" * 60)
    
    # Test 1: Basic load balancing
    print("\nTest 1: Basic load balancing (round-robin effect)")
    result = load_balancer(
        num_targets=3,
        max_connections_per_target=10,
        requests=[
            "CONNECT user1",  # -> server 1 (all empty, pick smallest)
            "CONNECT user2",  # -> server 2 (server 1 has 1)
            "CONNECT user3",  # -> server 3 (servers 1,2 have 1)
            "CONNECT user4",  # -> server 1 (all have 1, pick smallest)
        ]
    )
    print(f"  Result: {result}")
    assert result == ["1,user1,1", "2,user2,2", "3,user3,3", "4,user4,1"], f"Got {result}"
    print("  ✓ Passed")
    
    # Test 2: DISCONNECT
    print("\nTest 2: DISCONNECT frees up server capacity")
    result = load_balancer(
        num_targets=2,
        max_connections_per_target=10,
        requests=[
            "CONNECT user1",     # -> server 1
            "CONNECT user2",     # -> server 2
            "DISCONNECT 1",      # free server 1
            "CONNECT user3",     # -> server 1 (now has 0)
        ]
    )
    print(f"  Result: {result}")
    assert result == ["1,user1,1", "2,user2,2", "3,user3,1"]
    print("  ✓ Passed")
    
    # Test 3: SHUTDOWN
    print("\nTest 3: SHUTDOWN excludes server from routing")
    result = load_balancer(
        num_targets=3,
        max_connections_per_target=10,
        requests=[
            "CONNECT user1",     # -> server 1
            "SHUTDOWN 1",        # server 1 unavailable
            "CONNECT user2",     # -> server 2
            "CONNECT user3",     # -> server 3
            "CONNECT user4",     # -> server 2 (tie, pick smaller)
        ]
    )
    print(f"  Result: {result}")
    assert result == ["1,user1,1", "2,user2,2", "3,user3,3", "4,user4,2"]
    print("  ✓ Passed")
    
    # Test 4: Max connections limit
    print("\nTest 4: Servers at capacity are skipped")
    result = load_balancer(
        num_targets=2,
        max_connections_per_target=2,
        requests=[
            "CONNECT user1",     # -> server 1
            "CONNECT user2",     # -> server 2
            "CONNECT user3",     # -> server 1
            "CONNECT user4",     # -> server 2 (server 1 full)
            "CONNECT user5",     # -> None (both full)
        ]
    )
    print(f"  Result: {result}")
    assert result == ["1,user1,1", "2,user2,2", "3,user3,1", "4,user4,2"]
    print("  ✓ Passed")
    
    # Test 5: Combined scenario
    print("\nTest 5: Combined CONNECT/DISCONNECT/SHUTDOWN")
    result = load_balancer(
        num_targets=3,
        max_connections_per_target=2,
        requests=[
            "CONNECT user1",     # -> server 1
            "CONNECT user2",     # -> server 2
            "CONNECT user3",     # -> server 3
            "CONNECT user4",     # -> server 1
            "SHUTDOWN 1",        # server 1 unavailable
            "CONNECT user5",     # -> server 2
            "DISCONNECT 2",      # free server 2
            "CONNECT user6",     # -> server 2 (has 1)
        ]
    )
    print(f"  Result: {result}")
    assert result == ["1,user1,1", "2,user2,2", "3,user3,3", "4,user4,1", "5,user5,2", "6,user6,2"]
    print("  ✓ Passed")
    
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)


if __name__ == "__main__":
    test_load_balancer()
