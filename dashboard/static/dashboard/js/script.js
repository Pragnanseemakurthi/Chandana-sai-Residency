
const loadingOverlay = document.getElementById("loading-overlay");

document.addEventListener("wheel", (event) => {
    if (
        event.target instanceof HTMLInputElement
        && event.target.type === "number"
    ) {
        event.preventDefault();
    }
}, { passive: false });

document.addEventListener("keydown", (event) => {
    if (
        event.target instanceof HTMLInputElement
        && event.target.type === "number"
        && (event.key === "ArrowUp" || event.key === "ArrowDown")
    ) {
        event.preventDefault();
    }
});

if (loadingOverlay) {
    const showLoading = () => {
        loadingOverlay.hidden = false;
        document.body.setAttribute("aria-busy", "true");
    };

    const hideLoading = () => {
        loadingOverlay.hidden = true;
        document.body.removeAttribute("aria-busy");
        document.querySelectorAll("form[data-loading]").forEach((form) => {
            delete form.dataset.loading;
        });
    };

    document.addEventListener("click", (event) => {
        if (
            event.defaultPrevented
            || event.button !== 0
            || event.metaKey
            || event.ctrlKey
            || event.shiftKey
            || event.altKey
            || !(event.target instanceof Element)
        ) {
            return;
        }

        const link = event.target.closest("a[href]");
        if (!link || link.hasAttribute("download") || (link.target && link.target !== "_self")) {
            return;
        }

        const destination = new URL(link.href, window.location.href);
        if (!["http:", "https:"].includes(destination.protocol)) {
            return;
        }

        const current = new URL(window.location.href);
        if (
            destination.origin === current.origin
            && destination.pathname === current.pathname
            && destination.search === current.search
        ) {
            return;
        }

        showLoading();
    });

    document.addEventListener("submit", (event) => {
        if (event.defaultPrevented || !(event.target instanceof HTMLFormElement)) {
            return;
        }

        const form = event.target;
        if ((form.target && form.target !== "_self") || form.dataset.loading) {
            if (form.dataset.loading) {
                event.preventDefault();
            }
            return;
        }

        form.dataset.loading = "true";
        showLoading();
    });

    window.addEventListener("pagehide", showLoading);
    window.addEventListener("pageshow", hideLoading);
}
