/* ============================================================
   پنل مدیریت — اسکریپت مشترک
   ============================================================ */
(function () {
    "use strict";

    /* منوی موبایل */
    const menuBtn = document.getElementById("admin-menu-btn");
    const sidebar = document.getElementById("admin-sidebar");
    if (menuBtn && sidebar) {
        menuBtn.addEventListener("click", () => sidebar.classList.toggle("open"));
        document.addEventListener("click", e => {
            if (window.innerWidth <= 900 && sidebar.classList.contains("open") &&
                !sidebar.contains(e.target) && e.target !== menuBtn) {
                sidebar.classList.remove("open");
            }
        });
    }

    /* Toast */
    function toast(message, type = "success") {
        const wrap = document.getElementById("toast-wrap");
        if (!wrap) return;
        const el = document.createElement("div");
        el.className = "toast " + type;
        el.innerHTML = (type === "success" ? "✓ " : "✕ ") + message;
        wrap.appendChild(el);
        setTimeout(() => {
            el.classList.add("out");
            setTimeout(() => el.remove(), 320);
        }, 3200);
    }
    window.toast = toast;

    /* اعلان‌ها با AJAX polling */
    const notifBtn = document.getElementById("notif-btn");
    const notifPanel = document.getElementById("notif-panel");
    const notifBadge = document.getElementById("notif-badge");
    const notifList = document.getElementById("notif-list");

    let lastCount = 0;

    function renderNotifications(data) {
        if (data.count > 0) {
            notifBadge.hidden = false;
            notifBadge.textContent = toFaDigits(data.count);
        } else {
            notifBadge.hidden = true;
        }
        if (!data.items.length) {
            notifList.innerHTML = '<div class="notif-empty">اعلان جدیدی ندارید ✦</div>';
        } else {
            notifList.innerHTML = data.items.map(n => `
                <a class="notif-item" href="${n.link}">
                    <b>${n.title}</b>
                    <small>${n.time}</small>
                </a>`).join("");
        }
        lastCount = data.count;
    }

    function pollNotifications() {
        if (!notifBtn || document.hidden) return;
        fetch(window.ADMIN.notificationsUrl)
            .then(r => r.json())
            .then(data => {
                renderNotifications(data);
            })
            .catch(() => {});
    }

    if (notifBtn && notifPanel) {
        notifBtn.addEventListener("click", e => {
            e.stopPropagation();
            notifPanel.classList.toggle("open");
            if (notifPanel.classList.contains("open")) pollNotifications();
        });
        document.addEventListener("click", e => {
            if (!notifPanel.contains(e.target) && e.target !== notifBtn) {
                notifPanel.classList.remove("open");
            }
        });
        const readAll = document.getElementById("notif-read-all");
        if (readAll) {
            readAll.addEventListener("click", () => {
                fetch(window.ADMIN.notificationsReadUrl, {
                    method: "POST",
                    headers: { "X-CSRFToken": window.ADMIN.csrfToken }
                }).then(() => {
                    notifPanel.classList.remove("open");
                    pollNotifications();
                });
            });
        }
        pollNotifications();
        setInterval(pollNotifications, 30000);
    }

    function toFaDigits(n) {
        return String(n).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d]);
    }
    window.toFaDigits = toFaDigits;

    /* پیش‌نمایش تصویر در آپلود */
    document.querySelectorAll(".file-drop").forEach(drop => {
        const input = drop.querySelector("input[type=file]");
        const label = drop.querySelector(".fd-label");
        if (!input) return;
        drop.addEventListener("click", () => input.click());
        input.addEventListener("change", () => {
            if (input.files.length && label) {
                label.textContent = input.files[0].name;
            }
        });
        ["dragover", "dragleave", "drop"].forEach(evt => {
            drop.addEventListener(evt, e => {
                e.preventDefault();
                drop.classList.toggle("dragover", evt === "dragover");
                if (evt === "drop" && e.dataTransfer.files.length) {
                    input.files = e.dataTransfer.files;
                    if (label) label.textContent = input.files[0].name;
                }
            });
        });
    });

    /* مشخصات فنی پویا */
    const specRows = document.getElementById("spec-rows");
    const addSpecBtn = document.getElementById("add-spec");
    if (specRows && addSpecBtn) {
        addSpecBtn.addEventListener("click", () => {
            const row = document.createElement("div");
            row.className = "spec-row";
            row.innerHTML = `
                <input class="input" name="spec_key" placeholder="عنوان (مثلاً وزن)">
                <input class="input" name="spec_value" placeholder="مقدار (مثلاً ۲۵۰ گرم)">
                <button type="button" class="tbl-btn danger" onclick="this.parentElement.remove()">✕</button>`;
            specRows.appendChild(row);
            row.querySelector("input").focus();
        });
    }
})();
