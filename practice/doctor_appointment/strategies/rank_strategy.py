from ..models import *


class SlotRankStrategy:
    @abstractmethod
    def rank(self, results: list[AvailabilitySlot]):
        pass


class SortByTimeStrategy(SlotRankStrategy):
    def rank(self, results: list[AvailabilitySlot]):
        results.sort(key=lambda x: x.slot)
        return results


class DoctorRatingBasedRankStrategy:
    @abstractmethod
    def rank(self, results: list[AvailabilitySlot]):
        results.sort(key=lambda x: (x.doctor.rating, x.slot))