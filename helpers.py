"""توابع کمکی روت‌ها: احراز هویت، CSRF، هویت سبد خرید."""
import secrets
from functools import wraps

from flask import abort, flash, g, redirect, request, session, url_for

import models


# ---------------------------------------------------------------- CSRF
def generate_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def csrf_protect():
    """بررسی توکن CSRF برای همه درخواست‌های POST/PUT/DELETE."""
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if not token or token != session.get("csrf_token"):
            abort(400, "توکن امنیتی نامعتبر است. لطفاً صفحه را تازه‌سازی کنید.")


# ---------------------------------------------------------------- کاربر جاری
def get_current_user():
    if "user_id" in session:
        if not hasattr(g, "current_user"):
            g.current_user = models.get_user_by_id(session["user_id"])
        return g.current_user
    return None


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("برای ادامه ابتدا وارد حساب کاربری خود شوید.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user or user["role"] != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------- سبد خرید
def cart_identity():
    """هویت سبد خرید: اگر کاربر لاگین است user_id، وگرنه session_id مهمان."""
    if "user_id" in session:
        return {"user_id": session["user_id"], "session_id": None}
    if "session_id" not in session:
        session["session_id"] = secrets.token_hex(16)
    return {"user_id": None, "session_id": session["session_id"]}


def cart_count():
    ident = cart_identity()
    return models.cart_count(session_id=ident["session_id"], user_id=ident["user_id"])
