"""ساخت داده‌های اولیه برای تست و شروع کار.

اجرا:  python seed.py
کاربر ادمین:  admin / admin123
"""
import os
import random
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from app import create_app
from database import get_db
from utils import slugify

app = create_app()
ctx = app.app_context()
ctx.push()

db = get_db()

# ---------------------------------------------------------------- تنظیمات
settings = {
    "site_name": "آرمین‌استور",
    "site_tagline": "خرید آنلاین با تجربه‌ای متفاوت",
    "shipping_cost": "350000",
    "support_phone": "۰۲۱-۹۱۰۰۹۱۰۰",
    "support_email": "support@armin-store.ir",
    "about_text": "آرمین‌استور با هدف ارائه تجربه‌ای متفاوت از خرید آنلاین راه‌اندازی شده است. "
                  "کیفیت، اصالت کالا و پشتیبانی واقعی، سه اصل همیشگی ماست.",
}
for k, v in settings.items():
    db.execute(
        "INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=?",
        (k, v, v),
    )

# ---------------------------------------------------------------- کاربر ادمین
db.execute(
    "INSERT OR IGNORE INTO users (username, email, phone, password_hash, role) "
    "VALUES (?,?,?,?,?)",
    ("admin", "admin@armin-store.ir", "09120000000",
     generate_password_hash("admin123"), "admin"),
)
# کاربر نمونه مشتری
db.execute(
    "INSERT OR IGNORE INTO users (username, email, phone, password_hash, role) "
    "VALUES (?,?,?,?,?)",
    ("customer", "customer@example.com", "09121111111",
     generate_password_hash("123456"), "customer"),
)

# ---------------------------------------------------------------- دسته‌بندی‌ها
categories = [
    ("کالای دیجیتال", "digital", "موبایل، لپ‌تاپ، گجت و لوازم جانبی"),
    ("پوشاک", "fashion", "لباس، کفش و پوشیدنی‌های روزمره"),
    ("اکسسوری", "accessories", "کیف، عینک، ساعت و زیورآلات"),
    ("خانه و آشپزخانه", "home", "وسایل کاربردی خانه و آشپزخانه"),
    ("زیبایی و سلامت", "beauty", "عطر، لوازم آرایشی و بهداشتی"),
]
cat_ids = {}
for i, (name, slug, desc) in enumerate(categories):
    cur = db.execute(
        "INSERT OR IGNORE INTO categories (name, slug, description, sort_order) VALUES (?,?,?,?)",
        (name, slug, desc, i),
    )
    row = db.execute("SELECT id FROM categories WHERE slug=?", (slug,)).fetchone()
    cat_ids[slug] = row["id"]

# ---------------------------------------------------------------- محصولات
# (نام، دسته، قیمت، قیمت تخفیف، موجودی، تصویر، توضیح کوتاه، ویژه)
products = [
    ("هدفون بی‌سیم پرو", "digital", 48500000, 39900000, 24, "products/headphones.jpg",
     "حذف نویز فعال، ۴۰ ساعت شارژدهی و صدای استودیویی.", 1),
    ("ساعت هوشمند اولترا", "digital", 62000000, None, 15, "products/smartwatch.jpg",
     "صفحه AMOLED، GPS دوگانه و سنسورهای کامل سلامتی.", 1),
    ("کفش رانینگ ایرفلکس", "fashion", 32000000, 26500000, 40, "products/sneakers.jpg",
     "سبک، تنفس‌پذیر و مناسب دویدن‌های طولانی.", 1),
    ("کوله‌پشتی چرم طبیعی", "accessories", 45000000, None, 12, "products/backpack.jpg",
     "چرم گاوی دست‌دوز با جیب لپ‌تاپ ۱۵ اینچی.", 0),
    ("عینک آفتابی کلاسیک", "accessories", 18500000, 14900000, 30, "products/sunglasses.jpg",
     "فریم لاک‌پشتی با عدسی UV400 پلاریزه.", 0),
    ("عطر ادکلن کهربا", "beauty", 54000000, None, 18, "products/perfume.jpg",
     "رایحه گرم کهربا و وانیل، ماندگاری ۱۲ ساعته.", 1),
    ("کتری برقی مینیمال", "home", 15800000, 12900000, 50, "products/kettle.jpg",
     "بدنه استیل مات با دسته چوبی، ۱.۷ لیتری.", 0),
    ("چراغ رومیزی برنجی", "home", 27500000, None, 9, "products/lamp.jpg",
     "نور گرم قابل تنظیم با پایه برنجی.", 0),
    ("بطری استیل عایق‌دار", "home", 8900000, 6900000, 80, "products/bottle.jpg",
     "حفظ دما تا ۲۴ ساعت، ۷۵۰ میلی‌لیتر.", 0),
    ("کیف پول چرم دست‌دوز", "accessories", 12500000, 9900000, 35, "products/wallet.jpg",
     "چرم طبیعی با ۸ جای کارت و جیب سکه.", 0),
]

