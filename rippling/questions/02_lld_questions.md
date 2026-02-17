# Rippling LLD (Low Level Design) Questions

Clean OOP implementations for machine coding / LLD questions asked in Rippling interviews.

---

## 1. Delivery System / Driver Payment Dashboard

**Problem:** Design a system to track food deliveries and calculate driver payments.

- Add drivers with hourly rates
- Record deliveries with start/end times
- Calculate total cost across all deliveries
- Handle concurrent deliveries per driver

### Follow-ups:
- Stream deliveries and show live cost on dashboard
- Support truck drivers with different payment models
- Handle shipment costs

```python
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
from threading import Lock
from enum import Enum


@dataclass
class Driver:
    """Represents a delivery driver."""
    driver_id: str
    name: str
    hourly_rate: float
    
    def calculate_payment(self, duration_hours: float) -> float:
        """Calculate payment for given duration."""
        return self.hourly_rate * duration_hours


@dataclass
class Delivery:
    """Represents a single delivery."""
    delivery_id: str
    driver_id: str
    start_time: datetime
    end_time: datetime
    
    @property
    def duration_hours(self) -> float:
        """Calculate delivery duration in hours."""
        delta = self.end_time - self.start_time
        return delta.total_seconds() / 3600


class DeliveryService:
    """
    Manages drivers and deliveries with cost calculations.
    Thread-safe implementation.
    """
    
    def __init__(self):
        self._drivers: Dict[str, Driver] = {}
        self._deliveries: List[Delivery] = []
        self._delivery_counter = 0
        self._lock = Lock()
        self._total_cost = 0.0  # Cached for O(1) queries
    
    def add_driver(self, driver_id: str, name: str, hourly_rate: float) -> Driver:
        """Register a new driver."""
        with self._lock:
            if driver_id in self._drivers:
                raise ValueError(f"Driver {driver_id} already exists")
            
            driver = Driver(driver_id=driver_id, name=name, hourly_rate=hourly_rate)
            self._drivers[driver_id] = driver
            return driver
    
    def get_driver_rate(self, driver_id: str) -> float:
        """Get hourly rate for a driver."""
        with self._lock:
            if driver_id not in self._drivers:
                raise ValueError(f"Driver {driver_id} not found")
            return self._drivers[driver_id].hourly_rate
    
    def record_delivery(
        self, 
        driver_id: str, 
        start_time: datetime, 
        end_time: datetime
    ) -> Delivery:
        """
        Record a completed delivery and update total cost.
        Time: O(1) for recording
        """
        with self._lock:
            if driver_id not in self._drivers:
                raise ValueError(f"Driver {driver_id} not found")
            
            if end_time <= start_time:
                raise ValueError("End time must be after start time")
            
            self._delivery_counter += 1
            delivery = Delivery(
                delivery_id=f"DEL-{self._delivery_counter:06d}",
                driver_id=driver_id,
                start_time=start_time,
                end_time=end_time
            )
            
            # Calculate and cache cost
            driver = self._drivers[driver_id]
            cost = driver.calculate_payment(delivery.duration_hours)
            self._total_cost += cost
            
            self._deliveries.append(delivery)
            return delivery
    
    def get_total_cost(self) -> float:
        """
        Get total cost of all deliveries.
        Time: O(1) using cached value
        """
        with self._lock:
            return round(self._total_cost, 2)
    
    def get_driver_earnings(self, driver_id: str) -> float:
        """Get total earnings for a specific driver."""
        with self._lock:
            if driver_id not in self._drivers:
                raise ValueError(f"Driver {driver_id} not found")
            
            driver = self._drivers[driver_id]
            total = 0.0
            
            for delivery in self._deliveries:
                if delivery.driver_id == driver_id:
                    total += driver.calculate_payment(delivery.duration_hours)
            
            return round(total, 2)
    
    def get_delivery_count(self, driver_id: Optional[str] = None) -> int:
        """Get count of deliveries, optionally filtered by driver."""
        with self._lock:
            if driver_id is None:
                return len(self._deliveries)
            return sum(1 for d in self._deliveries if d.driver_id == driver_id)


# Example usage
if __name__ == "__main__":
    from datetime import timedelta
    
    service = DeliveryService()
    
    # Add drivers
    service.add_driver("D001", "Alice", 10.00)  # $10/hour
    service.add_driver("D002", "Bob", 12.50)    # $12.50/hour
    
    # Record deliveries
    now = datetime.now()
    
    # Alice: 1.5 hour delivery = $15.00
    service.record_delivery("D001", now, now + timedelta(hours=1.5))
    
    # Bob: 2 hour delivery = $25.00
    service.record_delivery("D002", now, now + timedelta(hours=2))
    
    # Alice: 30 min delivery = $5.00
    service.record_delivery("D001", now, now + timedelta(minutes=30))
    
    print(f"Total cost: ${service.get_total_cost()}")  # $45.00
    print(f"Alice earnings: ${service.get_driver_earnings('D001')}")  # $20.00
    print(f"Bob earnings: ${service.get_driver_earnings('D002')}")  # $25.00
```

---

## 2. Music Player / Spotify Analytics

**Problem:** Build a music player service with analytics.

- Add songs to catalog (generate IDs)
- Track plays per user
- Print analytics (unique listeners per song, sorted)
- Get last 3 played songs per user
- Ensure O(1) or O(log n) operations where possible

### Follow-ups:
- Print only top K songs
- Handle concurrent access

```python
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional
from collections import defaultdict, OrderedDict
from threading import Lock
import heapq


@dataclass
class Song:
    """Represents a song in the catalog."""
    song_id: int
    title: str


class MusicAnalyticsService:
    """
    Music player with analytics tracking.
    Thread-safe with optimized data structures.
    """
    
    def __init__(self):
        self._songs: Dict[int, Song] = {}
        self._song_counter = 0
        
        # user_id -> list of song_ids (play history)
        self._user_history: Dict[int, List[int]] = defaultdict(list)
        
        # song_id -> set of user_ids (unique listeners)
        self._song_listeners: Dict[int, Set[int]] = defaultdict(set)
        
        self._lock = Lock()
    
    def add_song(self, title: str) -> int:
        """
        Add a song and return its ID.
        Time: O(1)
        """
        with self._lock:
            self._song_counter += 1
            song = Song(song_id=self._song_counter, title=title)
            self._songs[song.song_id] = song
            return song.song_id
    
    def play_song(self, song_id: int, user_id: int) -> None:
        """
        Record a song play by a user.
        Time: O(1)
        """
        with self._lock:
            if song_id not in self._songs:
                raise ValueError(f"Song {song_id} not found")
            
            # Track user play history
            self._user_history[user_id].append(song_id)
            
            # Track unique listeners
            self._song_listeners[song_id].add(user_id)
    
    def print_summary(self, k: Optional[int] = None) -> List[tuple]:
        """
        Print song analytics sorted by unique listeners (desc).
        Returns list of (song_title, unique_listeners).
        Time: O(n log k) if k specified, O(n log n) otherwise
        """
        with self._lock:
            # Build list of (listener_count, song_id, title)
            song_stats = []
            for song_id, song in self._songs.items():
                listener_count = len(self._song_listeners.get(song_id, set()))
                song_stats.append((-listener_count, song_id, song.title))
            
            if k is not None and k < len(song_stats):
                # Use heap for top K
                top_k = heapq.nsmallest(k, song_stats)
                result = [(title, -count) for count, _, title in top_k]
            else:
                # Sort all
                song_stats.sort()
                result = [(title, -count) for count, _, title in song_stats]
            
            # Print and return
            for title, count in result:
                print(f"{title}: {count} unique listeners")
            
            return result
    
    def get_last_played(self, user_id: int, n: int = 3) -> List[str]:
        """
        Get last N played songs for a user.
        Time: O(n)
        """
        with self._lock:
            history = self._user_history.get(user_id, [])
            last_n = history[-n:] if len(history) >= n else history
            
            # Convert song IDs to titles (reverse order for most recent first)
            return [self._songs[song_id].title for song_id in reversed(last_n)]
    
    def get_song_info(self, song_id: int) -> Optional[Song]:
        """Get song by ID."""
        with self._lock:
            return self._songs.get(song_id)


# Example usage
if __name__ == "__main__":
    service = MusicAnalyticsService()
    
    # Add songs
    song1 = service.add_song("Bohemian Rhapsody")
    song2 = service.add_song("Stairway to Heaven")
    song3 = service.add_song("Hotel California")
    
    # Users play songs
    service.play_song(song1, user_id=1)
    service.play_song(song1, user_id=2)
    service.play_song(song1, user_id=3)
    
    service.play_song(song2, user_id=1)
    service.play_song(song2, user_id=2)
    
    service.play_song(song3, user_id=1)
    service.play_song(song3, user_id=1)  # Same user, still 1 unique
    
    # User 1 plays more songs
    service.play_song(song1, user_id=1)
    service.play_song(song2, user_id=1)
    
    print("=== All Songs by Unique Listeners ===")
    service.print_summary()
    
    print("\n=== Top 2 Songs ===")
    service.print_summary(k=2)
    
    print(f"\n=== Last 3 played by User 1 ===")
    print(service.get_last_played(user_id=1, n=3))
```

