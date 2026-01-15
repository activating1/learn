"""
Design a spreadsheet similar to Google Sheets which supports:
1. Setting up a cell: A1 = 1
2. Sum operations: A2 = "1+2"
3. Multiplication: A2 = "2*3"
4. Dependencies: A2 = "B1+B2"

Design Patterns Used:
- Observer Pattern: Cells notify dependents when their value changes
- Dependency Graph + Topological Sort: Correct evaluation order
"""

import re
from collections import deque
from dataclasses import dataclass, field
from typing import Optional, Callable


# ═══════════════════════════════════════════════════════════════════
# CELL CLASS (Subject in Observer Pattern)
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Cell:
    """
    Represents a spreadsheet cell.
    - Can hold a literal value (e.g., 5) or a formula (e.g., "A1+B1")
    - Tracks dependencies (cells this cell references)
    - Tracks dependents/observers (cells that reference this cell)
    """
    name: str
    raw_input: str = ""                           # Original input ("5" or "A1+B1")
    computed_value: Optional[float] = None        # Calculated numeric value
    dependencies: set = field(default_factory=set)  # Cells we depend on
    dependents: set = field(default_factory=set)    # Cells that depend on us (observers)
    
    def add_dependent(self, cell_name: str) -> None:
        """Observer pattern: register a dependent cell."""
        self.dependents.add(cell_name)
    
    def remove_dependent(self, cell_name: str) -> None:
        """Observer pattern: unregister a dependent cell."""
        self.dependents.discard(cell_name)


# ═══════════════════════════════════════════════════════════════════
# SPREADSHEET CLASS
# ═══════════════════════════════════════════════════════════════════

