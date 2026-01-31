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

## 7. Employee Access Management System (RBAC)

**Problem:** Design an Employee Access Management system with the following functionalities:
- `grant(employee_id, resource, permission)`: Grant permission on a resource to an employee
- `revoke(employee_id, resource, permission)`: Revoke permission from an employee
- `get(employee_id, resource)`: Get all permissions an employee has on a resource
- `check(employee_id, resource, permission)`: Check if employee has specific permission

### Requirements
- Support multiple resources (e.g., "database", "api", "admin_panel")
- Support multiple permissions (e.g., "read", "write", "delete", "admin")
- Support role-based access (optional extension)
- Handle edge cases: non-existent employees, invalid permissions
- Thread-safe operations

### Follow-ups
1. Add role-based access (roles like "admin", "developer", "viewer")
2. Add hierarchical resources (e.g., `/projects/project1/files`)
3. Add permission inheritance (admin includes read, write, delete)
4. Add time-based access (permissions expire after certain time)
5. Add audit logging for all access changes

### Approach
1. Use composition: separate Employee, Resource, Permission entities
2. Use Set for O(1) permission lookup
3. Use nested dictionaries: `employee_id -> resource -> Set[permissions]`
4. Consider permission hierarchy for inheritance

### Test Case Walkthrough
```
grant("emp1", "database", "read")
grant("emp1", "database", "write")
grant("emp1", "api", "read")

get("emp1", "database") → {"read", "write"}
check("emp1", "database", "read") → True
check("emp1", "database", "delete") → False

revoke("emp1", "database", "write")
get("emp1", "database") → {"read"}
```

