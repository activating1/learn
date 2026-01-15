"""Excel Spreadsheet with Dependency Graph and Topological Sorting.

Design Principles:
- Single Responsibility: Each class has one clear purpose
- Dependency Inversion: High-level modules don't depend on low-level details
- Open/Closed: Easy to extend (add new formula functions, cell types)
- Pydantic: Type-safe data models with validation
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from enum import Enum

from pydantic import BaseModel, Field, field_validator


# =============================================================================
# Domain Models (Pydantic)
# =============================================================================


class CellType(str, Enum):
    """Type of cell content."""

    NUMBER = "number"
    FORMULA = "formula"
    EMPTY = "empty"


class CellAddress(BaseModel):
    """Represents a cell address like A1, B2, AA100."""

    address: str

    @field_validator("address")
    @classmethod
    def validate_address(cls, v: str) -> str:
        """Validate cell address format (e.g., A1, B2, AA100)."""
        if not re.match(r"^[A-Z]+\d+$", v.upper()):
            raise ValueError(f"Invalid cell address: {v}")
        return v.upper()

    @property
    def column(self) -> str:
        """Extract column letters from address."""
        return re.match(r"^([A-Z]+)", self.address).group(1)

    @property
    def row(self) -> int:
        """Extract row number from address."""
        return int(re.search(r"(\d+)$", self.address).group(1))

    def __hash__(self) -> int:
        """Hash based on address string."""
        return hash(self.address)

    def __eq__(self, other: object) -> bool:
        """Compare addresses for equality."""
        if isinstance(other, CellAddress):
            return self.address == other.address
        return False

    def __str__(self) -> str:
        """Return address string."""
        return self.address


class CellValue(BaseModel):
    """Represents the value stored in a cell."""

    raw: str | int | float | None = None
    cell_type: CellType = CellType.EMPTY

    @classmethod
    def from_input(cls, value: str | int | float | None) -> CellValue:
        """Factory method to create CellValue from user input."""
        if value is None:
            return cls(raw=None, cell_type=CellType.EMPTY)
        if isinstance(value, int | float):
            return cls(raw=value, cell_type=CellType.NUMBER)
        if isinstance(value, str):
            if value.startswith("="):
                return cls(raw=value, cell_type=CellType.FORMULA)
            return cls(raw=float(value), cell_type=CellType.NUMBER)
        raise ValueError(f"Unsupported value type: {type(value)}")


class Cell(BaseModel):
    """Represents a single cell in the spreadsheet."""

    address: CellAddress
    value: CellValue = Field(default_factory=lambda: CellValue())
    computed: float = 0.0

    class Config:
        """Pydantic configuration."""

        arbitrary_types_allowed = True

    @property
    def is_formula(self) -> bool:
        """Check if cell contains a formula."""
        return self.value.cell_type == CellType.FORMULA

    @property
    def formula(self) -> str | None:
        """Get formula expression (without leading '=')."""
        if self.is_formula and isinstance(self.value.raw, str):
            return self.value.raw[1:]  # Strip leading '='
        return None


# =============================================================================
# Formula Parser (Single Responsibility)
# =============================================================================


class FormulaParser(ABC):
    """Abstract base for parsing formulas."""

    @abstractmethod
    def parse_references(self, formula: str) -> set[str]:
        """Extract cell references from a formula."""

    @abstractmethod
    def evaluate(self, formula: str, cell_values: dict[str, float]) -> float:
        """Evaluate a formula given cell values."""


class SimpleFormulaParser(FormulaParser):
    """Simple formula parser supporting basic arithmetic and cell references."""

    CELL_PATTERN = re.compile(r"[A-Z]+\d+")

    def parse_references(self, formula: str) -> set[str]:
        """Extract cell references (A1, B2, etc.) from formula."""
        return set(self.CELL_PATTERN.findall(formula.upper()))

    def evaluate(self, formula: str, cell_values: dict[str, float]) -> float:
        """Evaluate formula by substituting cell values."""
        expr = formula
        # Replace longer refs first to avoid partial matches (AA1 vs A1)
        for ref in sorted(self.parse_references(formula), key=len, reverse=True):
            expr = expr.replace(ref, str(cell_values.get(ref, 0.0)))
        try:
            return float(eval(expr))  # noqa: S307
        except Exception as e:
            raise ValueError(f"Failed to evaluate formula '{formula}': {e}") from e


# =============================================================================
# Dependency Graph (Single Responsibility)
# =============================================================================


class DependencyGraph:
    """Manages cell dependencies and provides topological ordering."""

    def __init__(self) -> None:
        """Initialize empty dependency graph."""
        # cell_address -> set of cells that depend on it
        self._dependents: dict[str, set[str]] = defaultdict(set)
        # cell_address -> set of cells it references
        self._dependencies: dict[str, set[str]] = defaultdict(set)

    def update_dependencies(self, cell: str, new_deps: set[str]) -> None:
        """Update the dependencies for a cell."""
        # Remove old dependency links
        for old_dep in self._dependencies[cell]:
            self._dependents[old_dep].discard(cell)

        # Set new dependencies
        self._dependencies[cell] = new_deps

        # Add new dependency links
        for dep in new_deps:
            self._dependents[dep].add(cell)

    def get_dependents(self, cell: str) -> set[str]:
        """Get cells that depend on the given cell."""
        return self._dependents.get(cell, set())

    def get_dependencies(self, cell: str) -> set[str]:
        """Get cells that the given cell depends on."""
        return self._dependencies.get(cell, set())

    def get_affected_cells(self, start: str) -> set[str]:
        """Get all cells affected by a change (BFS traversal)."""
        affected = set()
        queue = deque([start])

        while queue:
            cell = queue.popleft()
            if cell not in affected:
                affected.add(cell)
                queue.extend(self._dependents[cell])

        return affected

    def topological_sort(self, cells: set[str]) -> list[str]:
        """Return cells in topological order using Kahn's algorithm."""
        in_degree: dict[str, int] = defaultdict(int)

        for cell in cells:
            for dep in self._dependencies[cell]:
                if dep in cells:
                    in_degree[cell] += 1

        queue = deque(c for c in cells if in_degree[c] == 0)
        result = []

        while queue:
            cell = queue.popleft()
            result.append(cell)
            for dependent in self._dependents[cell]:
                if dependent in cells:
                    in_degree[dependent] -= 1
                    if in_degree[dependent] == 0:
                        queue.append(dependent)

        if len(result) != len(cells):
            raise ValueError("Circular dependency detected!")

        return result

    def clear_cell(self, cell: str) -> None:
        """Remove all dependency information for a cell."""
        for dep in self._dependencies[cell]:
            self._dependents[dep].discard(cell)
        self._dependencies[cell].clear()


