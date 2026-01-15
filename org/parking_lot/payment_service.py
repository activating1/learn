class PaymentService:
    def __init__(self, payment_repository):
        self.payment_repository = payment_repository

    def make_a_payment(self, payment):
        self.payment_repository.make_a_payment(payment)
        print(f"{payment.booking.user.name} making payment of {payment.amount}")
