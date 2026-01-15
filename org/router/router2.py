from pydantic import BaseModel
from typing import Optional


class RouterItem(BaseModel):
    item: str
    next_items: list["RouterItem"]
    next_params_items: list["RouterItem"]
    next_star_item: Optional["RouterItem"] = None
    result: Optional[str] = None


class Router:
    def __init__(self):
        self.head = RouterItem(item="", next_items=[], next_params_items=[])

    def recursively_add_path(self, head, path_items, index, result):
        if index >= len(path_items):
            return

        item = path_items[index]

        next_node = None
        for next_item in head.next_items:
            if next_item.item == item:
                next_node = next_item

        for next_item in head.next_params_items:
            if next_item.item == item:
                next_node = next_item

        for next_item in [head.next_star_item]:
            if next_item and next_item.item == item:
                next_node = next_item

        if not next_node:
            next_node = RouterItem(item=item, next_items=[], next_params_items=[])
            if item == "*":
                head.next_star_item = next_node
            elif item.startswith(":"):
                head.next_params_items.append(next_node)
            else:
                head.next_items.append(next_node)

        if index == len(path_items)-1:
            next_node.result = result

        self.recursively_add_path(next_node, path_items, index+1, result)

    def add_router(self, path, result):
        path_items = path.split("/")[1:]
        self.recursively_add_path(head=self.head, path_items=path_items, index=0, result=result)

    def get_router_result(self, path):
        path_items = path.split("/")
        return self.recursively_search_path(self.head, path_items, 0)

    def recursively_search_path(self, head, path_items, index):
        if index >= len(path_items):
            return

        if not head:
            return

        if head.item != "*" and not head.item.startswith(":") and head.item != path_items[index]:
            return

        if not head.next_items and not head.next_params_items and not head.next_star_item and index<len(path_items)-1:
            return

        if index == len(path_items)-1:
            return head.result

        for next_item in head.next_items:
            if result := self.recursively_search_path(next_item, path_items, index+1):
                return result

        for next_item in ([head.next_star_item] if head.next_star_item else []):
            if result := self.recursively_search_path(next_item, path_items, index+1):
                return result

        for next_item in head.next_params_items:
            if result := self.recursively_search_path(next_item, path_items, index+1):
                return result

        return

