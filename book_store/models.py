from pydantic import BaseModel, Field
from uuid import UUID, uuid4


class UniqueIdModel(BaseModel):
    id: uuid4 = Field(default_factory=uuid4)


class User(UniqueIdModel):
    name: str


class Author(UniqueIdModel):
    name: str


class Book(UniqueIdModel):
    name: str
    author: Author
    price: int


class Inventory(UniqueIdModel):
    book: Book
    available: int
    reserve: int = 0


class Order(UniqueIdModel):
    user: User
    items: list["OrderItem"]
    status: str

    @property
    def total_value(self):
        return sum([item.book.price for item in self.items])


class OrderItem(UniqueIdModel):
    book: Book
    quantity: int


class CartItem(OrderItem):
    pass


class Cart(UniqueIdModel):
    user: User
    items: list[CartItem] = []

    @property
    def total_value(self):
        return sum([item.book.price for item in self.items])


class Payment(UniqueIdModel):
    order: Order
    amount: int
    source: str = "Card"
    receipt_id: uuid4 = uuid4()
    status: str

