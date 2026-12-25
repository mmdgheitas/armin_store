"""ساخت داده‌های اولیه برای تست و شروع کار.

اجرا:  python seed.py
کاربر ادمین:  admin / admin123

این اسکریپت فقط از مکانیزم‌های موجود برنامه (همان جداول و ستون‌های فعلی)
برای به‌روزرسانی محتوای کاتالوگ استفاده می‌کند و هیچ تغییری در اسکیمای
دیتابیس ایجاد نمی‌کند. اجرای دوباره آن idempotent است: دسته‌بندی‌ها و
محصولات بر اساس slug و بنرها بر اساس جایگاه (hero/promo) به‌روزرسانی
می‌شوند و رکوردهای کاتالوگ قبلی که در فروشگاه نمایش داده نمی‌شوند،
به‌جای حذف، غیرفعال می‌شوند تا هیچ داده تاریخی (سفارش، کاربر و...) از
بین نرود.
"""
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
    "site_tagline": "فروشگاه تخصصی برنج، حبوبات، زعفران و چای",
    "shipping_cost": "350000",
    "support_phone": "۰۲۱-۹۱۰۰۹۱۰۰",
    "support_email": "support@armin-store.ir",
    "about_text": "آرمین‌استور فروشگاهی تخصصی برای خرید برنج ایرانی، حبوبات، زعفران و چای است. "
                  "تمرکز ما بر انتخاب دقیق محصول، بسته‌بندی مناسب مواد غذایی و ارائه اطلاعات شفاف "
                  "درباره هر کالا است تا خرید روزانه شما ساده‌تر و مطمئن‌تر شود.",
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
# (نام، slug، توضیح، تصویر، ترتیب)
categories = [
    ("برنج", "rice",
     "انواع برنج ایرانی با عطر، طعم و کیفیت مطلوب برای مصرف روزانه و مجالس.",
     "products/rice.jpg", 0),
    ("حبوبات", "legumes",
     "مجموعه‌ای از حبوبات پرمصرف و باکیفیت برای آشپزی و تهیه غذاهای ایرانی.",
     "products/legumes.jpg", 1),
    ("زعفران", "saffron",
     "زعفران با عطر و رنگ دلنشین برای استفاده در غذاها، نوشیدنی‌ها و پذیرایی.",
     "products/saffron.jpg", 2),
    ("چای", "tea",
     "انواع چای برای تجربه یک نوشیدنی خوش‌عطر و دلپذیر در طول روز.",
     "products/tea.jpg", 3),
]
cat_ids = {}
for name, slug, desc, image, sort_order in categories:
    existing = db.execute(
        "SELECT id FROM categories WHERE slug=?", (slug,)
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE categories SET name=?, description=?, image=?, sort_order=?, "
            "is_active=1 WHERE id=?",
            (name, desc, image, sort_order, existing["id"]),
        )
        cat_ids[slug] = existing["id"]
    else:
        cur = db.execute(
            "INSERT INTO categories (name, slug, description, image, sort_order) "
            "VALUES (?,?,?,?,?)",
            (name, slug, desc, image, sort_order),
        )
        cat_ids[slug] = cur.lastrowid

# دسته‌بندی‌های قدیمی کاتالوگ عمومی حذف نمی‌شوند؛ فقط از فروشگاه غیرفعال می‌شوند.
new_cat_slugs = [c[1] for c in categories]
db.execute(
    "UPDATE categories SET is_active=0 WHERE slug NOT IN ({})".format(
        ",".join("?" * len(new_cat_slugs))
    ),
    new_cat_slugs,
)

