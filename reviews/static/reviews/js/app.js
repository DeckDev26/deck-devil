// Minimal progressive enhancement. All forms work without JS (server-side validation).
(function () {
  // Upload: drag-and-drop, chosen-file state, Replace, double-submit guard.
  var zone = document.querySelector("[data-dropzone]");
  if (zone) {
    var input = zone.querySelector("[data-file-input]");
    var hint = zone.querySelector("[data-file-hint]");
    var chosen = zone.querySelector("[data-file-chosen]");
    var nameEl = zone.querySelector("[data-file-name]");
    var choose = zone.querySelector("[data-choose]");

    var show = function () {
      var f = input.files && input.files[0];
      if (!f) { chosen.hidden = true; hint.hidden = false; return; }
      nameEl.textContent = f.name + " (" + (f.size / 1048576).toFixed(1) + " MB)";
      chosen.hidden = false; hint.hidden = true;
    };
    input.addEventListener("change", show);
    choose.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); }
    });
    zone.querySelector("[data-file-replace]").addEventListener("click", function () { input.click(); });
    ["dragenter", "dragover"].forEach(function (t) {
      zone.addEventListener(t, function (e) { e.preventDefault(); zone.classList.add("is-over"); });
    });
    ["dragleave", "drop"].forEach(function (t) {
      zone.addEventListener(t, function (e) { e.preventDefault(); zone.classList.remove("is-over"); });
    });
    zone.addEventListener("drop", function (e) {
      // Dropping only selects the file; review starts on the Generate button.
      if (e.dataTransfer && e.dataTransfer.files.length) {
        input.files = e.dataTransfer.files;
        show();
      }
    });
  }

  var form = document.querySelector("[data-upload-form]");
  if (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector("[data-submit]");
      if (btn.disabled) return;
      btn.disabled = true;
      var s = document.getElementById("submit-status");
      if (s) s.textContent = "Processing…";
    });
  }

  // Client-side list filtering for search boxes (server data only; no access decisions here).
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
