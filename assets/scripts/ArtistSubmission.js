document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector(".submission-form");
  const button = form.querySelector("button[type=submit]");
  const failure = form.querySelector("[data-failure]");
  const limit = form.querySelector("[data-limit]");
  const buttonLabel = button.textContent;
  let requestId;
  let countdown;

  function clearLimit() {
    clearTimeout(countdown);
    limit.hidden = true;
  }

  function showLimit(message, seconds) {
    const retryAt = Date.now() + seconds * 1000;
    function update() {
      const remaining = retryAt - Date.now();
      if (remaining <= 0) {
        limit.textContent = "You can try submitting again now.";
        return;
      }
      const totalMinutes = Math.ceil(remaining / 60000);
      const hours = Math.floor(totalMinutes / 60);
      const minutes = totalMinutes % 60;
      const duration = [];
      if (hours) duration.push(`${hours} hour${hours === 1 ? "" : "s"}`);
      if (minutes) duration.push(`${minutes} minute${minutes === 1 ? "" : "s"}`);
      limit.textContent = `${message} Try again in ${duration.join(" and ")}.`;
      countdown = setTimeout(update, remaining % 60000 || 60000);
    }

    if (seconds > 0) update();
    else limit.textContent = message;
    limit.hidden = false;
    limit.scrollIntoView({ block: "nearest" });
  }

  form.addEventListener("input", clearLimit);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (button.disabled) return;

    failure.hidden = true;
    clearLimit();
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
        const result = await response.json().catch(() => null);
        showLimit(result?.message || "Submission limit reached. Please try again later.",
          Number(response.headers.get("Retry-After")));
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