# ---------------------------------------------------------------- محصولات
# قیمت‌ها به ریال ذخیره می‌شوند (قرارداد فعلی برنامه) و قیمت نمونه کاتالوگ هستند.
# (نام، slug دسته، قیمت، قیمت تخفیف، موجودی، SKU، تصویر مشترک دسته،
#  توضیح کوتاه، توضیح کامل، ویژه، بازدید، وزن، بسته‌بندی، جزئیات نوع)
products = [
    # ---------------- برنج ----------------
    ("برنج هاشمی ممتاز ۵ کیلویی", "rice", 8450000, 7690000, 60,
     "RICE-HASHEMI-5KG", "products/rice.jpg",
     "برنج هاشمی خوش‌پخت با دانه‌های بلند و عطر دلنشین، در بسته‌بندی ۵ کیلویی؛ مناسب مصرف روزانه خانواده.",
     "برنج هاشمی از انواع شناخته‌شده برنج ایرانی است که پس از پخت، دانه‌هایی بلند و خوش‌عطر به سفره می‌آورد. "
     "این محصول در بسته‌بندی ۵ کیلویی عرضه می‌شود تا برای مصارف روزانه خانواده انتخابی مقرون‌به‌صرفه و کاربردی باشد. "
     "برای بهترین نتیجه، پیش از پخت برنج را در آب خیس کنید و پس از دم‌کشیدن، چند دقیقه پیش از سرو در قابلمه را بردارید.",
     1, 840, "۵ کیلوگرم", "کیسه بسته‌بندی‌شده ۵ کیلویی", "برنج هاشمی"),
    ("برنج طارم محلی ۱۰ کیلویی", "rice", 16900000, None, 35,
     "RICE-TAROM-10KG", "products/rice.jpg",
     "برنج طارم محلی با دانه‌های کشیده و طعم اصیل، در بسته‌بندی اقتصادی ۱۰ کیلویی برای خانواده‌های پرجمعیت.",
     "برنج طارم محلی با دانه‌های کشیده و عطر ملایم، انتخابی آشنا برای سفره‌های ایرانی است. این محصول در بسته‌بندی "
     "۱۰ کیلویی عرضه می‌شود و برای خانواده‌های پرمصرف و افرادی که خرید ماهانه انجام می‌دهند مناسب است. "
     "برنج را در جای خشک و خنک و دور از نور مستقیم نگهداری کنید تا عطر آن حفظ شود.",
     1, 720, "۱۰ کیلوگرم", "کیسه بسته‌بندی‌شده ۱۰ کیلویی", "برنج طارم"),
    ("برنج فجر ایرانی ۵ کیلویی", "rice", 6250000, 5790000, 80,
     "RICE-FAJR-5KG", "products/rice.jpg",
     "برنج فجر ایرانی خوش‌پخت و همه‌کاره برای انواع غذاهای برنجی روزانه، در بسته‌بندی ۵ کیلویی.",
     "برنج فجر ایرانی از انواع پرمصرف و خوش‌پخت بازار است که برای پلوهای روزانه، غذاهای مخلوط و سفره‌های خانوادگی "
     "انتخابی مناسب به شمار می‌رود. بسته‌بندی ۵ کیلویی آن نگهداری آسان‌تری دارد و برای شروع مصرف یا خانواده‌های کم‌جمعیت "
     "متناسب است. پس از باز کردن بسته، برنج را در ظرف دربسته و جای خشک نگهداری کنید.",
     0, 430, "۵ کیلوگرم", "کیسه بسته‌بندی‌شده ۵ کیلویی", "برنج فجر"),
    ("برنج شیرودی درجه یک ۱۰ کیلویی", "rice", 13750000, None, 45,
     "RICE-SHIROODI-10KG", "products/rice.jpg",
     "برنج شیرودی درجه یک با دانه‌های خوش‌فرم و پخت یکدست، در بسته‌بندی ۱۰ کیلویی مقرون‌به‌صرفه.",
     "برنج شیرودی درجه یک با دانه‌هایی خوش‌فرم و بافت مناسب پس از پخت، برای انواع پلو و غذاهای برنجی روزانه مناسب است. "
     "این محصول در بسته‌بندی ۱۰ کیلویی عرضه می‌شود تا خرید دوره‌ای خانواده ساده‌تر شود. برای نتیجه بهتر، نسبت آب و برنج "
     "را با توجه به روش پخت همیشگی خود تنظیم کنید و برنج را پیش از پخت چند ساعت خیس کنید.",
     0, 310, "۱۰ کیلوگرم", "کیسه بسته‌بندی‌شده ۱۰ کیلویی", "برنج شیرودی"),
    # ---------------- حبوبات ----------------
    ("عدس سبز ممتاز ۱ کیلویی", "legumes", 1850000, 1690000, 120,
     "LEG-LENTIL-GREEN-1KG", "products/legumes.jpg",
     "عدس سبز ممتاز ۱ کیلویی برای انواع شوربا، آش و غذاهای روزانه؛ پاک‌شده و آماده مصرف پس از شست‌وشو.",
     "عدس سبز ممتاز از حبوبات پرمصرف آشپزخانه ایرانی است و برای شوربا، آش، کوکو و غذاهای روزمره کاربرد دارد. "
     "این محصول در بسته‌بندی ۱ کیلویی عرضه می‌شود. پیش از پخت، عدس را خوب بشویید و در صورت نیاز چند ساعت خیس کنید "
     "تا پخت یکدست‌تری داشته باشد. در جای خشک و خنک نگهداری شود.",
     1, 560, "۱ کیلوگرم", "بسته پلاستیکی ۱ کیلویی", "عدس سبز"),
    ("نخود کرمانشاه ۱ کیلویی", "legumes", 2450000, None, 90,
     "LEG-CHICKPEA-1KG", "products/legumes.jpg",
     "نخود کرمانشاه ۱ کیلویی با دانه‌های درشت و یکدست؛ مناسب آبگوشت، خورشت و غذاهای سنتی.",
     "نخود کرمانشاه با دانه‌های درشت و خوش‌فرم، انتخابی مناسب برای آبگوشت، خورشت‌ها و غذاهای سنتی ایرانی است. "
     "این محصول در بسته‌بندی ۱ کیلویی عرضه می‌شود. برای پخت بهتر، نخود را از شب قبل در آب خیس کنید و در طول خیساندن "
     "آب آن را یک تا دو بار تعویض کنید. در جای خشک و خنک نگهداری شود.",
     0, 390, "۱ کیلوگرم", "بسته پلاستیکی ۱ کیلویی", "نخود"),
    ("لوبیا چیتی درجه یک ۱ کیلویی", "legumes", 3290000, 2990000, 75,
     "LEG-PINTO-1KG", "products/legumes.jpg",
     "لوبیا چیتی درجه یک ۱ کیلویی با دانه‌های یکدست؛ مناسب خورشت، آش و سالاد لوبیا.",
     "لوبیا چیتی درجه یک با رنگ و دانه‌های یکدست، برای خورشت‌ها، آش‌ها و انواع سالاد و غذاهای خانگی کاربرد دارد. "
     "این محصول در بسته‌بندی ۱ کیلویی عرضه می‌شود. پیش از پخت آن را بشویید و چند ساعت در آب خیس کنید تا هم زمان پخت "
     "کوتاه‌تر شود و هم بافت آن پس از پخت لطیف‌تر باشد. در جای خشک و خنک نگهداری شود.",
     1, 480, "۱ کیلوگرم", "بسته پلاستیکی ۱ کیلویی", "لوبیا چیتی"),
    ("لوبیا قرمز ممتاز ۱ کیلویی", "legumes", 2780000, None, 85,
     "LEG-KIDNEY-1KG", "products/legumes.jpg",
     "لوبیا قرمز ممتاز ۱ کیلویی با دانه‌های خوش‌رنگ؛ مناسب خوراک لوبیا، خورشت و غذاهای متنوع.",
     "لوبیا قرمز ممتاز با دانه‌هایی خوش‌رنگ و یکدست، برای خوراک لوبیا، خورشت‌ها و غذاهای مختلف خانگی مناسب است. "
     "این محصول در بسته‌بندی ۱ کیلویی عرضه می‌شود. لوبیا را پیش از پخت خوب بشویید و در آب خیس کنید؛ هنگام پخت نیز نمک "
     "را در مراحل پایانی اضافه کنید تا دانه‌ها بهتر بپزند. در جای خشک و خنک نگهداری شود.",
     0, 290, "۱ کیلوگرم", "بسته پلاستیکی ۱ کیلویی", "لوبیا قرمز"),
    # ---------------- زعفران ----------------
    ("زعفران نگین ممتاز ۱ گرمی", "saffron", 3450000, 3150000, 50,
     "SAFF-NEGIN-1G", "products/saffron.jpg",
     "زعفران نگین ممتاز ۱ گرمی با رشته‌های درشت و رنگ دلنشین؛ مناسب غذاها، دمنوش و پذیرایی.",
     "زعفران نگین ممتاز با رشته‌هایی درشت و رنگی دلنشین، برای غذاهای زعفرانی، نوشیدنی‌ها و پذیرایی انتخابی ممتاز است. "
     "این محصول در بسته‌بندی ۱ گرمی عرضه می‌شود که برای چند بار مصرف خانگی مناسب است. برای استخراج بهتر رنگ و عطر، "
     "مقدار کمی زعفران را ساییده و در آب گرم دم کنید. دور از نور و رطوبت نگهداری شود.",
     1, 910, "۱ گرم", "بسته‌بندی شیشه‌ای کوچک ۱ گرمی", "زعفران نگین"),
    ("زعفران سرگل ۲ گرمی", "saffron", 6290000, None, 40,
     "SAFF-SARGOL-2G", "products/saffron.jpg",
     "زعفران سرگل ۲ گرمی با رنگ و عطر مطلوب؛ انتخابی مناسب برای مصرف خانگی و مهمانی‌ها.",
     "زعفران سرگل با رشته‌های سرگل و رنگ‌دهی مناسب، برای پلوهای زعفرانی، خورشت‌ها و نوشیدنی‌های گرم انتخابی کاربردی "
     "است. این محصول در بسته‌بندی ۲ گرمی عرضه می‌شود تا برای دوره مصرف یک خانواده یا مهمانی مناسب باشد. زعفران را "
     "دور از نور مستقیم و رطوبت و در ظرف کاملاً دربسته نگهداری کنید.",
     0, 640, "۲ گرم", "بسته‌بندی شیشه‌ای کوچک ۲ گرمی", "زعفران سرگل"),
    ("زعفران پوشال ۱ گرمی", "saffron", 1980000, None, 65,
     "SAFF-PUSHAL-1G", "products/saffron.jpg",
     "زعفران پوشال ۱ گرمی با عطر و رنگ مناسب؛ گزینه‌ای اقتصادی‌تر برای مصرف روزمره و آشپزی.",
     "زعفران پوشال با رشته‌هایی شامل بخش‌های قرمز و زرد، عطر و رنگ مناسبی برای آشپزی روزمره فراهم می‌کند و گزینه‌ای "
     "اقتصادی‌تر در میان انواع زعفران است. این محصول در بسته‌بندی ۱ گرمی عرضه می‌شود. برای دم‌کردن، زعفران ساییده را "
     "با آب گرم مخلوط کنید و چند دقیقه زمان دهید تا رنگ آن آزاد شود. در جای خشک و دور از نور نگهداری شود.",
     0, 360, "۱ گرم", "بسته‌بندی شیشه‌ای کوچک ۱ گرمی", "زعفران پوشال"),
    ("زعفران نگین صادراتی ۴ گرمی", "saffron", 12900000, 11990000, 25,
     "SAFF-NEGIN-EXPORT-4G", "products/saffron.jpg",
     "زعفران نگین صادراتی ۴ گرمی با رشته‌های درشت و ظاهر یکدست؛ مناسب مصارف ویژه، هدیه و پذیرایی.",
     "زعفران نگین صادراتی با رشته‌های درشت، سالم و خوش‌رنگ، برای مصارف ویژه، پذیرایی و هدیه‌دادن انتخابی ارزشمند است. "
     "این محصول در بسته‌بندی ۴ گرمی عرضه می‌شود تا برای دوره طولانی‌تری پاسخگوی مصرف خانگی یا مهمانی باشد. برای حفظ "
     "عطر و رنگ، آن را دور از نور و رطوبت و در ظرف دربسته نگهداری کنید و هنگام مصرف به مقدار کم بسایید.",
     1, 780, "۴ گرم", "بسته‌بندی شیشه‌ای دربسته ۴ گرمی", "زعفران نگین"),
    # ---------------- چای ----------------
    ("چای سیاه ایرانی ممتاز ۵۰۰ گرمی", "tea", 3850000, 3490000, 70,
     "TEA-BLACK-IRANIAN-500G", "products/tea.jpg",
     "چای سیاه ایرانی ممتاز ۵۰۰ گرمی با عطر و طعم متعادل؛ مناسب مصرف روزانه و پذیرایی.",
     "چای سیاه ایرانی ممتاز با برگ‌هایی خوش‌فرم و عطر و طعمی متعادل، برای مصرف روزانه و پذیرایی از مهمان مناسب است. "
     "این محصول در بسته‌بندی ۵۰۰ گرمی عرضه می‌شود. برای دم‌کردن، به ازای هر قاشق چای‌خوری، آب تازه استفاده کنید و پیش "
     "از افزودن چای، قوری را با آب گرم گرم کنید تا دم یکدست‌تری داشته باشید. در جای خشک و دور از بوهای دیگر نگهداری شود.",
     1, 690, "۵۰۰ گرم", "بسته‌بندی پاکتی ۵۰۰ گرمی", "چای سیاه"),
    ("چای قلم بهاره ۱ کیلویی", "tea", 6750000, None, 45,
     "TEA-QALAM-BAHAREH-1KG", "products/tea.jpg",
     "چای قلم بهاره ۱ کیلویی با برگ‌های درشت و دم‌آوری آسان؛ گزینه‌ای مناسب برای خرید دوره‌ای خانواده.",
     "چای قلم بهاره با برگ‌های درشت‌تر و عطر ملایم، برای کسانی مناسب است که چای با دم‌آوری سنتی و طعم آرام می‌پسندند. "
     "این محصول در بسته‌بندی ۱ کیلویی عرضه می‌شود و برای مصرف دوره‌ای خانواده انتخابی کاربردی است. چای را در ظرف "
     "دربسته، جای خشک و دور از نور و بوهای تند نگهداری کنید تا عطر آن حفظ شود.",
     1, 520, "۱ کیلوگرم", "بسته‌بندی پاکتی ۱ کیلویی", "چای قلم"),
    ("چای شکسته ممتاز ۵۰۰ گرمی", "tea", 2950000, None, 95,
     "TEA-SHEKASTEH-500G", "products/tea.jpg",
     "چای شکسته ممتاز ۵۰۰ گرمی با رنگ‌دهی سریع‌تر؛ مناسب دم‌کردن روزانه و مهمانی‌های پرجمعیت.",
     "چای شکسته ممتاز به دلیل ریزتر بودن برگ‌ها، سریع‌تر رنگ می‌دهد و برای دم‌کردن روزانه و پذیرایی گزینه‌ای سریع و "
     "کاربردی است. این محصول در بسته‌بندی ۵۰۰ گرمی عرضه می‌شود. هنگام دم‌کردن، مقدار چای را با ذائقه خود تنظیم کنید و "
     "از آب جوش تازه استفاده کنید. در ظرف دربسته و دور از رطوبت و بوهای دیگر نگهداری شود.",
     0, 410, "۵۰۰ گرم", "بسته‌بندی پاکتی ۵۰۰ گرمی", "چای شکسته"),
    ("چای سیلان معطر ۵۰۰ گرمی", "tea", 4290000, None, 55,
     "TEA-CEYLON-500G", "products/tea.jpg",
     "چای سیلان معطر ۵۰۰ گرمی با عطر دلنشین و طعم قوی؛ مناسب دوستداران چای پررنگ و خوش‌عطر.",
     "چای سیلان معطر با عطری دلنشین و طعمی قوی‌تر، برای دوستداران چای پررنگ و خوش‌عطر انتخابی جذاب است. این محصول در "
     "بسته‌بندی ۵۰۰ گرمی عرضه می‌شود. برای بهترین طعم، چای را با آب تازه دم کنید و اجازه دهید چند دقیقه دم بکشد؛ سپس "
     "با توجه به ذائقه خود آن را رقیق یا غلیظ‌تر سرو کنید. دور از رطوبت و نور نگهداری شود.",
     0, 470, "۵۰۰ گرم", "بسته‌بندی پاکتی ۵۰۰ گرمی", "چای سیلان"),
]

