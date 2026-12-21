# Tools: the actions. Plain Python, no AI in here.
#
#   update_lead  -> CRM tool: save what we learned about the customer
#   make_quote   -> calculator tool: prices, GST and total from the catalog
#   set_discount -> discount tool: recalculate a quote with a discount
#   write_bill   -> billing tool: write the invoice file, mark the lead as won
#
# The model never does the maths. It asks for a tool and reads the answer.
# Who is ALLOWED to call set_discount and write_bill is decided in agent.py.

from datetime import date
from pathlib import Path

import memory
import retrieval

GST_RATE = 18        # percent, added after the discount
AUTO_DISCOUNT = 5    # the agent may give up to this much on its own
MAX_DISCOUNT = 20    # nobody, not even the seller, goes above this
SHOP = "Kalpana Electronics, T. Nagar, Chennai"
BILLS_DIR = Path(__file__).parent / "bills"


def amounts(subtotal, discount_pct):
    """The one place where money is calculated."""
    discount = round(subtotal * discount_pct / 100)
    gst = round((subtotal - discount) * GST_RATE / 100)
    total = subtotal - discount + gst
    return discount, gst, total


def quote_text(quote_id):
    """A quote as readable lines, for the customer, the seller and the bill."""
    q = memory.get_quote(quote_id)
    lines = [f"Quote {quote_id}:"]
    for item in q["items"]:
        lines.append(f"  {item['name']} ({item['product_id']}) x {item['qty']} "
                     f"@ Rs {item['price']:,} = Rs {item['line']:,}")
    lines.append(f"  Subtotal: Rs {q['subtotal']:,}")
    if q["discount"]:
        lines.append(f"  Discount {q['discount_pct']:g}%: - Rs {q['discount']:,}")
    lines.append(f"  GST {GST_RATE}%: + Rs {q['gst']:,}")
    lines.append(f"  Total: Rs {q['total']:,}")
    return "\n".join(lines)


def update_lead(phone, name="", city="", interest="", budget=0, status="", note=""):
    """Save only the fields that have a value. Empty means 'not known'."""
    # the agent may only move a lead forward: new -> interested, or mark it lost.
    # quoted and won are set by make_quote and write_bill, never by the agent.
    current = memory.get_customer(phone)["status"]
    if not ((status == "interested" and current == "new") or (status == "lost" and current != "won")):
        status = ""
    changed = []
    for field, value in [("name", name), ("city", city), ("interest", interest),
                         ("budget", int(budget or 0)), ("status", status)]:
        if value:
            memory.update_customer(phone, field, value)
            changed.append(field)
    if note:
        memory.add_note(phone, note)
        changed.append("note")
    return "Saved: " + (", ".join(changed) if changed else "nothing new")


def make_quote(phone, items):
    """items = [{"product_id": "P012", "qty": 1}, ...]"""
    lines = []
    for item in items:
        product = retrieval.get_product(item["product_id"])
        qty = int(item["qty"])
        if not product:
            return f"Error: no product with id {item['product_id']}."
        if qty < 1:
            return "Error: quantity must be 1 or more."
        if product["stock"] < qty:
            return f"Error: only {product['stock']} of {product['name']} in stock."
        lines.append({"product_id": product["product_id"], "name": product["name"], "qty": qty,
                      "price": product["price"], "line": product["price"] * qty})

    if not lines:
        return "Error: the quote has no items."

    subtotal = sum(line["line"] for line in lines)
    _, gst, total = amounts(subtotal, 0)
    # the first item's category is used to look up past discount decisions
    category = retrieval.get_product(lines[0]["product_id"])["category"]
    quote_id = memory.save_quote(phone, lines, category, subtotal, gst, total)
    memory.update_customer(phone, "status", "quoted")
    return quote_text(quote_id)


def set_discount(quote_id, percent):
    q = memory.get_quote(quote_id)
    discount, gst, total = amounts(q["subtotal"], percent)
    memory.update_quote(quote_id, discount_pct=percent, discount=discount, gst=gst, total=total)
    return quote_text(quote_id)


def write_bill(quote_id):
    """Write bills/INV-0001.txt and close the sale."""
    q = memory.get_quote(quote_id)
    customer = memory.get_customer(q["phone"])
    invoice = f"INV-{quote_id:04d}"

    BILLS_DIR.mkdir(exist_ok=True)
    bill = "\n".join([
        SHOP,
        f"Invoice {invoice}    Date {date.today()}",
        f"Customer: {customer['name'] or '-'}, phone {q['phone']}",
        "-" * 50,
        quote_text(quote_id),
        "-" * 50,
        "Approved by the seller. Thank you for shopping with us!",
    ])
    (BILLS_DIR / f"{invoice}.txt").write_text(bill + "\n")

    memory.update_quote(quote_id, status="billed")
    memory.update_customer(q["phone"], "status", "won")
    return (f"The seller APPROVED the bill. Bill {invoice} is created (bills/{invoice}.txt), "
            f"total Rs {q['total']:,}. The sale is complete and the lead is marked as won.")
