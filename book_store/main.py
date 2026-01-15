"""
### 1. Book Management
- Add new books to the catalog

### 2. User Management

### 3. Shopping Cart
- Add books to cart with quantity
- Update quantity of items in cart
- Remove items from cart
- View cart with total price calculation
- Cart should persist for logged-in users
- Apply discount coupons (percentage-based or flat discount)

### 4. Order Management
- Place an order from cart items


### 5. Inventory Management
- Trak stock for each book
- Prevent orders if stock is insufficient

"""
from zzzz.book_store.repositories import *
from zzzz.book_store.models import *
from zzzz.book_store.cart_service import *
from zzzz.book_store.inventory_service import *
from zzzz.book_store.order_service import *
from zzzz.book_store.book_store import *
from zzzz.book_store.lock_manager import LockManager

user_repo = UserRepository()
book_repo = BookRepository()
cart_repo = CartRepository()
order_repo = OrderRepository()
payment_repo = PaymentRepository()

inventory_repo = InventoryRepository()
lock_manager = LockManager()

inventory_service = InventoryService(inventory_repo=inventory_repo, book_repo=book_repo)
cart_service = CartService(cart_repo=cart_repo)
payment_service = PaymentService(payment_repo=payment_repo)
order_service = OrderService(
    order_repo=order_repo,
    inventory_service=inventory_service,
    cart_service=cart_service,
    payment_service=payment_service,
    lock_manager=lock_manager
)
book_store = BookStore(
    inventory_service=inventory_service,
    order_service=order_service,
    cart_service=cart_service
)

author1 = Author(name="Author1")
author2 = Author(name="Author2")

# ideally should be called through its service
nikhil_user = user_repo.add_user(User(name="Nikhil"))
parag_user = user_repo.add_user(User(name="Parag"))

book1 = book_repo.add_book(book=Book(name="Book1", author=author1, price=10))
book2 = book_repo.add_book(book=Book(name="Book2", author=author1, price=20))

book_store.add_book_inventory(book=book1, quantity=10)
book_store.add_book_inventory(book=book2, quantity=5)

nikhil_cart = book_store.add_book_to_cart(user=nikhil_user, book=book1, quantity=20)
parag_cart = book_store.add_book_to_cart(user=parag_user, book=book1, quantity=4)
parag_cart = book_store.add_book_to_cart(user=parag_user, book=book2, quantity=2)

book_store.checkout(parag_cart)