product_ids = []
new_product_slugs = []
for (name, cat_slug, price, discount, stock, sku, image, short, long_desc,
     featured, views, weight, pack, detail) in products:
    slug = slugify(name)
    new_product_slugs.append(slug)
    existing = db.execute(
        "SELECT id FROM products WHERE slug=?", (slug,)
    ).fetchone()
    if existing:
        pid = existing["id"]
        db.execute(
            "UPDATE products SET name=?, sku=?, short_desc=?, description=?, price=?, "
            "discount_price=?, stock=?, category_id=?, image=?, is_active=1, "
            "is_featured=?, views=? WHERE id=?",
            (name, sku, short, long_desc, price, discount, stock, cat_ids[cat_slug],
             image, featured, views, pid),
        )
    else:
        cur = db.execute(
            "INSERT INTO products (name, slug, sku, short_desc, description, price, "
            "discount_price, stock, category_id, image, is_active, is_featured, views) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (name, slug, sku, short, long_desc, price, discount, stock,
             cat_ids[cat_slug], image, 1, featured, views),
        )
        pid = cur.lastrowid
    product_ids.append(pid)

    # مشخصات محصول (با همان جدول product_specs موجود)
    db.execute("DELETE FROM product_specs WHERE product_id=?", (pid,))
    specs = [
        ("وزن خالص", weight),
        ("بسته‌بندی", pack),
        ("نوع محصول", detail),
        ("شرایط نگهداری", "در جای خشک و خنک، دور از نور مستقیم و رطوبت نگهداری شود."),
    ]
    for i, (k, v) in enumerate(specs):
        db.execute(
            "INSERT INTO product_specs (product_id, spec_key, spec_value, sort_order) "
            "VALUES (?,?,?,?)",
            (pid, k, v, i),
        )

