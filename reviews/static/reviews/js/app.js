// Minimal progressive enhancement (Charles's design + backend hooks). Every form
// works without JS; the server validates everything. Hooks: handbook/UI_INTEGRATION.md.
(function () {
  "use strict";

  // Upload: drag-and-drop, chosen-file state, Replace.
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
      if (!f) { chosen.hidden = true; hint.hidden = false; return; }
      nameEl.textContent = f.name + " (" + (f.size / 1048576).toFixed(1) + " MB)";
      chosen.hidden = false; hint.hidden = true;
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
      // Dropping only selects the file; review starts on the submit button.
      if (e.dataTransfer && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        show();
      }
    });
  }

  // Any form with data-prevent-double-submit: disable its submit button once.
  document.addEventListener("submit", function (e) {
    var form = e.target;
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
    var status = form.querySelector("[role=status]");
    if (status && form.hasAttribute("data-upload-form")) status.textContent = "Reading your deck and checking the numbers…";
  });

  // Client-side filtering of server-rendered rows (no access decisions here).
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
})();
