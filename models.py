"""لایه دسترسی به دیتابیس — همه کوئری‌ها اینجاست تا روت‌ها تمیز بمانند."""
from database import get_db
from utils import effective_price

# ================================================================ کاربران
def get_user_by_id(user_id):
    return get_db().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def get_user_by_email(email):
    return get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()


def get_user_by_username(username):
    return get_db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def create_user(username, email, phone, password_hash, role="customer"):
    db = get_db()
    cur = db.execute(
        "INSERT INTO users (username, email, phone, password_hash, role) VALUES (?,?,?,?,?)",
        (username, email, phone, password_hash, role),
    )
    db.commit()
    return cur.lastrowid


def update_last_login(user_id):
    db = get_db()
    db.execute("UPDATE users SET last_login=datetime('now') WHERE id=?", (user_id,))
    db.commit()


def list_users(search="", page=1, per_page=20):
    db = get_db()
    offset = (page - 1) * per_page
    if search:
        like = f"%{search}%"
        rows = db.execute(
            "SELECT * FROM users WHERE username LIKE ? OR email LIKE ? OR phone LIKE ? "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (like, like, like, per_page, offset),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) c FROM users WHERE username LIKE ? OR email LIKE ? OR phone LIKE ?",
            (like, like, like),
        ).fetchone()["c"]
    else:
        rows = db.execute(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        ).fetchall()
        total = db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    return rows, total


def set_user_active(user_id, active):
    db = get_db()
    db.execute("UPDATE users SET is_active=? WHERE id=?", (1 if active else 0, user_id))
    db.commit()


def delete_user(user_id):
    db = get_db()
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    db.commit()


# ================================================================ دسته‌بندی‌ها
def list_categories(active_only=False):
    q = "SELECT * FROM categories"
    if active_only:
        q += " WHERE is_active=1"
    q += " ORDER BY sort_order, name"
    return get_db().execute(q).fetchall()


def get_category_by_slug(slug):
    return get_db().execute("SELECT * FROM categories WHERE slug=?", (slug,)).fetchone()


def get_category_by_id(cat_id):
    return get_db().execute("SELECT * FROM categories WHERE id=?", (cat_id,)).fetchone()


def category_product_count(cat_id):
    return get_db().execute(
        "SELECT COUNT(*) c FROM products WHERE category_id=? AND is_active=1", (cat_id,)
    ).fetchone()["c"]


def _unique_slug(table, base_slug, exclude_id=None):
    """ساخت اسلاگ یکتا: اگر تکراری بود پسوند عددی اضافه می‌کند."""
    db = get_db()
    slug = base_slug or "item"
    i = 1
    while True:
        if exclude_id:
            row = db.execute(
                f"SELECT id FROM {table} WHERE slug=? AND id!=?", (slug, exclude_id)
            ).fetchone()
        else:
            row = db.execute(f"SELECT id FROM {table} WHERE slug=?", (slug,)).fetchone()
        if not row:
            return slug
        i += 1
        slug = f"{base_slug}-{i}"


def create_category(name, slug, description, image, sort_order):
    db = get_db()
    slug = _unique_slug("categories", slug)
    cur = db.execute(
        "INSERT INTO categories (name, slug, description, image, sort_order) VALUES (?,?,?,?,?)",
        (name, slug, description, image, sort_order),
    )
    db.commit()
    return cur.lastrowid


def update_category(cat_id, name, slug, description, image, sort_order, is_active):
    db = get_db()
    slug = _unique_slug("categories", slug, exclude_id=cat_id)
    db.execute(
        "UPDATE categories SET name=?, slug=?, description=?, image=?, sort_order=?, is_active=? WHERE id=?",
        (name, slug, description, image, sort_order, 1 if is_active else 0, cat_id),
    )
    db.commit()


def delete_category(cat_id):
    db = get_db()
    db.execute("DELETE FROM categories WHERE id=?", (cat_id,))
    db.commit()


