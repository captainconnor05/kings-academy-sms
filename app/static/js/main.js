(function () {
  "use strict";

  // Admin sidebar ---------------------------------------------------------
  var body = document.body;
  var sidebarToggle = document.getElementById("sidebarToggle");
  var sidebarOverlay = document.getElementById("sidebarOverlay");

  function closeSidebar() {
    body.classList.remove("sidebar-open");
  }

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", function () {
      body.classList.toggle("sidebar-open");
    });
  }

  if (sidebarOverlay) {
    sidebarOverlay.addEventListener("click", closeSidebar);
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      closeSidebar();
    }
  });

  window.addEventListener("resize", function () {
    if (window.innerWidth >= 1200) {
      closeSidebar();
    }
  });

  // Show / hide password --------------------------------------------------
  document.addEventListener("click", function (event) {
    var button = event.target.closest("[data-toggle-password]");
    if (!button) return;

    var target = document.querySelector(
      button.getAttribute("data-toggle-password")
    );
    if (!target) return;

    var isPassword = target.getAttribute("type") === "password";
    target.setAttribute("type", isPassword ? "text" : "password");
    var icon = button.querySelector("i");
    if (icon) {
      icon.classList.toggle("bi-eye", !isPassword);
      icon.classList.toggle("bi-eye-slash", isPassword);
    }
    button.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
    button.setAttribute("aria-pressed", isPassword ? "true" : "false");
  });

  // Confirm save, reset and other data-changing submissions ----------------
  var saveActionPattern = /(^|\s)(save|update|create|add|enrol|enroll|publish|record payment|generate invoices|set current|mark all read|reset|clear|restore|delete|remove)(\s|$)/;
  var nonActionPattern = /(^|\s)(filter|load|view|run report|search|sign in|login)(\s|$)/;

  function submittedButton(form, event) {
    if (event.submitter) return event.submitter;
    return form.querySelector('button[type="submit"], input[type="submit"]');
  }

  function confirmationMessage(form, event) {
    if (form.hasAttribute("data-confirm")) {
      return form.getAttribute("data-confirm") || "Are you sure?";
    }
    if (!document.body.classList.contains("admin-body")) return null;

    var button = submittedButton(form, event);
    if (!button) return null;

    var label = (button.textContent || button.value || "").trim().replace(/\s+/g, " ");
    var hint = (
      (button.getAttribute("title") || "") + " " +
      (button.getAttribute("aria-label") || "")
    ).trim().replace(/\s+/g, " ");
    var action = (label + " " + hint).toLowerCase();

    if (!saveActionPattern.test(action) || nonActionPattern.test(action)) {
      return null;
    }
    return "Please confirm: " + (label || hint || "continue") + ". Do you want to continue?";
  }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement)) return;

    var message = confirmationMessage(form, event);
    if (message && !window.confirm(message)) {
      event.preventDefault();
      return;
    }
    if (event.defaultPrevented) return;

    var button = submittedButton(form, event);
    if (!button || button.disabled) return;
    window.setTimeout(function () {
      button.disabled = true;
      button.classList.add("disabled");
    }, 0);
  });

  // Auto-dismiss flash messages -------------------------------------------
  document.querySelectorAll(".flash-stack .alert").forEach(function (alert) {
    window.setTimeout(function () {
      if (window.bootstrap && window.bootstrap.Alert) {
        window.bootstrap.Alert.getOrCreateInstance(alert).close();
      }
    }, 6000);
  });
})();