---

## 3. Key-Value Store with Transactions

**Problem:** Design an in-memory KV store with transaction support.

- Basic get/set operations
- Begin transaction
- Commit/Rollback transaction
- Support nested transactions

```python
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from threading import Lock
from copy import deepcopy


class KeyNotFoundException(Exception):
    """Raised when key is not found in store."""
    pass


class NoActiveTransactionException(Exception):
    """Raised when commit/rollback called without active transaction."""
    pass


@dataclass
class Transaction:
    """Represents a transaction with local changes."""
    changes: Dict[str, Any] = field(default_factory=dict)
    deletions: set = field(default_factory=set)


class TransactionalKVStore:
    """
    In-memory key-value store with nested transaction support.
    
    Operations:
    - get(key): Get value, checking transaction stack first
    - set(key, value): Set value in current transaction or base
    - delete(key): Mark key as deleted
    - begin(): Start a new transaction
    - commit(): Apply transaction changes to parent
    - rollback(): Discard transaction changes
    """
    
    def __init__(self):
        self._store: Dict[str, Any] = {}
        self._transactions: List[Transaction] = []  # Stack of transactions
        self._lock = Lock()
    
    def get(self, key: str) -> Any:
        """
        Get value for key.
        Checks transaction stack from top to bottom, then base store.
        Time: O(T) where T = number of active transactions
        """
        with self._lock:
            # Check transactions from most recent to oldest
            for txn in reversed(self._transactions):
                if key in txn.deletions:
                    raise KeyNotFoundException(f"Key '{key}' not found")
                if key in txn.changes:
                    return txn.changes[key]
            
            # Check base store
            if key not in self._store:
                raise KeyNotFoundException(f"Key '{key}' not found")
            return self._store[key]
    
    def set(self, key: str, value: Any) -> None:
        """
        Set value for key.
        If transaction active, writes to transaction; otherwise to base.
        Time: O(1)
        """
        with self._lock:
            if self._transactions:
                txn = self._transactions[-1]
                txn.changes[key] = value
                txn.deletions.discard(key)
            else:
                self._store[key] = value
    
    def delete(self, key: str) -> None:
        """
        Delete a key.
        Time: O(1)
        """
        with self._lock:
            if self._transactions:
                txn = self._transactions[-1]
                txn.deletions.add(key)
                txn.changes.pop(key, None)
            else:
                self._store.pop(key, None)
    
    def begin(self) -> None:
        """
        Start a new transaction.
        Time: O(1)
        """
        with self._lock:
            self._transactions.append(Transaction())
    
    def commit(self) -> None:
        """
        Commit current transaction.
        Applies changes to parent transaction or base store.
        Time: O(K) where K = keys modified in transaction
        """
        with self._lock:
            if not self._transactions:
                raise NoActiveTransactionException("No active transaction to commit")
            
            txn = self._transactions.pop()
            
            if self._transactions:
                # Merge into parent transaction
                parent = self._transactions[-1]
                parent.changes.update(txn.changes)
                parent.deletions.update(txn.deletions)
                # Remove from parent deletions if we set the key
                for key in txn.changes:
                    parent.deletions.discard(key)
            else:
                # Apply to base store
                self._store.update(txn.changes)
                for key in txn.deletions:
                    self._store.pop(key, None)
    
    def rollback(self) -> None:
        """
        Rollback current transaction, discarding all changes.
        Time: O(1)
        """
        with self._lock:
            if not self._transactions:
                raise NoActiveTransactionException("No active transaction to rollback")
            self._transactions.pop()
    
    def has_transaction(self) -> bool:
        """Check if there's an active transaction."""
        return len(self._transactions) > 0
    
    def get_all(self) -> Dict[str, Any]:
        """Get all key-value pairs (for debugging)."""
        with self._lock:
            result = dict(self._store)
            
            for txn in self._transactions:
                result.update(txn.changes)
                for key in txn.deletions:
                    result.pop(key, None)
            
            return result


# Example usage
if __name__ == "__main__":
    store = TransactionalKVStore()
    
    # Basic operations
    store.set("name", "Alice")
    store.set("age", 30)
    print(f"name: {store.get('name')}")  # Alice
    
    # Transaction with commit
    store.begin()
    store.set("name", "Bob")
    store.set("city", "NYC")
    print(f"In transaction - name: {store.get('name')}")  # Bob
    store.commit()
    print(f"After commit - name: {store.get('name')}")  # Bob
    
    # Transaction with rollback
    store.begin()
    store.set("name", "Charlie")
    print(f"In transaction - name: {store.get('name')}")  # Charlie
    store.rollback()
    print(f"After rollback - name: {store.get('name')}")  # Bob
    
    # Nested transactions
    store.begin()  # T1
    store.set("x", 1)
    
    store.begin()  # T2 (nested)
    store.set("x", 2)
    store.set("y", 10)
    print(f"In T2 - x: {store.get('x')}, y: {store.get('y')}")  # 2, 10
    
    store.rollback()  # Rollback T2
    print(f"After T2 rollback - x: {store.get('x')}")  # 1
    
    store.commit()  # Commit T1
    print(f"After T1 commit - x: {store.get('x')}")  # 1
```

---

## 4. Spreadsheet / Excel Design

**Problem:** Design a spreadsheet with formulas and cell references.

- Set cell values (numbers, strings)
- Support formulas (=A1+B2)
- Handle circular references
- Update dependent cells on change

