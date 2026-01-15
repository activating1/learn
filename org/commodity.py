stream = [(3, 1), (2, 3), (1, 2),(2,0),(1,-1),(3,-2), (4, 3), (0, 9), (0,-1), (4,0), (2,-1)]
from collections import defaultdict
from queue import Queue

class MaxCommodityPriceCalculator:
    def __init__(self):
        self.prices = {}
        self.price_count = defaultdict(int)
        self.max_price = None

    @property
    def max_price_count(self):
        return self.price_count[self.max_price]

    def add_or_update_item(self, timestamp, value):
        if self.max_price is None:
            self.prices[timestamp]=value
            self.price_count[value]+=1
            self.max_price = value
            return

        older_value = self.prices.get(timestamp)
        self.prices[timestamp] = value
        self.price_count[value] += 1

        if not older_value:
            # no need to decrement count
            if value > self.max_price:
                self.max_price = value

        elif older_value == self.max_price:
            if self.max_price_count == 1:
                self._recalculate_maxima()

            elif self.max_price_count > 1:
                # maxima remains same
                pass

            self._decrement_value(older_value)

        elif older_value > self.max_price:
            # not possible
            self._decrement_value(older_value)
            pass

        elif older_value < self.max_price:
            # do nothing
            self._decrement_value(older_value)

            pass

    def _recalculate_maxima(self):
        self.max_price = max(self.prices.values())

    def _decrement_value(self, value):
        self.price_count[value] -= 1
        if self.price_count[value] == 0:
            self.price_count.pop(value, None)

    def evaulate_stream(self, stream):
        for item in stream:
            self.add_or_update_item(item[0], item[1])
            print("Added ", item)
            print("Max Price so far:", self.max_price)
            print(self.prices)


MaxCommodityPriceCalculator().evaulate_stream(stream=stream)