from .repositories import *
from .models import *
from .cart_service import *
from .inventory_service import *
from .payment_service import *
from .lock_manager import LockManager, locked_books


class InsufficientStockError(Exception):
    """Raised when there's not enough stock to fulfill the order."""
    pass


class OrderService:
    # make it singleton

    def __init__(self, order_repo: OrderRepository, cart_service, payment_service, inventory_service, lock_manager: LockManager):
        self.order_repo = order_repo
        self.cart_service: CartService = cart_service
        self.payment_service: PaymentService = payment_service
        self.inventory_service: InventoryService = inventory_service
        self.lock_manager = lock_manager
        self.user_cart_cache = {}

    def add_book_to_cart(self, user, book, quantity=1):
        if not self.inventory_service.is_quantity_available(book, quantity):
            print("Quantity not available")
            return
        return self.cart_service.add_book_in_cart(user, book, quantity)

    def checkout(self, cart: Cart):
        # Get all book IDs from cart for locking
        book_ids = [item.book.id for item in cart.items]

        # Acquire locks on all books in sorted order (prevents deadlock)
        with locked_books(self.lock_manager, book_ids):
            # Phase 1: Check availability for ALL items while holding locks
            for item in cart.items:
                if not self.inventory_service.is_quantity_available(item.book, item.quantity):
                    raise InsufficientStockError(f"Not enough stock for {item.book.name}")

            # Phase 2: Reserve all quantities (safe now, we hold the locks)
            for item in cart.items:
                self.inventory_service.reserve_quantity(book=item.book, quantity_to_reserve=item.quantity)

        # Locks released - proceed with order creation and payment
        items_to_process = cart.items
        self.user_cart_cache[cart.user.id] = items_to_process

        cart.items = []

        order = Order(user=cart.user, items=items_to_process, status="In progress")
        self.order_repo.add_order(order=order)
        payment = self.payment_service.make_payment(order)

        if payment.status == "Failed":
            # Re-acquire locks to unreserve
            with locked_books(self.lock_manager, book_ids):
                cart.items = self.user_cart_cache[cart.user.id]
                for item in cart.items:
                    self.inventory_service.unreserve_quantitu(book=item.book, quantity_to_unreserve=item.quantity)

        self.user_cart_cache.pop(cart.user.id, None)

        print("Order processed successfully.", order)
        return order

