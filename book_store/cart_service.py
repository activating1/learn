from .repositories import *
from .models import *


class CartService:
    def __init__(self, cart_repo: CartRepository, ):
        self.cart_repo = cart_repo

    def add_book_in_cart(self, user, book, quantity):
        existing_cart = self.cart_repo.get_user_cart(user)
        cart_item = [item for item in existing_cart.items if item.book==book]
        if cart_item:
            cart_item[0].quantity += quantity
            return

        existing_cart.items.append(CartItem(book=book, quantity=quantity))
        return existing_cart

    def make_cart_empty(self, user):
        existing_cart = self.cart_repo.get_user_cart(user)
        existing_cart.items = []