product_ids = []
for name, cat_slug, price, discount, stock, image, short, featured in products:
    slug = slugify(name)
    cur = db.execute(
        "INSERT OR IGNORE INTO products (name, slug, sku, short_desc, description, price, "
        "discount_price, stock, category_id, image, is_featured, views) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (name, slug, f"AR-{random.randint(1000, 9999)}", short,
         short + " محصولی با کیفیت تضمینی، دارای گارانتی اصالت و ۷ روز مهلت بازگشت کالا.",
         price, discount, stock, cat_ids[cat_slug], image, featured,
         random.randint(50, 900)),
    )
    row = db.execute("SELECT id FROM products WHERE slug=?", (slug,)).fetchone()
    product_ids.append(row["id"])

# مشخصات فنی نمونه برای دو محصول اول
specs = [
    (product_ids[0], "برند", "آرمین‌صدا"),
    (product_ids[0], "مدل", "Pro X2"),
    (product_ids[0], "شارژدهی", "۴۰ ساعت"),
    (product_ids[0], "بلوتوث", "نسخه ۵.۳"),
    (product_ids[1], "صفحه نمایش", "AMOLED دو اینچی"),
    (product_ids[1], "ضد آب", "IP68"),
    (product_ids[1], "باتری", "۷ روز"),
]
if db.execute("SELECT COUNT(*) c FROM product_specs").fetchone()["c"] == 0:
    for pid, k, v in specs:
            db.execute(
            "INSERT INTO product_specs (product_id, spec_key, spec_value) VALUES (?,?,?)",
            (pid, k, v),
        )

# ---------------------------------------------------------------- بنرها
if db.execute("SELECT COUNT(*) c FROM banners").fetchone()["c"] == 0:
    db.execute(
    "INSERT INTO banners (title, subtitle, image, link, position, sort_order) "
    "VALUES (?,?,?,?,?,?)",
    ("جشنواره تابستانه", "تا ۳۰٪ تخفیف روی کالای دیجیتال", "banners/hero.svg",
     "/products?category=digital", "hero", 1),
    )
    db.execute(
    "INSERT INTO banners (title, subtitle, image, link, position, sort_order) "
    "VALUES (?,?,?,?,?,?)",
        ("جدیدترین‌ها رسید", "مجموعه جدید اکسسوری چرم", "banners/promo.svg",
         "/products?category=accessories", "promo", 1),
    )

# ---------------------------------------------------------------- کوپن‌ها
db.execute(
    "INSERT OR IGNORE INTO coupons (code, discount_type, discount_value, min_amount, max_uses) "
    "VALUES (?,?,?,?,?)",
    ("ARMIN10", "percent", 10, 5000000, 100),
)
db.execute(
    "INSERT OR IGNORE INTO coupons (code, discount_type, discount_value, min_amount, max_uses) "
    "VALUES (?,?,?,?,?)",
    ("WELCOME500", "fixed", 500000, 10000000, 50),
)

