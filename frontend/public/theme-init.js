// Runs before first paint so a saved theme never flashes the wrong colours.
// External file (not inline) so the Content-Security-Policy can forbid inline scripts.
(function () {
  try {
    var saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") {
      document.documentElement.dataset.theme = saved;
    }
  } catch {
    // Storage blocked (private mode): fall back to the OS preference.
  }
})();
