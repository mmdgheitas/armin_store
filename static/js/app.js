/* ============================================================
   آرمین‌استور — اسکریپت‌های عمومی
   ============================================================ */
(function () {
    "use strict";

    const CSRF = window.APP.csrfToken;

    /* ---------------------------------------------- آیکون‌های SVG برای JS */
    const ICON_PATHS = {
        success: '<circle cx="12" cy="12" r="8.8"/><path d="M8.2 12.2l2.6 2.6 4.8-5"/>',
        danger:  '<circle cx="12" cy="12" r="8.8"/><path d="M9.3 9.3l5.4 5.4M14.7 9.3l-5.4 5.4"/>',
        info:    '<circle cx="12" cy="12" r="8.8"/><path d="M12 11v5.4M12 7.9v.1"/>',
        close:   '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>'
    };
    function svgIcon(name, size = 18) {
        return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none"
            stroke="currentColor" stroke-width="1.7" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ICON_PATHS.info}</svg>`;
    }
    window.svgIcon = svgIcon;

    /* ---------------------------------------------- Toast */
    function toast(message, type = "success") {
        const wrap = document.getElementById("toast-wrap");
        if (!wrap) return;
        const el = document.createElement("div");
        el.className = "toast " + type;
        el.innerHTML = svgIcon(type, 19) + "<span>" + message + "</span>";
        wrap.appendChild(el);
        setTimeout(() => {
            el.classList.add("out");
            setTimeout(() => el.remove(), 320);
        }, 3200);
    }
    window.toast = toast;

    /* ---------------------------------------------- تم روشن/تاریک */
    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
        themeBtn.addEventListener("click", () => {
            const cur = document.documentElement.getAttribute("data-theme");
            const next = cur === "dark" ? "light" : "dark";
            document.documentElement.setAttribute("data-theme", next);
            localStorage.setItem("theme", next);
            document.body.classList.toggle("is-dark", next === "dark");
        });
        document.body.classList.toggle(
            "is-dark",
            document.documentElement.getAttribute("data-theme") === "dark"
        );
    }

    /* ---------------------------------------------- هدر چسبان */
    const header = document.getElementById("site-header");
    if (header) {
        let lastScroll = 0;
        window.addEventListener("scroll", () => {
            header.classList.toggle("scrolled", window.scrollY > 10);
        }, { passive: true });
    }

    /* ---------------------------------------------- منوی موبایل */
    const menuBtn = document.getElementById("mobile-menu-btn");
    const mainNav = document.getElementById("main-nav");
    if (menuBtn && mainNav) {
        menuBtn.addEventListener("click", () => mainNav.classList.toggle("open"));
    }

    /* ---------------------------------------------- بج سبد خرید (AJAX polling) */
    function setCartBadge(count) {
        const badge = document.getElementById("cart-badge");
        if (!badge) return;
        badge.textContent = toFaDigits(count);
        badge.classList.toggle("show", count > 0);
        badge.classList.remove("bump");
        void badge.offsetWidth;
        badge.classList.add("bump");
    }

    function toFaDigits(n) {
        return String(n).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d]);
    }
    window.toFaDigits = toFaDigits;
    window.setCartBadge = setCartBadge;

    // polling سبک هر ۴۵ ثانیه — فقط اگر تب فعال باشد
    let pollTimer = null;
    function pollCart() {
        if (document.hidden) return;
        fetch(window.APP.cartCountUrl, { headers: { "X-Requested-With": "XMLHttpRequest" } })
            .then(r => r.json())
            .then(d => setCartBadge(d.count))
            .catch(() => {});
    }
    if (document.getElementById("cart-badge")) {
        pollTimer = setInterval(pollCart, 45000);
        document.addEventListener("visibilitychange", () => { if (!document.hidden) pollCart(); });
    }

    /* ---------------------------------------------- جستجوی زنده */
    const searchInput = document.getElementById("search-input");
    const suggestBox = document.getElementById("search-suggestions");
    if (searchInput && suggestBox) {
        let debounce = null;
        let lastQuery = "";

        searchInput.addEventListener("input", () => {
            const q = searchInput.value.trim();
            clearTimeout(debounce);
            if (q.length < 2) {
                suggestBox.classList.remove("open");
                return;
            }
            debounce = setTimeout(() => {
                lastQuery = q;
                fetch(window.APP.searchUrl + "?q=" + encodeURIComponent(q))
                    .then(r => r.json())
                    .then(d => {
                        if (lastQuery !== q) return;
                        if (!d.items.length) {
                            suggestBox.innerHTML = '<div style="padding:16px;color:var(--muted);font-size:14px">نتیجه‌ای یافت نشد</div>';
                        } else {
                            suggestBox.innerHTML = d.items.map(it => `
                                <a href="/product/${encodeURIComponent(it.slug)}">
                                    <img src="/static/images/${it.image || 'products/headphones.jpg'}" alt="">
                                    <span class="ss-name">${escapeHtml(it.name)}</span>
                                    <span class="ss-price">${it.price} ریال</span>
                                </a>`).join("");
                        }
                        suggestBox.classList.add("open");
                    })
                    .catch(() => {});
            }, 260);
        });

        document.addEventListener("click", e => {
            if (!suggestBox.contains(e.target) && e.target !== searchInput) {
                suggestBox.classList.remove("open");
            }
        });

        searchInput.addEventListener("keydown", e => {
            if (e.key === "Escape") suggestBox.classList.remove("open");
        });
    }

    function escapeHtml(s) {
        const div = document.createElement("div");
        div.textContent = s;
        return div.innerHTML;
    }

    /* ---------------------------------------------- افزودن به سبد (AJAX) */
    document.addEventListener("click", e => {
        const btn = e.target.closest("[data-add-cart]");
        if (!btn) return;
        e.preventDefault();
        if (btn.disabled) return;
        const productId = btn.dataset.addCart;
        const qtyInput = document.getElementById("qty-input");
        const quantity = btn.dataset.qty || (qtyInput ? qtyInput.value : 1);

        const orig = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = "در حال افزودن...";

        const body = new FormData();
        body.append("product_id", productId);
        body.append("quantity", quantity);
        body.append("csrf_token", CSRF);

        fetch("/api/cart/add", { method: "POST", body })
            .then(r => r.json())
            .then(d => {
                toast(d.message, d.ok ? "success" : "danger");
                if (d.ok) {
                    setCartBadge(d.count);
                    btn.classList.add("added");
                    btn.innerHTML = svgIcon("success", 17) + "<span>اضافه شد</span>";
                    setTimeout(() => {
                        btn.classList.remove("added");
                        btn.innerHTML = orig;
                        btn.disabled = false;
                    }, 1600);
                } else {
                    btn.innerHTML = orig;
                    btn.disabled = false;
                }
            })
            .catch(() => {
                toast("خطا در ارتباط با سرور", "danger");
                btn.innerHTML = orig;
                btn.disabled = false;
            });
    });

    /* ---------------------------------------------- تایید حذف */
    document.addEventListener("submit", e => {
        const form = e.target;
        if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
            e.preventDefault();
        }
    });

    /* ---------------------------------------------- انیمیشن ورود */
    const revealEls = document.querySelectorAll(".reveal");
    if (revealEls.length) {
        if ("IntersectionObserver" in window) {
            const io = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add("visible");
                        io.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
            revealEls.forEach(el => io.observe(el));
        } else {
            revealEls.forEach(el => el.classList.add("visible"));
        }
    }

    /* ---------------------------------------------- اسلایدر هیرو */
    const slides = document.querySelectorAll(".hero-slide");
    const dots = document.querySelectorAll(".hero-dots button");
    if (slides.length > 1) {
        let idx = 0;
        let autoTimer = null;
        function go(i) {
            idx = (i + slides.length) % slides.length;
            slides.forEach((s, k) => s.classList.toggle("active", k === idx));
            dots.forEach((d, k) => d.classList.toggle("active", k === idx));
        }
        function startAuto() {
            stopAuto();
            autoTimer = setInterval(() => go(idx + 1), 6000);
        }
        function stopAuto() { if (autoTimer) clearInterval(autoTimer); }
        dots.forEach((d, k) => d.addEventListener("click", () => { go(k); startAuto(); }));
        const hero = document.querySelector(".hero-visual");
        if (hero) {
            hero.addEventListener("mouseenter", stopAuto);
            hero.addEventListener("mouseleave", startAuto);
        }
        go(0);
        startAuto();
    }
})();
