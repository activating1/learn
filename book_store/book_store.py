from .repositories import *
from .models import *
from .cart_service import *
from .inventory_service import *
from .order_service import *


class BookStore:
    def __init__(self, cart_service: CartService, order_service: OrderService, inventory_service: InventoryService):
        self.cart_service = cart_service
        self.order_service = order_service
        self.inventory_service = inventory_service

    def add_book_inventory(self, book, quantity):
        return self.inventory_service.add_inventory(book, quantity)

    def add_book_to_cart(self, user, book, quantity):
        return self.cart_service.add_book_to_cart(user, book, quantity)

    def checkout(self, cart):
        return self.order_service.checkout(cart)