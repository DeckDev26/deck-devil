// Minimal behaviour for Deck Devil. Hooks are data-* attributes documented in
// handbook/UI_INTEGRATION.md: keep them when restyling templates.
(function () {
  "use strict";

  // Show the chosen file name under the upload box.
  document.querySelectorAll('input[type="file"][name="deck_file"]').forEach(function (input) {
    var out = input.closest("[data-dropzone]") && input.closest("[data-dropzone]").querySelector("[data-file-name]");
    input.addEventListener("change", function () {
      if (out) out.textContent = input.files.length ? input.files[0].name : "";
    });
  });

  // Drag and drop onto [data-dropzone] fills its file input (the button still works alone).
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

  // Filter reviewer <select> options by a search box: data-reviewer-search="<select id>".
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

  // Prevent double submit; the button text becomes data-loading-text.
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.hasAttribute("data-prevent-double-submit")) return;
    if (form.dataset.submitting === "1") { e.preventDefault(); return; }
    form.dataset.submitting = "1";
    var btn = form.querySelector('button[type="submit"]');
    if (btn) {
      btn.disabled = true;
      if (btn.dataset.loadingText) btn.textContent = btn.dataset.loadingText;
    }
  });

  // Drawer: open from [data-drawer-open="<url>"], close with [data-drawer-close] or Escape.
  var drawer = document.getElementById("deck-drawer");
  if (!drawer) return;
  var body = drawer.querySelector("[data-drawer-body]");
  var lastTrigger = null;

  function openDrawer() {
    drawer.hidden = false;
    drawer.focus();
  }

  function closeDrawer() {
    drawer.hidden = true;
    var url = new URL(window.location.href);
    if (url.searchParams.has("open")) {
      url.searchParams.delete("open");
      window.history.replaceState(null, "", url);
    }
    if (lastTrigger) lastTrigger.focus();
  }

  document.addEventListener("click", function (e) {
    var opener = e.target.closest("[data-drawer-open]");
    if (opener) {
      lastTrigger = opener;
      fetch(opener.getAttribute("data-drawer-open"), { headers: { "X-Requested-With": "fetch" } })
        .then(function (res) { if (!res.ok) throw new Error(res.status); return res.text(); })
        .then(function (html) { body.innerHTML = html; openDrawer(); })
        .catch(function () { body.innerHTML = '<p role="alert">Detail gagal dimuat. Coba lagi.</p>'; openDrawer(); });
      return;
    }
    if (e.target.closest("[data-drawer-close]")) closeDrawer();
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !drawer.hidden) closeDrawer();
  });

  // Drawer opened by the server (?open=<id>): remember its row for focus return.
  if (!drawer.hidden) {
    var openId = new URL(window.location.href).searchParams.get("open");
    var row = openId && document.getElementById("deck-" + openId);
    lastTrigger = row ? row.querySelector("[data-drawer-open]") : null;
    drawer.focus();
  }
})();
