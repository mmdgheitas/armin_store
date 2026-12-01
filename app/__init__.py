from __future__ import annotations

import json
import logging

from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import unquote

from flask import Flask, g, redirect, render_template, request
from markupsafe import Markup
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect

from app.config import Config
from app.db import close_db, get_db, run_migrations
from app.repositories.catalog import list_categories
from app.repositories.cms import find_redirect, list_pages
from app.repositories.settings import get_all_settings
from app.services.auth import load_current_user
from app.services.cart import build_cart_summary
from app.utils.persian import (
    sanitize_html,
    format_rial,
    format_toman,
    to_jalali,
    to_jalali_date,
    to_persian_digits,
)

csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])

ASSET_VERSION = "20261201-editorial"
