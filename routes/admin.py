"""پنل مدیریت: داشبورد، محصولات، سفارش‌ها، نظرات، بنرها و تنظیمات."""
import os
import secrets
from datetime import datetime

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

import models
from helpers import admin_required, get_current_user
from utils import (ORDER_STATUSES, PAYMENT_METHODS, allowed_file, format_price,
                   jalali_date, slugify, time_ago)

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.context_processor
def admin_globals():
    """شمارنده‌های سایدبار برای همه صفحات ادمین."""
    if not session.get("user_id"):
        return {}
    stats = models.dashboard_stats()
    return {
        "pending_orders_count": stats["pending_orders"],
        "pending_comments_count": stats["pending_comments"],
    }


# ---------------------------------------------------------------- ورود ادمین
@bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        user = get_current_user()
        if user and user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        user = None
        if "@" in identifier:
            user = models.get_user_by_email(identifier.lower())
        else:
            user = models.get_user_by_username(identifier)
        if not user or user["role"] != "admin":
            flash("دسترسی ندارید یا اطلاعات ورود اشتباه است.", "danger")
        elif not check_password_hash(user["password_hash"], password):
            flash("رمز عبور اشتباه است.", "danger")
        else:
            session["user_id"] = user["id"]
            session.permanent = True
            models.update_last_login(user["id"])
            return redirect(url_for("admin.dashboard"))
    return render_template("admin/login.html")


# ---------------------------------------------------------------- داشبورد
@bp.route("/")
@admin_required
def dashboard():
    stats = models.dashboard_stats()
    sales = models.sales_last_days(14)
    by_status = models.orders_by_status()
    top = models.top_products(5)
    recent = models.recent_orders(8)
    low_stock = models.get_low_stock_products(10)
    return render_template(
        "admin/dashboard.html",
        stats=stats, sales=sales, by_status=by_status, top=top,
        recent=recent, low_stock=low_stock,
        statuses=ORDER_STATUSES, jalali_date=jalali_date,
    )


@bp.route("/api/notifications")
@admin_required
def notifications_api():
    """polling اعلان‌های ادمین (سفارش/نظر جدید)."""
    unread = models.unread_notifications()
    return jsonify({
        "count": len(unread),
        "items": [
            {"title": n["title"], "link": n["link"] or "#",
             "time": time_ago(n["created_at"])}
            for n in unread
        ],
    })


@bp.route("/api/notifications/read", methods=["POST"])
@admin_required
def notifications_read():
    models.mark_notifications_read()
    return jsonify({"ok": True})


# ---------------------------------------------------------------- آپلود تصویر
def _save_upload(file_storage, subdir="products"):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        return None
    filename = secure_filename(file_storage.filename)
    unique = f"{secrets.token_hex(6)}_{filename}"
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], subdir)
    os.makedirs(folder, exist_ok=True)
    file_storage.save(os.path.join(folder, unique))
    return f"uploads/{subdir}/{unique}"


def _delete_upload(rel_path):
    if not rel_path:
        return
    full = os.path.join(current_app.static_folder, rel_path)
    if os.path.exists(full):
        try:
            os.remove(full)
        except OSError:
            pass


# ---------------------------------------------------------------- محصولات
@bp.route("/products")
@admin_required
def products():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    items, total = models.admin_list_products(search, page)
    total_pages = max(1, (total + 19) // 20)
    return render_template(
        "admin/products.html", products=items, search=search,
        page=page, total_pages=total_pages, total=total,
    )


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_new():
    categories = models.list_categories()
    if request.method == "POST":
        data = _read_product_form()
        if data is None:
            return redirect(url_for("admin.product_new"))
        models.create_product(data)
        flash("محصول جدید با موفقیت اضافه شد.", "success")
        return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=None, categories=categories)


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = models.get_product_by_id(product_id)
    if not product:
        flash("محصول یافت نشد.", "danger")
        return redirect(url_for("admin.products"))
    categories = models.list_categories()
    specs = models.get_product_specs(product_id)
    if request.method == "POST":
        data = _read_product_form(existing=product)
        if data is None:
            return redirect(url_for("admin.product_edit", product_id=product_id))
        models.update_product(product_id, data)
        flash("محصول با موفقیت به‌روزرسانی شد.", "success")
        return redirect(url_for("admin.products"))
    return render_template(
        "admin/product_form.html", product=product, categories=categories, specs=specs
    )


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    product = models.get_product_by_id(product_id)
    if product:
        _delete_upload(product["image"])
        models.delete_product(product_id)
        flash("محصول حذف شد.", "success")
    return redirect(url_for("admin.products"))


