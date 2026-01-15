"""1) Invoice Reconciliation (Payment → Invoice Mapping)

📌 Seen in multiple LeetCode posts (Phone screen, Round 1).

Problem

You are given:

A payment string: "paymentId,amount,Paying off: invoiceId"

A list of invoices strings: "invoiceId,dueDate,amountDue"

You must print:

<paymentId> pays off <amount> for <invoiceId> due on <dueDate>

Assume the memo always references a valid invoice.

Function Signature
def reconcile_payment(payment: str, invoices: List[str]) -> str:

Sample Input
payment = "payment5,1000,Paying off: invoiceC"
invoices = [
  "invoiceA,2024-01-01,100",
  "invoiceB,2024-02-01,200",
  "invoiceC,2023-01-30,1000"
]

Sample Output
payment5 pays off 1000 for invoiceC due on 2023-01-30


✅ Follow-ups Stripe often adds

Handle missing invoice in memo line.

Allow multiple invoices (memo line could contain more than one invoice id).
Validate amount matches invoice amount.
"""

payment = "payment5,1000,Paying off: invoiceC"
invoices = [
  "invoiceA,2024-01-01,100",
  "invoiceB,2024-02-01,200",
  "invoiceC,2023-01-30,1000"
]

output = "payment5 pays off 1000 for invoiceC due on 2023-01-30"


class Invoice:
    def __init__(self, invoice_name: str, date: str, amount):
        self.invoice_name = invoice_name
        self.date = date
        self.amount = amount

    @classmethod
    def parse_from_invoice_str(cls, invoice_str):
        invoice_details = invoice_str.split(",")
        return Invoice(
            invoice_name=invoice_details[0],
            date=invoice_details[1],
            amount=invoice_details[2]
        )


class InvoiceGenerator:
    def __init__(self, invoices: list[str]):
        self.invoices = invoices
        self.invoice_map = self.parse_invoices()

    def parse_invoices(self):
        invoices_map = {}
        for invoice_str in self.invoices:
            invoice_obj = Invoice.parse_from_invoice_str(invoice_str=invoice_str)
            invoices_map[invoice_obj.invoice_name] = invoice_obj
        return invoices_map

    def generate_output_for_payment(self, payment_str: str):
        payment_details: list[str] = payment_str.split(",")
        invoice_name = payment_details[-1].removeprefix("Paying off: ")

        if invoice_name not in self.invoice_map:
            raise Exception("Invalid Invoice provided")

        invoice_details: Invoice = self.invoice_map[invoice_name]

        if invoice_details.amount != payment_details[1]:
            raise Exception("Amount does not match")

        return f"{payment_details[0]} pays off {invoice_details.amount} for {invoice_name} due on {invoice_details.date}"


assert output, InvoiceGenerator(invoices=invoices).generate_output_for_payment(payment_str=payment)
print(InvoiceGenerator(invoices=invoices).generate_output_for_payment(payment_str=payment))


"""
public class InvoiceNotification {

private static String reconcilePayment(String payment, List<String> invoices) {
    if (StringUtils.isBlank(payment) || invoices == null || invoices.size() == 0)
        return "";

    String[] paymentDetails = payment.split(",");
    Payment paymentObj = new Payment(paymentDetails);
    Map<String, Invoice> invoiceMap = invoices.stream()
            .map(inv -> inv.split(","))
            .map(Invoice::new)
            .collect(Collectors.toMap(Invoice::getId, Function.identity()));

    String invoiceId = paymentObj.getInvoiceId();

    if (!invoiceMap.containsKey(invoiceId))
        return "";

    return String.format("%s pays off %s for %s due on %s",
            paymentObj.paymentId,
            paymentObj.amount,
            paymentObj.getInvoiceId(),
            invoiceMap.get(paymentObj.getInvoiceId()).getDueDate());
}

public static void main(String[] args) {
    String result = reconcilePayment(
            "payment5,1000,Paying off: invoiceC",
            Arrays.asList("invoiceA,2024-01-01,100", "invoiceB,2024-02-01,200", "invoiceC,2023-01-30,1000"));

    assert result.equals("payment5 pays off 1000 for invoiceC due on 2023-01-30");
}
}

class Invoice {
String id;
String dueDate;
int amount;

public Invoice(String id, String dueDate, int amount) {
    this.id = id;
    this.dueDate = dueDate;
    this.amount = amount;
}

public Invoice(String[] invoiceDetails) {
    this(invoiceDetails[0], invoiceDetails[1], Integer.parseInt(invoiceDetails[2]));
}

public String getId() {
    return id;
}

public String getDueDate() {
    return dueDate;
}
}

class Payment {
String paymentId;
int amount;
String memo;

private Payment(String paymentId, int amount, String memo) {
    this.paymentId = paymentId;
    this.amount = amount;
    this.memo = memo;
}

public Payment(String[] paymentDetails) {
    this(paymentDetails[0], Integer.parseInt(paymentDetails[1]), paymentDetails[2]);
}

public String getInvoiceId() {
    return this.memo.split(":")[1].trim();
}
}
"""