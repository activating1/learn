class PaymentRepository:
    def __init__(self):
        self.payments = {}

    def make_a_payment(self, payment):
        self.payments[payment.uuid] = payment
