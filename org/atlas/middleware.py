"""
Middleware Router
a) We want to implement a middleware router for our web service, which based on the path returns different strings
Our interface for the router looks something like:
Interface Router {
Fun addRoute(path: String, result: String) : Unit;
Fun callRoute(path:String) :String;
}

Usage:
Router.addRoute(“/bar” , “result)
Router.callRoute(“/bar”) -> “result”

Scale Up 1 – Wildcards using ordered checking
Scale Up 2 – PathParams
router = Router()
router.add_router("/users/:id", "Hello")
router.add_router("/users/:userId/posts/:postId/*", "Hello2")
router.add_router("/users/*", "Hello3")
router.add_router("/users/123", "Hello4")
router.add_router("/users/1233", "Hello5")
router.add_router("/users/123/*/xyz", "Hello6")

print(router.head)
print(router.get_router_result("/users/124"))
print(router.get_router_result("/users/12/posts/13/nikh"))
print(router.get_router_result("/users/124/123"))
print(router.get_router_result("/users/1"))
"""


class Node:
    def __init__(self, val):
        self.val = val
        self.result = None
        self.next_nodes = []

    def __str__(self):
        return str(self.val)



class Router:
    def __init__(self):
        self.head = Node(val=None)

    def add_item_recursively(self, index, items, head: Node, result):
        if index >= len(items):
            head.result = result
            return

        for next_head in head.next_nodes:
            if next_head.val == items[index]:
                return self.add_item_recursively(index+1, items, next_head, result)

        # if we don't find anything, we add it.
        node_to_be_inserted = Node(items[index])
        head.next_nodes.append(node_to_be_inserted)

        return self.add_item_recursively(index + 1, items, node_to_be_inserted, result)

    def add_router(self, route, result):
        path_items: list = route.split("/")
        path_items.remove("")

        self.add_item_recursively(0, path_items, self.head, result)

    def check_recursively(self, index, items, head: Node, params):
        if index == len(items):
            return head.result

        star_node = None
        colon_nodes = []

        for next_node in head.next_nodes:
            if next_node.val == items[index]:
                return self.check_recursively(index+1, items, next_node, params)
            elif next_node.val == "*":
                star_node = next_node
            elif next_node.val.startswith(":"):
                colon_nodes.append(next_node)

        if star_node:
            if result := self.check_recursively(index+1, items, star_node, params):
                return result

        if colon_nodes:
            for colon_node in colon_nodes:
                params[colon_node.val] = items[index]
                if response := self.check_recursively(index+1, items, colon_node, params):
                    return response
                params.pop(colon_node.val, None)

        return None

    def get_router_result(self, route):
        path_items: list = route.split("/")
        path_items.remove("")
        params = {}
        return self.check_recursively(0, path_items, self.head, params), params



router = Router()
router.add_router("/users/:id", "Hello")
router.add_router("/users/:userId/posts/:postId/*", "Hello2")
router.add_router("/users/*", "Hello3")
router.add_router("/users/123", "Hello4")
router.add_router("/users/1233", "Hello5")
router.add_router("/users/123/*/xyz", "Hello6")

print(router.head)
print(router.get_router_result("/users/124"))
print(router.get_router_result("/users/12/posts/13/nikh"))
print(router.get_router_result("/users/124/123"))
print(router.get_router_result("/users/1"))