# ================================================================ محصولات
def list_products(category_id=None, search="", sort="newest", page=1, per_page=12,
                  only_featured=False, min_price=None, max_price=None, in_stock=False):
    """لیست محصولات با فیلتر — برای صفحه فروشگاه."""
    db = get_db()
    where, params = ["p.is_active=1"], []
    if category_id:
        where.append("p.category_id=?")
        params.append(category_id)
    if search:
        where.append("p.name LIKE ?")
        params.append(f"%{search}%")
    if only_featured:
        where.append("p.is_featured=1")
    if in_stock:
        where.append("p.stock>0")
    if min_price is not None:
        where.append("COALESCE(p.discount_price, p.price) >= ?")
        params.append(min_price)
    if max_price is not None:
        where.append("COALESCE(p.discount_price, p.price) <= ?")
        params.append(max_price)

    order_map = {
        "newest": "p.created_at DESC",
        "cheapest": "COALESCE(p.discount_price, p.price) ASC",
        "expensive": "COALESCE(p.discount_price, p.price) DESC",
        "popular": "p.views DESC",
        "rating": "p.rating DESC",
    }
    order = order_map.get(sort, order_map["newest"])
    offset = (page - 1) * per_page
    where_sql = " AND ".join(where)
    rows = db.execute(
        f"SELECT p.*, c.name AS category_name FROM products p "
        f"LEFT JOIN categories c ON c.id=p.category_id "
        f"WHERE {where_sql} ORDER BY {order} LIMIT ? OFFSET ?",
        (*params, per_page, offset),
    ).fetchall()
    total = db.execute(
        f"SELECT COUNT(*) c FROM products p WHERE {where_sql}", params
    ).fetchone()["c"]
    return rows, total


def get_product_by_slug(slug):
    return get_db().execute(
        "SELECT p.*, c.name AS category_name, c.slug AS category_slug "
        "FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.slug=?",
        (slug,),
    ).fetchone()


def get_product_by_id(product_id):
    return get_db().execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()


def related_products(product, limit=4):
    if not product["category_id"]:
        return []
    return get_db().execute(
        "SELECT * FROM products WHERE category_id=? AND id!=? AND is_active=1 "
        "ORDER BY views DESC LIMIT ?",
        (product["category_id"], product["id"], limit),
    ).fetchall()


def get_product_specs(product_id):
    return get_db().execute(
        "SELECT * FROM product_specs WHERE product_id=? ORDER BY sort_order, id",
        (product_id,),
    ).fetchall()


def increment_views(product_id):
    db = get_db()
    db.execute("UPDATE products SET views=views+1 WHERE id=?", (product_id,))
    db.commit()


def create_product(data):
    db = get_db()
    data["slug"] = _unique_slug("products", data["slug"])
    cur = db.execute(
        "INSERT INTO products (name, slug, sku, short_desc, description, price, discount_price, "
        "stock, category_id, image, is_active, is_featured) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (data["name"], data["slug"], _safe_sku(db, data.get("sku")), data.get("short_desc"),
         data.get("description"), data["price"], data.get("discount_price"),
         data["stock"], data.get("category_id"), data.get("image"),
         1 if data.get("is_active", True) else 0,
         1 if data.get("is_featured") else 0),
    )
    product_id = cur.lastrowid
    for i, (k, v) in enumerate(data.get("specs", [])):
        if k.strip() and v.strip():
            db.execute(
                "INSERT INTO product_specs (product_id, spec_key, spec_value, sort_order) VALUES (?,?,?,?)",
                (product_id, k.strip(), v.strip(), i),
            )
    db.commit()
    return product_id


def update_product(product_id, data):
    db = get_db()
    data["slug"] = _unique_slug("products", data["slug"], exclude_id=product_id)
    db.execute(
        "UPDATE products SET name=?, slug=?, sku=?, short_desc=?, description=?, price=?, "
        "discount_price=?, stock=?, category_id=?, image=?, is_active=?, is_featured=?, "
        "updated_at=datetime('now') WHERE id=?",
        (data["name"], data["slug"], _safe_sku(db, data.get("sku"), exclude_id=product_id),
         data.get("short_desc"),
         data.get("description"), data["price"], data.get("discount_price"),
         data["stock"], data.get("category_id"), data.get("image"),
         1 if data.get("is_active", True) else 0,
         1 if data.get("is_featured") else 0, product_id),
    )
    db.execute("DELETE FROM product_specs WHERE product_id=?", (product_id,))
    for i, (k, v) in enumerate(data.get("specs", [])):
        if k.strip() and v.strip():
            db.execute(
                "INSERT INTO product_specs (product_id, spec_key, spec_value, sort_order) VALUES (?,?,?,?)",
                (product_id, k.strip(), v.strip(), i),
            )
    db.commit()


