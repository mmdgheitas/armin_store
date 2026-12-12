"""ابزارهای کمکی: اعداد فارسی، تاریخ شمسی، فرمت قیمت و..."""
import re
import secrets
import unicodedata
from datetime import datetime, timezone

# ---------------------------------------------------------------- اعداد فارسی
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_FA_DIGITS_REV = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def to_fa(value):
    """تبدیل ارقام لاتین به فارسی."""
    return str(value).translate(_FA_DIGITS)


def from_fa(value):
    """تبدیل ارقام فارسی به لاتین (برای ورودی کاربر)."""
    return str(value).translate(_FA_DIGITS_REV)


def format_price(amount):
    """فرمت قیمت به ریال با جداکننده هزارگان فارسی. مثل: ۱۲٬۵۰۰٬۰۰۰ ریال"""
    try:
        amount = int(amount or 0)
    except (TypeError, ValueError):
        amount = 0
    return to_fa(f"{amount:,}") + " ریال"


def format_number(num):
    """فرمت عدد با جداکننده هزارگان فارسی."""
    try:
        num = int(num or 0)
    except (TypeError, ValueError):
        num = 0
    return to_fa(f"{num:,}")


# ---------------------------------------------------------------- تاریخ شمسی
# الگوریتم تبدیل میلادی به شمسی (بر پایه jalaali-js، نسخه فشرده)
def _div(a, b):
    return int(a / b)


def _jal_cal(jy):
    breaks = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635,
              2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178]
    bl = len(breaks)
    gy = jy + 621
    leap_j = -14
    jp = breaks[0]
    jump = 0
    for i in range(1, bl):
        jm = breaks[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(jump % 33, 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(n % 33 + 3, 4)
    if jump % 33 == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((gy % 100 + 1) * 3, 100) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = (((n + 1) % 33) - 1) % 4
    if leap == -1:
        leap = 4
    return leap, gy, march


def gregorian_to_jalali(gy, gm, gd):
    leap, gy2, march = _jal_cal(gy)
    jy = gy - 621
    jnp = gd - march
    if jnp >= 0:
        if gm == 1:
            jnp = gd - march + 11
        jm = gm - 1
        if jm == 0:
            jm = 12
            jy += 1
        elif gm <= 7:
            jm = gm - 1
        else:
            jnp += 6
            jm = gm - 7
    else:
        jnp = gd + _div(gy2 * 365 + (gy2 // 4) - (gy2 // 100) + leap, 365) - 1
        jm = 12
    return jy, jm, jnp + 1


FA_MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
             "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
FA_WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]


def jalali_date(dt=None, with_time=False):
    """تبدیل datetime به رشته تاریخ شمسی فارسی. مثل: ۲۱ آذر ۱۴۰۴"""
    if dt is None:
        dt = datetime.now(timezone.utc).replace(tzinfo=None)
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace(" ", "T"))
        except ValueError:
            return dt
    jy, jm, jd = gregorian_to_jalali(dt.year, dt.month, dt.day)
    result = f"{to_fa(jd)} {FA_MONTHS[jm - 1]} {to_fa(jy)}"
    if with_time:
        result += f" — ساعت {to_fa(dt.strftime('%H:%M'))}"
    return result


def time_ago(dt):
    """نمایش نسبی زمان: «۵ دقیقه پیش»، «۲ ساعت پیش»..."""
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace(" ", "T"))
        except ValueError:
            return ""
    now = datetime.utcnow()
    diff = (now - dt).total_seconds()
    if diff < 60:
        return "همین حالا"
    if diff < 3600:
        return f"{to_fa(int(diff // 60))} دقیقه پیش"
    if diff < 86400:
        return f"{to_fa(int(diff // 3600))} ساعت پیش"
    if diff < 86400 * 30:
        return f"{to_fa(int(diff // 86400))} روز پیش"
    return jalali_date(dt)


# ---------------------------------------------------------------- سایر ابزارها
def slugify(text):
    """ساخت اسلاگ از متن فارسی/انگلیسی."""
    text = unicodedata.normalize("NFKD", str(text or "")).strip().lower()
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"[^a-z0-9\u0600-\u06FF-]", "", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text or "item"


def generate_order_number():
    """شماره سفارش یکتا: AR-XXXXXX"""
    return "AR-" + secrets.token_hex(3).upper()


def effective_price(product):
    """قیمت نهایی محصول با احتساب تخفیف."""
    discount = product["discount_price"]
    if discount and discount > 0 and discount < product["price"]:
        return discount
    return product["price"]


def discount_percent(product):
    """درصد تخفیف محصول (۰ اگر تخفیف ندارد)."""
    discount = product["discount_price"]
    price = product["price"]
    if discount and 0 < discount < price:
        return round((price - discount) / price * 100)
    return 0


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in {
        "png", "jpg", "jpeg", "webp", "gif"}


ORDER_STATUSES = {
    "pending": "در انتظار پرداخت",
    "paid": "پرداخت‌شده",
    "processing": "در حال آماده‌سازی",
    "shipped": "ارسال‌شده",
    "delivered": "تحویل‌شده",
    "cancelled": "لغوشده",
    "refunded": "مستردشده",
}

PAYMENT_METHODS = {
    "online": "پرداخت آنلاین",
    "cod": "پرداخت در محل",
}
