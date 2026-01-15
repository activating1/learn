"""Design an atomic stack using a linked list node."""
from threading import Lock


class Node:
    def __init__(self, val, prev=None, next=None):
        self.val = val
        self.next = next
        self.prev = prev


class AtomicStack:
    def __init__(self):
        self.head = None
        self.lock = Lock()

    def push(self, node):
        with self.lock:
            if not self.head:
                self.head = node
            else:
                older = self.head
                self.head.next = node
                self.head = node
                self.head.prev = older
        print(f"Element pushed {self.head.val}")

    def pop(self):
        with self.lock:
            if not self.head:
                raise Exception("No element is present")

            node = self.head
            self.head = self.head.prev
            return node


stack = AtomicStack()
stack.push(Node(1))
stack.push(Node(2))
stack.push(Node(3))
stack.push(Node(4))
print(stack.pop().val)
print(stack.pop().val)
print(stack.pop().val)
print(stack.pop().val)