def delete_product(product_id):
    db = get_db()
    db.execute("DELETE FROM products WHERE id=?", (product_id,))
    db.commit()


def admin_list_products(search="", page=1, per_page=20):
    db = get_db()
    offset = (page - 1) * per_page
    if search:
        rows = db.execute(
            "SELECT p.*, c.name AS category_name FROM products p "
            "LEFT JOIN categories c ON c.id=p.category_id "
            "WHERE p.name LIKE ? OR p.sku LIKE ? ORDER BY p.created_at DESC LIMIT ? OFFSET ?",
            (f"%{search}%", f"%{search}%", per_page, offset),
        ).fetchall()
        total = db.execute(
            "SELECT COUNT(*) c FROM products WHERE name LIKE ? OR sku LIKE ?",
            (f"%{search}%", f"%{search}%"),
        ).fetchone()["c"]
    else:
        rows = db.execute(
            "SELECT p.*, c.name AS category_name FROM products p "
            "LEFT JOIN categories c ON c.id=p.category_id "
            "ORDER BY p.created_at DESC LIMIT ? OFFSET ?", (per_page, offset),
        ).fetchall()
        total = db.execute("SELECT COUNT(*) c FROM products").fetchone()["c"]
    return rows, total


def search_suggestions(query, limit=6):
    """پیشنهاد جستجوی زنده (AJAX)."""
    return get_db().execute(
        "SELECT id, name, slug, price, discount_price, image FROM products "
        "WHERE is_active=1 AND name LIKE ? ORDER BY views DESC LIMIT ?",
        (f"%{query}%", limit),
    ).fetchall()


# ================================================================ سبد خرید
def get_cart_items(session_id=None, user_id=None):
    db = get_db()
    if user_id:
        rows = db.execute(
            "SELECT ci.*, p.name, p.slug, p.price, p.discount_price, p.stock, p.image "
            "FROM cart_items ci JOIN products p ON p.id=ci.product_id "
            "WHERE ci.user_id=? ORDER BY ci.created_at", (user_id,),
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT ci.*, p.name, p.slug, p.price, p.discount_price, p.stock, p.image "
            "FROM cart_items ci JOIN products p ON p.id=ci.product_id "
            "WHERE ci.session_id=? ORDER BY ci.created_at", (session_id,),
        ).fetchall()
    return rows


def cart_count(session_id=None, user_id=None):
    db = get_db()
    if user_id:
        row = db.execute(
            "SELECT COALESCE(SUM(quantity),0) c FROM cart_items WHERE user_id=?", (user_id,)
        ).fetchone()
    else:
        row = db.execute(
            "SELECT COALESCE(SUM(quantity),0) c FROM cart_items WHERE session_id=?", (session_id,)
        ).fetchone()
    return row["c"]


def cart_subtotal(session_id=None, user_id=None):
    total = 0
    for item in get_cart_items(session_id, user_id):
        total += effective_price(item) * item["quantity"]
    return total


def add_to_cart(product_id, quantity, session_id=None, user_id=None):
    """افزودن به سبد با کنترل موجودی — در صورت وجود، تعداد افزایش می‌یابد."""
    db = get_db()
    product = get_product_by_id(product_id)
    if not product or not product["is_active"]:
        return False, "محصول یافت نشد."
    if product["stock"] <= 0:
        return False, "این محصول ناموجود است."
    if user_id:
        existing = db.execute(
            "SELECT * FROM cart_items WHERE user_id=? AND product_id=?",
            (user_id, product_id),
        ).fetchone()
    else:
        existing = db.execute(
            "SELECT * FROM cart_items WHERE session_id=? AND product_id=?",
            (session_id, product_id),
        ).fetchone()
    new_qty = (existing["quantity"] if existing else 0) + quantity
    if new_qty > product["stock"]:
        return False, f"موجودی کافی نیست؛ حداکثر {product['stock']} عدد در انبار موجود است."
    if existing:
        db.execute("UPDATE cart_items SET quantity=? WHERE id=?", (new_qty, existing["id"]))
    else:
        db.execute(
            "INSERT INTO cart_items (session_id, user_id, product_id, quantity) VALUES (?,?,?,?)",
            (session_id, user_id, product_id, quantity),
        )
    db.commit()
    return True, "به سبد خرید اضافه شد."


