// Deck Devil — progressive enhancement on the 8020 design. Every form still works
// without JS; the server validates everything. Hooks: handbook/UI_INTEGRATION.md.
(function () {
  "use strict";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Upload box (Charles): chosen file name + drag and drop ---------------
  document.querySelectorAll('input[type="file"][name="deck_file"]').forEach(function (input) {
    var zone = input.closest("[data-dropzone]");
    var out = zone && zone.querySelector("[data-file-name]");
    // Deck title follows the file name until the user types their own title.
    var title = input.form && input.form.querySelector('input[name="title"]');
    var autoTitle = "";
    input.addEventListener("change", function () {
      if (out) out.textContent = input.files.length ? input.files[0].name : "";
      if (zone) zone.classList.toggle("has-file", input.files.length > 0);
      if (title && input.files.length && (!title.value.trim() || title.value === autoTitle)) {
        var name = input.files[0].name;
        var dot = name.lastIndexOf(".");
        autoTitle = (dot > 0 ? name.slice(0, dot) : name).slice(0, 255);
        title.value = autoTitle;
        title.dispatchEvent(new Event("input", { bubbles: true }));
      }
    });
  });
  document.querySelectorAll("[data-dropzone]").forEach(function (zone) {
    var input = zone.querySelector('input[type="file"]');
    if (!input) return;
    ["dragenter", "dragover"].forEach(function (evt) {
      zone.addEventListener(evt, function (e) { e.preventDefault(); zone.classList.add("is-dragover"); });
    });
    ["dragleave", "drop"].forEach(function (evt) {
      zone.addEventListener(evt, function () { zone.classList.remove("is-dragover"); });
    });
    zone.addEventListener("drop", function (e) {
      e.preventDefault();
      if (e.dataTransfer && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        input.dispatchEvent(new Event("change"));
      }
    });
  });

  // ---- Live clock on Home (Charles) -----------------------------------------
  var clock = document.querySelector("[data-clock]");
  if (clock) {
    var dateFmt = new Intl.DateTimeFormat("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });
    var timeFmt = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
    var tickClock = function () {
      var now = new Date();
      clock.textContent = dateFmt.format(now) + " · " + timeFmt.format(now);
      clock.setAttribute("datetime", now.toISOString());
    };
    tickClock();
    setInterval(tickClock, 1000);
  }

  // ---- Hamburger menu on narrow screens (Charles) ---------------------------
  (function () {
    var toggle = document.querySelector("[data-nav-toggle]");
    var nav = document.getElementById("site-nav");
    var overlay = document.querySelector("[data-nav-overlay]");
    if (!toggle || !nav || !overlay) return;
    var root = document.documentElement;
    var narrow = window.matchMedia("(max-width: 900px)");
    function setOpen(open) {
      nav.classList.toggle("is-open", open);
      overlay.hidden = !open;
      root.classList.toggle("nav-locked", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.setAttribute("aria-label", open ? "Tutup menu" : "Buka menu");
    }
    toggle.addEventListener("click", function () { setOpen(!nav.classList.contains("is-open")); });
    overlay.addEventListener("click", function () { setOpen(false); });
    nav.addEventListener("click", function (e) { if (e.target.closest("a")) setOpen(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("is-open")) { setOpen(false); toggle.focus(); }
    });
    narrow.addEventListener("change", function () { if (!narrow.matches) setOpen(false); });
  })();

  // ---- Toasts: slide in, auto-dismiss, pause on hover/focus -----------------
  document.querySelectorAll("[data-toast]").forEach(function (toast, i) {
    var timer = null;
    var wait = toast.hasAttribute("data-toast-sticky") ? 20000 : 5000 + i * 600;
    var close = function () {
      toast.classList.add("is-leaving");
      setTimeout(function () { toast.remove(); }, reduceMotion ? 0 : 250);
    };
    var arm = function () { clearTimeout(timer); timer = setTimeout(close, wait); };
    toast.querySelector("[data-toast-close]").addEventListener("click", close);
    toast.addEventListener("mouseenter", function () { clearTimeout(timer); });
    toast.addEventListener("focusin", function () { clearTimeout(timer); });
    toast.addEventListener("mouseleave", arm);
    arm();
  });

  function toast(text) {
    var box = document.querySelector(".toasts");
    if (!box) return;
    var el = document.createElement("div");
    el.className = "toast toast-success";
    el.setAttribute("role", "status");
    el.innerHTML = '<span class="toast-icon" aria-hidden="true">✓</span><p class="grow"></p>';
    el.querySelector("p").textContent = text;
    box.appendChild(el);
    setTimeout(function () { el.classList.add("is-leaving"); setTimeout(function () { el.remove(); }, 250); }, 3000);
  }

  // ---- Confirm dialog for destructive forms (data-confirm="...") ------------
  var dialog = document.getElementById("confirm-dialog");
  var pendingForm = null;
  if (dialog) {
    dialog.querySelector("[data-confirm-cancel]").addEventListener("click", function () { dialog.close(); });
    dialog.querySelector("[data-confirm-ok-btn]").addEventListener("click", function () {
      dialog.close();
      if (pendingForm) { pendingForm.dataset.confirmed = "1"; pendingForm.requestSubmit(); }
    });
  }

  // ---- Processing overlay while the server reviews a deck -------------------
  function showProcessing() {
    var overlay = document.getElementById("processing");
    if (!overlay) return;
    overlay.hidden = false;
    // The review runs in one request, so the bar is an estimate: it eases towards 95%
    // over the expected time and only reaches 100% when the result page takes over.
    var steps = overlay.querySelectorAll("[data-step]");
    var bar = overlay.querySelector("[data-progress]");
    var fill = overlay.querySelector("[data-progress-fill]");
    var pctOut = overlay.querySelector("[data-progress-pct]");
    var labelOut = overlay.querySelector("[data-progress-label]");
    var hint = overlay.querySelector("[data-processing-hint]");
    var eta = parseFloat(overlay.getAttribute("data-eta")) || 30;
    var start = Date.now(), shown = -1, timer;
    var render = function (pct) {
      if (pct === shown) return;
      shown = pct;
      fill.style.width = pct + "%";
      pctOut.textContent = pct + "%";
      bar.setAttribute("aria-valuenow", pct);
      var active = Math.min(steps.length - 1, Math.floor(pct / (95 / steps.length)));
      steps.forEach(function (s, k) {
        s.classList.toggle("is-done", k < active || pct === 100);
        s.classList.toggle("is-active", k === active && pct < 100);
      });
      labelOut.textContent = pct === 100 ? "Selesai, membuka hasil…" : steps[active].textContent;
    };
    var tick = function () {
      var t = (Date.now() - start) / 1000;
      var pct = Math.floor(95 * (1 - Math.exp(-2.3 * t / eta)));
      render(pct);
      if (t > eta * 1.2 && hint) hint.textContent = "Hampir selesai: AI masih menulis pertanyaan.";
    };
    tick();
    timer = setInterval(tick, 250);
    window.addEventListener("pagehide", function () { clearInterval(timer); render(100); });
  }

  // ---- Submit: confirm, double-submit guard, overlay ------------------------
  var dirty = false;
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form.hasAttribute("data-confirm") && form.dataset.confirmed !== "1" && dialog) {
      e.preventDefault();
      pendingForm = form;
      dialog.querySelector("#confirm-text").textContent = form.getAttribute("data-confirm");
      dialog.querySelector("[data-confirm-ok-btn]").textContent = form.getAttribute("data-confirm-ok") || "Lanjut";
      dialog.showModal();
      return;
    }
    dirty = false;
    if (!form.hasAttribute("data-prevent-double-submit")) return;
    if (form.dataset.submitting === "1") { e.preventDefault(); return; }
    form.dataset.submitting = "1";
    var btn = form.querySelector('button[type="submit"]');
    if (btn) {
      btn.disabled = true;
      if (btn.dataset.loadingText) {
        var label = btn.querySelector("span") || btn;
        label.textContent = btn.dataset.loadingText;
      }
    }
    if (form.hasAttribute("data-upload-form")) showProcessing();
  });

  // ---- Unsaved-changes guard + character counters ---------------------------
  document.querySelectorAll("[data-unsaved-guard]").forEach(function (form) {
    form.addEventListener("input", function () { dirty = true; });
  });
  window.addEventListener("beforeunload", function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });
  document.querySelectorAll("[data-char-count]").forEach(function (out) {
    var field = document.getElementById(out.getAttribute("data-char-count"));
    var max = parseInt(out.getAttribute("data-char-max"), 10);
    if (!field) return;
    var update = function () {
      out.textContent = field.value.length.toLocaleString() + " / " + max.toLocaleString();
      out.classList.toggle("is-near", field.value.length > max * 0.9);
    };
    field.addEventListener("input", update);
    update();
  });

  // ---- Client-side filters --------------------------------------------------
  document.querySelectorAll("[data-reviewer-search]").forEach(function (search) {
    var select = document.getElementById(search.getAttribute("data-reviewer-search"));
    if (!select) return;
    search.addEventListener("input", function () {
      var q = search.value.trim().toLowerCase();
      Array.prototype.forEach.call(select.options, function (opt) {
        if (!opt.value) return;
        opt.hidden = q !== "" && opt.text.toLowerCase().indexOf(q) === -1;
      });
    });
  });
  document.querySelectorAll("[data-filter-input]").forEach(function (box) {
    var list = document.getElementById(box.getAttribute("data-filter-input"));
    if (!list) return;
    var rows = list.querySelectorAll("[data-filter-row]");
    var count = document.querySelector("[data-filter-count]");
    box.addEventListener("input", function () {
      var q = box.value.trim().toLowerCase();
      var shown = 0;
      rows.forEach(function (r) {
        var hit = !q || r.getAttribute("data-filter-row").indexOf(q) !== -1;
        r.hidden = !hit;
        if (hit) shown++;
      });
      if (count) count.textContent = shown + " deck" + (shown === 1 ? "" : "s");
    });
  });

  // ---- Rehearsal readiness + small celebration ------------------------------
  var readiness = document.querySelector("[data-readiness]");
  if (readiness) {
    var key = "deckdevil:" + readiness.getAttribute("data-readiness");
    var total = parseInt(readiness.getAttribute("data-total"), 10);
    var fill = readiness.querySelector("[data-readiness-fill]");
    var label = readiness.querySelector("[data-readiness-label]");
    var celebrate = document.querySelector("[data-celebrate]");
    var state = {};
    try { state = JSON.parse(localStorage.getItem(key) || "{}"); } catch (err) { state = {}; }
    var boxes = document.querySelectorAll("[data-ready-toggle]");
    var render = function (justTicked) {
      var done = 0;
      boxes.forEach(function (b) {
        b.checked = !!state[b.getAttribute("data-ready-toggle")];
        b.closest(".q").classList.toggle("is-ready", b.checked);
        if (b.checked) done++;
      });
      fill.style.width = (total ? (done / total) * 100 : 0) + "%";
      label.textContent = done === total ? "Semua " + total + " siap. Go get them." : done + " dari " + total + " siap";
      readiness.classList.toggle("is-complete", done === total);
      if (celebrate) celebrate.hidden = done !== total;
      if (justTicked && done === total) confetti();
    };
    boxes.forEach(function (b) {
      b.addEventListener("change", function () {
        state[b.getAttribute("data-ready-toggle")] = b.checked;
        try { localStorage.setItem(key, JSON.stringify(state)); } catch (err) { /* private mode */ }
        render(b.checked);
      });
    });
    render(false);
  }

  function confetti() {
    if (reduceMotion) return;
    var colors = ["#8b1a2b", "#c2a063", "#f0d6d3", "#5a0f1d"];
    for (var i = 0; i < 28; i++) {
      var p = document.createElement("span");
      p.className = "confetti";
      p.style.left = (40 + Math.random() * 20) + "vw";
      p.style.background = colors[i % colors.length];
      p.style.setProperty("--dx", (Math.random() * 60 - 30) + "vw");
      p.style.setProperty("--rot", (Math.random() * 720 - 360) + "deg");
      p.style.animationDelay = (Math.random() * 0.2) + "s";
      document.body.appendChild(p);
      setTimeout(function (el) { el.remove(); }.bind(null, p), 1800);
    }
  }

  // ---- Slide lightbox ------------------------------------------------------
  var lightbox = document.getElementById("slide-lightbox");
  if (lightbox) {
    var lbImg = lightbox.querySelector("img");
    document.querySelectorAll("[data-slide-zoom]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        lbImg.src = btn.getAttribute("data-slide-zoom");
        lbImg.alt = btn.getAttribute("aria-label") || "Slide";
        lightbox.showModal();
      });
    });
    lightbox.addEventListener("click", function () { lightbox.close(); });
  }

  // ---- Question language: ID / EN (remembered per browser) ------------------
  var root = document.documentElement;
  var langButtons = document.querySelectorAll("[data-set-lang]");
  var applyLang = function (lang) {
    root.dataset.uiLang = lang;
    langButtons.forEach(function (b) { b.setAttribute("aria-pressed", b.getAttribute("data-set-lang") === lang ? "true" : "false"); });
    try { localStorage.setItem("deckdevil:lang", lang); } catch (err) { /* private mode */ }
  };
  langButtons.forEach(function (b) {
    b.addEventListener("click", function () { applyLang(b.getAttribute("data-set-lang")); });
  });
  if (langButtons.length) applyLang(root.dataset.uiLang === "en" ? "en" : "id");

  // ---- Copy all questions ----------------------------------------------------
  var copyBtn = document.querySelector("[data-copy-questions]");
  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var lines = [];
      document.querySelectorAll("#question-list .q").forEach(function (q, i) {
        var lang = root.dataset.uiLang === "en" ? "en" : "id";
        var span = q.querySelector('.q-text [data-lang="' + lang + '"]') || q.querySelector(".q-text");
        lines.push((i + 1) + ". " + span.textContent.trim());
      });
      var done = function () { toast(lines.length + " pertanyaan disalin. Tempel ke catatan latihanmu."); };
      if (navigator.clipboard) navigator.clipboard.writeText(lines.join("\n")).then(done, done);
    });
  }

  // ---- Account placeholder popover ---------------------------------------------
  var account = document.querySelector("[data-account]");
  if (account) {
    var accBtn = account.querySelector("[data-account-toggle]");
    var accPanel = account.querySelector(".account-panel");
    var setOpen = function (open, focusBack) {
      accPanel.hidden = !open;
      accBtn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) { var first = accPanel.querySelector("button"); if (first) first.focus(); }
      else if (focusBack) accBtn.focus();
    };
    accBtn.addEventListener("click", function () { setOpen(accPanel.hidden); });
    document.addEventListener("click", function (e) { if (!accPanel.hidden && !account.contains(e.target)) setOpen(false); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !accPanel.hidden) setOpen(false, true); });
    accPanel.querySelectorAll("[data-account-dummy]").forEach(function (b) {
      b.addEventListener("click", function () { setOpen(false, true); toast(b.getAttribute("data-account-dummy")); });
    });
  }
})();
