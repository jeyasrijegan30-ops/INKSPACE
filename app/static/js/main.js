// Client-side scripts for INKSPACE
document.addEventListener("DOMContentLoaded", function () {
    var dropdown = document.getElementById("userDropdown");
    var toggleBtn = document.getElementById("userDropdownBtn");

    if (dropdown && toggleBtn) {
        toggleBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            var isOpen = dropdown.classList.toggle("open");
            toggleBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
        });

        document.addEventListener("click", function (e) {
            if (!dropdown.contains(e.target)) {
                dropdown.classList.remove("open");
                toggleBtn.setAttribute("aria-expanded", "false");
            }
        });
    }
});

document.addEventListener("DOMContentLoaded", function () {
    // AJAX Like toggle
    document.querySelectorAll(".js-like-form").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" }
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    var btn = form.querySelector(".js-like-btn");
                    var label = form.querySelector(".js-like-label");
                    var count = form.querySelector(".js-like-count");
                    if (label) label.textContent = data.liked ? "Liked" : "Like";
                    if (count) count.textContent = data.likes_count;
                    if (btn) {
                        btn.classList.toggle("btn-primary", data.liked);
                        btn.classList.toggle("btn-outline", !data.liked);
                    }
                });
        });
    });

    // AJAX Bookmark toggle
    document.querySelectorAll(".js-bookmark-form").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" }
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    var btn = form.querySelector(".js-bookmark-btn");
                    var label = form.querySelector(".js-bookmark-label");
                    if (label) label.textContent = data.bookmarked ? "Saved" : "Save";
                    if (btn) {
                        btn.classList.toggle("btn-primary", data.bookmarked);
                        btn.classList.toggle("btn-outline", !data.bookmarked);
                    }
                });
        });
    });

    // Copy Blog Link
    document.querySelectorAll(".js-copy-link-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
            var url = btn.getAttribute("data-url") || window.location.href;
            var feedback = btn.parentElement.querySelector(".js-copy-feedback");
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(url).then(function () {
                    if (feedback) {
                        feedback.textContent = "Link copied!";
                        setTimeout(function () { feedback.textContent = ""; }, 2500);
                    }
                });
            }
        });
    });

    // Native Web Share API
    document.querySelectorAll(".js-native-share-btn").forEach(function (btn) {
        if (navigator.share) {
            btn.style.display = "inline-block";
            btn.addEventListener("click", function () {
                navigator.share({
                    title: btn.getAttribute("data-title"),
                    url: btn.getAttribute("data-url") || window.location.href
                }).catch(function () {});
            });
        }
    });
});

document.addEventListener("DOMContentLoaded", function () {
    // Cover image upload preview
    document.querySelectorAll(".js-cover-input").forEach(function (input) {
        input.addEventListener("change", function () {
            var box = input.parentElement.querySelector(".js-cover-preview-box");
            var img = input.parentElement.querySelector(".js-cover-preview-img");
            if (input.files && input.files[0] && box && img) {
                var reader = new FileReader();
                reader.onload = function (ev) {
                    img.src = ev.target.result;
                    box.style.display = "block";
                };
                reader.readAsDataURL(input.files[0]);
            }
        });
    });

    // Editor live preview toggle
    document.querySelectorAll(".js-toggle-preview-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
            var form = btn.closest("form");
            var panel = form.querySelector(".js-editor-preview");
            if (!panel) return;
            var isHidden = panel.style.display === "none";
            if (isHidden) {
                panel.querySelector(".js-preview-title").textContent =
                    form.querySelector("#title").value || "Untitled Story";
                panel.querySelector(".js-preview-category").textContent =
                    form.querySelector("#category").value || "Uncategorized";
                panel.querySelector(".js-preview-content").textContent =
                    form.querySelector("#content").value || "";
                panel.style.display = "block";
                btn.textContent = "Hide Preview";
            } else {
                panel.style.display = "none";
                btn.textContent = "Preview";
            }
        });
    });
});

