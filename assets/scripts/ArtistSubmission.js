document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector(".submission-form");
  const button = form.querySelector("button[type=submit]");
  const failure = form.querySelector("[data-failure]");
  const limit = form.querySelector("[data-limit]");
  const buttonLabel = button.textContent;
  let requestId;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) return;

    failure.hidden = true;
    limit.hidden = true;
    button.disabled = true;
    button.textContent = "Sending…";

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      // Keep the same ID for retries if the response was lost after saving.
      const body = new URLSearchParams(new FormData(form));
      requestId ??= crypto.randomUUID?.();
      if (requestId) body.set("requestId", requestId);
      const response = await fetch(form.action, {
        method: form.method,
        headers: { Accept: "application/json" },
        body,
        signal: controller.signal,
      });

      if (response.status === 429) {
        limit.hidden = false;
        limit.scrollIntoView({ block: "nearest" });
        return;
      }

      if (!response.ok || (await response.json()).ok !== true) {
        throw new Error("Submission not confirmed");
      }

      requestId = undefined;
      form.reset();
      window.location.hash = "thanks";
    } catch {
      failure.hidden = false;
      failure.scrollIntoView({ block: "nearest" });
    } finally {
      clearTimeout(timer);
      button.disabled = false;
      button.textContent = buttonLabel;
    }
  });
});
