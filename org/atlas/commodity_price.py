import heapq


class StreamHandler:
    def __init__(self):
        self.data = []
        self.latest_mapping = {}

    def add(self, timestamp, price):
        self.latest_mapping[timestamp] = price
        heapq.heappush(self.data, (-price, timestamp))

    def maxima_so_far(self):
        while self.data and self.data[0][0] != -self.latest_mapping[self.data[0][1]]:
                heapq.heappop(self.data)

        return -self.data[0][0]


s = StreamHandler()
s.add(1, 100)
s.add(2, 200)
s.add(3, 300)
s.add(4, 400)
s.add(5, 500)
print(s.maxima_so_far())
s.add(6, 600)
print(s.maxima_so_far())
s.add(7, 700)
print(s.maxima_so_far())
s.add(8, 800)
print(s.maxima_so_far())
s.add(9, 900)
print(s.maxima_so_far())
s.add(10, 1000)
print(s.maxima_so_far())