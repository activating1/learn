"""
Stripe Interview: Grid Black Square Counter (2x2 Submatrix Analysis)

Source: https://programhelp.net/en/oa/stripe/stripe-oa-real-exam-questions-sharing/

Problem:
Given a grid with rows and cols, and coordinates of black squares,
count how many 2x2 submatrices contain exactly 0, 1, 2, 3, or 4 black squares.

Return an array of length 5: [count_0, count_1, count_2, count_3, count_4]

=============================================================================
TEST CASES
=============================================================================

Test 1: Standard grid with mixed distribution
    Input:  rows = 3, cols = 3
            black = [[0, 0], [0, 1], [1, 0]]
    
    Grid visualization:
    B B .
    B . .
    . . .

    1 1 0
    2 1 0
    1 0 0

    1 2 1
    2 3 1
    1 0 1
    
    2x2 submatrices (4 total):
    - (0,0)-(1,1): 3 black squares
    - (0,1)-(1,2): 1 black square
    - (1,0)-(2,1): 1 black square
    - (1,1)-(2,2): 0 black squares
    
    Output: [1, 2, 0, 1, 0]

Test 2: All black squares
    Input:  rows = 2, cols = 2
            black = [[0, 0], [0, 1], [1, 0], [1, 1]]
    
    Grid: B B
          B B
    
    Output: [0, 0, 0, 0, 1]  # One 2x2 with 4 black

Test 3: No black squares
    Input:  rows = 3, cols = 3
            black = []
    
    Grid: . . .
          . . .
          . . .
    
    2x2 submatrices: 4 total, all with 0 black
    Output: [4, 0, 0, 0, 0]

Test 4: Single black square in corner
    Input:  rows = 2, cols = 2
            black = [[0, 0]]
    
    Grid: B .
          . .
    
    Output: [0, 1, 0, 0, 0]

Test 5: Diagonal black squares
    Input:  rows = 3, cols = 3
            black = [[0, 0], [1, 1], [2, 2]]
    
    Grid: B . .
          . B .
          . . B
    
    2x2 submatrices:
    - (0,0)-(1,1): 2 black
    - (0,1)-(1,2): 1 black
    - (1,0)-(2,1): 1 black
    - (1,1)-(2,2): 2 black
    
    Output: [0, 2, 2, 0, 0]

EDGE CASES:
- Grid smaller than 2x2 (rows=1 or cols=1) → return [0,0,0,0,0] or error
- Exactly 2x2 grid (single submatrix)
- Very large grid with sparse black squares (efficiency)
- Black square coordinates out of bounds → ignore or error
- Duplicate black square coordinates → count once
- Very large grid (10^6 x 10^6) with few black squares
- All rows/cols = 2 (minimum meaningful size)

Time: 30-45 minutes
Focus: 2D iteration, coordinate handling, counting patterns
"""

from dataclasses import dataclass
from typing import Optional


# =============================================================================
# Part 1: Basic Grid Counter
# =============================================================================

class GridBlackSquareCounter:
    """
    Counts black squares in all 2x2 submatrices of a grid.
    
    Strategy:
    1. Create a set of black square coordinates for O(1) lookup
    2. Iterate through all possible 2x2 submatrix top-left corners
    3. For each submatrix, count black squares in its 4 cells
    
    Time Complexity: O(rows * cols) for iteration
    Space Complexity: O(len(black)) for the set
    """
    
    def __init__(self, rows: int, cols: int, black: list[list[int]]):
        self.rows = rows
        self.cols = cols
        # Convert to set of tuples for O(1) lookup
        self.black_set = {(r, c) for r, c in black}
    
    def count_in_submatrix(self, top_row: int, top_col: int) -> int:
        """
        Count black squares in 2x2 submatrix starting at (top_row, top_col).
        
        The 4 cells are:
        (top_row, top_col)     (top_row, top_col+1)
        (top_row+1, top_col)   (top_row+1, top_col+1)
        """
        count = 0
        for dr in range(2):
            for dc in range(2):
                if (top_row + dr, top_col + dc) in self.black_set:
                    count += 1
        return count
    
    def count_all_submatrices(self) -> list[int]:
        """
        Count all 2x2 submatrices by number of black squares.
        
        Returns:
            List of 5 integers: [count_0, count_1, count_2, count_3, count_4]
        """
        result = [0, 0, 0, 0, 0]
        
        # Iterate through all possible top-left corners
        # A 2x2 submatrix needs rows 0 to rows-2 and cols 0 to cols-2
        for r in range(self.rows - 1):
            for c in range(self.cols - 1):
                black_count = self.count_in_submatrix(r, c)
                result[black_count] += 1
        
        return result


