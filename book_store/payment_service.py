from .repositories import *
from .models import *


class PaymentService:
    def __init__(self, payment_repo: PaymentRepository):
        self.payment_repo = payment_repo

    def make_payment(self, order: Order):
        order_amount = order.total_value
        payment = Payment(
            order=order,
            amount=order_amount,
            payment_receipt="Unique payment receipt by payment gateway",
            status="Success"
        )
        return self.payment_repo.make_payment(payment)
