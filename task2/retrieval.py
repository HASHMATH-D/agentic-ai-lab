# Retrieval: find the right products in catalog.csv for what the customer asked.
#
# No vector database, no embeddings. Each product gets a score:
#   +2 for every query word found in its name or category
#   +1 for every query word found in its brand or features
# The highest scores come back first. Simple, and you can see why it works.

import csv
from pathlib import Path

CATALOG_FILE = Path(__file__).parent / "catalog.csv"

# load the whole catalog once, when the program starts
with open(CATALOG_FILE, newline="") as file:
    PRODUCTS = list(csv.DictReader(file))
for product in PRODUCTS:
    product["price"] = int(product["price"])
    product["stock"] = int(product["stock"])

STOP_WORDS = {"a", "an", "the", "i", "me", "my", "for", "and", "or", "with", "to", "of", "in",
              "is", "it", "want", "need", "looking", "good", "best", "some", "any", "under",
              "below", "around", "buy", "show", "please", "rs", "rupees", "budget"}


def words(text):
    """'Gaming Laptops, 16GB!' -> {'gaming', 'laptop', '16gb'}"""
    cleaned = "".join(ch if ch.isalnum() or ch == "." else " " for ch in text.lower())
    result = set()
    for word in cleaned.split():
        if word in STOP_WORDS:
            continue
        if len(word) > 3 and word.endswith("s"):  # laptops -> laptop
            word = word[:-1]
        result.add(word)
    return result


def get_product(product_id):
    for product in PRODUCTS:
        if product["product_id"] == product_id.strip().upper():
            return product
    return None


def describe(product):
    stock = f"{product['stock']} in stock" if product["stock"] else "OUT OF STOCK"
    return (f"{product['product_id']} | {product['name']} | {product['category']} | "
            f"Rs {product['price']:,} | {stock} | {product['warranty_months']} months warranty | "
            f"{product['features']}")


def search_products(query, max_price=0, top_k=5):
    """Best matching products. max_price 0 means no budget limit."""
    wanted = words(query)
    scored = []
    for product in PRODUCTS:
        if max_price and product["price"] > max_price:
            continue
        score = (2 * len(wanted & words(product["name"] + " " + product["category"]))
                 + len(wanted & words(product["brand"] + " " + product["features"])))
        if score:
            scored.append((score, product))

    if not scored:
        return "No matching products. Try other words or a higher budget."

    # best score first; for equal scores, the cheaper product first
    scored.sort(key=lambda pair: (-pair[0], pair[1]["price"]))
    return "\n".join(describe(product) for _, product in scored[:top_k])