```python
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Set, List, Optional
from enum import Enum, auto
from threading import RLock
from collections import defaultdict


class Permission(Enum):
    """Standard permission types."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"
    EXECUTE = "execute"
    
    @classmethod
    def from_string(cls, value: str) -> 'Permission':
        """Convert string to Permission enum."""
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(f"Invalid permission: {value}")


# Permission hierarchy: higher permissions include lower ones
PERMISSION_HIERARCHY = {
    Permission.ADMIN: {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.EXECUTE},
    Permission.WRITE: {Permission.READ},
    Permission.DELETE: {Permission.READ},
}


@dataclass
class AccessGrant:
    """Represents a single access grant with metadata."""
    permission: Permission
    granted_at: datetime = field(default_factory=datetime.now)
    granted_by: Optional[str] = None
    expires_at: Optional[datetime] = None
    
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return datetime.now() > self.expires_at


@dataclass
class AuditLogEntry:
    """Audit log for access changes."""
    timestamp: datetime
    action: str  # "grant" or "revoke"
    employee_id: str
    resource: str
    permission: Permission
    performed_by: Optional[str] = None


class AccessDeniedException(Exception):
    """Raised when access check fails."""
    pass


class EmployeeNotFoundException(Exception):
    """Raised when employee doesn't exist."""
    pass


class EmployeeAccessManager:
    """
    Employee Access Management System (RBAC).
    
    Features:
    - Grant/revoke permissions per employee per resource
    - Check permissions with O(1) lookup
    - Permission hierarchy support
    - Audit logging
    - Thread-safe operations
    
    Time Complexity:
    - grant: O(1)
    - revoke: O(1)
    - get: O(P) where P = permissions for that resource
    - check: O(H) where H = hierarchy depth (typically constant)
    """
    
    def __init__(self, enable_hierarchy: bool = True, enable_audit: bool = True):
        # employee_id -> resource -> Set[Permission]
        self._access_map: Dict[str, Dict[str, Set[Permission]]] = defaultdict(
            lambda: defaultdict(set)
        )
        
        # For detailed tracking with metadata
        # employee_id -> resource -> permission -> AccessGrant
        self._grants: Dict[str, Dict[str, Dict[Permission, AccessGrant]]] = defaultdict(
            lambda: defaultdict(dict)
        )
        
        self._enable_hierarchy = enable_hierarchy
        self._enable_audit = enable_audit
        self._audit_log: List[AuditLogEntry] = []
        self._lock = RLock()
    
    def _log_audit(
        self, 
        action: str, 
        employee_id: str, 
        resource: str, 
        permission: Permission,
        performed_by: Optional[str] = None
    ) -> None:
        """Add entry to audit log."""
        if self._enable_audit:
            entry = AuditLogEntry(
                timestamp=datetime.now(),
                action=action,
                employee_id=employee_id,
                resource=resource,
                permission=permission,
                performed_by=performed_by
            )
            self._audit_log.append(entry)
    
    def grant(
        self, 
        employee_id: str, 
        resource: str, 
        permission: str | Permission,
        granted_by: Optional[str] = None,
        expires_in: Optional[timedelta] = None
    ) -> bool:
        """
        Grant permission on a resource to an employee.
        
        Args:
            employee_id: The employee identifier
            resource: The resource name (e.g., "database", "api")
            permission: The permission to grant
            granted_by: Who is granting this permission
            expires_in: Optional expiration duration
        
        Returns:
            True if newly granted, False if already existed
        """
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        
        with self._lock:
            # Check if already granted
            if permission in self._access_map[employee_id][resource]:
                return False
            
            # Add to quick lookup map
            self._access_map[employee_id][resource].add(permission)
            
            # Create detailed grant record
            expires_at = None
            if expires_in:
                expires_at = datetime.now() + expires_in
            
            grant = AccessGrant(
                permission=permission,
                granted_by=granted_by,
                expires_at=expires_at
            )
            self._grants[employee_id][resource][permission] = grant
            
            # Audit log
            self._log_audit("grant", employee_id, resource, permission, granted_by)
            
            return True
    
    def revoke(
        self, 
        employee_id: str, 
        resource: str, 
        permission: str | Permission,
        revoked_by: Optional[str] = None
    ) -> bool:
        """
        Revoke permission from an employee.
        
        Returns:
            True if revoked, False if didn't exist
        """
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        
        with self._lock:
            if permission not in self._access_map[employee_id][resource]:
                return False
            
            # Remove from quick lookup
            self._access_map[employee_id][resource].discard(permission)
            
            # Remove detailed grant
            self._grants[employee_id][resource].pop(permission, None)
            
            # Cleanup empty entries
            if not self._access_map[employee_id][resource]:
                del self._access_map[employee_id][resource]
            if not self._access_map[employee_id]:
                del self._access_map[employee_id]
            
            # Audit log
            self._log_audit("revoke", employee_id, resource, permission, revoked_by)
            
            return True
    
    def get(self, employee_id: str, resource: str) -> Set[str]:
        """
        Get all permissions an employee has on a resource.
        
        Returns:
            Set of permission names (as strings)
        """
        with self._lock:
            # Clean up expired grants first
            self._cleanup_expired(employee_id, resource)
            
            permissions = self._access_map[employee_id][resource]
            return {p.value for p in permissions}
    
    def get_all_access(self, employee_id: str) -> Dict[str, Set[str]]:
        """
        Get all access for an employee across all resources.
        
        Returns:
            Dict of resource -> Set of permission names
        """
        with self._lock:
            result = {}
            for resource in list(self._access_map[employee_id].keys()):
                self._cleanup_expired(employee_id, resource)
                perms = self._access_map[employee_id][resource]
                if perms:
                    result[resource] = {p.value for p in perms}
            return result
    
    def check(
        self, 
        employee_id: str, 
        resource: str, 
        permission: str | Permission
    ) -> bool:
        """
        Check if employee has specific permission on resource.
        Considers permission hierarchy if enabled.
        
        Time: O(1) without hierarchy, O(H) with hierarchy
        """
        if isinstance(permission, str):
            permission = Permission.from_string(permission)
        
        with self._lock:
            self._cleanup_expired(employee_id, resource)
            
            employee_perms = self._access_map[employee_id][resource]
            
            # Direct permission check
            if permission in employee_perms:
                return True
            
            # Check hierarchy (e.g., ADMIN includes READ)
            if self._enable_hierarchy:
                for held_perm in employee_perms:
                    if held_perm in PERMISSION_HIERARCHY:
                        if permission in PERMISSION_HIERARCHY[held_perm]:
                            return True
            
            return False
    
    def require(
        self, 
        employee_id: str, 
        resource: str, 
        permission: str | Permission
    ) -> None:
        """
        Require permission or raise AccessDeniedException.
        Useful for guard clauses.
        """
        if not self.check(employee_id, resource, permission):
            raise AccessDeniedException(
                f"Employee {employee_id} does not have {permission} access to {resource}"
            )
    
    def _cleanup_expired(self, employee_id: str, resource: str) -> None:
        """Remove expired grants."""
        grants = self._grants[employee_id][resource]
        expired = [
            perm for perm, grant in grants.items() 
            if grant.is_expired()
        ]
        for perm in expired:
            self._access_map[employee_id][resource].discard(perm)
            del grants[perm]
    
    def get_audit_log(
        self, 
        employee_id: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditLogEntry]:
        """Get audit log entries, optionally filtered by employee."""
        with self._lock:
            if employee_id:
                entries = [e for e in self._audit_log if e.employee_id == employee_id]
            else:
                entries = self._audit_log
            return entries[-limit:]
    
    def bulk_grant(
        self, 
        employee_id: str, 
        resource: str, 
        permissions: List[str | Permission],
        granted_by: Optional[str] = None
    ) -> int:
        """Grant multiple permissions at once. Returns count of newly granted."""
        count = 0
        for perm in permissions:
            if self.grant(employee_id, resource, perm, granted_by):
                count += 1
        return count
    
    def revoke_all(self, employee_id: str, resource: Optional[str] = None) -> int:
        """
        Revoke all permissions for an employee.
        If resource specified, only revoke for that resource.
        Returns count of revoked permissions.
        """
        with self._lock:
            count = 0
            if resource:
                perms = list(self._access_map[employee_id][resource])
                for perm in perms:
                    if self.revoke(employee_id, resource, perm):
                        count += 1
            else:
                resources = list(self._access_map[employee_id].keys())
                for res in resources:
                    perms = list(self._access_map[employee_id][res])
                    for perm in perms:
                        if self.revoke(employee_id, res, perm):
                            count += 1
            return count


# ============================================================
# Role-Based Extension
# ============================================================

class Role(Enum):
    """Predefined roles with permission sets."""
    ADMIN = "admin"
    DEVELOPER = "developer"
    VIEWER = "viewer"
    MANAGER = "manager"


# Role to permissions mapping
ROLE_PERMISSIONS = {
    Role.ADMIN: {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.ADMIN},
    Role.DEVELOPER: {Permission.READ, Permission.WRITE, Permission.EXECUTE},
    Role.VIEWER: {Permission.READ},
    Role.MANAGER: {Permission.READ, Permission.WRITE},
}


class RoleBasedAccessManager(EmployeeAccessManager):
    """
    Extended access manager with role support.
    Roles are templates that grant multiple permissions at once.
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # employee_id -> resource -> Set[Role]
        self._roles: Dict[str, Dict[str, Set[Role]]] = defaultdict(
            lambda: defaultdict(set)
        )
    
    def assign_role(
        self, 
        employee_id: str, 
        resource: str, 
        role: str | Role,
        assigned_by: Optional[str] = None
    ) -> bool:
        """Assign a role to an employee for a resource."""
        if isinstance(role, str):
            role = Role(role.lower())
        
        with self._lock:
            if role in self._roles[employee_id][resource]:
                return False
            
            self._roles[employee_id][resource].add(role)
            
            # Grant all permissions from the role
            for perm in ROLE_PERMISSIONS[role]:
                self.grant(employee_id, resource, perm, assigned_by)
            
            return True
    
    def remove_role(
        self, 
        employee_id: str, 
        resource: str, 
        role: str | Role
    ) -> bool:
        """Remove a role from an employee."""
        if isinstance(role, str):
            role = Role(role.lower())
        
        with self._lock:
            if role not in self._roles[employee_id][resource]:
                return False
            
            self._roles[employee_id][resource].discard(role)
            
            # Only revoke permissions not covered by other roles
            remaining_perms = set()
            for r in self._roles[employee_id][resource]:
                remaining_perms.update(ROLE_PERMISSIONS[r])
            
            for perm in ROLE_PERMISSIONS[role]:
                if perm not in remaining_perms:
                    self.revoke(employee_id, resource, perm)
            
            return True
    
    def get_roles(self, employee_id: str, resource: str) -> Set[str]:
        """Get all roles for an employee on a resource."""
        with self._lock:
            return {r.value for r in self._roles[employee_id][resource]}


# ============================================================
# Example Usage
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("Employee Access Management System Demo")
    print("=" * 60)
    
    # Create manager
    manager = EmployeeAccessManager(enable_hierarchy=True)
    
    # Grant permissions
    print("\n1. Granting permissions:")
    manager.grant("emp001", "database", "read", granted_by="admin")
    manager.grant("emp001", "database", "write", granted_by="admin")
    manager.grant("emp001", "api", "read")
    manager.grant("emp002", "database", "admin")  # Admin includes all
    
    print(f"   emp001 on database: {manager.get('emp001', 'database')}")
    print(f"   emp001 on api: {manager.get('emp001', 'api')}")
    print(f"   emp002 on database: {manager.get('emp002', 'database')}")
    
    # Check permissions
    print("\n2. Checking permissions:")
    print(f"   emp001 has READ on database? {manager.check('emp001', 'database', 'read')}")
    print(f"   emp001 has DELETE on database? {manager.check('emp001', 'database', 'delete')}")
    print(f"   emp002 has DELETE on database? {manager.check('emp002', 'database', 'delete')}")
    print("   (emp002 has ADMIN which includes DELETE via hierarchy)")
    
    # Revoke permission
    print("\n3. Revoking permissions:")
    manager.revoke("emp001", "database", "write")
    print(f"   emp001 on database after revoke: {manager.get('emp001', 'database')}")
    
    # Get all access
    print("\n4. All access for emp001:")
    print(f"   {manager.get_all_access('emp001')}")
    
    # Audit log
    print("\n5. Audit log:")
    for entry in manager.get_audit_log(limit=5):
        print(f"   [{entry.timestamp.strftime('%H:%M:%S')}] {entry.action}: "
              f"{entry.employee_id} - {entry.resource}/{entry.permission.value}")
    
    # Role-based access demo
    print("\n" + "=" * 60)
    print("Role-Based Access Demo")
    print("=" * 60)
    
    rbac = RoleBasedAccessManager()
    
    # Assign roles
    rbac.assign_role("emp003", "project_x", "developer")
    rbac.assign_role("emp004", "project_x", "admin")
    
    print(f"\nemp003 roles: {rbac.get_roles('emp003', 'project_x')}")
    print(f"emp003 permissions: {rbac.get('emp003', 'project_x')}")
    print(f"\nemp004 roles: {rbac.get_roles('emp004', 'project_x')}")
    print(f"emp004 permissions: {rbac.get('emp004', 'project_x')}")
    
    # Check with require (guard clause)
    print("\n6. Using require() as guard clause:")
    try:
        rbac.require("emp003", "project_x", "read")
        print("   emp003 can read project_x ✓")
    except AccessDeniedException as e:
        print(f"   Access denied: {e}")
    
    try:
        rbac.require("emp003", "project_x", "admin")
        print("   emp003 has admin on project_x ✓")
    except AccessDeniedException as e:
        print(f"   Access denied: {e}")
```

### Complexity Analysis

| Operation | Time Complexity | Space Complexity |
|-----------|-----------------|------------------|
| grant | O(1) | O(1) |
| revoke | O(1) | O(1) |
| get | O(P) where P = permissions | O(P) |
| check (no hierarchy) | O(1) | O(1) |
| check (with hierarchy) | O(H) where H = held permissions | O(1) |
| get_all_access | O(R × P) | O(R × P) |

### Key Design Decisions

1. **Composition over Inheritance**: Separate Permission, AccessGrant, Role classes
2. **Permission Hierarchy**: ADMIN includes READ, WRITE, DELETE
3. **Thread Safety**: RLock for all operations
4. **Audit Trail**: Every grant/revoke is logged
5. **Expiration Support**: Permissions can have TTL
6. **Role Templates**: Roles are pre-defined permission bundles

### Edge Cases Handled
- Granting already-granted permission → returns False
- Revoking non-existent permission → returns False
- Checking non-existent employee → returns False (not exception)
- Expired permissions → automatically cleaned up on access

