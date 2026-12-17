(function () {
  var toggle = document.querySelector("[data-nav-toggle]");
  var nav = document.getElementById("sidebar-nav");
  if (toggle && nav) {
    function setNavOpen(open) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      nav.classList.toggle("is-open", open);
    }

    toggle.addEventListener("click", function () {
      setNavOpen(toggle.getAttribute("aria-expanded") !== "true");
    });

    nav.addEventListener("click", function (event) {
      if (event.target.closest("a.nav-item") && window.matchMedia("(max-width: 780px)").matches) {
        setNavOpen(false);
      }
    });
  }

  var accountDropdown = document.querySelector("[data-account-dropdown]");
  var accountToggle = document.querySelector("[data-account-toggle]");
  var accountMenu = document.getElementById("account-menu");
  if (accountDropdown && accountToggle && accountMenu) {
    function setAccountOpen(open) {
      accountToggle.setAttribute("aria-expanded", open ? "true" : "false");
      accountMenu.hidden = !open;
    }

    accountToggle.addEventListener("click", function (event) {
      event.stopPropagation();
      setAccountOpen(accountMenu.hidden);
    });

    document.addEventListener("click", function (event) {
      if (!accountMenu.hidden && !accountDropdown.contains(event.target)) {
        setAccountOpen(false);
      }
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    if (accountToggle && accountMenu && !accountMenu.hidden) {
      accountToggle.setAttribute("aria-expanded", "false");
      accountMenu.hidden = true;
      accountToggle.focus();
      return;
    }
    if (toggle && nav && toggle.getAttribute("aria-expanded") === "true") {
      toggle.setAttribute("aria-expanded", "false");
      nav.classList.remove("is-open");
      toggle.focus();
    }
  });
})();
