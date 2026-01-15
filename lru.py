"""
Get least recently element
"""
import threading
from collections import deque

"""
Note: This is not correct implementation, as lru get and add both changes the data structures, so only a single lock will be required.
"""

class Node:
    def __init__(self, key, val):
        self.key = key
        self.val = val
        self.next = None
        self.prev = None


class LRU:
    def __init__(self, capacity=3):
        self.head = Node(0, 0)
        self.tail = Node(0, 0)
        self.head.next = self.tail
        self.tail.prev = self.head
        self.map = {}
        self.capacity = capacity
        self.lock = threading.Lock()
        self.read_condition = threading.Condition(self.lock)
        self.write_condition = threading.Condition(self.lock)
        self.writer = 0
        self.reader = 0

        self.write_lock = threading.Lock()
        self.read_lock = threading.Lock()

    def delete_node(self, node):
        node_to_delete = self.take_out_a_node(node)
        del node_to_delete

    def take_out_a_node(self, node):
        prev_node = node.prev
        next_node = node.next

        prev_node.next = next_node
        next_node.prev = prev_node

        return node

    def move_node_to_front(self, node):
        next_node = self.head.next
        prev_node = self.head
        node.prev = prev_node
        node.next = next_node
        prev_node.next = node
        next_node.prev = node

    def check_if_element_can_be_added(self):
        return len(self.map.keys()) < self.capacity

    def add_element(self, key, val):
        if key in self.map:
            node = self.map[key]
            node.val = val
            self.take_out_a_node(node)
            self.move_node_to_front(node)
            return

        if not self.check_if_element_can_be_added():
            # remove last element from list and then from map
            node_to_remove = self.take_out_a_node(self.tail.prev)
            self.map.pop(node_to_remove.key)
            print(f"removing {node_to_remove.key}, {node_to_remove.val}")

        # now add new key and val
        new_node = Node(key, val)
        self.map[key] = new_node
        self.move_node_to_front(new_node)

    def get(self, key):
        if key not in self.map:
            return -1

        node = self.map[key]
        val = node.val

        self.take_out_a_node(node)
        self.move_node_to_front(node)
        return val

    def add_element_with_lock(self, key, val):
        with self.write_condition:
            while self.reader > 0:
                self.write_condition.wait()

            self.writer += 1
            self.add_element(key, val)
            self.writer -= 1

        self.read_condition.notify_all()
        self.write_condition.notify_all()

    def get_element_with_lock(self, key):
        with self.read_condition:
            while self.writer > 0:
                self.read_condition.wait()
            self.reader += 1

        val = self.get(key)

        with self.read_condition:
            self.reader -= 1
            if self.reader == 0:
                self.write_condition.notify_all()

        return val