def _read_product_form(existing=None):
    name = request.form.get("name", "").strip()
    price_raw = request.form.get("price", "").strip()
    stock_raw = request.form.get("stock", "0").strip()
    if not name or not price_raw:
        flash("نام و قیمت محصول الزامی است.", "danger")
        return None
    try:
        price = int(price_raw.replace(",", ""))
        stock = int(stock_raw.replace(",", ""))
    except ValueError:
        flash("قیمت و موجودی باید عدد باشد.", "danger")
        return None
    discount_raw = request.form.get("discount_price", "").strip()
    discount = None
    if discount_raw:
        try:
            discount = int(discount_raw.replace(",", ""))
        except ValueError:
            flash("قیمت تخفیف باید عدد باشد.", "danger")
            return None
    image = existing["image"] if existing else None
    uploaded = _save_upload(request.files.get("image"))
    if uploaded:
        if existing:
            _delete_upload(existing["image"])
        image = uploaded
    specs = list(zip(
        request.form.getlist("spec_key"), request.form.getlist("spec_value")
    ))
    return {
        "name": name,
        "slug": slugify(request.form.get("slug", "").strip() or name),
        "sku": request.form.get("sku", "").strip() or None,
        "short_desc": request.form.get("short_desc", "").strip() or None,
        "description": request.form.get("description", "").strip() or None,
        "price": price,
        "discount_price": discount,
        "stock": stock,
        "category_id": request.form.get("category_id", type=int) or None,
        "image": image,
        "is_active": request.form.get("is_active") == "1",
        "is_featured": request.form.get("is_featured") == "1",
        "specs": specs,
    }


# ---------------------------------------------------------------- دسته‌بندی‌ها
@bp.route("/categories")
@admin_required
def categories():
    cats = models.list_categories()
    return render_template("admin/categories.html", categories=cats)


@bp.route("/categories/new", methods=["POST"])
@admin_required
def category_new():
    name = request.form.get("name", "").strip()
    if not name:
        flash("نام دسته‌بندی الزامی است.", "danger")
        return redirect(url_for("admin.categories"))
    slug = slugify(request.form.get("slug", "").strip() or name)
    image = _save_upload(request.files.get("image"), "categories")
    models.create_category(
        name, slug, request.form.get("description", "").strip() or None,
        image, request.form.get("sort_order", 0, type=int),
    )
    flash("دسته‌بندی جدید اضافه شد.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/<int:cat_id>/edit", methods=["POST"])
@admin_required
def category_edit(cat_id):
    cat = models.get_category_by_id(cat_id)
    if not cat:
        return redirect(url_for("admin.categories"))
    name = request.form.get("name", "").strip() or cat["name"]
    slug = slugify(request.form.get("slug", "").strip() or name)
    image = cat["image"]
    uploaded = _save_upload(request.files.get("image"), "categories")
    if uploaded:
        _delete_upload(cat["image"])
        image = uploaded
    models.update_category(
        cat_id, name, slug, request.form.get("description", "").strip() or None,
        image, request.form.get("sort_order", 0, type=int),
        request.form.get("is_active") == "1",
    )
    flash("دسته‌بندی به‌روزرسانی شد.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/<int:cat_id>/delete", methods=["POST"])
@admin_required
def category_delete(cat_id):
    cat = models.get_category_by_id(cat_id)
    if cat:
        _delete_upload(cat["image"])
        models.delete_category(cat_id)
        flash("دسته‌بندی حذف شد.", "success")
    return redirect(url_for("admin.categories"))