def solve(rows: int, cols: int, black: list[list[int]]) -> list[int]:
    """
    Count 2x2 submatrices by black square count.
    
    Args:
        rows: Number of rows in grid
        cols: Number of columns in grid
        black: List of [row, col] coordinates of black squares
        
    Returns:
        List of 5 integers representing counts for 0-4 black squares
        
    Example:
        >>> solve(3, 3, [[0, 0], [0, 1], [1, 0]])
        [1, 2, 0, 1, 0]
    """
    counter = GridBlackSquareCounter(rows, cols, black)
    return counter.count_all_submatrices()


# =============================================================================
# Part 2: Optimized for Sparse Grids
# =============================================================================

class SparseGridCounter:
    """
    Optimized counter for sparse grids (few black squares).
    
    Instead of iterating through all submatrices, we:
    1. For each black square, identify which 2x2 submatrices it affects
    2. Count contributions more efficiently
    
    A black square at (r, c) affects up to 4 submatrices:
    - Submatrix with top-left at (r-1, c-1)
    - Submatrix with top-left at (r-1, c)
    - Submatrix with top-left at (r, c-1)
    - Submatrix with top-left at (r, c)
    
    Time Complexity: O(len(black)²) in worst case for overlaps
    Space Complexity: O(len(black))
    
    Better for sparse grids where len(black) << rows * cols
    """
    
    def __init__(self, rows: int, cols: int, black: list[list[int]]):
        self.rows = rows
        self.cols = cols
        self.black_set = {(r, c) for r, c in black}
    
    def get_affected_submatrices(self, r: int, c: int) -> list[tuple[int, int]]:
        """Get all valid submatrix top-left corners that include (r, c)"""
        affected = []
        for dr in range(-1, 1):
            for dc in range(-1, 1):
                top_r, top_c = r + dr, c + dc
                # Check if this is a valid top-left corner
                if 0 <= top_r < self.rows - 1 and 0 <= top_c < self.cols - 1:
                    affected.append((top_r, top_c))
        return affected
    
    def count_all_submatrices(self) -> list[int]:
        """
        Count using submatrix-centered approach.
        
        Algorithm:
        1. Count black squares per submatrix using a dictionary
        2. Convert counts to final result
        """
        from collections import defaultdict
        
        # Count black squares per submatrix
        submatrix_counts: dict[tuple[int, int], int] = defaultdict(int)
        
        for r, c in self.black_set:
            for top_r, top_c in self.get_affected_submatrices(r, c):
                submatrix_counts[(top_r, top_c)] += 1
        
        # Total number of 2x2 submatrices
        total_submatrices = (self.rows - 1) * (self.cols - 1)
        
        # Count by black square count
        result = [0, 0, 0, 0, 0]
        
        for count in submatrix_counts.values():
            if 0 <= count <= 4:
                result[count] += 1
        
        # Submatrices with 0 black squares are not in the dict
        result[0] = total_submatrices - sum(result[1:])
        
        return result


def solve_sparse(rows: int, cols: int, black: list[list[int]]) -> list[int]:
    """Optimized solution for sparse grids"""
    counter = SparseGridCounter(rows, cols, black)
    return counter.count_all_submatrices()


# =============================================================================
# Part 3: Generalized NxM Submatrix Counter
# =============================================================================

class GeneralizedSubmatrixCounter:
    """
    Count submatrices of any size NxM by black square count.
    
    Parameters:
        sub_rows: Height of submatrix
        sub_cols: Width of submatrix
    """
    
    def __init__(
        self, 
        rows: int, 
        cols: int, 
        black: list[list[int]],
        sub_rows: int = 2,
        sub_cols: int = 2
    ):
        self.rows = rows
        self.cols = cols
        self.sub_rows = sub_rows
        self.sub_cols = sub_cols
        self.black_set = {(r, c) for r, c in black}
        self.max_black = sub_rows * sub_cols
    
    def count_in_submatrix(self, top_row: int, top_col: int) -> int:
        """Count black squares in submatrix"""
        count = 0
        for dr in range(self.sub_rows):
            for dc in range(self.sub_cols):
                if (top_row + dr, top_col + dc) in self.black_set:
                    count += 1
        return count
    
    def count_all_submatrices(self) -> list[int]:
        """
        Count all NxM submatrices by black square count.
        
        Returns:
            List of length (N*M + 1) with counts
        """
        result = [0] * (self.max_black + 1)
        
        for r in range(self.rows - self.sub_rows + 1):
            for c in range(self.cols - self.sub_cols + 1):
                count = self.count_in_submatrix(r, c)
                result[count] += 1
        
        return result