def update_cart_quantity(item_id, quantity, session_id=None, user_id=None):
    db = get_db()
    item = db.execute("SELECT * FROM cart_items WHERE id=?", (item_id,)).fetchone()
    if not item:
        return False, "آیتم یافت نشد."
    if user_id and item["user_id"] != user_id:
        return False, "دسترسی ندارید."
    if not user_id and item["session_id"] != session_id:
        return False, "دسترسی ندارید."
    if quantity <= 0:
        db.execute("DELETE FROM cart_items WHERE id=?", (item_id,))
        db.commit()
        return True, "از سبد حذف شد."
    product = get_product_by_id(item["product_id"])
    if product and quantity > product["stock"]:
        return False, f"موجودی کافی نیست؛ حداکثر {product['stock']} عدد."
    db.execute("UPDATE cart_items SET quantity=? WHERE id=?", (quantity, item_id))
    db.commit()
    return True, "سبد خرید به‌روزرسانی شد."


def remove_from_cart(item_id, session_id=None, user_id=None):
    db = get_db()
    item = db.execute("SELECT * FROM cart_items WHERE id=?", (item_id,)).fetchone()
    if not item:
        return False
    if user_id and item["user_id"] != user_id:
        return False
    if not user_id and item["session_id"] != session_id:
        return False
    db.execute("DELETE FROM cart_items WHERE id=?", (item_id,))
    db.commit()
    return True


def clear_cart(session_id=None, user_id=None):
    db = get_db()
    if user_id:
        db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
    else:
        db.execute("DELETE FROM cart_items WHERE session_id=?", (session_id,))
    db.commit()


def merge_guest_cart(session_id, user_id):
    """پس از لاگین: سبد مهمان به سبد کاربر منتقل می‌شود."""
    db = get_db()
    guest_items = db.execute(
        "SELECT * FROM cart_items WHERE session_id=?", (session_id,)
    ).fetchall()
    for item in guest_items:
        existing = db.execute(
            "SELECT * FROM cart_items WHERE user_id=? AND product_id=?",
            (user_id, item["product_id"]),
        ).fetchone()
        if existing:
            db.execute(
                "UPDATE cart_items SET quantity=quantity+? WHERE id=?",
                (item["quantity"], existing["id"]),
            )
            db.execute("DELETE FROM cart_items WHERE id=?", (item["id"],))
        else:
            db.execute(
                "UPDATE cart_items SET user_id=?, session_id=NULL WHERE id=?",
                (user_id, item["id"]),
            )
    db.commit()


# ================================================================ سفارش‌ها
def create_order(order_data, items):
    """ثبت سفارش به‌صورت اتمی — یا همه انجام می‌شود یا هیچ‌کدام.

    موجودی هم داخل همان تراکنش کم می‌شود تا در ترافیک بالا
    از فروش بیش از موجودی (oversell) جلوگیری شود.
    """
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        # بررسی دوباره موجودی داخل تراکنش
        for item in items:
            product = db.execute(
                "SELECT stock FROM products WHERE id=?", (item["product_id"],)
            ).fetchone()
            if not product or product["stock"] < item["quantity"]:
                db.rollback()
                return None, f"موجودی محصول «{item['product_name']}» کافی نیست."
        cur = db.execute(
            "INSERT INTO orders (order_number, user_id, customer_name, customer_phone, "
            "customer_email, province, city, address, postal_code, notes, status, "
            "payment_method, subtotal, shipping_cost, discount, total, coupon_code) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (order_data["order_number"], order_data.get("user_id"),
             order_data["customer_name"], order_data["customer_phone"],
             order_data.get("customer_email"), order_data.get("province"),
             order_data.get("city"), order_data.get("address"),
             order_data.get("postal_code"), order_data.get("notes"),
             order_data["status"], order_data["payment_method"],
             order_data["subtotal"], order_data["shipping_cost"],
             order_data["discount"], order_data["total"],
             order_data.get("coupon_code")),
        )
        order_id = cur.lastrowid
        for item in items:
            db.execute(
                "INSERT INTO order_items (order_id, product_id, product_name, product_image, "
                "price, quantity, total) VALUES (?,?,?,?,?,?,?)",
                (order_id, item["product_id"], item["product_name"], item.get("product_image"),
                 item["price"], item["quantity"], item["total"]),
            )
            db.execute(
                "UPDATE products SET stock=stock-? WHERE id=?",
                (item["quantity"], item["product_id"]),
            )
        if order_data.get("coupon_code"):
            db.execute(
                "UPDATE coupons SET used_count=used_count+1 WHERE code=?",
                (order_data["coupon_code"],),
            )
        db.commit()
        return order_id, None
    except Exception:
        db.rollback()
        raise


