// Deck Devil — progressive enhancement. Every form still works without JS; the
// server validates everything. Hooks are documented in handbook/UI_INTEGRATION.md.
(function () {
  "use strict";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Toasts: slide in, auto-dismiss (sticky ones stay until closed) -------
  document.querySelectorAll("[data-toast]").forEach(function (toast, i) {
    var timer = null;
    var wait = toast.hasAttribute("data-toast-sticky") ? 20000 : 5000 + i * 600;
    var close = function () {
      toast.classList.add("is-leaving");
      setTimeout(function () { toast.remove(); }, reduceMotion ? 0 : 250);
    };
    var arm = function () { clearTimeout(timer); timer = setTimeout(close, wait); };
    toast.querySelector("[data-toast-close]").addEventListener("click", close);
    // Hovering or focusing a toast pauses it, so "Undo" never escapes the user.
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

  // ---- Upload: drag-and-drop, chosen-file state, Replace --------------------
  var zone = document.querySelector("[data-dropzone]");
  if (zone) {
    var input = zone.querySelector("[data-file-input]");
    var hint = zone.querySelector("[data-file-hint]");
    var chosen = zone.querySelector("[data-file-chosen]");
    var nameEl = zone.querySelector("[data-file-name]");
    var choose = zone.querySelector("[data-choose]");
    var replace = zone.querySelector("[data-file-replace]");
    var show = function () {
      var f = input.files && input.files[0];
      if (!f) { chosen.hidden = true; hint.hidden = false; zone.classList.remove("has-file"); return; }
      nameEl.textContent = f.name + " (" + (f.size / 1048576).toFixed(1) + " MB)";
      chosen.hidden = false; hint.hidden = true;
      zone.classList.add("has-file");
    };
    input.addEventListener("change", show);
    if (choose) choose.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); }
    });
    if (replace) replace.addEventListener("click", function () { input.click(); });
    ["dragenter", "dragover"].forEach(function (t) {
      zone.addEventListener(t, function (e) { e.preventDefault(); zone.classList.add("is-over"); });
    });
    ["dragleave", "drop"].forEach(function (t) {
      zone.addEventListener(t, function (e) { e.preventDefault(); zone.classList.remove("is-over"); });
    });
    zone.addEventListener("drop", function (e) {
      if (e.dataTransfer && e.dataTransfer.files.length) { input.files = e.dataTransfer.files; show(); }
    });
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

  // ---- Processing overlay: honest step-by-step progress while the server works
  function showProcessing() {
    var overlay = document.getElementById("processing");
    if (!overlay) return;
    overlay.hidden = false;
    var steps = overlay.querySelectorAll("[data-step]");
    var i = 0;
    var tick = function () {
      if (i > 0) steps[i - 1].classList.add("is-done");
      if (i < steps.length) { steps[i].classList.add("is-active"); i++; setTimeout(tick, 2600 + i * 900); }
      else overlay.querySelector("[data-processing-hint]").textContent = "Almost there: the AI is still writing. Hang tight.";
    };
    tick();
  }

  // ---- Submit handling: confirm, double-submit guard, overlay ---------------
  var dirty = false;
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form.hasAttribute("data-confirm") && form.dataset.confirmed !== "1" && dialog) {
      e.preventDefault();
      pendingForm = form;
      dialog.querySelector("#confirm-text").textContent = form.getAttribute("data-confirm");
      dialog.querySelector("[data-confirm-ok-btn]").textContent = form.getAttribute("data-confirm-ok") || "Continue";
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

  // ---- Unsaved-changes guard on editors -------------------------------------
  document.querySelectorAll("[data-unsaved-guard]").forEach(function (form) {
    form.addEventListener("input", function () { dirty = true; });
  });
  window.addEventListener("beforeunload", function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });

  // ---- Character counters ---------------------------------------------------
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

  // ---- Client-side filtering of server-rendered rows ------------------------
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

  // ---- Rehearsal readiness: tick questions, celebrate when all are ready ----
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
    var render = function (justFinished) {
      var done = 0;
      boxes.forEach(function (b) {
        b.checked = !!state[b.getAttribute("data-ready-toggle")];
        b.closest(".q").classList.toggle("is-ready", b.checked);
        if (b.checked) done++;
      });
      fill.style.width = (total ? (done / total) * 100 : 0) + "%";
      label.textContent = done === total ? "All " + total + " ready. Go get them." : done + " of " + total + " ready";
      readiness.classList.toggle("is-complete", done === total);
      if (celebrate) celebrate.hidden = done !== total;
      if (justFinished && done === total) confetti();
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

  // ---- Copy all questions for rehearsal --------------------------------------
  var copyBtn = document.querySelector("[data-copy-questions]");
  if (copyBtn) {
    copyBtn.addEventListener("click", function () {
      var lines = [];
      document.querySelectorAll("#question-list .q").forEach(function (q, i) {
        lines.push((i + 1) + ". " + q.querySelector(".q-text").textContent.trim());
      });
      var text = lines.join("\n");
      var done = function () { toast("Copied " + lines.length + " questions. Paste them into your rehearsal notes."); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, done);
    });
  }
})();
