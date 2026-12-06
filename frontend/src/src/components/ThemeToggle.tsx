import { useState } from "react";
import { Icon } from "./Icon";

type Theme = "light" | "dark";

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "dark" ? "dark" : "light",
  );
  const dark = theme === "dark";
  function toggle() {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute("content", next === "dark" ? "#0c1422" : "#f6f8fb");
    setTheme(next);
    try {
      localStorage.setItem("touchstone-theme", next);
    } catch {
      /* The toggle still works for this visit. */
    }
  }
  return (
    <button
      type="button"
      className="theme-toggle"
      role="switch"
      aria-label="Dark mode"
      aria-checked={dark}
      title={dark ? "Switch to light mode" : "Switch to dark mode"}
      onClick={toggle}
    >
      <span className="theme-toggle-thumb" aria-hidden="true" />
      <span className="theme-sun" aria-hidden="true">
        <Icon name="sun" size={17} />
      </span>
      <span className="theme-moon" aria-hidden="true">
        <Icon name="moon" size={17} />
      </span>
    </button>
  );
}
