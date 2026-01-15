from .cell import Cell


class Board:
    def __init__(self):
        self.cells = self._setup_cells()

    def get_cell(self, location):
        return self.cells[location[0]][location[1]]

    def _setup_cells(self):
        board = []
        for i in range(8):
            row_cells = []
            for j in range(8):
                row_cells.append(Cell(location=(i, j)))
            board.append(row_cells)
        return board

    def setup_pieces(self):




