from collections import defaultdict


class Booking:
    def __init__(self, id, start_time, end_time):
        self.id = id
        self.start_time = start_time
        self.end_time = end_time


class MinCourtComputer:
    def __init__(self, booking_list, a=None):
        self.bookings = booking_list
        self.booking_to_court_dict = {}
        self.court_id_to_booking_list = defaultdict(list)
        self.start_time_array = self.get_start_time_array()
        self.end_time_array = self.get_end_time_array()
        self.court_for_deep_cleaning = {}
        self.available_court_list = list(range(len(self.bookings), 0, -1))
        self.a = a

    def add_booking(self, booking_id, court_id):
        self.booking_to_court_dict[booking_id] = court_id
        self.court_id_to_booking_list[court_id].append(booking_id)

        if self.a and len(self.court_id_to_booking_list[court_id])%self.a==0:
            self.court_for_deep_cleaning[court_id]=1
        else:
            self.court_for_deep_cleaning.pop(court_id, None)

    def book_next_available_free_court(self, booking_id):
        court_id = self.available_court_list.pop()
        self.add_booking(booking_id, court_id)

    def free_court_occupied_by_a_booking(self, booking_id):
        court_id = self.booking_to_court_dict[booking_id]
        self.available_court_list.append(court_id)

    def update_court_position(self, booking_id, y, a, j):
        court_id = self.booking_to_court_dict.get(booking_id)
        if a and court_id and len(self.court_id_to_booking_list[court_id])%a == 0 and court_id not in self.court_for_deep_cleaning:
            self.court_for_deep_cleaning[court_id] = 1 # we will have to remove this
            self.end_time_array[j]=(self.end_time_array[j][0] + y, self.end_time_array[j][1])
            print(self.end_time_array)
            self.end_time_array.sort()
            print("After sorting", self.end_time_array)

    def get_start_time_array(self):
        arr = [(booking.start_time, booking.id) for booking in self.bookings]
        arr.sort()
        return arr

    def get_end_time_array(self):
        arr = [(booking.end_time, booking.id) for booking in self.bookings]
        arr.sort()
        return arr

    def add_x_time_to_end_time_array(self, x):
        new_end_time_array = []
        for item in self.end_time_array:
            new_end_time_array.append((item[0]+x, item[1]))

        return new_end_time_array

    def assign_courts(self, y=None, x=0):
        end_time_array = self.add_x_time_to_end_time_array(x)
        print(self.start_time_array)
        print(end_time_array)
        i, j = 0, 0

        while i < len(self.bookings) and j < len(self.bookings):
            if self.a and y:
                booking_to_be_end_id = end_time_array[j][1]
                print(booking_to_be_end_id, self.booking_to_court_dict)
                self.update_court_position(booking_id=booking_to_be_end_id, y=y, a=self.a, j=j)

            if self.start_time_array[i][0] < end_time_array[j][0]:
                self.book_next_available_free_court(booking_id=self.start_time_array[i][1])
                i+=1
            elif self.start_time_array[i][0] > end_time_array[j][0]:
                self.free_court_occupied_by_a_booking(booking_id=end_time_array[j][1])
                j+=1
            else:
                self.free_court_occupied_by_a_booking(booking_id=end_time_array[j][1])
                self.book_next_available_free_court(booking_id=self.start_time_array[i][1])
                i+=1
                j+=1

        return self.court_id_to_booking_list


bookings = [Booking(1,1,8),Booking(2,2,3),Booking(3, 3,4),Booking(4,2,4),Booking(5, 5,6), Booking(6, 4,7)]

# (1,1),(2,2),(4,2),(3,3),(5,5)
# (2,3)(4,4),(3,4),(5,6),(1,8)
print(MinCourtComputer(booking_list=bookings).assign_courts())
print(MinCourtComputer(booking_list=bookings).assign_courts(x=1))
print(MinCourtComputer(booking_list=bookings, a=2).assign_courts(y=2))




Courts = defaultdict(list)

def generate_court_plan(booking: list[Booking]):
    start_time_array = [(bookings.start_time, booking.id) for booking in bookings]
    end_time_array = [(bookings.end_time, booking.id) for booking in bookings]
    start_time_array.sort()
    end_time_array.sort()


bookings = [Booking(1,1,8),Booking(2,2,3),Booking(3, 3,4),Booking(4,2,4),Booking(5, 5,6), Booking(6, 4,7)]