# محصولات قدیمی کاتالوگ عمومی حذف نمی‌شوند؛ فقط از فروشگاه غیرفعال می‌شوند
# تا سوابق سفارش و داده‌های تاریخی دست‌نخورده باقی بماند.
db.execute(
    "UPDATE products SET is_active=0 WHERE slug NOT IN ({})".format(
        ",".join("?" * len(new_product_slugs))
    ),
    new_product_slugs,
)

# ---------------------------------------------------------------- بنرها
# دقیقاً دو بنر فعال: یکی در جایگاه hero و یکی در جایگاه promo (همان سازوکار فعلی).
hero_banner = db.execute(
    "SELECT id FROM banners WHERE position='hero' ORDER BY sort_order, id LIMIT 1"
).fetchone()
promo_banner = db.execute(
    "SELECT id FROM banners WHERE position='promo' ORDER BY sort_order, id LIMIT 1"
).fetchone()

if hero_banner:
    db.execute(
        "UPDATE banners SET title=?, subtitle=?, image=?, link=?, sort_order=1, is_active=1 "
        "WHERE id=?",
        ("عطر اصیل برنج ایرانی", "انتخابی خوش‌عطر برای سفره‌های ایرانی",
         "banners/banner-rice.jpg", "/products?category=rice", hero_banner["id"]),
    )
    hero_id = hero_banner["id"]
