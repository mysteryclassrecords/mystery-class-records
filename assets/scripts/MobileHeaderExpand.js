document.addEventListener("DOMContentLoaded", () => {
  const header = document.querySelector(".header");
  const hamburger = header.querySelector(".hamburger-icon button");

  function setExpanded(expanded) {
    header.dataset.expanded = expanded;
    hamburger.setAttribute("aria-expanded", expanded);
  }

  hamburger.addEventListener("click", () => {
    setExpanded(header.dataset.expanded !== "true");
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && header.dataset.expanded === "true") {
      setExpanded(false);
      hamburger.focus();
    }
  });

  window.matchMedia("(max-width: 768px)").addEventListener("change", () => {
    setExpanded(false);
  });
});