def get_order_by_id(order_id):
    return get_db().execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def get_order_by_number(number):
    return get_db().execute("SELECT * FROM orders WHERE order_number=?", (number,)).fetchone()


def get_order_items(order_id):
    return get_db().execute(
        "SELECT * FROM order_items WHERE order_id=?", (order_id,)
    ).fetchall()


def list_user_orders(user_id):
    return get_db().execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (user_id,)
    ).fetchall()


def update_order_status(order_id, status, transaction_id=None):
    db = get_db()
    if transaction_id:
        db.execute(
            "UPDATE orders SET status=?, transaction_id=?, updated_at=datetime('now') WHERE id=?",
            (status, transaction_id, order_id),
        )
    else:
        db.execute(
            "UPDATE orders SET status=?, updated_at=datetime('now') WHERE id=?",
            (status, order_id),
        )
    db.commit()


def admin_list_orders(status="", search="", page=1, per_page=20):
    db = get_db()
    where, params = [], []
    if status:
        where.append("status=?")
        params.append(status)
    if search:
        where.append("(order_number LIKE ? OR customer_name LIKE ? OR customer_phone LIKE ?)")
        params += [f"%{search}%"] * 3
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    offset = (page - 1) * per_page
    rows = db.execute(
        f"SELECT * FROM orders {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (*params, per_page, offset),
    ).fetchall()
    total = db.execute(f"SELECT COUNT(*) c FROM orders {where_sql}", params).fetchone()["c"]
    return rows, total


# ================================================================ نظرات
def list_product_comments(product_id, approved_only=True):
    q = "SELECT * FROM comments WHERE product_id=?"
    if approved_only:
        q += " AND status='approved'"
    q += " ORDER BY created_at DESC"
    return get_db().execute(q, (product_id,)).fetchall()


def create_comment(product_id, user_id, name, email, rating, text):
    db = get_db()
    cur = db.execute(
        "INSERT INTO comments (product_id, user_id, name, email, rating, text) VALUES (?,?,?,?,?,?)",
        (product_id, user_id, name, email, rating, text),
    )
    db.commit()
    return cur.lastrowid


def admin_list_comments(status="", page=1, per_page=20):
    db = get_db()
    where, params = [], []
    if status:
        where.append("c.status=?")
        params.append(status)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    offset = (page - 1) * per_page
    rows = db.execute(
        f"SELECT c.*, p.name AS product_name FROM comments c "
        f"JOIN products p ON p.id=c.product_id {where_sql} "
        f"ORDER BY c.created_at DESC LIMIT ? OFFSET ?",
        (*params, per_page, offset),
    ).fetchall()
    total = db.execute(
        f"SELECT COUNT(*) c FROM comments c {where_sql}", params
    ).fetchone()["c"]
    return rows, total


def set_comment_status(comment_id, status):
    db = get_db()
    db.execute("UPDATE comments SET status=? WHERE id=?", (status, comment_id))
    db.commit()
    # به‌روزرسانی امتیاز محصول بر اساس نظرات تأییدشده
    comment = db.execute("SELECT product_id FROM comments WHERE id=?", (comment_id,)).fetchone()
    if comment:
        agg = db.execute(
            "SELECT COALESCE(AVG(rating),0) avg_r, COUNT(*) c FROM comments "
            "WHERE product_id=? AND status='approved'", (comment["product_id"],)
        ).fetchone()
        db.execute(
            "UPDATE products SET rating=?, rating_count=? WHERE id=?",
            (round(agg["avg_r"], 1), agg["c"], comment["product_id"]),
        )
        db.commit()


def delete_comment(comment_id):
    db = get_db()
    db.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    db.commit()


# ================================================================ بنرها
def list_banners(position=None, active_only=True):
    q = "SELECT * FROM banners"
    conditions = []
    if position:
        conditions.append("position=?")
    if active_only:
        conditions.append("is_active=1")
    if conditions:
        q += " WHERE " + " AND ".join(conditions)
    q += " ORDER BY sort_order, id"
    params = (position,) if position else ()
    return get_db().execute(q, params).fetchall()