else:
    cur = db.execute(
        "INSERT INTO banners (title, subtitle, image, link, position, sort_order) "
        "VALUES (?,?,?,?,?,?)",
        ("عطر اصیل برنج ایرانی", "انتخابی خوش‌عطر برای سفره‌های ایرانی",
         "banners/banner-rice.jpg", "/products?category=rice", "hero", 1),
    )
    hero_id = cur.lastrowid

if promo_banner:
    db.execute(
        "UPDATE banners SET title=?, subtitle=?, image=?, link=?, sort_order=1, is_active=1 "
        "WHERE id=?",
        ("کیفیت در انتخاب، طعم در تجربه", "برنج، حبوبات، زعفران و چای با انتخابی مطمئن",
         "banners/banner-saffron-legumes-tea.jpg", "/products", promo_banner["id"]),
    )
    promo_id = promo_banner["id"]
else:
    cur = db.execute(
        "INSERT INTO banners (title, subtitle, image, link, position, sort_order) "
        "VALUES (?,?,?,?,?,?)",
        ("کیفیت در انتخاب، طعم در تجربه", "برنج، حبوبات، زعفران و چای با انتخابی مطمئن",
         "banners/banner-saffron-legumes-tea.jpg", "/products", "promo", 1),
    )
    promo_id = cur.lastrowid