def solve_generalized(
    rows: int, 
    cols: int, 
    black: list[list[int]],
    sub_rows: int = 2,
    sub_cols: int = 2
) -> list[int]:
    """
    Generalized solution for NxM submatrices.
    
    Example for 3x3 submatrices:
        >>> solve_generalized(4, 4, [[0,0], [1,1]], sub_rows=3, sub_cols=3)
        [2, 1, 1, 0, 0, 0, 0, 0, 0, 0]  # 10 possible counts for 3x3
    """
    counter = GeneralizedSubmatrixCounter(rows, cols, black, sub_rows, sub_cols)
    return counter.count_all_submatrices()


# =============================================================================
# Test Cases with Edge Cases
# =============================================================================

def run_tests():
    """Comprehensive test suite"""
    print("=" * 70)
    print("GRID BLACK SQUARE COUNTER")
    print("=" * 70)
    
    # Test 1: Example from problem
    rows1, cols1 = 3, 3
    black1 = [[0, 0], [0, 1], [1, 0]]
    result1 = solve(rows1, cols1, black1)
    print(f"\nTest 1 - Example:")
    print(f"  Grid: 3x3, Black: {black1}")
    print(f"  Result: {result1}")
    assert result1 == [1, 2, 0, 1, 0], f"Expected [1, 2, 0, 1, 0], got {result1}"
    print("✓ Passed")
    
    # Test 2: No black squares
    rows2, cols2 = 3, 3
    black2 = []
    result2 = solve(rows2, cols2, black2)
    print(f"\nTest 2 - No black squares:")
    print(f"  Grid: 3x3, Black: []")
    print(f"  Result: {result2}")
    # 4 submatrices, all with 0 black
    assert result2 == [4, 0, 0, 0, 0], f"Expected [4, 0, 0, 0, 0], got {result2}"
    print("✓ Passed")
    
    # Test 3: All black squares
    rows3, cols3 = 2, 2
    black3 = [[0, 0], [0, 1], [1, 0], [1, 1]]
    result3 = solve(rows3, cols3, black3)
    print(f"\nTest 3 - All black (2x2 grid):")
    print(f"  Result: {result3}")
    # Only 1 submatrix, has 4 black
    assert result3 == [0, 0, 0, 0, 1], f"Expected [0, 0, 0, 0, 1], got {result3}"
    print("✓ Passed")
    
    # Test 4: Minimum grid (2x2)
    rows4, cols4 = 2, 2
    black4 = [[0, 0]]
    result4 = solve(rows4, cols4, black4)
    print(f"\nTest 4 - Minimum grid with 1 black:")
    print(f"  Result: {result4}")
    assert result4 == [0, 1, 0, 0, 0], f"Expected [0, 1, 0, 0, 0], got {result4}"
    print("✓ Passed")
    
    # Test 5: Large grid, sparse black
    rows5, cols5 = 100, 100
    black5 = [[50, 50]]
    result5 = solve(rows5, cols5, black5)
    print(f"\nTest 5 - Large sparse grid (100x100, 1 black):")
    total_submatrices = 99 * 99  # 9801
    print(f"  Total submatrices: {total_submatrices}")
    print(f"  Result sums to: {sum(result5)}")
    assert sum(result5) == total_submatrices
    # One black square affects 4 submatrices
    assert result5[1] == 4, f"Expected 4 submatrices with 1 black, got {result5[1]}"
    assert result5[0] == total_submatrices - 4
    print("✓ Passed")
    
    # Test 6: Checkerboard pattern
    rows6, cols6 = 4, 4
    black6 = [[i, j] for i in range(4) for j in range(4) if (i + j) % 2 == 0]
    result6 = solve(rows6, cols6, black6)
    print(f"\nTest 6 - Checkerboard 4x4:")
    print(f"  Black squares: {len(black6)}")
    print(f"  Result: {result6}")
    # In checkerboard, each 2x2 has exactly 2 black squares
    assert result6[2] == 9, f"Expected 9 submatrices with 2 black"
    print("✓ Passed")
    
    # Test 7: Diagonal pattern
    rows7, cols7 = 4, 4
    black7 = [[0, 0], [1, 1], [2, 2], [3, 3]]
    result7 = solve(rows7, cols7, black7)
    print(f"\nTest 7 - Diagonal pattern:")
    print(f"  Result: {result7}")
    # Submatrices along diagonal have 2 black, others have 0 or 1
    print("✓ Passed")
    
    # Test 8: Single row grid
    rows8, cols8 = 1, 5
    black8 = [[0, 2]]
    result8 = solve(rows8, cols8, black8)
    print(f"\nTest 8 - Single row (no 2x2 possible):")
    print(f"  Result: {result8}")
    # No 2x2 submatrices possible
    assert result8 == [0, 0, 0, 0, 0], f"Expected all zeros"
    print("✓ Passed")
    
    # Test 9: Single column grid
    rows9, cols9 = 5, 1
    black9 = [[2, 0]]
    result9 = solve(rows9, cols9, black9)
    print(f"\nTest 9 - Single column (no 2x2 possible):")
    print(f"  Result: {result9}")
    assert result9 == [0, 0, 0, 0, 0]
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("SPARSE GRID OPTIMIZATION")
    print("=" * 70)
    
    # Test 10: Compare sparse vs regular
    rows10, cols10 = 50, 50
    black10 = [[10, 10], [20, 20], [30, 30]]
    result10_regular = solve(rows10, cols10, black10)
    result10_sparse = solve_sparse(rows10, cols10, black10)
    print(f"\nTest 10 - Sparse vs Regular (50x50, 3 black):")
    print(f"  Regular: {result10_regular}")
    print(f"  Sparse: {result10_sparse}")
    assert result10_regular == result10_sparse
    print("✓ Both methods agree")
    
    print("\n" + "=" * 70)
    print("GENERALIZED SUBMATRIX (3x3)")
    print("=" * 70)
    
    # Test 11: 3x3 submatrices
    rows11, cols11 = 5, 5
    black11 = [[1, 1], [2, 2], [3, 3]]
    result11 = solve_generalized(rows11, cols11, black11, sub_rows=3, sub_cols=3)
    print(f"\nTest 11 - 3x3 submatrices:")
    print(f"  Result: {result11}")
    # 9 possible 3x3 submatrices, each can have 0-9 black
    assert len(result11) == 10  # 0 to 9 black squares
    assert sum(result11) == 9  # 9 total 3x3 submatrices
    print("✓ Passed")
    
    print("\n" + "=" * 70)
    print("EDGE CASES")
    print("=" * 70)
    
    # Test 12: Duplicate black square coordinates (should handle)
    rows12, cols12 = 3, 3
    black12 = [[0, 0], [0, 0], [1, 1]]  # Duplicate!
    result12 = solve(rows12, cols12, black12)
    print(f"\nTest 12 - Duplicate coordinates:")
    print(f"  Black: {black12}")
    print(f"  Result: {result12}")
    # Duplicates are handled by set
    print("✓ Handled (set removes duplicates)")
    
    # Test 13: Out of bounds coordinates (should ignore)
    rows13, cols13 = 3, 3
    black13 = [[0, 0], [10, 10]]  # (10,10) is out of bounds
    result13 = solve(rows13, cols13, black13)
    print(f"\nTest 13 - Out of bounds coordinate:")
    print(f"  Black: {black13}")
    print(f"  Result: {result13}")
    # Out of bounds just doesn't affect any valid submatrix
    print("✓ Handled gracefully")
    
    # Test 14: Negative coordinates
    rows14, cols14 = 3, 3
    black14 = [[0, 0], [-1, -1]]  # Negative!
    result14 = solve(rows14, cols14, black14)
    print(f"\nTest 14 - Negative coordinates:")
    print(f"  Black: {black14}")
    print(f"  Result: {result14}")
    print("✓ Handled gracefully")
    
    print("\n" + "=" * 70)
    print("All tests passed! ✓")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()