# ---------------------------------------------------------------- بنرها
@bp.route("/banners")
@admin_required
def banners():
    items = models.list_banners(active_only=False)
    return render_template("admin/banners.html", banners=items)


@bp.route("/banners/new", methods=["POST"])
@admin_required
def banner_new():
    title = request.form.get("title", "").strip()
    if not title:
        flash("عنوان بنر الزامی است.", "danger")
        return redirect(url_for("admin.banners"))
    image = _save_upload(request.files.get("image"), "banners")
    models.create_banner({
        "title": title,
        "subtitle": request.form.get("subtitle", "").strip() or None,
        "image": image,
        "link": request.form.get("link", "").strip() or None,
        "position": request.form.get("position", "hero"),
        "sort_order": request.form.get("sort_order", 0, type=int),
        "is_active": request.form.get("is_active") == "1",
    })
    flash("بنر جدید اضافه شد.", "success")
    return redirect(url_for("admin.banners"))


@bp.route("/banners/<int:banner_id>/edit", methods=["POST"])
@admin_required
def banner_edit(banner_id):
    banner = models.get_banner_by_id(banner_id)
    if not banner:
        return redirect(url_for("admin.banners"))
    image = banner["image"]
    uploaded = _save_upload(request.files.get("image"), "banners")
    if uploaded:
        _delete_upload(banner["image"])
        image = uploaded
    models.update_banner(banner_id, {
        "title": request.form.get("title", "").strip() or banner["title"],
        "subtitle": request.form.get("subtitle", "").strip() or None,
        "image": image,
        "link": request.form.get("link", "").strip() or None,
        "position": request.form.get("position", "hero"),
        "sort_order": request.form.get("sort_order", 0, type=int),
        "is_active": request.form.get("is_active") == "1",
    })
    flash("بنر به‌روزرسانی شد.", "success")
    return redirect(url_for("admin.banners"))


@bp.route("/banners/<int:banner_id>/delete", methods=["POST"])
@admin_required
def banner_delete(banner_id):
    banner = models.get_banner_by_id(banner_id)
    if banner:
        _delete_upload(banner["image"])
        models.delete_banner(banner_id)
        flash("بنر حذف شد.", "success")
    return redirect(url_for("admin.banners"))


