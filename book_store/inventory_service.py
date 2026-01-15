from .repositories import *
from .models import *


class InventoryService:
    def __init__(self, book_repo: BookRepository, inventory_repo: InventoryRepository):
        self.book_repo = book_repo
        self.inventory_repo = inventory_repo

    def add_inventory(self, book, quantity):
        book = self.book_repo.add_book(book=book)
        self.inventory_repo.add_inventory(book=book, quantity=quantity)

    def is_quantity_available(self, book, quantity):
        inventory = self.inventory_repo.get_inventory(book)
        return inventory.available >= quantity

    def reserve_quantity(self, book, quantity_to_reserve):
        if not self.is_quantity_available(book, quantity_to_reserve):
            print("Quantity not available to reserve, Skipping.")
            return

        inventory = self.inventory_repo.get_inventory(book)
        inventory.available -= quantity_to_reserve
        inventory.reserve += quantity_to_reserve

        return inventory

    def get_all_inventory(self):
        return self.inventory_repo.get_all_available_inventory()

    def unreserve_quantitu(self, book, quantity_to_unreserve):
        inventory = self.inventory_repo.get_inventory(book)
        inventory.available += quantity_to_unreserve
        inventory.reserve -= quantity_to_unreserve

        return inventory