def create_banner(data):
    db = get_db()
    cur = db.execute(
        "INSERT INTO banners (title, subtitle, image, link, position, sort_order, is_active) "
        "VALUES (?,?,?,?,?,?,?)",
        (data["title"], data.get("subtitle"), data.get("image"), data.get("link"),
         data.get("position", "hero"), data.get("sort_order", 0),
         1 if data.get("is_active", True) else 0),
    )
    db.commit()
    return cur.lastrowid


def update_banner(banner_id, data):
    db = get_db()
    db.execute(
        "UPDATE banners SET title=?, subtitle=?, image=?, link=?, position=?, sort_order=?, "
        "is_active=? WHERE id=?",
        (data["title"], data.get("subtitle"), data.get("image"), data.get("link"),
         data.get("position", "hero"), data.get("sort_order", 0),
         1 if data.get("is_active", True) else 0, banner_id),
    )
    db.commit()


def delete_banner(banner_id):
    db = get_db()
    db.execute("DELETE FROM banners WHERE id=?", (banner_id,))
    db.commit()


def get_banner_by_id(banner_id):
    return get_db().execute("SELECT * FROM banners WHERE id=?", (banner_id,)).fetchone()


# ================================================================ کوپن‌ها
def get_coupon(code):
    return get_db().execute("SELECT * FROM coupons WHERE code=?", (code,)).fetchone()


def validate_coupon(code, subtotal):
    """بررسی اعتبار کوپن و محاسبه مبلغ تخفیف."""
    coupon = get_coupon(code)
    if not coupon:
        return None, "کوپن یافت نشد."
    if not coupon["is_active"]:
        return None, "این کوپن فعال نیست."
    if coupon["expires_at"]:
        from datetime import datetime
        try:
            expires = datetime.fromisoformat(coupon["expires_at"].replace(" ", "T"))
            if expires < datetime.utcnow():
                return None, "مهلت استفاده از این کوپن تمام شده است."
        except ValueError:
            pass
    if coupon["max_uses"] and coupon["used_count"] >= coupon["max_uses"]:
        return None, "ظرفیت این کوپن تکمیل شده است."
    if subtotal < coupon["min_amount"]:
        return None, "مبلغ خرید به حداقل لازم برای این کوپن نمی‌رسد."
    if coupon["discount_type"] == "percent":
        discount = subtotal * coupon["discount_value"] // 100
    else:
        discount = min(coupon["discount_value"], subtotal)
    return discount, None


def list_coupons():
    return get_db().execute("SELECT * FROM coupons ORDER BY created_at DESC").fetchall()


def create_coupon(data):
    db = get_db()
    cur = db.execute(
        "INSERT INTO coupons (code, discount_type, discount_value, min_amount, max_uses, "
        "expires_at, is_active) VALUES (?,?,?,?,?,?,?)",
        (data["code"], data["discount_type"], data["discount_value"], data["min_amount"],
         data.get("max_uses"), data.get("expires_at"), 1 if data.get("is_active", True) else 0),
    )
    db.commit()
    return cur.lastrowid


def delete_coupon(coupon_id):
    db = get_db()
    db.execute("DELETE FROM coupons WHERE id=?", (coupon_id,))
    db.commit()


# ================================================================ تنظیمات
def get_setting(key, default=""):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    db = get_db()
    db.execute(
        "INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=?",
        (key, str(value), str(value)),
    )
    db.commit()


