"""
Imagine you are given a stream of content ids along with an associated action to be performed on them
Example of contents are video, pages, posts etc. There cam be two actions associated with a content id:
• increasePopularity -> increases the popularity of the content by 1. The popularity increases when someone comments on the content or likes the comtent
• decreasePopularity-> decreases the popularity of the content by 1. The popularity decreases when a spam bot’s/users comments are deleted from the content or its likes are removed from the content
• content ids are positive integers
Implement a class that can return the mostPopular content id at any time while consuming the stream of content ids and its associated action. If there are no contentIds with popularity greater than 0, return -1

"""
import sys



class Node:
    def __init__(self, count=0):
        self.count = count
        self.content_id_set = set()
        self.next = None
        self.prev = None

    def is_next_node_count_plus_one(self):
        if self.next and self.next.count == self.count+1:
            return True
        return False


class ContentStream:
    INF = sys.maxsize

    def __init__(self):
        self.head = Node(count=-1)
        self.tail = Node(count=self.INF)
        self.head.next = self.tail
        self.tail.prev = self.head
        self.content_to_its_node = {}

    def print(self):
        head1 = self.head
        elements = []
        while head1:
            elements.append((head1.count, head1.content_id_set))
            head1 = head1.next

        print(elements)
    def get_content_id_node(self, content_id):
        return self.content_to_its_node.get(content_id)

    def fetch_or_create_node_with_count_1(self):
        if self.head.next.count == 1:
            return self.head.next

        return Node(count=1)

    def insert_node_in_bw(self, node1, node2, node_to_insert):
        node1.next = node_to_insert
        node_to_insert.prev = node1
        node2.prev = node_to_insert
        node_to_insert.next = node2

    def remove_content_id_key_from_current_node(self, content_id, node):
        node.content_id_set.remove(content_id)
        if not node.content_id_set:
            self.remove_node(node)

    def remove_node(self, node):
        node_prev = node.prev
        node_next = node.next

        node_prev.next = node_next
        node_next.prev = node_prev
        del node

    def increase_popularity(self, content_id):
        if not (content_id_current_node := self.get_content_id_node(content_id)):
            if self.head.next.count == 1:
                self.head.next.content_id_set.add(content_id)
                self.content_to_its_node[content_id] = self.head.next
                return
            else:
                content_id_current_node = Node(count=1)
                content_id_current_node.content_id_set.add(content_id)
                self.content_to_its_node[content_id] = content_id_current_node
                self.insert_node_in_bw(self.head, self.head.next, content_id_current_node)
                return

        # checking if counter+1 node exists
        if content_id_current_node.next.count != content_id_current_node.count+1:
            # create a node and insert it.
            node_to_insert = Node(count=content_id_current_node.count+1)
            node_to_insert.content_id_set.add(content_id)
            self.content_to_its_node[content_id] = node_to_insert

            self.insert_node_in_bw(content_id_current_node, content_id_current_node.next, node_to_insert)
            self.remove_content_id_key_from_current_node(content_id, content_id_current_node)
            return

        new_node_to_be_mapped = content_id_current_node.next
        self.content_to_its_node[content_id] = new_node_to_be_mapped
        new_node_to_be_mapped.content_id_sets.add(content_id)
        self.remove_content_id_key_from_current_node(content_id, content_id_current_node)

    def decrease_popularity(self, content_id):
        if not (content_id_current_node := self.get_content_id_node(content_id)):
            raise Exception(f"Node not found for content_id: {content_id}")

        if content_id_current_node.count == 1:
            # totally remove the item and remove its mapping as well.
            self.remove_content_id_key_from_current_node(content_id, content_id_current_node)
            self.content_to_its_node[content_id] = None
            return

            # checking if counter-1 node exists
        if content_id_current_node.prev.count != content_id_current_node.count - 1:
            # create a node and insert it.
            node_to_insert = Node(count=content_id_current_node.count - 1)
            node_to_insert.content_id_set.add(content_id)
            self.content_to_its_node[content_id] = node_to_insert

            self.insert_node_in_bw(content_id_current_node.prev, content_id_current_node, node_to_insert)
            self.remove_content_id_key_from_current_node(content_id, content_id_current_node)
            return

        new_node_to_be_mapped = content_id_current_node.prev
        self.content_to_its_node[content_id] = new_node_to_be_mapped
        new_node_to_be_mapped.content_id_sets.add(content_id)
        self.remove_content_id_key_from_current_node(content_id, content_id_current_node)

    def get_least_popular_content_ids(self):
        if self.head.next.count == self.INF:
            return "No least popular post as of now"
        return self.head.next.content_id_set

    def get_most_popular_content_ids(self):
        if self.tail.prev.count == -1:
            return "No most popular post as of now"
        return self.tail.prev.content_id_set



stream = ContentStream()
stream.increase_popularity(1)
stream.print()
stream.increase_popularity(2)
stream.print()
stream.increase_popularity(2)
stream.print()
stream.increase_popularity(4)
stream.print()
stream.increase_popularity(2)
stream.increase_popularity(2)
stream.increase_popularity(2)
stream.print()
stream.increase_popularity(7)
stream.print()
print(stream.get_most_popular_content_ids())
print(stream.get_least_popular_content_ids())

stream.decrease_popularity(2)
stream.decrease_popularity(2)
stream.print()
stream.decrease_popularity(1)
stream.print()
stream.decrease_popularity(4)
stream.print()
print(stream.get_most_popular_content_ids())
print(stream.get_least_popular_content_ids())