# ---------------------------------------------------------------- نظرات نمونه
existing_comments = db.execute("SELECT COUNT(*) c FROM comments").fetchone()["c"]
sample_comments = [
    (product_ids[0], "سارا محمدی", 5, "کیفیت صدا فوق‌العاده‌ست، دقیقاً همون چیزی بود که انتظار داشتم."),
    (product_ids[0], "علی رضایی", 4, "بسته‌بندی عالی و ارسال سریع. باتریش واقعاً ۴۰ ساعته."),
    (product_ids[2], "مریم کریمی", 5, "خیلی سبک و راحته، برای پیاده‌روی روزانه عالیه."),
    (product_ids[5], "رضا احمدی", 5, "رایحه‌ش ماندگاری بالایی داره، حتماً دوباره می‌خرم."),
]
if existing_comments == 0:
    for pid, name, rating, text in sample_comments:
        db.execute(
            "INSERT INTO comments (product_id, name, rating, text, status) VALUES (?,?,?,?,?)",
            (pid, name, rating, text, "approved"),
        )

# به‌روزرسانی امتیاز محصولات بر اساس نظرات
for pid in product_ids:
    agg = db.execute(
        "SELECT COALESCE(AVG(rating),0) a, COUNT(*) c FROM comments "
        "WHERE product_id=? AND status='approved'", (pid,)
    ).fetchone()
    db.execute(
        "UPDATE products SET rating=?, rating_count=? WHERE id=?",
        (round(agg["a"], 1), agg["c"], pid),
    )

# ---------------------------------------------------------------- سفارش‌های نمونه برای داشبورد
existing_orders = db.execute("SELECT COUNT(*) c FROM orders").fetchone()["c"]
statuses = ["paid", "processing", "shipped", "delivered", "delivered", "paid"]
names = ["سارا محمدی", "علی رضایی", "مریم کریمی", "رضا احمدی", "زهرا موسوی", "حسین نادری"]
for i in range(6):
    if existing_orders:
        break
    created = (datetime.utcnow() - timedelta(days=random.randint(0, 13))).strftime(
        "%Y-%m-%d %H:%M:%S")
    order_number = f"AR-{100000 + i}"
    chosen = random.sample(product_ids, k=random.randint(1, 3))
    subtotal = 0
    items_data = []
    for pid in chosen:
        p = db.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        price = p["discount_price"] or p["price"]
        qty = random.randint(1, 2)
        subtotal += price * qty
        items_data.append((pid, p["name"], p["image"], price, qty, price * qty))
    total = subtotal + 350000
    cur = db.execute(
        "INSERT INTO orders (order_number, customer_name, customer_phone, province, city, "
        "address, status, payment_method, subtotal, shipping_cost, total, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (order_number, names[i], f"0912{random.randint(1000000, 9999999)}",
         "تهران", "تهران", "خیابان نمونه، پلاک ۱۲", statuses[i], "online",
         subtotal, 350000, total, created),
    )
    oid = cur.lastrowid
    for pid, pname, pimg, price, qty, line_total in items_data:
        db.execute(
            "INSERT INTO order_items (order_id, product_id, product_name, product_image, "
            "price, quantity, total) VALUES (?,?,?,?,?,?,?)",
            (oid, pid, pname, pimg, price, qty, line_total),
        )

# بازدیدهای نمونه برای آمار
if db.execute("SELECT COUNT(*) c FROM page_views").fetchone()["c"] == 0:
    for _ in range(120):
        created = (datetime.utcnow() - timedelta(days=random.randint(0, 13))).strftime(
            "%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT INTO page_views (path, created_at) VALUES (?,?)",
            (random.choice(["/", "/products", "/product/x"]), created),
        )

db.commit()
print("داده‌های اولیه با موفقیت ساخته شد.")
print("ورود ادمین:  admin / admin123")
print("ورود مشتری نمونه:  customer / 123456")
