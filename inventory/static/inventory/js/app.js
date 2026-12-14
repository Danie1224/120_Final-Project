/* StockWise Inventory: small progressive-enhancement helpers (no framework). */
(function () {
  "use strict";

  var THEME_KEY = "stockwise-theme";

  function storedTheme() {
    try { return window.localStorage.getItem(THEME_KEY); } catch (e) { return null; }
  }

  function saveTheme(theme) {
    try { window.localStorage.setItem(THEME_KEY, theme); } catch (e) { /* private mode etc. */ }
  }

  function currentTheme() {
    return document.documentElement.getAttribute("data-bs-theme") === "dark" ? "dark" : "light";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-bs-theme", theme);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      btn.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
      btn.setAttribute("title", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    });
    document.dispatchEvent(new CustomEvent("sw:themechange", { detail: { theme: theme } }));
  }

  window.StockWise = { currentTheme: currentTheme };

  document.addEventListener("DOMContentLoaded", function () {
    var hasBootstrap = typeof window.bootstrap !== "undefined";

    // ---- theme toggle ------------------------------------------------------
    applyTheme(currentTheme());
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var next = currentTheme() === "dark" ? "light" : "dark";
        saveTheme(next);
        applyTheme(next);
      });
    });
    // follow the OS setting until the user picks a theme explicitly
    try {
      var mq = window.matchMedia("(prefers-color-scheme: dark)");
      var onChange = function (e) { if (!storedTheme()) { applyTheme(e.matches ? "dark" : "light"); } };
      if (mq.addEventListener) { mq.addEventListener("change", onChange); }
    } catch (e) { /* old browsers */ }

    if (!hasBootstrap) { return; }

    // ---- toasts (Django messages) -----------------------------------------
    document.querySelectorAll(".toast[data-autoshow]").forEach(function (el) {
      var delay = parseInt(el.getAttribute("data-delay") || "5000", 10);
      new bootstrap.Toast(el, { delay: delay, autohide: true }).show();
    });

    // ---- tooltips ----------------------------------------------------------
    document.querySelectorAll("[data-tooltip]").forEach(function (el) {
      new bootstrap.Tooltip(el, { title: el.getAttribute("data-tooltip"), trigger: "hover focus" });
    });

    // ---- delete confirmation modal ----------------------------------------
    var modalEl = document.getElementById("deleteModal");
    if (modalEl) {
      var modal = new bootstrap.Modal(modalEl);
      document.addEventListener("click", function (ev) {
        var trigger = ev.target.closest("[data-delete-url]");
        if (!trigger) { return; }
        ev.preventDefault();
        var tip = bootstrap.Tooltip.getInstance(trigger);
        if (tip) { tip.hide(); }
        modalEl.querySelector("form").setAttribute("action", trigger.getAttribute("data-delete-url"));
        modalEl.querySelector("[data-delete-name]").textContent = trigger.getAttribute("data-delete-name") || "this item";
        modalEl.querySelector("[data-delete-type]").textContent = trigger.getAttribute("data-delete-type") || "item";
        var warn = modalEl.querySelector("[data-delete-warning]");
        var text = trigger.getAttribute("data-delete-warning") || "";
        warn.textContent = text;
        warn.classList.toggle("d-none", !text);
        modal.show();
      });
    }
  });

  document.addEventListener("DOMContentLoaded", function () {
    // ---- show / hide password ---------------------------------------------
    document.querySelectorAll("[data-password-toggle]").forEach(function (btn) {
      var input = document.getElementById(btn.getAttribute("data-password-toggle"));
      if (!input) { return; }
      btn.addEventListener("click", function () {
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.setAttribute("aria-pressed", show ? "true" : "false");
        btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
        btn.querySelector("i").className = show ? "bi bi-eye-slash" : "bi bi-eye";
      });
    });

    // ---- loading state on submit ------------------------------------------
    document.querySelectorAll("form[data-loading]").forEach(function (form) {
      form.addEventListener("submit", function () {
        var btn = form.querySelector("[type=submit]");
        if (!btn || btn.disabled) { return; }
        btn.setAttribute("aria-busy", "true");
        btn.disabled = true;
        var label = btn.getAttribute("data-loading-text") || "Please wait…";
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>' + label;
      });
    });
  });
})();
