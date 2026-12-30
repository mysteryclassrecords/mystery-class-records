document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector(".submission-form");
  const button = form.querySelector("button[type=submit]");
  const error = form.querySelector(".submission-error");
  const buttonLabel = button.textContent;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) return;

    error.hidden = true;
    button.disabled = true;
    button.textContent = "Sending…";

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(form.action, {
        method: form.method,
        headers: { Accept: "application/json" },
        body: new FormData(form),
        signal: controller.signal,
      });

      if (!response.ok || (await response.json()).ok !== true) {
        throw new Error("Submission not confirmed");
      }

      form.reset();
      window.location.hash = "thanks";
    } catch {
      error.hidden = false;
      error.scrollIntoView({ block: "nearest" });
    } finally {
      clearTimeout(timer);
      button.disabled = false;
      button.textContent = buttonLabel;
    }
  });
});