class Spreadsheet:
    """
    A spreadsheet that supports:
    - Literal values: set("A1", "5")
    - Formulas with +, -, *, /: set("A2", "1+2*3")
    - Cell references: set("A3", "A1+A2")
    - Automatic recalculation via observer pattern
    """
    
    # Regex to find cell references like A1, B2, AA10, etc.
    CELL_REF_PATTERN = re.compile(r'\b([A-Z]+[0-9]+)\b')
    
    def __init__(self):
        self.cells: dict[str, Cell] = {}
    
    def _get_or_create_cell(self, name: str) -> Cell:
        """Get existing cell or create a new one."""
        if name not in self.cells:
            self.cells[name] = Cell(name=name)
        return self.cells[name]
    
    def _parse_dependencies(self, formula: str) -> set[str]:
        """Extract cell references from a formula."""
        return set(self.CELL_REF_PATTERN.findall(formula))
    
    def _detect_cycle(self, start: str, target: str) -> bool:
        """
        DFS to check if setting 'start' to depend on 'target' creates a cycle.
        Returns True if cycle would be created.
        """
        if start == target:
            return True
        
        visited = set()
        stack = [target]
        
        while stack:
            current = stack.pop()
            if current == start:
                return True
            if current in visited:
                continue
            visited.add(current)
            
            if current in self.cells:
                stack.extend(self.cells[current].dependencies)
        
        return False
    
    def _evaluate_formula(self, formula: str) -> float:
        """
        Evaluate a formula by replacing cell references with their values.
        Supports: +, -, *, /, parentheses, and cell references.
        """
        def replace_cell_ref(match):
            cell_name = match.group(1)
            cell = self.cells.get(cell_name)
            if cell is None or cell.computed_value is None:
                return "0"  # Default to 0 for undefined cells
            return str(cell.computed_value)
        
        # Replace all cell references with their values
        expression = self.CELL_REF_PATTERN.sub(replace_cell_ref, formula)
        
        # Safely evaluate the mathematical expression
        try:
            # Only allow safe characters
            if not re.match(r'^[\d\s\+\-\*\/\.\(\)]+$', expression):
                raise ValueError(f"Invalid expression: {expression}")
            return float(eval(expression))
        except Exception as e:
            raise ValueError(f"Cannot evaluate '{formula}': {e}")
    
    def _recalculate_cell(self, cell: Cell) -> None:
        """Recalculate a single cell's value."""
        if not cell.raw_input:
            cell.computed_value = None
            return
        
        # Check if it's a pure number
        try:
            cell.computed_value = float(cell.raw_input)
        except ValueError:
            # It's a formula
            cell.computed_value = self._evaluate_formula(cell.raw_input)
    
    def _topological_sort(self, start_cells: list[str]) -> list[str]:
        """
        Topological sort starting from given cells and including all dependents.
        Returns cells in order they should be recalculated.
        """
        # Find all cells that need recalculation (BFS through dependents)
        to_recalculate = set(start_cells)
        queue = deque(start_cells)
        
        while queue:
            current = queue.popleft()
            if current in self.cells:
                for dep in self.cells[current].dependents:
                    if dep not in to_recalculate:
                        to_recalculate.add(dep)
                        queue.append(dep)
        
        # Kahn's algorithm for topological sort
        in_degree = {name: 0 for name in to_recalculate}
        
        for name in to_recalculate:
            if name in self.cells:
                for dep in self.cells[name].dependencies:
                    if dep in to_recalculate:
                        in_degree[name] += 1
        
        # Start with cells that have no dependencies (in this subgraph)
        queue = deque([name for name in to_recalculate if in_degree[name] == 0])
        result = []
        
        while queue:
            current = queue.popleft()
            result.append(current)
            
            if current in self.cells:
                for dependent in self.cells[current].dependents:
                    if dependent in to_recalculate:
                        in_degree[dependent] -= 1
                        if in_degree[dependent] == 0:
                            queue.append(dependent)
        
        return result
    
    def set(self, cell_name: str, value: str) -> None:
        """
        Set a cell's value. Can be a literal or a formula.
        Automatically recalculates this cell and all dependents.
        
        Examples:
            set("A1", "5")          # Literal
            set("A2", "1+2")        # Formula
            set("A3", "A1+A2")      # Formula with cell references
            set("A4", "A1*2+B1")    # Mixed formula
        """
        cell = self._get_or_create_cell(cell_name)
        
        # Parse new dependencies
        new_deps = self._parse_dependencies(value)
        
        # Check for circular dependency
        for dep in new_deps:
            if self._detect_cycle(cell_name, dep):
                raise ValueError(f"Circular dependency detected: {cell_name} -> {dep}")
        
        # Remove old dependencies (unsubscribe from old cells)
        for old_dep in cell.dependencies:
            if old_dep in self.cells:
                self.cells[old_dep].remove_dependent(cell_name)
        
        # Update cell
        cell.raw_input = value
        cell.dependencies = new_deps
        
        # Add new dependencies (subscribe to new cells)
        for dep in new_deps:
            dep_cell = self._get_or_create_cell(dep)
            dep_cell.add_dependent(cell_name)
        
        # Recalculate this cell and all dependents in topological order
        order = self._topological_sort([cell_name])
        for name in order:
            if name in self.cells:
                self._recalculate_cell(self.cells[name])
    
    def get(self, cell_name: str) -> Optional[float]:
        """Get the computed value of a cell."""
        cell = self.cells.get(cell_name)
        return cell.computed_value if cell else None
    
    def get_formula(self, cell_name: str) -> Optional[str]:
        """Get the raw formula/value of a cell."""
        cell = self.cells.get(cell_name)
        return cell.raw_input if cell else None
    
    def delete(self, cell_name: str) -> None:
        """Delete a cell and recalculate dependents."""
        if cell_name not in self.cells:
            return
        
        cell = self.cells[cell_name]
        dependents = list(cell.dependents)
        
        # Remove from dependencies of other cells
        for dep in cell.dependencies:
            if dep in self.cells:
                self.cells[dep].remove_dependent(cell_name)
        
        # Delete the cell
        del self.cells[cell_name]
        
        # Recalculate dependents
        if dependents:
            order = self._topological_sort(dependents)
            for name in order:
                if name in self.cells:
                    self._recalculate_cell(self.cells[name])
    
    def debug_print(self) -> None:
        """Print all cells with their values and dependencies."""
        print("\n┌────────────────────────────────────────────────────────────")
        print("│ SPREADSHEET STATE")
        print("├────────────────────────────────────────────────────────────")
        for name, cell in sorted(self.cells.items()):
            deps = f" (deps: {cell.dependencies})" if cell.dependencies else ""
            observers = f" (observers: {cell.dependents})" if cell.dependents else ""
            print(f"│ {name} = {cell.raw_input} → {cell.computed_value}{deps}{observers}")
        print("└────────────────────────────────────────────────────────────\n")


# ═══════════════════════════════════════════════════════════════════
# TEST SUITE
# ═══════════════════════════════════════════════════════════════════

