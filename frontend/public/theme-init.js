// Apply the saved preference before the interface is painted.
// A new visitor starts with the device's preferred color scheme.
(function () {
  let saved;
  try {
    saved = localStorage.getItem("touchstone-theme");
  } catch {
    /* Storage may be disabled. */
  }
  const theme =
    saved === "light" || saved === "dark"
      ? saved
      : window.matchMedia &&
          window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
  document.documentElement.dataset.theme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta)
    meta.setAttribute("content", theme === "dark" ? "#0c1422" : "#f6f8fb");
})();
