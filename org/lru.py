class LFU:
    def __init__(self):
        self.lfu = {}
        self.access_count = {}
        self.capacity = 10
        self.current_size = 0

    def _drop_least_frequent_usage_key(self):

        self.access_count[key_to_be_dropped]=0



    def add_item(self, key, val):
        self.lfu[key] = val
        self.access_count[key]=0
        self.current_size+=1
        if self.current_size>10:
            self._drop_least_frequent_usage_key()

    def get_item(self, key):
        self.access_count[key]+=1
        return self.lfu[key]

