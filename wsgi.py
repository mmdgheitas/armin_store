"""نقطه ورود برای هاست لینوکس / cPanel (Python Passenger یا uWSGI).

در cPanel: در بخش «Setup Python App» مقدار Application startup file را
روی wsgi.py و Application entry point را روی app تنظیم کنید.
"""
from app import app

# برای Passenger/cPanel
application = app

if __name__ == "__main__":
    app.run()