# =============================================================================
# Excel Spreadsheet (Facade / Coordinator)
# =============================================================================


class Excel:
    """Excel spreadsheet with dependency tracking and eager evaluation.

    When a cell changes, all dependents are immediately recomputed
    in topological order to ensure correctness.
    """

    def __init__(self, parser: FormulaParser | None = None) -> None:
        """Initialize Excel with optional custom formula parser."""
        self._cells: dict[str, Cell] = {}
        self._graph = DependencyGraph()
        self._parser = parser or SimpleFormulaParser()

    def set(self, address: str, value: str | int | float | None) -> None:
        """Set a cell's value (number or formula like '=A1+B2')."""
        cell_addr = CellAddress(address=address)
        cell_value = CellValue.from_input(value)

        # Get or create cell
        cell = self._get_or_create_cell(cell_addr)
        cell.value = cell_value

        # Update dependencies
        if cell.is_formula:
            refs = self._parser.parse_references(cell.formula)
            self._graph.update_dependencies(str(cell_addr), refs)
        else:
            self._graph.update_dependencies(str(cell_addr), set())

        # Recompute affected cells
        self._recompute(str(cell_addr))

    def get(self, address: str) -> float:
        """Get the computed value of a cell."""
        cell_addr = CellAddress(address=address)
        cell = self._cells.get(str(cell_addr))
        return cell.computed if cell else 0.0

    def delete(self, address: str) -> None:
        """Delete a cell and update dependents."""
        cell_addr = CellAddress(address=address)
        addr_str = str(cell_addr)

        if addr_str in self._cells:
            self._graph.clear_cell(addr_str)
            del self._cells[addr_str]
            # Recompute cells that depended on this
            affected = self._graph.get_affected_cells(addr_str)
            affected.discard(addr_str)
            if affected:
                order = self._graph.topological_sort(affected)
                for cell_name in order:
                    self._evaluate_cell(cell_name)

    def _get_or_create_cell(self, address: CellAddress) -> Cell:
        """Get existing cell or create new one."""
        addr_str = str(address)
        if addr_str not in self._cells:
            self._cells[addr_str] = Cell(address=address)
        return self._cells[addr_str]

    def _recompute(self, start: str) -> None:
        """Recompute a cell and all its dependents in topological order."""
        affected = self._graph.get_affected_cells(start)
        order = self._graph.topological_sort(affected)

        for cell_name in order:
            self._evaluate_cell(cell_name)

    def _evaluate_cell(self, address: str) -> None:
        """Evaluate a single cell's value."""
        cell = self._cells.get(address)
        if not cell:
            return

        if cell.value.cell_type == CellType.EMPTY:
            cell.computed = 0.0
        elif cell.value.cell_type == CellType.NUMBER:
            cell.computed = float(cell.value.raw)
        elif cell.value.cell_type == CellType.FORMULA:
            cell_values = {name: c.computed for name, c in self._cells.items()}
            cell.computed = self._parser.evaluate(cell.formula, cell_values)

    def get_cell(self, address: str) -> Cell | None:
        """Get the full Cell object for inspection."""
        cell_addr = CellAddress(address=address)
        return self._cells.get(str(cell_addr))

    def print(self) -> None:
        """Print all cells with formulas and computed values."""
        print("-" * 40)
        for addr in sorted(self._cells.keys()):
            cell = self._cells[addr]
            raw = cell.value.raw
            print(f"{addr}: {raw} → {cell.computed}")
        print("-" * 40)


# =============================================================================
# Demo
# =============================================================================


if __name__ == "__main__":
    excel = Excel()

    print("=== Basic Operations ===")
    excel.set("A1", 5)
    excel.set("A2", 10)
    excel.set("A3", "=A1+A2")  # 15
    excel.print()
    print(f"A3 = {excel.get('A3')}")

    print("\n=== Update Propagation ===")
    excel.set("A1", 20)  # A3 auto-updates to 30
    excel.print()

    print("\n=== Chain Dependencies ===")
    excel.set("B1", "=A3*2")  # 60
    excel.set("B2", "=B1+A1")  # 80
    excel.print()

    print("\n=== Cascade Updates ===")
    excel.set("A2", 5)  # A3=25, B1=50, B2=70
    excel.print()

    print("\n=== Complex Formulas ===")
    excel.set("C1", "=A1+A2*2")  # 30
    excel.set("C2", "=(A1+A2)*2")  # 50
    excel.print()

    print("\n=== Cell Inspection ===")
    cell = excel.get_cell("A3")
    print(f"Cell A3: address={cell.address}, formula={cell.formula}")
    print(f"         computed={cell.computed}")

    print("\n=== Validation ===")
    try:
        CellAddress(address="invalid")
    except ValueError as e:
        print(f"Caught validation error: {e}")