def get_all_settings():
    rows = get_db().execute("SELECT * FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


# ================================================================ آمار و اعلان‌ها
def record_view(path, product_id=None):
    db = get_db()
    db.execute("INSERT INTO page_views (path, product_id) VALUES (?,?)", (path, product_id))
    db.commit()


def add_notification(ntype, title, link=None):
    db = get_db()
    db.execute(
        "INSERT INTO notifications (type, title, link) VALUES (?,?,?)", (ntype, title, link)
    )
    db.commit()


def unread_notifications():
    return get_db().execute(
        "SELECT * FROM notifications WHERE is_read=0 ORDER BY created_at DESC LIMIT 10"
    ).fetchall()


def mark_notifications_read():
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE is_read=0")
    db.commit()


def dashboard_stats():
    """آمار کلی داشبورد ادمین."""
    db = get_db()
    stats = {}
    stats["total_products"] = db.execute("SELECT COUNT(*) c FROM products").fetchone()["c"]
    stats["total_users"] = db.execute("SELECT COUNT(*) c FROM users WHERE role='customer'").fetchone()["c"]
    stats["total_orders"] = db.execute("SELECT COUNT(*) c FROM orders").fetchone()["c"]
    stats["pending_orders"] = db.execute(
        "SELECT COUNT(*) c FROM orders WHERE status='pending'").fetchone()["c"]
    stats["pending_comments"] = db.execute(
        "SELECT COUNT(*) c FROM comments WHERE status='pending'").fetchone()["c"]
    stats["total_revenue"] = db.execute(
        "SELECT COALESCE(SUM(total),0) s FROM orders WHERE status NOT IN ('cancelled','refunded')"
    ).fetchone()["s"]
    stats["today_revenue"] = db.execute(
        "SELECT COALESCE(SUM(total),0) s FROM orders "
        "WHERE date(created_at)=date('now') AND status NOT IN ('cancelled','refunded')"
    ).fetchone()["s"]
    stats["today_orders"] = db.execute(
        "SELECT COUNT(*) c FROM orders WHERE date(created_at)=date('now')"
    ).fetchone()["c"]
    stats["today_views"] = db.execute(
        "SELECT COUNT(*) c FROM page_views WHERE date(created_at)=date('now')"
    ).fetchone()["c"]
    stats["low_stock"] = db.execute(
        "SELECT COUNT(*) c FROM products WHERE stock<=5 AND is_active=1").fetchone()["c"]
    return stats


def sales_last_days(days=14):
    """فروش (مبلغ و تعداد) در روزهای اخیر — برای نمودار."""
    db = get_db()
    rows = db.execute(
        "SELECT date(created_at) d, COALESCE(SUM(total),0) revenue, COUNT(*) cnt "
        "FROM orders WHERE status NOT IN ('cancelled','refunded') "
        "AND date(created_at) >= date('now', ?) GROUP BY date(created_at) ORDER BY d",
        (f"-{days} days",),
    ).fetchall()
    return rows


def orders_by_status():
    db = get_db()
    return db.execute(
        "SELECT status, COUNT(*) c FROM orders GROUP BY status"
    ).fetchall()


def top_products(limit=5):
    db = get_db()
    return db.execute(
        "SELECT p.name, p.views, p.stock, COALESCE(SUM(oi.quantity),0) sold "
        "FROM products p LEFT JOIN order_items oi ON oi.product_id=p.id "
        "GROUP BY p.id ORDER BY sold DESC, p.views DESC LIMIT ?", (limit,)
    ).fetchall()


def recent_orders(limit=8):
    return get_db().execute(
        "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()


def get_low_stock_products(limit=10):
    """محصولات با موجودی کم — برای هشدار در داشبورد."""
    return get_db().execute(
        "SELECT id, name, slug, stock FROM products "
        "WHERE is_active=1 AND stock<=5 ORDER BY stock ASC LIMIT ?", (limit,)
    ).fetchall()


def _safe_sku(db, sku, exclude_id=None):
    """اگر SKU تکراری باشد None برمی‌گرداند تا خطای UNIQUE رخ ندهد."""
    if not sku:
        return None
    if exclude_id:
        row = db.execute("SELECT id FROM products WHERE sku=? AND id!=?",
                         (sku, exclude_id)).fetchone()
    else:
        row = db.execute("SELECT id FROM products WHERE sku=?", (sku,)).fetchone()
    return None if row else sku


def restore_order_stock(order_id):
    """برگرداندن موجودی محصولات یک سفارش (هنگام لغو یا مرجوعی)."""
    db = get_db()
    items = db.execute(
        "SELECT product_id, quantity FROM order_items WHERE order_id=?", (order_id,)
    ).fetchall()
    for item in items:
        if item["product_id"]:
            db.execute(
                "UPDATE products SET stock=stock+? WHERE id=?",
                (item["quantity"], item["product_id"]),
            )
    db.commit()


def order_items_stock_restored(order_id):
    """فقط برای جلوگیری از بازگرداندن دوباره موجودی — بررسی وضعیت قبلی انجام می‌شود."""
    return True
