import json
import random
import time
import urllib.parse
import urllib.request
from io import BytesIO
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils.text import slugify
from shop.models import Category, Product

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "ShopEasyInternshipProject/1.0 (student project; contact: none)"}


def _api_get(params):
    url = COMMONS_API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _search_once(term):
    search_data = _api_get({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",  # File: namespace
        "gsrsearch": term,
        "gsrlimit": "10",
        "prop": "imageinfo",
        "iiprop": "url|size",
        "iiurlwidth": "500",
    })
    pages = search_data.get("query", {}).get("pages", {})
    candidates = []
    for page in pages.values():
        title = page.get("title", "").lower()
        if not title.endswith((".jpg", ".jpeg", ".png")):
            continue
        info = page.get("imageinfo", [{}])[0]
        width = info.get("width", 0)
        thumb = info.get("thumburl") or info.get("url")
        if thumb and width and width >= 120:
            candidates.append(thumb)
    return candidates


def fetch_relevant_image(product_name, fallback_terms=None):
    """Search Wikimedia Commons (free, no API key) for a real photo matching the
    product. Tries the exact product name first, then simpler fallback keywords
    (since specific catalog names like 'Power Bank 20000mAh' rarely exist verbatim
    on Commons). Returns None if nothing usable is found after all attempts."""
    terms_to_try = [product_name] + (fallback_terms or [])
    for term in terms_to_try:
        candidates = []
        for attempt in range(2):  # retry once in case of a transient rate-limit
            try:
                candidates = _search_once(term)
                break
            except Exception:
                time.sleep(0.6)
        if candidates:
            try:
                req = urllib.request.Request(candidates[0], headers=HEADERS)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = BytesIO(resp.read())
                time.sleep(0.3)
                return data
            except Exception:
                continue
        time.sleep(0.3)
    return None


# Simpler/broader search terms to fall back on when the exact product name
# doesn't turn up a real photo on Commons (common for book titles and
# oddly-specific catalog names).
FALLBACK_KEYWORDS = {
    "Smart Watch": ["smartwatch", "wristwatch"],
    "Power Bank 20000mAh": ["power bank", "portable charger"],
    "USB-C Hub": ["USB hub", "USB-C adapter"],
    "Women's Denim Jacket": ["denim jacket"],
    "Running Shoes": ["running shoes", "sneakers", "athletic shoe"],
    "Leather Wallet": ["leather wallet", "wallet"],
    "Sunglasses": ["sunglasses", "eyewear", "glasses", "sun glasses"],
    "Non-Stick Pan Set": ["frying pan", "cookware", "saucepan"],
    "Electric Kettle": ["kettle", "electric kettle", "tea kettle"],
    "LED Desk Lamp": ["desk lamp", "table lamp", "reading lamp"],
    "Storage Organizer": ["storage box", "storage container", "plastic box"],
    "Coffee Maker": ["coffee machine", "espresso machine", "coffee maker"],
    "Python Crash Course": ["programming book", "book stack", "bookshelf", "open book", "book"],
    "Clean Code": ["programming book", "book stack", "bookshelf", "open book", "book"],
    "Atomic Habits": ["self help book", "book stack", "bookshelf", "open book", "book"],
    "The Pragmatic Programmer": ["programming book", "book stack", "bookshelf", "open book", "book"],
    "Django for Beginners": ["programming book", "book stack", "bookshelf", "open book", "book"],
    "Yoga Mat": ["yoga mat", "exercise mat"],
    "Adjustable Dumbbells": ["dumbbell"],
    "Cricket Bat": ["cricket bat"],
    "Football": ["soccer ball", "football"],
    "Skipping Rope": ["jump rope", "skipping rope"],
}

CATEGORIES = ["Electronics", "Fashion", "Home & Kitchen", "Books", "Sports"]

PRODUCTS = {
    "Electronics": ["Wireless Earbuds", "Bluetooth Speaker", "Smart Watch", "Power Bank 20000mAh", "USB-C Hub"],
    "Fashion": ["Men's Cotton T-Shirt", "Women's Denim Jacket", "Running Shoes", "Leather Wallet", "Sunglasses"],
    "Home & Kitchen": ["Non-Stick Pan Set", "Electric Kettle", "LED Desk Lamp", "Storage Organizer", "Coffee Maker"],
    "Books": ["Python Crash Course", "Clean Code", "Atomic Habits", "The Pragmatic Programmer", "Django for Beginners"],
    "Sports": ["Yoga Mat", "Adjustable Dumbbells", "Cricket Bat", "Football", "Skipping Rope"],
}


class Command(BaseCommand):
    help = "Seed the database with sample categories and 20+ products"

    def add_arguments(self, parser):
        parser.add_argument(
            '--no-images', action='store_true',
            help="Skip downloading placeholder images (faster, no internet needed)."
        )

    def handle(self, *args, **options):
        fetch_images = not options['no_images']
        created_products = []
        for cat_name in CATEGORIES:
            category, _ = Category.objects.get_or_create(
                name=cat_name, defaults={"slug": slugify(cat_name)}
            )
            for prod_name in PRODUCTS[cat_name]:
                slug = slugify(prod_name)
                if Product.objects.filter(slug=slug).exists():
                    continue
                price = random.randint(299, 4999)
                has_discount = random.random() < 0.4
                product = Product(
                    name=prod_name,
                    slug=slug,
                    category=category,
                    description=f"High quality {prod_name.lower()} — great value for money.",
                    price=price,
                    discount_price=round(price * 0.85) if has_discount else None,
                    stock=random.randint(0, 50),
                    is_active=True,
                    is_featured=random.random() < 0.3,
                )
                product.save()
                created_products.append(product)

                if fetch_images:
                    image_data = fetch_relevant_image(prod_name, FALLBACK_KEYWORDS.get(prod_name))
                    if image_data:
                        product.image.save(f"{slug}.jpg", ContentFile(image_data.read()), save=True)
                        self.stdout.write(f"  image: {prod_name}")
                    else:
                        self.stdout.write(self.style.WARNING(f"  no matching image found: {prod_name}"))
                    time.sleep(0.8)  # be gentle with the Commons API between products

        # Second pass: retry any product that still has no image, with a longer
        # pause first — most "no match" cases are transient rate-limiting, not
        # actually missing content.
        if fetch_images:
            still_missing = [p for p in created_products if not p.image]
            if still_missing:
                self.stdout.write(f"Retrying {len(still_missing)} product(s) without images...")
                time.sleep(3)
                for product in still_missing:
                    image_data = fetch_relevant_image(product.name, FALLBACK_KEYWORDS.get(product.name))
                    if image_data:
                        product.image.save(f"{product.slug}.jpg", ContentFile(image_data.read()), save=True)
                        self.stdout.write(f"  image (retry): {product.name}")
                    else:
                        self.stdout.write(self.style.WARNING(f"  still no image: {product.name}"))
                    time.sleep(1)

        total = Product.objects.count()
        self.stdout.write(self.style.SUCCESS(f"Done. {total} products across {Category.objects.count()} categories."))