"""روت‌های عمومی فروشگاه: صفحه اصلی، محصولات، سبد، تسویه و پرداخت."""
import secrets

from flask import (Blueprint, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

import models
from helpers import cart_identity, get_current_user, login_required
from utils import (ORDER_STATUSES, effective_price, format_price, from_fa,
                   generate_order_number, jalali_date, slugify)

bp = Blueprint("main", __name__)


# ---------------------------------------------------------------- صفحه اصلی
@bp.route("/")
def index():
    models.record_view("/")
    hero_banners = models.list_banners("hero")
    promo_banners = models.list_banners("promo")
    categories = models.list_categories(active_only=True)
    featured, _ = models.list_products(only_featured=True, per_page=8, sort="popular")
    newest, _ = models.list_products(per_page=8, sort="newest")
    # محصولات با تخفیف
    all_discounted, _ = models.list_products(per_page=24, sort="cheapest")
    discounted = [p for p in all_discounted if p["discount_price"]][:8]
    return render_template(
        "index.html",
        hero_banners=hero_banners,
        promo_banners=promo_banners,
        categories=categories,
        featured=featured,
        newest=newest,
        discounted=discounted,
    )


# ---------------------------------------------------------------- لیست محصولات
@bp.route("/products")
def products():
    category_slug = request.args.get("category", "")
    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "newest")
    page = max(1, request.args.get("page", 1, type=int))
    in_stock = request.args.get("in_stock") == "1"

    category_id = None
    category = None
    if category_slug:
        category = models.get_category_by_slug(category_slug)
        if category:
            category_id = category["id"]

    per_page = current_app.config["PER_PAGE"]
    items, total = models.list_products(
        category_id=category_id, search=search, sort=sort, page=page,
        per_page=per_page, in_stock=in_stock,
    )
    categories = models.list_categories(active_only=True)
    total_pages = max(1, (total + per_page - 1) // per_page)
    return render_template(
        "products.html",
        products=items, categories=categories, category=category,
        search=search, sort=sort, page=page, total_pages=total_pages,
        total=total, in_stock=in_stock,
    )


@bp.route("/category/<slug>")
def category_page(slug):
    category = models.get_category_by_slug(slug)
    if not category:
        abort(404)
    return redirect(url_for("main.products", category=slug))


# ---------------------------------------------------------------- جزئیات محصول
@bp.route("/product/<slug>")
def product_detail(slug):
    product = models.get_product_by_slug(slug)
    if not product or not product["is_active"]:
        abort(404)
    models.increment_views(product["id"])
    models.record_view(f"/product/{slug}", product["id"])
    specs = models.get_product_specs(product["id"])
    comments = models.list_product_comments(product["id"])
    related = models.related_products(product)
    return render_template(
        "product.html",
        product=product, specs=specs, comments=comments, related=related,
    )


@bp.route("/product/<int:product_id>/comment", methods=["POST"])
def submit_comment(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        abort(404)
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    text = request.form.get("text", "").strip()
    rating = request.form.get("rating", 5, type=int)
    rating = min(5, max(1, rating))
    if not name or not text:
        flash("نام و متن نظر الزامی است.", "danger")
        return redirect(url_for("main.product_detail", slug=product["slug"]))
    user = get_current_user()
    comment_id = models.create_comment(
        product_id, user["id"] if user else None, name, email, rating, text
    )
    models.add_notification(
        "new_comment", f"نظر جدید از «{name}» برای {product['name']} در انتظار تأیید است.",
        url_for("admin.comments", status="pending"),
    )
    flash("نظر شما ثبت شد و پس از تأیید نمایش داده می‌شود. ممنون!", "success")
    return redirect(url_for("main.product_detail", slug=product["slug"]))


# ---------------------------------------------------------------- جستجو (AJAX)
@bp.route("/api/search-suggestions")
def search_suggestions():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify({"items": []})
    rows = models.search_suggestions(q)
    items = [
        {
            "id": r["id"], "name": r["name"], "slug": r["slug"],
            "price": format_price(effective_price(r)),
            "image": r["image"] or "",
        }
        for r in rows
    ]
    return jsonify({"items": items})


# ---------------------------------------------------------------- سبد خرید
@bp.route("/cart")
def cart():
    ident = cart_identity()
    items = models.get_cart_items(session_id=ident["session_id"], user_id=ident["user_id"])
    subtotal = sum(effective_price(i) * i["quantity"] for i in items)
    shipping = int(models.get_setting("shipping_cost", current_app.config["DEFAULT_SHIPPING_COST"]))
    return render_template(
        "cart.html", items=items, subtotal=subtotal, shipping=shipping,
        total=subtotal + shipping,
    )


@bp.route("/api/cart/add", methods=["POST"])
def cart_add():
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", 1, type=int) or 1
    quantity = max(1, min(quantity, 99))
    ident = cart_identity()
    ok, msg = models.add_to_cart(
        product_id, quantity, session_id=ident["session_id"], user_id=ident["user_id"]
    )
    return jsonify({
        "ok": ok, "message": msg,
        "count": models.cart_count(session_id=ident["session_id"], user_id=ident["user_id"]),
    })


@bp.route("/api/cart/update", methods=["POST"])
def cart_update():
    item_id = request.form.get("item_id", type=int)
    quantity = request.form.get("quantity", 1, type=int)
    ident = cart_identity()
    ok, msg = models.update_cart_quantity(
        item_id, quantity, session_id=ident["session_id"], user_id=ident["user_id"]
    )
    subtotal = models.cart_subtotal(session_id=ident["session_id"], user_id=ident["user_id"])
    return jsonify({
        "ok": ok, "message": msg, "subtotal": format_price(subtotal),
        "count": models.cart_count(session_id=ident["session_id"], user_id=ident["user_id"]),
    })


@bp.route("/api/cart/remove", methods=["POST"])
def cart_remove():
    item_id = request.form.get("item_id", type=int)
    ident = cart_identity()
    ok = models.remove_from_cart(
        item_id, session_id=ident["session_id"], user_id=ident["user_id"]
    )
    subtotal = models.cart_subtotal(session_id=ident["session_id"], user_id=ident["user_id"])
    return jsonify({
        "ok": ok, "subtotal": format_price(subtotal),
        "count": models.cart_count(session_id=ident["session_id"], user_id=ident["user_id"]),
    })


@bp.route("/api/cart-count")
def cart_count_api():
    """نقطه پایانی polling برای به‌روزرسانی تعداد سبد در هدر."""
    ident = cart_identity()
    return jsonify({
        "count": models.cart_count(session_id=ident["session_id"], user_id=ident["user_id"])
    })


# ---------------------------------------------------------------- تسویه حساب
@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    ident = cart_identity()
    items = models.get_cart_items(session_id=ident["session_id"], user_id=ident["user_id"])
    if not items:
        flash("سبد خرید شما خالی است.", "warning")
        return redirect(url_for("main.cart"))

    if request.method == "POST":
        return _process_checkout(items)

    subtotal = sum(effective_price(i) * i["quantity"] for i in items)
    shipping = int(models.get_setting("shipping_cost", current_app.config["DEFAULT_SHIPPING_COST"]))
    user = get_current_user()
    return render_template(
        "checkout.html", items=items, subtotal=subtotal, shipping=shipping,
        total=subtotal + shipping, user=user,
    )


def _process_checkout(items):
    user = get_current_user()
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    province = request.form.get("province", "").strip()
    city = request.form.get("city", "").strip()
    address = request.form.get("address", "").strip()
    postal_code = request.form.get("postal_code", "").strip()
    notes = request.form.get("notes", "").strip()
    payment_method = request.form.get("payment_method", "online")
    coupon_code = request.form.get("coupon_code", "").strip().upper()

    if not name or not phone or not province or not city or not address:
        flash("لطفاً همه فیلدهای ستاره‌دار را تکمیل کنید.", "danger")
        return redirect(url_for("main.checkout"))

    subtotal = sum(effective_price(i) * i["quantity"] for i in items)
    shipping = int(models.get_setting("shipping_cost", current_app.config["DEFAULT_SHIPPING_COST"]))

    discount = 0
    if coupon_code:
        discount, err = models.validate_coupon(coupon_code, subtotal)
        if err:
            flash(err, "danger")
            return redirect(url_for("main.checkout"))
    else:
        coupon_code = None

    total = max(0, subtotal + shipping - discount)
    order_items = [
        {
            "product_id": i["product_id"],
            "product_name": i["name"],
            "product_image": i["image"],
            "price": effective_price(i),
            "quantity": i["quantity"],
            "total": effective_price(i) * i["quantity"],
        }
        for i in items
    ]
    order_data = {
        "order_number": generate_order_number(),
        "user_id": user["id"],
        "customer_name": name,
        "customer_phone": phone,
        "customer_email": email or None,
        "province": province,
        "city": city,
        "address": address,
        "postal_code": postal_code or None,
        "notes": notes or None,
        "status": "pending" if payment_method == "online" else "processing",
        "payment_method": payment_method,
        "subtotal": subtotal,
        "shipping_cost": shipping,
        "discount": discount,
        "total": total,
        "coupon_code": coupon_code,
    }
    order_id, error = models.create_order(order_data, order_items)
    if error:
        flash(error, "danger")
        return redirect(url_for("main.cart"))

    ident = cart_identity()
    models.clear_cart(session_id=ident["session_id"], user_id=ident["user_id"])
    models.add_notification(
        "new_order", f"سفارش جدید {order_data['order_number']} ثبت شد.",
        url_for("admin.order_detail", order_id=order_id),
    )

    if payment_method == "online":
        return redirect(url_for("main.payment", order_id=order_id))
    flash("سفارش شما با موفقیت ثبت شد. مبلغ هنگام تحویل پرداخت می‌شود.", "success")
    return redirect(url_for("main.my_orders"))


# ---------------------------------------------------------------- پرداخت شبیه‌سازی‌شده
@bp.route("/payment/<int:order_id>")
@login_required
def payment(order_id):
    order = models.get_order_by_id(order_id)
    if not order or order["user_id"] != session["user_id"]:
        abort(404)
    if order["status"] != "pending":
        return redirect(url_for("main.my_orders"))
    items = models.get_order_items(order_id)
    return render_template(
        "payment.html", order=order, items=items,
        gateway=current_app.config["GATEWAY_NAME"],
    )


@bp.route("/payment/<int:order_id>/pay", methods=["POST"])
@login_required
def payment_pay(order_id):
    order = models.get_order_by_id(order_id)
    if not order or order["user_id"] != session["user_id"]:
        abort(404)
    if order["status"] != "pending":
        return redirect(url_for("main.my_orders"))
    # در محیط واقعی اینجا به درگاه واقعی وصل می‌شوید و کاربر به آنجا هدایت می‌شود.
    # این پیاده‌سازی شبیه‌سازی‌شده است: پرداخت بلافاصله موفق فرض می‌شود.
    transaction_id = "TXN-" + secrets.token_hex(6).upper()
    models.update_order_status(order_id, "paid", transaction_id)
    flash("پرداخت با موفقیت انجام شد. سفارش شما در حال آماده‌سازی است.", "success")
    return redirect(url_for("main.my_orders"))


@bp.route("/payment/<int:order_id>/cancel", methods=["POST"])
@login_required
def payment_cancel(order_id):
    order = models.get_order_by_id(order_id)
    if not order or order["user_id"] != session["user_id"]:
        abort(404)
    if order["status"] == "pending":
        models.update_order_status(order_id, "cancelled")
        models.restore_order_stock(order_id)
        flash("پرداخت لغو شد و سفارش کنسل گردید.", "warning")
    return redirect(url_for("main.my_orders"))


# ---------------------------------------------------------------- سفارش‌های کاربر
@bp.route("/orders")
@login_required
def my_orders():
    orders = models.list_user_orders(session["user_id"])
    return render_template(
        "orders.html", orders=orders, statuses=ORDER_STATUSES,
        jalali_date=jalali_date,
    )


@bp.route("/track")
def track_search():
    """فرم وارد کردن شماره سفارش برای پیگیری."""
    number = request.args.get("number", "").strip()
    order = models.get_order_by_number(number) if number else None
    if not order:
        return render_template("track_search.html")

    # برای امنیت، اگر کاربر لاگین است فقط سفارش خودش؛ در غیر این صورت نیاز به موبایل
    user = get_current_user()
    if order["user_id"] and (not user or order["user_id"] != user["id"]):
        phone = request.args.get("phone", "").strip()
        if not phone or phone != order["customer_phone"]:
            return render_template(
                "track_search.html", number=number,
                error="برای مشاهده این سفارش، شماره موبایل ثبت‌شده را وارد کنید.",
            )
    return redirect(url_for("main.track_order", order_number=order["order_number"]))


@bp.route("/track/<order_number>")
def track_order(order_number):
    order = models.get_order_by_number(order_number)
    if not order:
        abort(404)
    # محافظت از حریم خصوصی: سفارش دیگران فقط برای صاحبش یا ادمین
    user = get_current_user()
    if order["user_id"] and (not user or (order["user_id"] != user["id"] and user["role"] != "admin")):
        flash("برای مشاهده این سفارش ابتدا وارد حساب خود شوید.", "warning")
        return redirect(url_for("auth.login", next=request.path))
    items = models.get_order_items(order["id"])
    return render_template(
        "track.html", order=order, items=items, statuses=ORDER_STATUSES,
        jalali_date=jalali_date,
    )


@bp.route("/api/order-status/<order_number>")
def order_status_api(order_number):
    """polling وضعیت سفارش در صفحه پیگیری."""
    order = models.get_order_by_number(order_number)
    if not order:
        return jsonify({"ok": False}), 404
    return jsonify({
        "ok": True,
        "status": order["status"],
        "status_label": ORDER_STATUSES.get(order["status"], order["status"]),
    })


# ---------------------------------------------------------------- صفحات ثابت
@bp.route("/about")
def about():
    return render_template("about.html", about_text=models.get_setting("about_text", ""))


@bp.route("/contact")
def contact():
    return render_template("contact.html")


@bp.route("/terms")
def terms():
    return render_template("terms.html")
