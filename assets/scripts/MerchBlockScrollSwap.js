document.addEventListener("DOMContentLoaded", function () {
    const blocks = document.querySelectorAll(".merch-block");
    if (!blocks.length) return;

    const mobile = window.matchMedia("(max-width: 768px)");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pixelsPerSecond = 36;
    const labelSelector = ".merch-block-artist-name, .merch-block-product-name, .merch-block-price";

    function stopScrolling(label) {
        if (!label.classList.contains("is-scrolling")) return;
        label.textContent = label.firstElementChild.textContent;
        label.classList.remove("is-scrolling");
        label.style.removeProperty("--scroll-duration");
    }

    function fitLabel(label) {
        // Measure the original line only, ignoring the repeat and hover scale.
        const original = label.firstElementChild;
        const width = original ? original.offsetWidth : label.scrollWidth;
        if (width <= label.clientWidth) {
            stopScrolling(label);
            return;
        }

        if (!original) {
            const text = document.createElement("span");
            text.textContent = label.textContent;
            const repeat = text.cloneNode(true);
            repeat.setAttribute("aria-hidden", "true");
            label.replaceChildren(text, repeat);
            label.classList.add("is-scrolling");
        }

        const distance = width + parseFloat(getComputedStyle(label).columnGap);
        label.style.setProperty("--scroll-duration", `${distance / pixelsPerSecond}s`);
    }

    const observer = new ResizeObserver(entries => {
        entries.forEach(entry => fitLabel(entry.target));
    });

    function updateText(block) {
        const active = !reducedMotion.matches && (
            block.matches(".scrolled, .is-hovered") || block.closest(".merch-link:focus-visible")
        );
        block.querySelectorAll(labelSelector).forEach(label => {
            if (active) {
                observer.observe(label);
            } else {
                observer.unobserve(label);
                stopScrolling(label);
            }
        });
    }

    blocks.forEach(block => {
        function onPointer(event) {
            if (event.pointerType !== "mouse") return;
            block.classList.toggle("is-hovered", event.type === "pointerenter");
            updateText(block);
        }

        block.addEventListener("pointerenter", onPointer);
        block.addEventListener("pointerleave", onPointer);
        const link = block.closest(".merch-link");
        link.addEventListener("focus", () => updateText(block));
        link.addEventListener("blur", () => updateText(block));
    });

    function checkMerchBlockPositions() {
        const threshold = window.innerHeight * 0.25;
        // The last row may never reach the top quarter of a tall screen.
        const atBottom = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1;
        blocks.forEach(block => {
            const rect = block.getBoundingClientRect();
            const scrolled = mobile.matches && rect.bottom > 0 && (rect.top < threshold || atBottom);
            if (scrolled === block.classList.contains("scrolled")) return;
            block.classList.toggle("scrolled", scrolled);
            updateText(block);
        });
    }

    function setupMobileScrollDetection() {
        if (mobile.matches) {
            window.addEventListener("scroll", checkMerchBlockPositions, { passive: true });
            window.addEventListener("resize", checkMerchBlockPositions);
        } else {
            window.removeEventListener("scroll", checkMerchBlockPositions);
            window.removeEventListener("resize", checkMerchBlockPositions);
        }
        checkMerchBlockPositions();
    }

    setupMobileScrollDetection();
    mobile.addEventListener("change", setupMobileScrollDetection);
    reducedMotion.addEventListener("change", () => blocks.forEach(updateText));
    document.fonts.ready.then(() => {
        // Loading a font can change the text width without resizing the label.
        observer.disconnect();
        if (mobile.matches) checkMerchBlockPositions();
        blocks.forEach(updateText);
    });
});
