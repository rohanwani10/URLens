// Apply the saved preference before the first paint on both pages.
(() => {
  const key = "urlens-theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const root = document.documentElement;
  let choice;
  function render() {
    const dark = choice === "dark" || (choice !== "light" && system.matches);
    root.dataset.theme = dark ? "dark" : "light";
    const toggle = document.getElementById("theme-toggle");
    if (!toggle) return;
    toggle.title = dark ? "Switch to light mode" : "Switch to dark mode";
    toggle.setAttribute("aria-label", toggle.title);
  }
  function restore() {
    try {
      choice = localStorage.getItem(key);
    } catch {
      // A session-only toggle still works if storage is disabled.
    }
    render();
  }
  restore();
  system.addEventListener("change", render);
  window.addEventListener("pageshow", restore);
  window.addEventListener("storage", (event) => {
    if (event.key === key || event.key === null) restore();
  });
  document.addEventListener("DOMContentLoaded", () => {
    const button = document.getElementById("theme-toggle");
    button.addEventListener("click", () => {
      choice = root.dataset.theme === "dark" ? "light" : "dark";
      render();
      try {
        localStorage.setItem(key, choice);
      } catch {
        // Keep the current page usable without persistence.
      }
    });
    render();
  });
})();
