/* theme.js - applies the saved theme before the page is drawn, so it never flashes. */
(function applySavedTheme() {
  try {
    document.documentElement.dataset.theme = localStorage.getItem("theme") === "light" ? "light" : "dark";
  } catch {
    document.documentElement.dataset.theme = "dark"; // storage is blocked
  }
})();