# بنرهای اضافی قبلی غیرفعال می‌شوند تا دقیقاً دو بنر در فروشگاه نمایش داده شود.
db.execute(
    "UPDATE banners SET is_active=0 WHERE id NOT IN (?,?)", (hero_id, promo_id)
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
    (product_ids[0], "سارا محمدی", 5, "برنج هاشمی عطر خیلی خوبی دارد و بعد از پخت دانه‌ها کاملاً جدا می‌مانند."),
    (product_ids[4], "علی رضایی", 4, "عدس تمیز و یکدست بود؛ برای شوربا خیلی خوب پخت و بسته‌بندی هم مرتب بود."),
    (product_ids[8], "مریم کریمی", 5, "رنگ زعفران نگین هنگام دم‌کردن خیلی خوب آزاد شد و عطرش عالی بود."),
    (product_ids[12], "رضا احمدی", 5, "چای سیاه ممتاز طعم متعادلی دارد؛ برای پذیرایی مهمان کاملاً راضی بودم."),
]
if existing_comments == 0:
    for pid, name, rating, text in sample_comments:
        db.execute(
            "INSERT INTO comments (product_id, name, rating, text, status) VALUES (?,?,?,?,?)",
            (pid, name, rating, text, "approved"),
        )

# به‌روزرسانی امتیاز محصولات جدید بر اساس نظرات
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
