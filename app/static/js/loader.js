/*
 * Loading overlay controller.
 *
 * 1. The overlay is in the HTML, so it covers the page from the first paint.
 * 2. It fades out once the window "load" event fires, after a short minimum
 *    display so fast pages don't flash.
 * 3. It comes back for same-origin navigations and form submits (sign-in,
 *    sign-out) so transitions don't show a blank browser.
 */
(function () {
    "use strict";

    var MIN_VISIBLE_MS = 700;
    var STUCK_TIMEOUT_MS = 15000;
    var DEFAULT_LABEL = "Loading workspace";

    var loader = document.querySelector("[data-loader]");
    if (!loader) {
        return;
    }

    var label = loader.querySelector("[data-loader-label]");
    var startedAt = performance.now();
    var stuckTimer = null;

    function show(message) {
        if (label) {
            label.textContent = message || DEFAULT_LABEL;
        }
        loader.classList.remove("is-hidden");
        loader.removeAttribute("aria-hidden");

        clearTimeout(stuckTimer);
        stuckTimer = setTimeout(function () {
            // Navigation never happened (blocked link, failed submit, offline).
            hide();
        }, STUCK_TIMEOUT_MS);
    }

    function hide() {
        clearTimeout(stuckTimer);
        loader.classList.add("is-hidden");
        if (loader.parentNode) {
            loader.setAttribute("aria-hidden", "true");
        }
    }

    // Initial page load: hold the overlay briefly, then reveal the page.
    window.addEventListener("load", function () {
        var elapsed = performance.now() - startedAt;
        window.setTimeout(hide, Math.max(MIN_VISIBLE_MS - elapsed, 0));
    });

    // Back/forward restore from bfcache should never keep the overlay up.
    window.addEventListener("pageshow", function (event) {
        if (event.persisted) {
            hide();
        }
    });

    document.addEventListener("click", function (event) {
        if (event.defaultPrevented || event.button !== 0) {
            return;
        }
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
            return;
        }

        var link = event.target.closest("a[href]");
        if (!link || link.hasAttribute("download")) {
            return;
        }
        if (link.target && link.target !== "_self") {
            return;
        }

        var url;
        try {
            url = new URL(link.href, window.location.href);
        } catch (error) {
            return;
        }

        if (url.origin !== window.location.origin) {
            return;
        }

        // In-page anchors move nothing, so skip those.
        var samePage = url.pathname === window.location.pathname &&
            url.search === window.location.search;
        if (url.hash && samePage) {
            return;
        }

        show(link.getAttribute("data-loader-message"));
    });

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!form || form.nodeName !== "FORM") {
            return;
        }
        show(form.getAttribute("data-loader-message"));
    });
})();
