"""نقطه ورود برنامه — ساخت اپلیکیشن Flask و ثبت روت‌ها."""
import os
from datetime import timedelta

from flask import Flask, abort, g, render_template, request, session

import models
from config import Config
from database import close_db, init_db
from helpers import cart_count, csrf_protect, generate_csrf_token, get_current_user
from utils import (discount_percent, effective_price, format_number,
                   format_price, jalali_date, time_ago, to_fa)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.permanent_session_lifetime = timedelta(days=30)

    # ساخت جداول در صورت نیاز (اولین اجرا)
    with app.app_context():
        init_db()

    # ثبت روت‌ها
    from routes import admin, auth, main
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)

    # محافظت CSRF برای همه POSTها
    app.before_request(csrf_protect)
    app.teardown_appcontext(close_db)

    # متغیرهای سراسری قالب‌ها
    @app.context_processor
    def inject_globals():
        user = get_current_user()
        return {
            "current_user": user,
            "cart_count": cart_count(),
            "csrf_token": generate_csrf_token(),
            "site_name": models.get_setting("site_name", "آرمین‌استور"),
            "site_tagline": models.get_setting("site_tagline", "فروشگاه تخصصی برنج، حبوبات، زعفران و چای"),
            "support_phone": models.get_setting("support_phone", "۰۲۱-۹۱۰۰۹۱۰۰"),
            "support_email": models.get_setting("support_email", "support@armin-store.ir"),
            "nav_categories": models.list_categories(active_only=True),
        }

    # توابع کمکی در قالب‌ها
    app.jinja_env.globals.update({
        "format_price": format_price,
        "format_number": format_number,
        "to_fa": to_fa,
        "jalali_date": jalali_date,
        "time_ago": time_ago,
        "effective_price": effective_price,
        "discount_percent": discount_percent,
        "url_for_static": lambda path: f"/static/{path}",
    })

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("403.html"), 403

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    # برای توسعه روی ویندوز/XAMPP — در هاست لینوکس از wsgi.py استفاده می‌شود
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