# ---------------------------------------------------------------- سفارش‌ها
@bp.route("/orders")
@admin_required
def orders():
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    items, total = models.admin_list_orders(status, search, page)
    total_pages = max(1, (total + 19) // 20)
    return render_template(
        "admin/orders.html", orders=items, statuses=ORDER_STATUSES,
        status=status, search=search, page=page, total_pages=total_pages,
        total=total, jalali_date=jalali_date,
    )


@bp.route("/orders/<int:order_id>")
@admin_required
def order_detail(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("سفارش یافت نشد.", "danger")
        return redirect(url_for("admin.orders"))
    items = models.get_order_items(order_id)
    return render_template(
        "admin/order_detail.html", order=order, items=items,
        statuses=ORDER_STATUSES, methods=PAYMENT_METHODS,
        jalali_date=jalali_date,
    )


@bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def order_status(order_id):
    status = request.form.get("status", "")
    order = models.get_order_by_id(order_id)
    if not order:
        flash("سفارش یافت نشد.", "danger")
        return redirect(url_for("admin.orders"))
    if status in ORDER_STATUSES:
        # اگر سفارش از وضعیت فعال به لغو/مرجوعی می‌رود، موجودی برگردد
        if status in ("cancelled", "refunded") and order["status"] not in ("cancelled", "refunded"):
            models.restore_order_stock(order_id)
        models.update_order_status(order_id, status)
        flash(f"وضعیت سفارش به «{ORDER_STATUSES[status]}» تغییر کرد.", "success")
    return redirect(url_for("admin.order_detail", order_id=order_id))


# ---------------------------------------------------------------- نظرات
@bp.route("/comments")
@admin_required
def comments():
    status = request.args.get("status", "")
    page = max(1, request.args.get("page", 1, type=int))
    items, total = models.admin_list_comments(status, page)
    total_pages = max(1, (total + 19) // 20)
    return render_template(
        "admin/comments.html", comments=items, status=status,
        page=page, total_pages=total_pages, total=total, jalali_date=jalali_date,
    )


@bp.route("/comments/<int:comment_id>/status", methods=["POST"])
@admin_required
def comment_status(comment_id):
    status = request.form.get("status", "")
    if status in ("approved", "rejected", "pending"):
        models.set_comment_status(comment_id, status)
        flash("وضعیت نظر به‌روزرسانی شد.", "success")
    return redirect(url_for("admin.comments", status=request.args.get("status", "")))


@bp.route("/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def comment_delete(comment_id):
    models.delete_comment(comment_id)
    flash("نظر حذف شد.", "success")
    return redirect(url_for("admin.comments"))


# ---------------------------------------------------------------- کاربران
@bp.route("/users")
@admin_required
def users():
    search = request.args.get("q", "").strip()
    page = max(1, request.args.get("page", 1, type=int))
    items, total = models.list_users(search, page)
    total_pages = max(1, (total + 19) // 20)
    return render_template(
        "admin/users.html", users=items, search=search,
        page=page, total_pages=total_pages, total=total, jalali_date=jalali_date,
    )


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def user_toggle(user_id):
    user = models.get_user_by_id(user_id)
    if user and user["role"] != "admin":
        models.set_user_active(user_id, not user["is_active"])
        flash("وضعیت کاربر تغییر کرد.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def user_delete(user_id):
    user = models.get_user_by_id(user_id)
    if user and user["role"] != "admin":
        models.delete_user(user_id)
        flash("کاربر حذف شد.", "success")
    return redirect(url_for("admin.users"))


# ---------------------------------------------------------------- کوپن‌ها
@bp.route("/coupons")
@admin_required
def coupons():
    items = models.list_coupons()
    return render_template("admin/coupons.html", coupons=items, jalali_date=jalali_date)


@bp.route("/coupons/new", methods=["POST"])
@admin_required
def coupon_new():
    code = request.form.get("code", "").strip().upper()
    if not code:
        flash("کد کوپن الزامی است.", "danger")
        return redirect(url_for("admin.coupons"))
    if models.get_coupon(code):
        flash("این کد قبلاً استفاده شده است.", "danger")
        return redirect(url_for("admin.coupons"))
    expires = request.form.get("expires_at", "").strip() or None
    models.create_coupon({
        "code": code,
        "discount_type": request.form.get("discount_type", "percent"),
        "discount_value": request.form.get("discount_value", 0, type=int),
        "min_amount": request.form.get("min_amount", 0, type=int),
        "max_uses": request.form.get("max_uses", type=int) or None,
        "expires_at": expires,
        "is_active": request.form.get("is_active") == "1",
    })
    flash("کوپن جدید ساخته شد.", "success")
    return redirect(url_for("admin.coupons"))


@bp.route("/coupons/<int:coupon_id>/delete", methods=["POST"])
@admin_required
def coupon_delete(coupon_id):
    models.delete_coupon(coupon_id)
    flash("کوپن حذف شد.", "success")
    return redirect(url_for("admin.coupons"))


# ---------------------------------------------------------------- تنظیمات
@bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        models.set_setting("site_name", request.form.get("site_name", "").strip())
        models.set_setting("site_tagline", request.form.get("site_tagline", "").strip())
        models.set_setting("shipping_cost", request.form.get("shipping_cost", "0").strip())
        models.set_setting("support_phone", request.form.get("support_phone", "").strip())
        models.set_setting("support_email", request.form.get("support_email", "").strip())
        models.set_setting("about_text", request.form.get("about_text", "").strip())
        flash("تنظیمات ذخیره شد.", "success")
        return redirect(url_for("admin.settings"))
    settings = models.get_all_settings()
    return render_template("admin/settings.html", settings=settings)
