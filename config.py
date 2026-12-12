"""تنظیمات برنامه — سازگار با ویندوز (XAMPP) و لینوکس (cPanel)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    # کلید رمزنگاری سشن — در محیط واقعی حتماً از متغیر محیطی بخوانید
    SECRET_KEY = os.environ.get("SECRET_KEY", "armin-store-dev-secret-key-change-me")

    # مسیر دیتابیس — پوشه instance در کنار فایل‌ها ساخته می‌شود
    DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "instance" / "armin_store.db"))

    # آپلود فایل‌ها
    UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # حداکثر ۱۶ مگابایت
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    # تعداد آیتم در هر صفحه لیست محصولات
    PER_PAGE = 12

    # هزینه ارسال پیش‌فرض (ریال) — از پنل ادمین قابل تغییر است
    DEFAULT_SHIPPING_COST = 350000

    # درگاه پرداخت شبیه‌سازی‌شده — برای اتصال به درگاه واقعی این بخش را تغییر دهید
    GATEWAY_NAME = "درگاه پرداخت آرمین‌استور (شبیه‌سازی)"
    GATEWAY_MERCHANT = "armin-store-simulated"