```python
from dataclasses import dataclass, field
from typing import Dict, Set, Optional, Union, Any
from enum import Enum
import re
from collections import deque


class CellType(Enum):
    NUMBER = "number"
    STRING = "string"
    FORMULA = "formula"
    ERROR = "error"


@dataclass
class Cell:
    """Represents a spreadsheet cell."""
    raw_value: str = ""
    computed_value: Any = None
    cell_type: CellType = CellType.STRING
    dependencies: Set[str] = field(default_factory=set)


class CircularReferenceError(Exception):
    """Raised when circular reference detected."""
    pass


class Spreadsheet:
    """
    Spreadsheet with formula support and dependency tracking.
    
    Features:
    - Set values: numbers, strings, or formulas (=A1+B2)
    - Automatic recalculation of dependents
    - Circular reference detection
    """
    
    def __init__(self):
        self._cells: Dict[str, Cell] = {}
        self._dependents: Dict[str, Set[str]] = {}  # cell -> cells that depend on it
    
    def _parse_cell_ref(self, ref: str) -> tuple:
        """Parse cell reference like 'A1' -> (col, row)."""
        match = re.match(r'^([A-Z]+)(\d+)$', ref.upper())
        if not match:
            raise ValueError(f"Invalid cell reference: {ref}")
        return match.group(1), int(match.group(2))
    
    def _extract_references(self, formula: str) -> Set[str]:
        """Extract cell references from formula."""
        # Match patterns like A1, B2, AA10
        refs = re.findall(r'[A-Z]+\d+', formula.upper())
        return set(refs)
    
    def _detect_cycle(self, start: str, target: str, visited: Set[str]) -> bool:
        """Check if adding dependency from start to target creates cycle."""
        if start == target:
            return True
        
        if start in visited:
            return False
        
        visited.add(start)
        
        for dependent in self._dependents.get(start, set()):
            if self._detect_cycle(dependent, target, visited):
                return True
        
        return False
    
    def _evaluate_formula(self, formula: str) -> Any:
        """
        Evaluate a formula string.
        Supports: +, -, *, /, cell references
        """
        if not formula.startswith('='):
            raise ValueError("Formula must start with '='")
        
        expr = formula[1:]  # Remove '='
        
        # Replace cell references with values
        refs = self._extract_references(expr)
        for ref in refs:
            if ref not in self._cells or self._cells[ref].computed_value is None:
                return "#REF!"
            
            value = self._cells[ref].computed_value
            if isinstance(value, str) and value.startswith('#'):
                return "#REF!"
            
            expr = re.sub(rf'\b{ref}\b', str(value), expr, flags=re.IGNORECASE)
        
        try:
            # Safe eval with only math operations
            result = eval(expr, {"__builtins__": {}}, {})
            return result
        except Exception as e:
            return "#ERROR!"
    
    def _update_dependents(self, cell_ref: str) -> None:
        """Recalculate all cells that depend on this cell."""
        # BFS to update in dependency order
        queue = deque(self._dependents.get(cell_ref, set()))
        visited = set()
        
        while queue:
            ref = queue.popleft()
            if ref in visited:
                continue
            visited.add(ref)
            
            cell = self._cells.get(ref)
            if cell and cell.cell_type == CellType.FORMULA:
                cell.computed_value = self._evaluate_formula(cell.raw_value)
            
            # Add cells that depend on this one
            for dependent in self._dependents.get(ref, set()):
                if dependent not in visited:
                    queue.append(dependent)
    
    def set_cell(self, cell_ref: str, value: str) -> Any:
        """
        Set cell value. Can be:
        - Number: "42", "3.14"
        - String: "Hello"
        - Formula: "=A1+B2"
        
        Returns computed value.
        """
        cell_ref = cell_ref.upper()
        self._parse_cell_ref(cell_ref)  # Validate
        
        # Remove old dependencies
        if cell_ref in self._cells:
            old_cell = self._cells[cell_ref]
            for dep in old_cell.dependencies:
                if dep in self._dependents:
                    self._dependents[dep].discard(cell_ref)
        
        cell = Cell(raw_value=value)
        
        if value.startswith('='):
            # Formula
            cell.cell_type = CellType.FORMULA
            cell.dependencies = self._extract_references(value)
            
            # Check for circular references
            for dep in cell.dependencies:
                if self._detect_cycle(cell_ref, dep, set()):
                    cell.computed_value = "#CIRCULAR!"
                    cell.cell_type = CellType.ERROR
                    self._cells[cell_ref] = cell
                    return cell.computed_value
            
            # Register dependencies
            for dep in cell.dependencies:
                if dep not in self._dependents:
                    self._dependents[dep] = set()
                self._dependents[dep].add(cell_ref)
            
            cell.computed_value = self._evaluate_formula(value)
        else:
            # Try to parse as number
            try:
                cell.computed_value = float(value)
                cell.cell_type = CellType.NUMBER
            except ValueError:
                cell.computed_value = value
                cell.cell_type = CellType.STRING
        
        self._cells[cell_ref] = cell
        
        # Update dependent cells
        self._update_dependents(cell_ref)
        
        return cell.computed_value
    
    def get_cell(self, cell_ref: str) -> Any:
        """Get computed value of cell."""
        cell_ref = cell_ref.upper()
        if cell_ref not in self._cells:
            return None
        return self._cells[cell_ref].computed_value
    
    def get_raw(self, cell_ref: str) -> str:
        """Get raw value (formula or literal)."""
        cell_ref = cell_ref.upper()
        if cell_ref not in self._cells:
            return ""
        return self._cells[cell_ref].raw_value


# Example usage
if __name__ == "__main__":
    sheet = Spreadsheet()
    
    # Set values
    sheet.set_cell("A1", "10")
    sheet.set_cell("A2", "20")
    sheet.set_cell("B1", "=A1+A2")  # 30
    
    print(f"A1: {sheet.get_cell('A1')}")  # 10
    print(f"A2: {sheet.get_cell('A2')}")  # 20
    print(f"B1: {sheet.get_cell('B1')}")  # 30
    
    # Update A1 -> B1 should auto-update
    sheet.set_cell("A1", "15")
    print(f"After update - B1: {sheet.get_cell('B1')}")  # 35
    
    # Complex formula
    sheet.set_cell("C1", "=B1*2")  # 70
    print(f"C1: {sheet.get_cell('C1')}")  # 70
    
    # String value
    sheet.set_cell("D1", "Hello")
    print(f"D1: {sheet.get_cell('D1')}")  # Hello
```

---

## 5. Chess Engine Design

**Problem:** Design a chess engine with:
- Board representation
- Piece movement validation
- Check/checkmate detection
- Game flow

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Set, Tuple
from copy import deepcopy


class Color(Enum):
    WHITE = "white"
    BLACK = "black"
    
    def opposite(self) -> 'Color':
        return Color.BLACK if self == Color.WHITE else Color.WHITE


class PieceType(Enum):
    KING = "K"
    QUEEN = "Q"
    ROOK = "R"
    BISHOP = "B"
    KNIGHT = "N"
    PAWN = "P"


@dataclass
class Position:
    """Board position (0-indexed)."""
    row: int
    col: int
    
    def is_valid(self) -> bool:
        return 0 <= self.row < 8 and 0 <= self.col < 8
    
    def __hash__(self):
        return hash((self.row, self.col))
    
    def __eq__(self, other):
        return self.row == other.row and self.col == other.col


class Piece(ABC):
    """Abstract base class for chess pieces."""
    
    def __init__(self, color: Color, position: Position):
        self.color = color
        self.position = position
        self.has_moved = False
    
    @property
    @abstractmethod
    def piece_type(self) -> PieceType:
        pass
    
    @abstractmethod
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        """Get all possible moves (may include illegal moves due to check)."""
        pass
    
    def __repr__(self):
        symbol = self.piece_type.value
        return symbol if self.color == Color.WHITE else symbol.lower()


