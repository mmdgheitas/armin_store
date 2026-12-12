"""احراز هویت: ثبت‌نام، ورود، خروج و پروفایل کاربر."""
import re

from flask import (Blueprint, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import models
from helpers import cart_identity, get_current_user, login_required

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if len(username) < 3:
            flash("نام کاربری باید حداقل ۳ کاراکتر باشد.", "danger")
        elif not EMAIL_RE.match(email):
            flash("ایمیل واردشده معتبر نیست.", "danger")
        elif len(password) < 6:
            flash("رمز عبور باید حداقل ۶ کاراکتر باشد.", "danger")
        elif password != confirm:
            flash("رمز عبور و تکرار آن مطابقت ندارند.", "danger")
        elif models.get_user_by_username(username):
            flash("این نام کاربری قبلاً استفاده شده است.", "danger")
        elif models.get_user_by_email(email):
            flash("این ایمیل قبلاً ثبت شده است.", "danger")
        else:
            user_id = models.create_user(
                username, email, phone or None, generate_password_hash(password)
            )
            _do_login(user_id)
            flash("حساب کاربری شما با موفقیت ساخته شد. خوش آمدید!", "success")
            return redirect(url_for("main.index"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        user = None
        if "@" in identifier:
            user = models.get_user_by_email(identifier.lower())
        else:
            user = models.get_user_by_username(identifier)
        if not user or not check_password_hash(user["password_hash"], password):
            flash("نام کاربری/ایمیل یا رمز عبور اشتباه است.", "danger")
        elif not user["is_active"]:
            flash("حساب کاربری شما غیرفعال شده است. با پشتیبانی تماس بگیرید.", "danger")
        else:
            _do_login(user["id"])
            models.update_last_login(user["id"])
            flash(f"خوش آمدید، {user['username']}!", "success")
            if user["role"] == "admin":
                return redirect(url_for("admin.dashboard"))
            next_url = request.args.get("next") or request.form.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("main.index"))
    return render_template("login.html", next=request.args.get("next", ""))


@bp.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("از حساب کاربری خود خارج شدید.", "info")
    return redirect(url_for("main.index"))


@bp.route("/profile")
@login_required
def profile():
    user = get_current_user()
    orders = models.list_user_orders(user["id"])
    return render_template("profile.html", user=user, orders=orders)


def _do_login(user_id):
    """ورود کاربر + انتقال سبد مهمان به سبد کاربر."""
    session["user_id"] = user_id
    session.permanent = True
    guest_session = session.get("session_id")
    if guest_session:
        models.merge_guest_cart(guest_session, user_id)