document.addEventListener("DOMContentLoaded", function () {
    // Notification bell dropdown
    var notifDropdown = document.getElementById("notifDropdown");
    var notifBtn = document.getElementById("notifBellBtn");
    if (notifDropdown && notifBtn) {
        notifBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            var isOpen = notifDropdown.classList.toggle("open");
            notifBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");
        });
        document.addEventListener("click", function (e) {
            if (!notifDropdown.contains(e.target)) {
                notifDropdown.classList.remove("open");
                notifBtn.setAttribute("aria-expanded", "false");
            }
        });
    }

    function updateUnreadBadges(count) {
        document.querySelectorAll(".js-notif-badge").forEach(function (badge) {
            badge.textContent = count;
            badge.style.display = count > 0 ? "inline-flex" : "none";
        });
    }

    // AJAX Mark single notification as read
    document.querySelectorAll(".js-mark-read-form").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" }
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    var item = form.closest(".notification-item");
                    if (item) item.classList.remove("unread");
                    form.remove();
                    updateUnreadBadges(data.unread_count);
                });
        });
    });

    // AJAX Mark all notifications as read
    document.querySelectorAll(".js-mark-all-read-form").forEach(function (form) {
        form.addEventListener("submit", function (e) {
            e.preventDefault();
            fetch(form.action, {
                method: "POST",
                headers: { "X-Requested-With": "XMLHttpRequest" }
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    document.querySelectorAll(".notification-item.unread").forEach(function (el) {
                        el.classList.remove("unread");
                    });
                    document.querySelectorAll(".js-mark-read-form").forEach(function (f) {
                        f.remove();
                    });
                    updateUnreadBadges(data.unread_count);
                });
        });
    });

    // Reply form toggle
    document.querySelectorAll(".js-reply-toggle").forEach(function (btn) {
        btn.addEventListener("click", function () {
            var id = btn.getAttribute("data-comment-id");
            var form = document.getElementById("replyForm-" + id);
            if (form) {
                form.style.display = form.style.display === "none" ? "block" : "none";
            }
        });
    });
});

document.addEventListener("DOMContentLoaded", function () {
    // Inline image upload inside blog editor
    document.querySelectorAll(".js-insert-inline-btn").forEach(function (btn) {
        var fileInput = btn.parentElement.querySelector(".js-inline-image-input");
        var status = btn.parentElement.querySelector(".js-inline-status");
        var textarea = btn.closest(".form-group").querySelector("textarea");
        if (!fileInput || !textarea) return;

        btn.addEventListener("click", function () {
            fileInput.click();
        });

        fileInput.addEventListener("change", function () {
            if (!fileInput.files || !fileInput.files[0]) return;
            var formData = new FormData();
            formData.append("image", fileInput.files[0]);
            if (status) status.textContent = "Uploading...";

            fetch(btn.getAttribute("data-upload-url"), {
                method: "POST",
                body: formData
            })
                .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
                .then(function (res) {
                    if (!res.ok) {
                        if (status) status.textContent = res.data.error || "Upload failed.";
                        return;
                    }
                    var snippet = "\n![" + fileInput.files[0].name + "](" + res.data.url + ")\n";
                    textarea.value += snippet;
                    if (status) status.textContent = "Inserted!";
                    fileInput.value = "";
                })
                .catch(function () {
                    if (status) status.textContent = "Upload failed.";
                });
        });
    });
});

document.addEventListener("DOMContentLoaded", function () {
    // Reading progress bar on blog detail pages
    var progressBar = document.getElementById("readingProgressBar");
    if (progressBar) {
        window.addEventListener("scroll", function () {
            var docHeight = document.documentElement.scrollHeight - window.innerHeight;
            var pct = docHeight > 0 ? Math.min(100, (window.scrollY / docHeight) * 100) : 0;
            progressBar.style.width = pct + "%";
        });
    }
});
