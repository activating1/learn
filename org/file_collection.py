import copy
from collections import defaultdict

files = [
    {"id": 1, "size": 100, "collections": ["A", "B"]},
    {"id": 2, "size": 300, "collections": ["B"]},
    {"id": 3, "size": 200, "collections": ["A", "C"]},
    # ...
]
output = {
    "total_file_size": 600,
    "top_N_collections": [("B", 400), ("A", 300)]
}

import heapq
import threading


class FileCollection:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, files):
        if hasattr(self, "_initialized"):
            return

        self.files = files
        self.write_lock = threading.Lock()
        self.read_lock = threading.Lock()
        self.read_count = 0
        self._initialized = True

    def update_file(self):
        # some method to update the files,
        self.write_lock.acquire()
        print("write happening")
        self.write_lock.release()

    def acquire_read_lock(self):
        self.read_lock.acquire()
        self.read_count += 1
        if self.read_count == 1:
            self.write_lock.acquire()
        self.read_lock.release()

    def release_read_lock(self):
        self.read_lock.acquire()
        self.read_count -= 1
        if self.read_count == 0:
            self.write_lock.release()
        self.read_lock.release()

    def _get_collection_array(self):
        collections_dict = defaultdict(list)
        collection_size_dict = defaultdict(int)
        for file in files:
            new_file = copy.deepcopy(file)
            new_file.pop("collections", None)

            for collection in file.get("collections", []):
                collections_dict[collection].append(new_file)
                collection_size_dict[collection] += new_file.get("size")

        collection_array = [(-size, collection) for collection, size in collection_size_dict.items()]
        return collection_array

    def _calculate_total_size_of_files(self):
        return sum([file.get("size") for file in self.files])

    def _get_top_n_collections(self, n):
        array = self._get_collection_array()
        heapq.heapify(array)
        top_collections = []

        while n:
            n -= 1
            top = heapq.heappop(array)
            top_collections.append((top[1], -top[0]))

        return top_collections

    def get_report(self, n):
        self.acquire_read_lock()
        data = {
            "Total size": self._calculate_total_size_of_files(),
            f"Top {n} collections": self._get_top_n_collections(n)
        }
        self.release_read_lock()
        return data


print(FileCollection(files=files).get_report(2))
