"""Collects discounted items from Shopify stores listed in stores.json."""
import json, re, time, urllib.request, urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = "PakDealsBot/1.0"

CATEGORIES = {  # first match wins
    "Watches": r"watch(es)?",
    "Rings": r"(finger )?rings?",
    "Bracelets": r"bracelets?|bangles?",
    "Jewellery": r"jewell?ery|necklaces?|earrings?|pendants?",
    "Shoes": r"shoes?|sneakers?|sandals?|slippers?|khussas?|heels?|boots?|loafers?",
    "Bags": r"bags?|wallets?|clutch(es)?",
    "Accessories": r"belts?|caps?|scarf|scarves|sunglasses|socks?|dupattas?|shawls?|ties?",
    "Clothing": r"shirts?|t-shirts?|tees?|kurtas?|kurtis?|suits?|trousers?|jeans|pants?|shorts|dress(es)?|frocks?|jackets?|hoodies?|sweaters?|sweatshirts?|tops?|shalwar|kameez|waistcoats?|unstitched|pret|[23] ?piece|rompers?|skirts?|polos?",
}
AUDIENCES = {
    "Baby": r"baby|infants?|newborns?|toddlers?",
    "Girls": r"girls?",
    "Boys": r"boys?",
    "Kids": r"kids?|junior|children",
    "Women": r"women|woman|womens|ladies|female",
    "Men": r"men|mens|man|male|gents",
}

def match(table, text):
    for label, pattern in table.items():
        if re.search(rf"\b({pattern})\b", text, re.I):
            return label
    return None

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8", "replace")

def to_deal(product, store):
    offers = []
    for v in product.get("variants", []):
        price = float(v.get("price") or 0)
        was = float(v.get("compare_at_price") or 0)
        if v.get("available", True) and 0 < price < was:
            offers.append((round((1 - price / was) * 100), price, was))
    if not offers:
        return None
    off, price, was = max(offers)
    tags = product.get("tags", [])
    tags = " ".join(tags) if isinstance(tags, list) else tags
    title, kind = product["title"], product.get("product_type", "")
    # Skip anything that is not something people wear or carry
    category = match(CATEGORIES, kind) or match(CATEGORIES, title)
    if not category:
        return None
    images = product.get("images") or []
    return {
        "title": title, "price": price, "was": was, "off": off,
        "store": store["name"], "category": category,
        "who": match(AUDIENCES, f"{title} {kind} {tags}") or "Unisex",
        "url": f"{store['url']}/products/{product['handle']}",
        "image": images[0]["src"] if images else "",
    }

def scrape(store):
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(get(store["url"] + "/robots.txt").splitlines())
    if not robots.can_fetch(AGENT, store["url"] + "/products.json"):
        raise RuntimeError("robots.txt does not allow this")
    deals = []
    for page in range(1, 5):
        time.sleep(2)
        products = json.loads(get(f"{store['url']}/products.json?limit=250&page={page}"))["products"]
        deals += filter(None, (to_deal(p, store) for p in products))
        if len(products) < 250:
            break
    return sorted(deals, key=lambda d: -d["off"])[:300]

def main():
    deals = []
    for store in json.loads((ROOT / "bot/stores.json").read_text()):
        try:
            found = scrape(store)
            print(f"{store['name']}: {len(found)} deals")
            deals += found
        except Exception as e:
            print(f"{store['name']}: SKIPPED ({e})")
    if not deals:
        print("WARNING: no deals found. Publishing an empty page.")
    data = {"updated": datetime.now(timezone.utc).isoformat(), "deals": deals}
    (ROOT / "web/deals.json").write_text(json.dumps(data))

if __name__ == "__main__":
    main()