def run_tests():
    print("=" * 60)
    print("TEST SUITE: Spreadsheet")
    print("=" * 60)
    
    # Test 1: Basic literal values
    print("\nTest 1: Basic Literal Values")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "10")
    assert sheet.get("A1") == 5.0
    assert sheet.get("B1") == 10.0
    print("✓ Literal values work")
    
    # Test 2: Simple formulas
    print("\nTest 2: Simple Formulas (no cell refs)")
    sheet = Spreadsheet()
    sheet.set("A1", "1+2")
    sheet.set("A2", "2*3")
    sheet.set("A3", "10/2")
    sheet.set("A4", "5-3")
    assert sheet.get("A1") == 3.0
    assert sheet.get("A2") == 6.0
    assert sheet.get("A3") == 5.0
    assert sheet.get("A4") == 2.0
    print("✓ Simple formulas work (+, -, *, /)")
    
    # Test 3: Cell references
    print("\nTest 3: Cell References")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "10")
    sheet.set("C1", "A1+B1")
    assert sheet.get("C1") == 15.0
    print("✓ Cell references work")
    
    # Test 4: Chained dependencies
    print("\nTest 4: Chained Dependencies")
    sheet = Spreadsheet()
    sheet.set("A1", "1")
    sheet.set("A2", "A1+1")    # 2
    sheet.set("A3", "A2+1")    # 3
    sheet.set("A4", "A3+1")    # 4
    assert sheet.get("A4") == 4.0
    print("✓ Chained dependencies work")
    
    # Test 5: Observer pattern - automatic recalculation
    print("\nTest 5: Observer Pattern (Auto-recalculation)")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "A1*2")    # 10
    sheet.set("C1", "B1+A1")   # 15
    
    assert sheet.get("C1") == 15.0
    
    # Now change A1 - B1 and C1 should auto-update
    sheet.set("A1", "10")
    assert sheet.get("B1") == 20.0   # 10 * 2
    assert sheet.get("C1") == 30.0   # 20 + 10
    print("✓ Observer pattern works - dependents auto-recalculate")
    
    # Test 6: Complex formula
    print("\nTest 6: Complex Formula")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "3")
    sheet.set("C1", "A1*2+B1*3")  # 5*2 + 3*3 = 19
    assert sheet.get("C1") == 19.0
    print("✓ Complex formulas work")
    
    # Test 7: The example from the problem (modified - original has circular dep)
    print("\nTest 7: Problem Example (Non-Circular Version)")
    # Original problem example E2=A2+B2, A2=D1+E2 is circular!
    # Using a corrected version:
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "6")
    sheet.set("D1", "1")
    sheet.set("B2", "1+A1")     # 1 + 5 = 6
    sheet.set("A2", "D1+B2")    # 1 + 6 = 7
    sheet.set("E2", "A2+B2")    # 7 + 6 = 13
    
    assert sheet.get("B2") == 6.0
    assert sheet.get("A2") == 7.0
    assert sheet.get("E2") == 13.0
    print("✓ Problem-style example works")
    
    # Test 8: Circular dependency detection
    print("\nTest 8: Circular Dependency Detection")
    sheet = Spreadsheet()
    sheet.set("A1", "1")
    sheet.set("B1", "A1+1")
    
    try:
        sheet.set("A1", "B1+1")  # Would create: A1 -> B1 -> A1
        assert False, "Should have raised error"
    except ValueError as e:
        assert "Circular" in str(e)
    print("✓ Circular dependency detected and prevented")
    
    # Test 9: Self-reference detection
    print("\nTest 9: Self-Reference Detection")
    sheet = Spreadsheet()
    try:
        sheet.set("A1", "A1+1")  # Self-reference
        assert False, "Should have raised error"
    except ValueError as e:
        assert "Circular" in str(e)
    print("✓ Self-reference detected and prevented")
    
    # Test 10: Undefined cell reference (defaults to 0)
    print("\nTest 10: Undefined Cell Reference")
    sheet = Spreadsheet()
    sheet.set("A1", "B1+5")  # B1 not defined, should be 0
    assert sheet.get("A1") == 5.0
    print("✓ Undefined cells default to 0")
    
    # Test 11: Updating formula
    print("\nTest 11: Updating Formula")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "10")
    sheet.set("C1", "A1+B1")   # 15
    assert sheet.get("C1") == 15.0
    
    sheet.set("C1", "A1*B1")   # Now 50
    assert sheet.get("C1") == 50.0
    print("✓ Updating formula works")
    
    # Test 12: Delete cell
    print("\nTest 12: Delete Cell")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "A1+10")  # 15
    
    sheet.delete("A1")
    assert sheet.get("A1") is None
    assert sheet.get("B1") == 10.0  # A1 now defaults to 0
    print("✓ Delete cell works and recalculates dependents")
    
    # Test 13: Multiple dependents
    print("\nTest 13: Multiple Dependents (Fan-out)")
    sheet = Spreadsheet()
    sheet.set("A1", "10")
    sheet.set("B1", "A1+1")   # 11
    sheet.set("C1", "A1+2")   # 12
    sheet.set("D1", "A1+3")   # 13
    sheet.set("E1", "A1+4")   # 14
    
    sheet.set("A1", "20")  # Update source
    assert sheet.get("B1") == 21.0
    assert sheet.get("C1") == 22.0
    assert sheet.get("D1") == 23.0
    assert sheet.get("E1") == 24.0
    print("✓ Multiple dependents all update correctly")
    
    # Test 14: Diamond dependency
    print("\nTest 14: Diamond Dependency")
    #       A1
    #      /  \
    #     B1   C1
    #      \  /
    #       D1
    sheet = Spreadsheet()
    sheet.set("A1", "10")
    sheet.set("B1", "A1+1")   # 11
    sheet.set("C1", "A1+2")   # 12
    sheet.set("D1", "B1+C1")  # 23
    
    assert sheet.get("D1") == 23.0
    
    sheet.set("A1", "20")
    assert sheet.get("D1") == 43.0  # (20+1) + (20+2) = 43
    print("✓ Diamond dependency works correctly")
    
    # Test 15: Parentheses in formulas
    print("\nTest 15: Parentheses in Formulas")
    sheet = Spreadsheet()
    sheet.set("A1", "5")
    sheet.set("B1", "(A1+3)*2")  # (5+3)*2 = 16
    assert sheet.get("B1") == 16.0
    print("✓ Parentheses work")
    
    # Test 16: Decimal values
    print("\nTest 16: Decimal Values")
    sheet = Spreadsheet()
    sheet.set("A1", "3.14")
    sheet.set("B1", "2.5")
    sheet.set("C1", "A1*B1")
    assert abs(sheet.get("C1") - 7.85) < 0.001
    print("✓ Decimal values work")
    
    print("\n" + "=" * 60)
    print("🎉 ALL TESTS PASSED!")
    print("=" * 60)


