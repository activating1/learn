from collections import defaultdict

from .models import *


class BookRepository:
    def __init__(self):
        self.books = []

    def add_book(self, book)-> Book:
        self.books.append(book)
        return book


class UserRepository:
    def __init__(self):
        self.users = []

    def add_user(self, user)-> User:
        self.users.append(user)
        return user


class CartRepository:
    def __init__(self):
        self.carts = {}

    def add_user_cart(self, cart: Cart):
        self.carts[cart.user] = cart

    def get_user_cart(self, user)-> Cart:
        user_cart = self.carts.get(user.id)
        if not user_cart:
            self.carts[user.id] = Cart(user=user)

        return self.carts[user.id]


class OrderRepository:
    def __init__(self):
        self.orders = defaultdict(list)

    def add_order(self, order: Order):
        self.orders[order.user.id].append(order)

    def get_user_orders(self, user) -> list[Order]:
        return self.orders.get(user.id)


class InventoryRepository:
    def __init__(self):
        self.inventory = {}

    def add_inventory(self, book, quantity):
        if book.id not in self.inventory:
            self.inventory[book.id] = Inventory(book=book, available=quantity)
            return

        self.inventory[book.id].available += quantity

    def get_inventory(self, book) -> Inventory:
        return self.inventory[book.id] or Inventory(book=book, available=0)

    def get_all_available_inventory(self):
        available_inventory = []
        for inventory_item in self.inventory:
            if inventory_item.available > 0:
                available_inventory.append(inventory_item)
        return available_inventory


class PaymentRepository:
    def __init__(self):
        self.payments = []
        self.order_to_payment = defaultdict(list)

    def make_payment(self, payment):
        self.payments.append(payment)
        self.order_to_payment[payment.order.id].append(payment)

        print("making payment", payment)
        return payment
