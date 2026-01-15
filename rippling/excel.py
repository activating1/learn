from collections import defaultdict
from pydantic import BaseModel
from typing import Optional
from abc import ABC


class Cell(BaseModel):
    cell: str
    expression: str
    value: Optional[int] = None

    def get_dependent_cells(self):
        if not self.is_dynamic:
            return []

        expression_items = [item.strip() for item in self.expression.split("+")]
        cells = []
        for item in expression_items:
            item: str
            if not self.is_cell_constant(item):
                if not item.startswith("+") and not item.startswith("-"):
                    cells.append(item)
                else:
                    cells.append(item[1:])
        return cells

    @property
    def is_dynamic(self):
        for item in range(65, 91):
            if chr(item) in self.expression:
                return True

        return False

    def is_cell_constant(self, item):
        try:
            int(item)
            return True
        except Exception:
            return False

    def evaluate(self, cell_index):
        expression_items = [item.strip() for item in self.expression.split("+")]

        ans = 0
        

        for item in expression_items:
            if not self.is_cell_constant(item):
                if not item.startswith("+") and not item.startswith("-"):
                    ans += cell_index[item].evaluate(cell_index)
                elif item.startswith("-"):
                    ans -= cell_index[item[1:]].evaluate(cell_index)
                else:
                    ans += cell_index[item[1:]].evaluate(cell_index)
            else:
                ans += int(item)
        return ans


class Excel:
    def __init__(self):
        self.cell_index = {}
        self.dependency_graph = defaultdict(list)

    def remove_dependency_graph(self, cell_obj):
        for cell, dependents in self.dependency_graph.items():
            if cell_obj.cell in dependents:
                dependents.remove(cell_obj.cell)

    def add_dependency_graph(self, cell_obj: Cell):
        dependencies = cell_obj.get_dependent_cells()
        for dependency in dependencies:
            self.dependency_graph[dependency].append(cell_obj.cell)

    def get_or_create_cell_object(self, cell, expression):
        if cell not in self.cell_index:
            self.cell_index[cell] = Cell(cell=cell, expression=expression)

        self.cell_index[cell].expression = expression
        return self.cell_index[cell]

    def update_all_dependent_cells(self, cell_object):
        cell_object.value = cell_object.evaluate(self.cell_index)

        dependents = self.dependency_graph[cell_object.cell]

        for dependent in dependents:
            dependent_obj = self.cell_index[dependent]
            self.update_all_dependent_cells(dependent_obj)

    def update_cell(self, cell, expression):
        if old_cell_obj := self.cell_index.get(cell):
            self.remove_dependency_graph(old_cell_obj)

        cell_obj = self.get_or_create_cell_object(cell, expression)

        self.add_dependency_graph(cell_obj)
        # now since my value has changed all of my dependent values should change
        self.update_all_dependent_cells(cell_obj)

    def get_cell_values(self, cell):
        return self.cell_index[cell].value


excel = Excel()
excel.update_cell("A1", "1 + 2 + 3") # 6
excel.update_cell("B1", "2 + -1 + 3") # 4
excel.update_cell("A2", "1 + 2 + 3") # 6
excel.update_cell("B2", "2 + -1 + 3") # 4

excel.update_cell("C1", "A1 + B1") # 10
excel.update_cell("C2", "C1 + B2") # 14
excel.update_cell("C1", "A1 + A2 + -10")
print(excel.get_cell_values("C2"))
