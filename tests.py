"""تست‌های خودکار فروشگاه — اجرا: python tests.py

پوشش: صفحات عمومی، احراز هویت، سبد خرید، ثبت سفارش، پرداخت،
پنل مدیریت (CRUD)، و صحت اتمیک بودن سفارش.
"""
import os
import re
import sys
import tempfile
import threading

os.environ.setdefault("FLASK_ENV", "testing")

from app import create_app
from database import get_db

PASS, FAIL = 0, 0
ERRORS = []


def check(name, cond, info=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        ERRORS.append((name, info))
        print(f"  ✗ {name} {info}")


def csrf(client):
    html = client.get("/login").data.decode()
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""


def main():
    app = create_app()
    app.config.update(TESTING=True)

    with app.app_context():
        db = get_db()
        db.execute("UPDATE products SET stock=50 WHERE id=1")
        db.execute("DELETE FROM cart_items")
        db.commit()

    print("\n=== ۱. صفحات عمومی ===")
    c = app.test_client()
    for name, url in [
        ("صفحه اصلی", "/"), ("لیست محصولات", "/products"),
        ("فیلتر دسته", "/products?category=rice"),
        ("جستجو", "/products?q=برنج"), ("صفحه محصول", "/product/برنج-هاشمی-ممتاز-۵-کیلویی"),
        ("سبد خالی", "/cart"), ("ورود", "/login"), ("ثبت‌نام", "/register"),
        ("درباره", "/about"), ("تماس", "/contact"), ("قوانین", "/terms"),
    ]:
        r = c.get(url)
        check(name, r.status_code == 200, f"status={r.status_code}")

    check("صفحه ۴۰۴", c.get("/no-such-page").status_code == 404)
    check("API پیشنهاد جستجو", c.get("/api/search-suggestions?q=برنج").is_json)
    check("API تعداد سبد", c.get("/api/cart-count").is_json)
    check("دسترسی ادمین بدون ورود", c.get("/admin/").status_code == 403)

    print("\n=== ۲. سبد خرید و CSRF ===")
    r = c.post("/api/cart/add", data={"product_id": 1, "quantity": 2})
    check("رد POST بدون CSRF", r.status_code == 400)

    tok = csrf(c)
    r = c.post("/api/cart/add", data={"product_id": 1, "quantity": 2, "csrf_token": tok})
    d = r.get_json()
    check("افزودن به سبد", d and d["ok"] and d["count"] == 2, str(d))
    r = c.post("/api/cart/add", data={"product_id": 999999, "quantity": 1, "csrf_token": tok})
    check("محصول ناموجود رد شود", not r.get_json()["ok"])

    print("\n=== ۳. ثبت‌نام و ورود ===")
    import random
    uname = f"user{random.randint(100000, 999999)}"
    r = c.post("/register", data={
        "username": uname, "email": uname + "@test.local", "phone": "09120000001",
        "password": "test123", "confirm_password": "test123", "csrf_token": tok,
    }, follow_redirects=False)
    check("ثبت‌نام موفق", r.status_code == 302, f"status={r.status_code}")
    check("کاربر واردشده به ثبت‌نام هدایت شود", c.get("/register").status_code == 302)

    fresh = app.test_client()
    ftok = csrf(fresh)
    r = fresh.post("/login", data={"identifier": uname, "password": "wrongpass",
                                   "csrf_token": ftok}, follow_redirects=True)
    check("رمز اشتباه رد شود", r.status_code == 200 and "اشتباه".encode() in r.data)
    r = fresh.post("/login", data={"identifier": uname, "password": "test123",
                                   "csrf_token": ftok}, follow_redirects=True)
    check("ورود با رمز صحیح", r.status_code == 200)

    print("\n=== ۴. تسویه حساب و پرداخت ===")
    r = c.post("/checkout", data={
        "name": "کاربر تست", "phone": "09121234567", "province": "تهران",
        "city": "تهران", "address": "خیابان تست پلاک ۱", "payment_method": "online",
        "coupon_code": "ARMIN10", "csrf_token": tok,
    }, follow_redirects=False)
    loc = r.headers.get("Location", "")
    check("انتقال به درگاه", "/payment/" in loc, loc)
    order_id = loc.rstrip("/").split("/")[-1]

    r = c.post(f"/payment/{order_id}/pay", data={"csrf_token": tok}, follow_redirects=True)
    check("پرداخت موفق", r.status_code == 200)
    r = c.get("/orders")
    check("سفارش در لیست من", "AR-".encode() in r.data)
    r = c.get("/profile")
    check("پروفایل", r.status_code == 200)

    print("\n=== ۵. کوپن و اعتبارسنجی ===")
    from models import validate_coupon
    with app.app_context():
        disc, err = validate_coupon("ARMIN10", 10_000_000)
        check("کوپن درصدی", err is None and disc == 1_000_000, f"{disc}/{err}")
        disc, err = validate_coupon("ARMIN10", 100)
        check("کوپن زیر حداقل خرید رد شود", err is not None)
        disc, err = validate_coupon("NOPE123", 10_000_000)
        check("کوپن ناموجود رد شود", err is not None)

    print("\n=== ۶. پنل مدیریت ===")
    admin = app.test_client()
    atok = csrf(admin)
    r = admin.post("/admin/login", data={"identifier": "admin", "password": "admin123",
                                         "csrf_token": atok})
    check("ورود ادمین", r.status_code == 302)

    for name, url in [
        ("داشبورد", "/admin/"), ("محصولات", "/admin/products"),
        ("محصول جدید", "/admin/products/new"), ("ویرایش محصول", "/admin/products/1/edit"),
        ("دسته‌بندی‌ها", "/admin/categories"), ("بنرها", "/admin/banners"),
        ("سفارش‌ها", "/admin/orders"), ("جزئیات سفارش", f"/admin/orders/{order_id}"),
        ("نظرات", "/admin/comments"), ("کاربران", "/admin/users"),
        ("کوپن‌ها", "/admin/coupons"), ("تنظیمات", "/admin/settings"),
        ("API اعلان‌ها", "/admin/api/notifications"),
    ]:
        r = admin.get(url)
        check(name, r.status_code == 200, f"status={r.status_code}")

    print("\n=== ۷. CRUD ادمین ===")
    r = admin.post("/admin/products/new", data={
        "name": "محصول تستی", "price": "1000000", "stock": "7",
        "category_id": "1", "is_active": "1", "csrf_token": atok,
    }, follow_redirects=True)
    check("ایجاد محصول", r.status_code == 200 and "محصول تستی".encode() in r.data)

    with app.app_context():
        row = get_db().execute("SELECT id FROM products WHERE name='محصول تستی'").fetchone()
        new_pid = row["id"] if row else None
    check("محصول در DB ذخیره شد", new_pid is not None)

    r = admin.post(f"/admin/products/{new_pid}/edit", data={
        "name": "محصول تستی ویرایش‌شده", "price": "1200000", "stock": "9",
        "category_id": "1", "is_active": "1", "csrf_token": atok,
    }, follow_redirects=True)
    check("ویرایش محصول", "ویرایش‌شده".encode() in r.data)

    r = admin.post(f"/admin/products/{new_pid}/delete", data={"csrf_token": atok},
                   follow_redirects=True)
    check("حذف محصول", r.status_code == 200)

    r = admin.post("/admin/categories/new", data={
        "name": "دسته تستی", "csrf_token": atok}, follow_redirects=True)
    check("ایجاد دسته‌بندی", "دسته تستی".encode() in r.data)

    r = admin.post("/admin/coupons/new", data={
        "code": "TESTCODE", "discount_type": "percent", "discount_value": "15",
        "min_amount": "0", "is_active": "1", "csrf_token": atok,
    }, follow_redirects=True)
    check("ایجاد کوپن", "TESTCODE".encode() in r.data)

    r = admin.post(f"/admin/orders/{order_id}/status", data={
        "status": "shipped", "csrf_token": atok}, follow_redirects=True)
    check("تغییر وضعیت سفارش", "\u0627\u0631\u0633\u0627\u0644" in r.data.decode())

    r = admin.post("/admin/settings", data={
        "site_name": "آرمین‌استور", "site_tagline": "فروشگاه تخصصی برنج، حبوبات، زعفران و چای",
        "shipping_cost": "350000", "support_phone": "۰۲۱-۹۱۰۰۹۱۰۰",
        "support_email": "support@armin-store.ir", "about_text": "متن تست",
        "csrf_token": atok,
    }, follow_redirects=True)
    check("ذخیره تنظیمات", r.status_code == 200)

    print("\n=== ۸. امنیت ===")
    r = admin.post("/admin/coupons/new", data={"code": "NOCSRF"})
    check("ادمین بدون CSRF رد شود", r.status_code == 400)

    guest = app.test_client()
    check("گفتن دسترسی به پنل کاربر عادی", guest.get("/admin/products").status_code == 403)

    print("\n=== ۹. بررسی همزمانی سفارش (بدون فروش بیش از موجودی) ===")
    with app.app_context():
        db = get_db()
        db.execute("UPDATE products SET stock=5 WHERE id=1")
        db.commit()

    results = []

    def place_order(i):
        with app.app_context():
            from models import create_order
            item = [{"product_id": 1, "product_name": "برنج هاشمی", "product_image": None,
                     "price": 1000, "quantity": 2, "total": 2000}]
            data = {"order_number": f"TEST-{i}-{threading.get_ident()}",
                    "user_id": None, "customer_name": "تست", "customer_phone": "0912",
                    "customer_email": None, "province": "تهران", "city": "تهران",
                    "address": "x", "postal_code": None, "notes": None,
                    "status": "paid", "payment_method": "online", "subtotal": 2000,
                    "shipping_cost": 0, "discount": 0, "total": 2000, "coupon_code": None}
            oid, err = create_order(data, item)
            results.append(err is None)

    threads = [threading.Thread(target=place_order, args=(i,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    with app.app_context():
        final_stock = get_db().execute("SELECT stock FROM products WHERE id=1").fetchone()["stock"]
    sold = sum(1 for ok in results if ok)
    check("موجودی منفی نشود", final_stock >= 0, f"stock={final_stock}")
    check("تعداد سفارش‌های موفق منطقی باشد", sold <= 2, f"sold={sold}, stock={final_stock}")

    with app.app_context():
        db = get_db()
        db.execute("UPDATE products SET stock=50 WHERE id=1")
        db.commit()

    print("\n" + "=" * 50)
    print(f"نتیجه: {PASS} موفق، {FAIL} ناموفق")
    if ERRORS:
        for e in ERRORS:
            print("  ✗", e[0], e[1])
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
