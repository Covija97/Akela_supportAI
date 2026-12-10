document.addEventListener("input", (event) => {
    if (!event.target.matches("[data-color-opcional] input[type='color']")) {
        return;
    }

    const selector = event.target.closest("[data-color-opcional]");
    selector.querySelector("input[type='checkbox']").checked = false;
});