def demo():
    """Interactive demo showing the spreadsheet in action."""
    print("\n" + "═" * 60)
    print("DEMO: Spreadsheet in Action")
    print("═" * 60)
    
    sheet = Spreadsheet()
    
    print("\n1. Setting literal values:")
    sheet.set("A1", "5")
    sheet.set("B1", "6")
    print(f"   A1 = 5  → get(A1) = {sheet.get('A1')}")
    print(f"   B1 = 6  → get(B1) = {sheet.get('B1')}")
    
    print("\n2. Setting formulas with cell references:")
    sheet.set("C1", "A1+B1")
    sheet.set("D1", "A1*B1")
    print(f"   C1 = A1+B1  → get(C1) = {sheet.get('C1')}")
    print(f"   D1 = A1*B1  → get(D1) = {sheet.get('D1')}")
    
    print("\n3. Chained dependency:")
    sheet.set("E1", "C1+D1")
    print(f"   E1 = C1+D1  → get(E1) = {sheet.get('E1')}")
    
    sheet.debug_print()
    
    print("4. Observer pattern - changing A1 to 10:")
    sheet.set("A1", "10")
    print(f"   A1 = 10")
    print(f"   → B1 stays at {sheet.get('B1')} (no dependency)")
    print(f"   → C1 auto-updated to {sheet.get('C1')} (10+6)")
    print(f"   → D1 auto-updated to {sheet.get('D1')} (10*6)")
    print(f"   → E1 auto-updated to {sheet.get('E1')} (16+60)")
    
    sheet.debug_print()
    
    print("5. Attempting circular dependency (A1 = E1+1):")
    try:
        sheet.set("A1", "E1+1")
    except ValueError as e:
        print(f"   ✗ Caught: {e}")


if __name__ == "__main__":
    run_tests()
    demo()