class King(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.KING
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        moves = []
        directions = [(-1,-1), (-1,0), (-1,1), (0,-1), (0,1), (1,-1), (1,0), (1,1)]
        
        for dr, dc in directions:
            new_pos = Position(self.position.row + dr, self.position.col + dc)
            if new_pos.is_valid():
                target = board.get_piece(new_pos)
                if target is None or target.color != self.color:
                    moves.append(new_pos)
        
        return moves


class Rook(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.ROOK
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        return self._get_line_moves(board, [(0,1), (0,-1), (1,0), (-1,0)])
    
    def _get_line_moves(self, board: 'Board', directions: List[Tuple]) -> List[Position]:
        moves = []
        for dr, dc in directions:
            for i in range(1, 8):
                new_pos = Position(self.position.row + dr*i, self.position.col + dc*i)
                if not new_pos.is_valid():
                    break
                target = board.get_piece(new_pos)
                if target is None:
                    moves.append(new_pos)
                elif target.color != self.color:
                    moves.append(new_pos)
                    break
                else:
                    break
        return moves


class Bishop(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.BISHOP
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        return self._get_line_moves(board, [(1,1), (1,-1), (-1,1), (-1,-1)])
    
    def _get_line_moves(self, board: 'Board', directions: List[Tuple]) -> List[Position]:
        moves = []
        for dr, dc in directions:
            for i in range(1, 8):
                new_pos = Position(self.position.row + dr*i, self.position.col + dc*i)
                if not new_pos.is_valid():
                    break
                target = board.get_piece(new_pos)
                if target is None:
                    moves.append(new_pos)
                elif target.color != self.color:
                    moves.append(new_pos)
                    break
                else:
                    break
        return moves


class Knight(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.KNIGHT
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        moves = []
        deltas = [(2,1), (2,-1), (-2,1), (-2,-1), (1,2), (1,-2), (-1,2), (-1,-2)]
        
        for dr, dc in deltas:
            new_pos = Position(self.position.row + dr, self.position.col + dc)
            if new_pos.is_valid():
                target = board.get_piece(new_pos)
                if target is None or target.color != self.color:
                    moves.append(new_pos)
        
        return moves


class Queen(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.QUEEN
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        directions = [(0,1), (0,-1), (1,0), (-1,0), (1,1), (1,-1), (-1,1), (-1,-1)]
        return self._get_line_moves(board, directions)
    
    def _get_line_moves(self, board: 'Board', directions: List[Tuple]) -> List[Position]:
        moves = []
        for dr, dc in directions:
            for i in range(1, 8):
                new_pos = Position(self.position.row + dr*i, self.position.col + dc*i)
                if not new_pos.is_valid():
                    break
                target = board.get_piece(new_pos)
                if target is None:
                    moves.append(new_pos)
                elif target.color != self.color:
                    moves.append(new_pos)
                    break
                else:
                    break
        return moves


class Pawn(Piece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.PAWN
    
    def get_possible_moves(self, board: 'Board') -> List[Position]:
        moves = []
        direction = -1 if self.color == Color.WHITE else 1
        
        # Forward move
        new_pos = Position(self.position.row + direction, self.position.col)
        if new_pos.is_valid() and board.get_piece(new_pos) is None:
            moves.append(new_pos)
            
            # Double move from starting position
            if not self.has_moved:
                new_pos2 = Position(self.position.row + 2*direction, self.position.col)
                if board.get_piece(new_pos2) is None:
                    moves.append(new_pos2)
        
        # Captures
        for dc in [-1, 1]:
            cap_pos = Position(self.position.row + direction, self.position.col + dc)
            if cap_pos.is_valid():
                target = board.get_piece(cap_pos)
                if target and target.color != self.color:
                    moves.append(cap_pos)
        
        return moves


class Board:
    """Chess board with piece management."""
    
    def __init__(self):
        self.grid: List[List[Optional[Piece]]] = [[None]*8 for _ in range(8)]
        self._setup_initial_position()
    
    def _setup_initial_position(self):
        """Set up standard chess starting position."""
        # Pawns
        for col in range(8):
            self.grid[6][col] = Pawn(Color.WHITE, Position(6, col))
            self.grid[1][col] = Pawn(Color.BLACK, Position(1, col))
        
        # Rooks
        self.grid[7][0] = Rook(Color.WHITE, Position(7, 0))
        self.grid[7][7] = Rook(Color.WHITE, Position(7, 7))
        self.grid[0][0] = Rook(Color.BLACK, Position(0, 0))
        self.grid[0][7] = Rook(Color.BLACK, Position(0, 7))
        
        # Knights
        self.grid[7][1] = Knight(Color.WHITE, Position(7, 1))
        self.grid[7][6] = Knight(Color.WHITE, Position(7, 6))
        self.grid[0][1] = Knight(Color.BLACK, Position(0, 1))
        self.grid[0][6] = Knight(Color.BLACK, Position(0, 6))
        
        # Bishops
        self.grid[7][2] = Bishop(Color.WHITE, Position(7, 2))
        self.grid[7][5] = Bishop(Color.WHITE, Position(7, 5))
        self.grid[0][2] = Bishop(Color.BLACK, Position(0, 2))
        self.grid[0][5] = Bishop(Color.BLACK, Position(0, 5))
        
        # Queens
        self.grid[7][3] = Queen(Color.WHITE, Position(7, 3))
        self.grid[0][3] = Queen(Color.BLACK, Position(0, 3))
        
        # Kings
        self.grid[7][4] = King(Color.WHITE, Position(7, 4))
        self.grid[0][4] = King(Color.BLACK, Position(0, 4))
    
    def get_piece(self, pos: Position) -> Optional[Piece]:
        if not pos.is_valid():
            return None
        return self.grid[pos.row][pos.col]
    
    def move_piece(self, from_pos: Position, to_pos: Position) -> Optional[Piece]:
        """Move piece and return captured piece if any."""
        piece = self.get_piece(from_pos)
        captured = self.get_piece(to_pos)
        
        self.grid[to_pos.row][to_pos.col] = piece
        self.grid[from_pos.row][from_pos.col] = None
        
        if piece:
            piece.position = to_pos
            piece.has_moved = True
        
        return captured
    
    def find_king(self, color: Color) -> Optional[Position]:
        """Find king position for given color."""
        for row in range(8):
            for col in range(8):
                piece = self.grid[row][col]
                if piece and piece.piece_type == PieceType.KING and piece.color == color:
                    return Position(row, col)
        return None
    
    def is_in_check(self, color: Color) -> bool:
        """Check if given color's king is in check."""
        king_pos = self.find_king(color)
        if not king_pos:
            return False
        
        # Check if any opponent piece can attack king
        for row in range(8):
            for col in range(8):
                piece = self.grid[row][col]
                if piece and piece.color != color:
                    moves = piece.get_possible_moves(self)
                    if king_pos in moves:
                        return True
        return False


class ChessGame:
    """Main game controller."""
    
    def __init__(self):
        self.board = Board()
        self.current_turn = Color.WHITE
        self.move_history = []
    
    def get_legal_moves(self, pos: Position) -> List[Position]:
        """Get legal moves that don't leave king in check."""
        piece = self.board.get_piece(pos)
        if not piece or piece.color != self.current_turn:
            return []
        
        legal_moves = []
        for move in piece.get_possible_moves(self.board):
            # Try move and check if king is still safe
            if self._is_move_legal(pos, move):
                legal_moves.append(move)
        
        return legal_moves
    
    def _is_move_legal(self, from_pos: Position, to_pos: Position) -> bool:
        """Check if move is legal (doesn't leave king in check)."""
        # Simulate move
        piece = self.board.get_piece(from_pos)
        captured = self.board.get_piece(to_pos)
        
        self.board.grid[to_pos.row][to_pos.col] = piece
        self.board.grid[from_pos.row][from_pos.col] = None
        old_pos = piece.position
        piece.position = to_pos
        
        in_check = self.board.is_in_check(self.current_turn)
        
        # Undo move
        piece.position = old_pos
        self.board.grid[from_pos.row][from_pos.col] = piece
        self.board.grid[to_pos.row][to_pos.col] = captured
        
        return not in_check
    
    def make_move(self, from_pos: Position, to_pos: Position) -> bool:
        """Make a move if legal."""
        if to_pos not in self.get_legal_moves(from_pos):
            return False
        
        captured = self.board.move_piece(from_pos, to_pos)
        self.move_history.append((from_pos, to_pos, captured))
        self.current_turn = self.current_turn.opposite()
        return True
    
    def is_checkmate(self) -> bool:
        """Check if current player is in checkmate."""
        if not self.board.is_in_check(self.current_turn):
            return False
        
        # Check if any legal move exists
        for row in range(8):
            for col in range(8):
                piece = self.board.get_piece(Position(row, col))
                if piece and piece.color == self.current_turn:
                    if self.get_legal_moves(Position(row, col)):
                        return False
        return True
    
    def is_stalemate(self) -> bool:
        """Check if current player is in stalemate."""
        if self.board.is_in_check(self.current_turn):
            return False
        
        for row in range(8):
            for col in range(8):
                piece = self.board.get_piece(Position(row, col))
                if piece and piece.color == self.current_turn:
                    if self.get_legal_moves(Position(row, col)):
                        return False
        return True


# Example usage
if __name__ == "__main__":
    game = ChessGame()
    
    # Get legal moves for white pawn at e2
    moves = game.get_legal_moves(Position(6, 4))
    print(f"Legal moves for e2 pawn: {[(m.row, m.col) for m in moves]}")
    
    # Make a move
    game.make_move(Position(6, 4), Position(4, 4))  # e4
    print(f"Current turn: {game.current_turn}")
    
    # Check if in check/checkmate
    print(f"White in check: {game.board.is_in_check(Color.WHITE)}")
    print(f"Checkmate: {game.is_checkmate()}")
```

---

## 6. Article Like/Dislike Service

**Problem:** Design a service that tracks the last 3 like/dislike switches per user on articles.

```python
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional
from enum import Enum


class Reaction(Enum):
    LIKE = "like"
    DISLIKE = "dislike"
    NONE = "none"


@dataclass
class ReactionSwitch:
    """Records a reaction switch event."""
    article_id: str
    from_reaction: Reaction
    to_reaction: Reaction
    timestamp: datetime


class ArticleReactionService:
    """
    Tracks user reactions on articles with history of switches.
    All operations are O(1).
    """
    
    def __init__(self, max_history: int = 3):
        self.max_history = max_history
        # user_id -> article_id -> current_reaction
        self._reactions: Dict[str, Dict[str, Reaction]] = {}
        # user_id -> deque of ReactionSwitch (last N)
        self._switch_history: Dict[str, deque] = {}
    
    def _get_user_reactions(self, user_id: str) -> Dict[str, Reaction]:
        if user_id not in self._reactions:
            self._reactions[user_id] = {}
        return self._reactions[user_id]
    
    def _get_user_history(self, user_id: str) -> deque:
        if user_id not in self._switch_history:
            self._switch_history[user_id] = deque(maxlen=self.max_history)
        return self._switch_history[user_id]
    
    def set_reaction(self, user_id: str, article_id: str, reaction: Reaction) -> None:
        """
        Set user's reaction on an article.
        Records switch if reaction changed.
        Time: O(1)
        """
        user_reactions = self._get_user_reactions(user_id)
        current = user_reactions.get(article_id, Reaction.NONE)
        
        if current != reaction:
            # Record the switch
            switch = ReactionSwitch(
                article_id=article_id,
                from_reaction=current,
                to_reaction=reaction,
                timestamp=datetime.now()
            )
            self._get_user_history(user_id).append(switch)
            
            # Update current reaction
            if reaction == Reaction.NONE:
                user_reactions.pop(article_id, None)
            else:
                user_reactions[article_id] = reaction
    
    def like(self, user_id: str, article_id: str) -> None:
        """Like an article."""
        self.set_reaction(user_id, article_id, Reaction.LIKE)
    
    def dislike(self, user_id: str, article_id: str) -> None:
        """Dislike an article."""
        self.set_reaction(user_id, article_id, Reaction.DISLIKE)
    
    def remove_reaction(self, user_id: str, article_id: str) -> None:
        """Remove reaction from article."""
        self.set_reaction(user_id, article_id, Reaction.NONE)
    
    def get_reaction(self, user_id: str, article_id: str) -> Reaction:
        """Get current reaction. O(1)"""
        return self._get_user_reactions(user_id).get(article_id, Reaction.NONE)
    
    def get_last_switches(self, user_id: str) -> List[ReactionSwitch]:
        """Get last N reaction switches. O(1)"""
        return list(self._get_user_history(user_id))


# Example usage
if __name__ == "__main__":
    service = ArticleReactionService(max_history=3)
    
    # User likes an article
    service.like("user1", "article1")
    print(f"Reaction: {service.get_reaction('user1', 'article1')}")
    
    # User changes to dislike
    service.dislike("user1", "article1")
    
    # User removes reaction
    service.remove_reaction("user1", "article1")
    
    # More switches
    service.like("user1", "article2")
    service.dislike("user1", "article2")
    
    # Get switch history
    switches = service.get_last_switches("user1")
    print(f"\nLast {len(switches)} switches:")
    for s in switches:
        print(f"  {s.article_id}: {s.from_reaction.value} -> {s.to_reaction.value}")
```

---

## 7. Employee Access Management System (RBAC) — with Provenance & Deny

**Problem:** Design an Employee Access Management subsystem with three primary operations:

- `grant(employee_id, resource_id, permission, metadata)` — grant a permission on a resource to an employee. `metadata` includes `granted_by`, `granted_at`, `expires_at` (optional), `reason`. Multiple grants may exist for the same employee+resource from different sources (direct vs role).
- `revoke(employee_id, resource_id, permission, source)` — revoke a previously granted permission. If the permission was granted both directly AND via a role, only the specified source is removed.
- `get(employee_id, resource_id)` — return the effective permission set with full provenance (source: direct grant vs role, expiry, who granted it).

### Key Requirements
1. Support **direct grants**; design allows easy extension to **roles/groups**.
2. Handle **time-bound grants** (expired grants are not effective).
3. Respect a defined **order of precedence**:
   - Explicit **DENY** always overrides any ALLOW.
   - **Direct** grants take precedence over **role** grants.
   - Among same-source grants, **latest** grant wins.

### Follow-ups
1. Add role-based access (predefined permission bundles)
2. Add explicit DENY that overrides all ALLOWs
3. Add hierarchical resources (e.g., `/projects/project1/files`)
4. Add time-based access (permissions expire after certain time)
5. Add full audit logging for every grant/revoke action
6. Add policy-based grants (e.g., "all engineers get read on staging")

### Approach
1. **Composite key `(permission, source)`** — allows a direct grant and a role grant for the *same* permission to coexist, and be revoked independently.
2. **GrantType enum (ALLOW / DENY)** — DENY at any source overrides all ALLOWs.
3. **GrantSource enum (DIRECT / ROLE / GROUP / POLICY)** — with a numeric precedence map for resolution.
4. **Resolution algorithm in `get()`**:
   - Collect all non-expired grants for (employee, resource).
   - Group by permission.
   - For each permission: if any grant is DENY → denied; else highest-precedence ALLOW wins.
5. **PermissionGrant dataclass** carries full metadata (who, when, why, expiry, source role name).
6. **EffectivePermission** returned by `get()` includes all contributing grants + the winning resolver.

### Test Case Walkthrough
```
grant("emp1", "database", "read",  source=DIRECT, granted_by="admin")
grant("emp1", "database", "write", source=DIRECT, granted_by="admin")
assign_role("emp1", "database", "viewer")  → creates ROLE grant for read

get("emp1", "database")
→ { "read":  {allowed: True, resolved_by: DIRECT (higher precedence), grants: [DIRECT, ROLE]},
     "write": {allowed: True, resolved_by: DIRECT, grants: [DIRECT]} }

revoke("emp1", "database", "read", source=DIRECT)
get("emp1", "database")
→ { "read":  {allowed: True, resolved_by: ROLE (still active)},
     "write": {allowed: True, resolved_by: DIRECT} }

deny("emp1", "database", "write", denied_by="security")
get("emp1", "database")
→ { "read":  {allowed: True,  resolved_by: ROLE},
     "write": {allowed: False, resolved_by: DENY (overrides ALLOW)} }
```

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set
from enum import Enum
from threading import RLock
from collections import defaultdict


# ═══════════════════════════════════════════════════════════════════
# ENUMS & VALUE OBJECTS
# ═══════════════════════════════════════════════════════════════════

class Permission(Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    EXECUTE = "execute"

    @classmethod
    def from_string(cls, value: str) -> "Permission":
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(f"Invalid permission: {value}")


class GrantType(Enum):
    """Whether a grant ALLOWS or DENIES the permission."""
    ALLOW = "allow"
    DENY = "deny"


class GrantSource(Enum):
    """Where the permission came from — used for provenance & precedence."""
    DIRECT = "direct"
    ROLE = "role"
    GROUP = "group"       # extension placeholder
    POLICY = "policy"     # extension placeholder


# Precedence: lower number = higher priority.
SOURCE_PRECEDENCE: Dict[GrantSource, int] = {
    GrantSource.DIRECT: 0,
    GrantSource.ROLE: 1,
    GrantSource.GROUP: 2,
    GrantSource.POLICY: 3,
}


# ═══════════════════════════════════════════════════════════════════
# DATA MODELS
# ═══════════════════════════════════════════════════════════════════

@dataclass
class PermissionGrant:
    """
    A single permission grant on (employee, resource).
    Carries full metadata for provenance tracking.
    """
    permission: Permission
    grant_type: GrantType = GrantType.ALLOW
    source: GrantSource = GrantSource.DIRECT
    granted_by: Optional[str] = None
    granted_at: datetime = field(default_factory=datetime.now)
    expires_at: Optional[datetime] = None
    reason: Optional[str] = None
    source_role: Optional[str] = None  # populated when source == ROLE

    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at

    def is_effective(self) -> bool:
        return not self.is_expired()

    def to_dict(self) -> dict:
        return {
            "permission": self.permission.value,
            "grant_type": self.grant_type.value,
            "source": self.source.value,
            "granted_by": self.granted_by,
            "granted_at": self.granted_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "reason": self.reason,
            "source_role": self.source_role,
        }


@dataclass
class EffectivePermission:
    """
    Resolved view of a single permission after precedence rules.
    Returned by get() so the caller knows *why* a permission is allowed/denied.
    """
    permission: Permission
    allowed: bool
    grants: List[PermissionGrant]          # all grants contributing
    resolved_by: Optional[PermissionGrant]  # the winning grant

    def to_dict(self) -> dict:
        return {
            "permission": self.permission.value,
            "allowed": self.allowed,
            "resolved_by": self.resolved_by.to_dict() if self.resolved_by else None,
            "all_grants": [g.to_dict() for g in self.grants],
        }


@dataclass
class AuditEntry:
    timestamp: datetime
    action: str
    employee_id: str
    resource_id: str
    permission: Optional[Permission]
    grant_type: Optional[GrantType] = None
    source: Optional[GrantSource] = None
    performed_by: Optional[str] = None
    detail: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════
# ROLE DEFINITION
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Role:
    name: str
    permissions: Set[Permission]
    description: str = ""


PREDEFINED_ROLES: Dict[str, Role] = {
    "viewer": Role("viewer", {Permission.READ}, "Read-only access"),
    "editor": Role("editor", {Permission.READ, Permission.WRITE}, "Read and write"),
    "admin": Role(
        "admin",
        {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.ADMIN},
        "Full administrative access",
    ),
    "developer": Role(
        "developer",
        {Permission.READ, Permission.WRITE, Permission.EXECUTE},
        "Developer access with execute",
    ),
}


# ═══════════════════════════════════════════════════════════════════
# CORE ENGINE
# ═══════════════════════════════════════════════════════════════════

class AccessManager:
    """
    Employee Access Management engine.

    Storage: employee_id → resource_id → (permission, source) → PermissionGrant
    The composite key (permission, source) lets a DIRECT grant and a ROLE grant
    for the same permission coexist and be revoked independently.

    Resolution (get / check):
      1. Collect all non-expired grants for (employee, resource).
      2. Group by permission.
      3. For each permission:
         a. If ANY grant is DENY → permission is denied.
         b. Else if ANY grant is ALLOW → permission is allowed.
         c. Winner = highest precedence (DENY > ALLOW, then source, then recency).
    """

    def __init__(self, enable_audit: bool = True):
        self._grants: Dict[str, Dict[str, Dict[tuple, PermissionGrant]]] = defaultdict(
            lambda: defaultdict(dict)
        )
        self._roles: Dict[str, Dict[str, Set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._audit_log: List[AuditEntry] = []
        self._enable_audit = enable_audit
        self._lock = RLock()

    # ── audit ──────────────────────────────────────────────────────
    def _audit(self, **kwargs) -> None:
        if self._enable_audit:
            self._audit_log.append(AuditEntry(timestamp=datetime.now(), **kwargs))

    def get_audit_log(self, employee_id: Optional[str] = None, limit: int = 100):
        with self._lock:
            entries = self._audit_log
            if employee_id:
                entries = [e for e in entries if e.employee_id == employee_id]
            return entries[-limit:]

    # ── grant ──────────────────────────────────────────────────────
    def grant(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        *,
        grant_type: str | GrantType = GrantType.ALLOW,
        source: GrantSource = GrantSource.DIRECT,
        granted_by: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        expires_in: Optional[timedelta] = None,
        reason: Optional[str] = None,
        source_role: Optional[str] = None,
    ) -> PermissionGrant:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        if isinstance(grant_type, str):
            grant_type = GrantType(grant_type.lower())
        if expires_in and not expires_at:
            expires_at = datetime.now() + expires_in

        grant_obj = PermissionGrant(
            permission=permission, grant_type=grant_type, source=source,
            granted_by=granted_by, expires_at=expires_at, reason=reason,
            source_role=source_role,
        )
        key = (permission, source)

        with self._lock:
            self._grants[employee_id][resource_id][key] = grant_obj
            self._audit(
                action="grant", employee_id=employee_id, resource_id=resource_id,
                permission=permission, grant_type=grant_type, source=source,
                performed_by=granted_by, detail=reason,
            )
        return grant_obj

    # ── revoke ─────────────────────────────────────────────────────
    def revoke(
        self,
        employee_id: str,
        resource_id: str,
        permission: str | Permission,
        source: GrantSource = GrantSource.DIRECT,
        *,
        revoked_by: Optional[str] = None,
    ) -> bool:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        key = (permission, source)

        with self._lock:
            resource_grants = self._grants.get(employee_id, {}).get(resource_id, {})
            if key not in resource_grants:
                return False
            del resource_grants[key]
            if not resource_grants:
                del self._grants[employee_id][resource_id]
            if not self._grants[employee_id]:
                del self._grants[employee_id]
            self._audit(
                action="revoke", employee_id=employee_id, resource_id=resource_id,
                permission=permission, source=source, performed_by=revoked_by,
            )
            return True

    # ── get — effective permissions with provenance ────────────────
    def get(self, employee_id: str, resource_id: str) -> Dict[str, EffectivePermission]:
        with self._lock:
            resource_grants = self._grants.get(employee_id, {}).get(resource_id, {})

            by_permission: Dict[Permission, List[PermissionGrant]] = defaultdict(list)
            for (_perm, _src), grant_obj in resource_grants.items():
                if grant_obj.is_effective():
                    by_permission[_perm].append(grant_obj)

            result: Dict[str, EffectivePermission] = {}
            for perm, grants in by_permission.items():
                denies = [g for g in grants if g.grant_type == GrantType.DENY]
                allows = [g for g in grants if g.grant_type == GrantType.ALLOW]

                if denies:
                    resolved = self._pick_winner(denies)
                    result[perm.value] = EffectivePermission(
                        permission=perm, allowed=False,
                        grants=grants, resolved_by=resolved,
                    )
                elif allows:
                    resolved = self._pick_winner(allows)
                    result[perm.value] = EffectivePermission(
                        permission=perm, allowed=True,
                        grants=grants, resolved_by=resolved,
                    )
            return result

    def _pick_winner(self, grants: List[PermissionGrant]) -> PermissionGrant:
        return min(
            grants,
            key=lambda g: (SOURCE_PRECEDENCE.get(g.source, 99), -g.granted_at.timestamp()),
        )

    # ── check — convenience boolean ───────────────────────────────
    def check(self, employee_id: str, resource_id: str, permission: str | Permission) -> bool:
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        effective = self.get(employee_id, resource_id)
        ep = effective.get(permission.value)
        return ep is not None and ep.allowed

    # ── role operations ───────────────────────────────────────────
    def assign_role(
        self, employee_id: str, resource_id: str, role_name: str, *,
        assigned_by: Optional[str] = None, expires_at: Optional[datetime] = None,
        reason: Optional[str] = None,
    ) -> bool:
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")
        role = PREDEFINED_ROLES[role_name]

        with self._lock:
            if role_name in self._roles[employee_id][resource_id]:
                return False
            self._roles[employee_id][resource_id].add(role_name)
            for perm in role.permissions:
                self.grant(
                    employee_id, resource_id, perm, source=GrantSource.ROLE,
                    granted_by=assigned_by, expires_at=expires_at,
                    reason=reason or f"Role assignment: {role_name}",
                    source_role=role_name,
                )
            self._audit(
                action="assign_role", employee_id=employee_id,
                resource_id=resource_id, permission=None,
                performed_by=assigned_by, detail=f"Assigned role: {role_name}",
            )
            return True

    def remove_role(
        self, employee_id: str, resource_id: str, role_name: str, *,
        removed_by: Optional[str] = None,
    ) -> bool:
        role_name = role_name.lower()
        if role_name not in PREDEFINED_ROLES:
            raise ValueError(f"Unknown role: {role_name}")
        role = PREDEFINED_ROLES[role_name]

        with self._lock:
            if role_name not in self._roles[employee_id][resource_id]:
                return False
            self._roles[employee_id][resource_id].discard(role_name)

            remaining_perms: Set[Permission] = set()
            for other in self._roles[employee_id][resource_id]:
                remaining_perms.update(PREDEFINED_ROLES[other].permissions)

            for perm in role.permissions:
                if perm not in remaining_perms:
                    self.revoke(employee_id, resource_id, perm, source=GrantSource.ROLE,
                                revoked_by=removed_by)
            self._audit(
                action="remove_role", employee_id=employee_id,
                resource_id=resource_id, permission=None,
                performed_by=removed_by, detail=f"Removed role: {role_name}",
            )
            return True

    def get_roles(self, employee_id: str, resource_id: str) -> Set[str]:
        with self._lock:
            return set(self._roles[employee_id][resource_id])

    # ── deny — convenience wrapper ────────────────────────────────
    def deny(
        self, employee_id: str, resource_id: str, permission: str | Permission, *,
        denied_by: Optional[str] = None, reason: Optional[str] = None,
    ) -> PermissionGrant:
        return self.grant(
            employee_id, resource_id, permission,
            grant_type=GrantType.DENY, source=GrantSource.DIRECT,
            granted_by=denied_by, reason=reason,
        )


# ═══════════════════════════════════════════════════════════════════
# EXAMPLE USAGE
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    mgr = AccessManager()

    # 1. Basic grant / get / check
    mgr.grant("emp1", "database", "read", granted_by="admin", reason="onboarding")
    mgr.grant("emp1", "database", "write", granted_by="admin")

    effective = mgr.get("emp1", "database")
    print(f"emp1 on database: {set(effective.keys())}")
    # → {'read', 'write'}

    print(f"check(read)   = {mgr.check('emp1', 'database', 'read')}")   # True
    print(f"check(delete) = {mgr.check('emp1', 'database', 'delete')}") # False

    # 2. Revoke only one source
    mgr.assign_role("emp1", "database", "viewer")  # adds ROLE read
    mgr.revoke("emp1", "database", "read", source=GrantSource.DIRECT)
    # ROLE read survives
    print(f"After revoking DIRECT read: {mgr.check('emp1', 'database', 'read')}")  # True

    # 3. Explicit DENY overrides everything
    mgr.deny("emp1", "database", "write", denied_by="security", reason="audit freeze")
    effective = mgr.get("emp1", "database")
    print(f"write allowed? {effective['write'].allowed}")  # False

    # 4. Time-bound grant
    mgr.grant(
        "emp2", "staging", "write",
        granted_by="lead",
        expires_at=datetime(2020, 1, 1),  # already expired
    )
    print(f"Expired grant effective? {mgr.check('emp2', 'staging', 'write')}")  # False

    # 5. Provenance
    mgr.assign_role("emp3", "service", "developer", assigned_by="eng_mgr")
    effective = mgr.get("emp3", "service")
    for p, ep in sorted(effective.items()):
        print(f"  {p}: source={ep.resolved_by.source.value}, role={ep.resolved_by.source_role}")
```

### Complexity Analysis

| Operation              | Time                | Space   |
|------------------------|---------------------|---------|
| grant                  | O(1)                | O(1)    |
| revoke                 | O(1)                | O(1)    |
| get (effective perms)  | O(P) P = grants     | O(P)    |
| check                  | O(P)                | O(1)    |
| assign_role            | O(R) R = role perms | O(R)    |
| remove_role            | O(R)                | O(R)    |

### Key Design Decisions

1. **Composite key `(permission, source)`** — a direct grant and a role grant for the same permission coexist. Revoking one does not affect the other.
2. **GrantType ALLOW / DENY** — explicit DENY at any source overrides all ALLOWs (deny-wins model).
3. **GrantSource precedence** — DIRECT > ROLE > GROUP > POLICY. The "resolved_by" field in get() tells the caller which grant won and why.
4. **PermissionGrant metadata** — every grant carries `granted_by`, `granted_at`, `expires_at`, `reason`, `source_role` for full audit provenance.
5. **EffectivePermission** — get() returns not just a boolean per permission but the winning grant AND all contributing grants, so callers can build rich UIs.
6. **Thread Safety** — RLock for all operations.
7. **Audit Trail** — every grant/revoke/assign_role/remove_role is logged.

### Edge Cases Handled
- Non-existent employee → get() returns empty dict, check() returns False
- Revoking non-existent grant → returns False
- Expired grants → automatically excluded during resolution (lazy cleanup)
- Double grant (same permission + source) → overwrites with latest metadata
- Removing a role when another role covers same permission → permission preserved

---

## 8. HashMap from Scratch (Hashing, Collisions, Resizing, Concurrency)

**Problem:** Implement a fully-featured HashMap data structure covering:

1. **Hashing** — deterministic hash function, distributing keys uniformly across buckets.
2. **Collision handling** — separate chaining with linked-list buckets.
3. **Resizing** — automatic grow (double) and shrink (halve) when load factor thresholds are crossed.
4. **Load factor** — configurable upper/lower bounds; resize triggers when `size / capacity > upper_threshold`.
5. **Concurrency** — a `ConcurrentHashMap` variant using per-segment striped locks so that operations on different segments proceed in parallel.

### Operations
- `put(key, value)` — insert or update. Amortised O(1).
- `get(key)` — lookup. O(1) expected.
- `remove(key)` — delete. O(1) expected.
- `contains(key)` — membership test.
- `keys() / values() / items()` — iteration helpers.

### Follow-ups
1. Implement open addressing (linear probing) instead of chaining
2. Add `ConcurrentHashMap` with striped segment locks
3. Support custom hash functions
4. Implement Robin Hood hashing for better cache performance
5. Add iterator invalidation detection (fail-fast on concurrent modification)

### Approach

**Hashing:**
- `index = abs(hash(key)) % capacity`
- Python's built-in `hash()` is used; pluggable via constructor.

**Collision Resolution — Separate Chaining:**
- Each bucket is a singly-linked list of `Node(key, value, next)`.
- On collision, new nodes are **prepended** (O(1)).
- Lookup walks the chain comparing keys with `==`.

**Resizing:**
- **Grow** when `size / capacity > 0.75` → double capacity, rehash all entries.
- **Shrink** when `size / capacity < 0.25` AND `capacity > initial` → halve capacity.
- Rehash is O(n) but amortised O(1) per operation.

**Why load factor 0.75?**
- At α = 0.75, expected chain length is 0.75 — nearly every lookup inspects ≤ 1 node.
- Higher α saves memory but degrades to O(n) chains.
- Lower α wastes memory. 0.75 is the classic trade-off (Java HashMap default).

**Concurrency — Striped Locks:**
- Split buckets into N segments, each with its own `RLock`.
- `segment_index = hash(key) % num_segments`.
- Operations on keys in different segments proceed fully in parallel.
- A single global lock would serialise everything; lock-per-bucket is too fine-grained.
- 16 segments gives near-linear scaling for ≤ 16 concurrent writers.

### Test Case Walkthrough
```
HashMap(capacity=4, load_factor_upper=0.75)

put("a", 1)  → idx=hash("a")%4=1, bucket[1]=[a:1],       size=1, LF=0.25
put("b", 2)  → idx=hash("b")%4=2, bucket[2]=[b:2],       size=2, LF=0.50
put("c", 3)  → idx=hash("c")%4=3, bucket[3]=[c:3],       size=3, LF=0.75
put("d", 4)  → LF would be 1.0 > 0.75 → RESIZE to capacity=8, rehash all
               idx=hash("d")%8=..., size=4, LF=0.50

get("a")     → idx=hash("a")%8, walk chain, find key "a" → return 1
get("z")     → idx=hash("z")%8, walk chain, no match     → return None

remove("b")  → idx=hash("b")%8, walk chain, splice node out → size=3

--- Collision scenario (capacity=2) ---
put("x", 10) → idx=0, bucket[0]=[x:10]
put("y", 20) → idx=0, bucket[0]=[y:20 → x:10]   (collision! chained)
get("x")     → idx=0, walk: y(skip) → x(match) → return 10
```

```python
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable, Iterator, List, Optional, Tuple


# ═══════════════════════════════════════════════════════════════════
# NODE — linked-list entry for separate chaining
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Node:
    """Single entry in a hash bucket (singly-linked list)."""
    key: Any
    value: Any
    next: Optional["Node"] = None


# ═══════════════════════════════════════════════════════════════════
# HASHMAP
# ═══════════════════════════════════════════════════════════════════

class HashMap:
    """
    Hash map using separate chaining for collision resolution.

    _buckets: list[Node | None] — array of linked-list heads.
    _size:    current number of key-value pairs.
    _capacity: length of the bucket array.

    index = abs(hash(key)) % capacity
    """

    DEFAULT_CAPACITY = 16
    LOAD_FACTOR_UPPER = 0.75
    LOAD_FACTOR_LOWER = 0.25

    def __init__(
        self,
        capacity: int = DEFAULT_CAPACITY,
        load_factor_upper: float = LOAD_FACTOR_UPPER,
        load_factor_lower: float = LOAD_FACTOR_LOWER,
        hash_fn: Optional[Callable[[Any], int]] = None,
    ):
        self._initial_capacity = max(capacity, 1)
        self._capacity = self._initial_capacity
        self._load_factor_upper = load_factor_upper
        self._load_factor_lower = load_factor_lower
        self._hash_fn = hash_fn or hash
        self._buckets: List[Optional[Node]] = [None] * self._capacity
        self._size = 0

    def _hash(self, key: Any) -> int:
        return abs(self._hash_fn(key)) % self._capacity

    # ── core operations ───────────────────────────────────────────

    def put(self, key: Any, value: Any) -> None:
        idx = self._hash(key)
        node = self._buckets[idx]

        while node is not None:
            if node.key == key:
                node.value = value  # update existing
                return
            node = node.next

        # Prepend new node
        new_node = Node(key=key, value=value, next=self._buckets[idx])
        self._buckets[idx] = new_node
        self._size += 1

        if self._size / self._capacity > self._load_factor_upper:
            self._resize(self._capacity * 2)

    def get(self, key: Any, default: Any = None) -> Any:
        idx = self._hash(key)
        node = self._buckets[idx]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return default

    def remove(self, key: Any) -> bool:
        idx = self._hash(key)
        node = self._buckets[idx]
        prev = None

        while node is not None:
            if node.key == key:
                if prev is None:
                    self._buckets[idx] = node.next
                else:
                    prev.next = node.next
                self._size -= 1

                if (
                    self._capacity > self._initial_capacity
                    and self._size / self._capacity < self._load_factor_lower
                ):
                    self._resize(max(self._capacity // 2, self._initial_capacity))
                return True
            prev = node
            node = node.next
        return False

    def contains(self, key: Any) -> bool:
        sentinel = object()
        return self.get(key, sentinel) is not sentinel

    # ── resizing ──────────────────────────────────────────────────

    def _resize(self, new_capacity: int) -> None:
        """Rehash all entries into new bucket array.  O(n)."""
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * self._capacity
        self._size = 0
        for head in old_buckets:
            node = head
            while node is not None:
                self.put(node.key, node.value)
                node = node.next

    # ── iteration ─────────────────────────────────────────────────

    def keys(self) -> List[Any]:
        return [k for k, _ in self.items()]

    def values(self) -> List[Any]:
        return [v for _, v in self.items()]

    def items(self) -> List[Tuple[Any, Any]]:
        result = []
        for head in self._buckets:
            node = head
            while node is not None:
                result.append((node.key, node.value))
                node = node.next
        return result

    # ── dunder methods ────────────────────────────────────────────

    def __contains__(self, key): return self.contains(key)
    def __setitem__(self, key, value): self.put(key, value)
    def __getitem__(self, key):
        s = object()
        v = self.get(key, s)
        if v is s: raise KeyError(key)
        return v
    def __delitem__(self, key):
        if not self.remove(key): raise KeyError(key)
    def __len__(self): return self._size
    def __iter__(self): return iter(self.keys())
    def __repr__(self):
        return "HashMap({" + ", ".join(f"{k!r}: {v!r}" for k, v in self.items()) + "})"

    # ── diagnostics ───────────────────────────────────────────────

    @property
    def capacity(self) -> int: return self._capacity

    @property
    def load_factor(self) -> float:
        return self._size / self._capacity if self._capacity else 0.0

    def bucket_lengths(self) -> List[int]:
        lengths = []
        for head in self._buckets:
            c, n = 0, head
            while n: c += 1; n = n.next
            lengths.append(c)
        return lengths


# ═══════════════════════════════════════════════════════════════════
# CONCURRENT HASHMAP — striped-lock variant
# ═══════════════════════════════════════════════════════════════════

class ConcurrentHashMap:
    """
    Thread-safe hash map using segment-level striped locks.

    N segments, each an independent HashMap guarded by its own RLock.
    segment_index = hash(key) % num_segments.

    Operations on keys in different segments proceed in parallel.
    Each segment resizes independently.
    """

    def __init__(self, num_segments: int = 16, segment_capacity: int = 16,
                 load_factor_upper: float = 0.75):
        self._num_segments = max(num_segments, 1)
        self._segments = [
            HashMap(capacity=segment_capacity, load_factor_upper=load_factor_upper)
            for _ in range(self._num_segments)
        ]
        self._locks = [RLock() for _ in range(self._num_segments)]

    def _seg(self, key: Any) -> tuple:
        idx = abs(hash(key)) % self._num_segments
        return self._segments[idx], self._locks[idx]

    def put(self, key, value):
        seg, lock = self._seg(key)
        with lock: seg.put(key, value)

    def get(self, key, default=None):
        seg, lock = self._seg(key)
        with lock: return seg.get(key, default)

    def remove(self, key) -> bool:
        seg, lock = self._seg(key)
        with lock: return seg.remove(key)

    def contains(self, key) -> bool:
        seg, lock = self._seg(key)
        with lock: return seg.contains(key)

    def size(self) -> int:
        total = 0
        for seg, lock in zip(self._segments, self._locks):
            with lock: total += len(seg)
        return total

    def items(self):
        result = []
        for seg, lock in zip(self._segments, self._locks):
            with lock: result.extend(seg.items())
        return result

    def __contains__(self, key): return self.contains(key)
    def __setitem__(self, key, value): self.put(key, value)
    def __getitem__(self, key):
        seg, lock = self._seg(key)
        with lock: return seg[key]
    def __delitem__(self, key):
        seg, lock = self._seg(key)
        with lock: del seg[key]
    def __len__(self): return self.size()


# ═══════════════════════════════════════════════════════════════════
# EXAMPLE USAGE
# ═══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Basic HashMap
    hm = HashMap(capacity=4)
    hm.put("name", "Alice")
    hm.put("age", 30)
    print(f"get('name') = {hm.get('name')}")  # Alice
    print(f"capacity={hm.capacity}, LF={hm.load_factor:.2f}")

    # Trigger resize
    for i in range(20):
        hm.put(i, i * 10)
    print(f"After 20 inserts: capacity={hm.capacity}, LF={hm.load_factor:.3f}")
    print(f"Bucket lengths: {hm.bucket_lengths()}")

    # ConcurrentHashMap — multi-threaded
    import threading
    chm = ConcurrentHashMap(num_segments=4)
    def worker(tid):
        for i in range(100):
            chm.put(f"t{tid}_k{i}", tid * 1000 + i)
    threads = [threading.Thread(target=worker, args=(t,)) for t in range(4)]
    for t in threads: t.start()
    for t in threads: t.join()
    print(f"ConcurrentHashMap size after 4 threads x 100 = {chm.size()}")
```

### Complexity Analysis

| Operation | Time (expected) | Time (worst) | Space |
|-----------|-----------------|--------------|-------|
| put       | O(1) amortised  | O(n) resize  | O(1)  |
| get       | O(1)            | O(n) chain   | O(1)  |
| remove    | O(1)            | O(n) chain   | O(1)  |
| resize    | O(n)            | O(n)         | O(n)  |
| contains  | O(1)            | O(n) chain   | O(1)  |

Load factor α = n / capacity. Average chain length = α. When α ≤ 0.75, nearly every lookup touches ≤ 1 node.

### Key Design Decisions

1. **Separate Chaining** — simpler than open addressing, handles high load gracefully (chains grow, but never need tombstones/probing).
2. **Prepend on insert** — O(1) insertion at chain head; order doesn't matter for a map.
3. **Automatic grow + shrink** — grow at 0.75, shrink at 0.25. Prevents both long chains and wasted memory.
4. **Rehash copies all entries** — on resize, every entry gets a new `hash(key) % new_capacity` index. O(n) but amortised O(1).
5. **Striped locks for concurrency** — N segments with independent locks. Near-linear throughput scaling up to N concurrent writers. Avoids single-lock bottleneck.
6. **Each segment resizes independently** — no global lock for resize; only the affected segment is locked.
7. **Pluggable hash function** — constructor accepts `hash_fn` for testing or custom hashing.

### Why Not Open Addressing?
- Open addressing (linear probing, Robin Hood) has better cache locality.
- But deletion requires tombstones, clustering degrades under high load, and resizing is more complex.
- For an interview, separate chaining is cleaner to implement and explain.

### Edge Cases Handled
- Empty map → get returns default, remove returns False
- Update existing key → value replaced, size unchanged
- Various key types → anything hashable (int, str, tuple, float)
- Very small capacity (1 or 2) → immediate resize on first inserts
- Shrink never goes below initial capacity

