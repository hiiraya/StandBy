/*
 * Phone navigation for the shared dashboard sidebar.
 *
 * The sidebar is deliberately not duplicated for mobile: it stays mounted while
 * loader.js replaces <main>, so its role-aware links and soft-navigation state
 * remain in sync.  On narrow viewports it becomes an off-canvas dialog with a
 * real backdrop, Escape support, focus management, and no hidden tab stops.
 */
(function () {
    "use strict";

    var toggle = document.querySelector("[data-mobile-nav-toggle]");
    var drawer = document.querySelector("[data-mobile-nav]");
    var backdrop = document.querySelector("[data-mobile-nav-backdrop]");
    var close = document.querySelector("[data-mobile-nav-close]");
    var label = document.querySelector("[data-mobile-nav-label]");

    if (!toggle || !drawer || !backdrop || !window.matchMedia) {
        return;
    }

    // Keep a no-script (or failed-script) fallback as an ordinary stacked nav.
    document.documentElement.classList.add("js");

    var query = window.matchMedia("(max-width: 900px)");
    var lastFocused = null;

    function isPhoneLayout() {
        return query.matches;
    }

    function focusableItems() {
        // The drawer owns this small set of controls. Avoid offsetParent here:
        // it may be null for descendants of a fixed-position drawer in some
        // engines even while those controls are plainly visible.
        return Array.prototype.slice.call(drawer.querySelectorAll(
            'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )).filter(function (element) {
            return !element.hidden && element.getAttribute("aria-hidden") !== "true";
        });
    }

    function updateAccessibility(open) {
        if (!isPhoneLayout()) {
            drawer.removeAttribute("aria-hidden");
            drawer.removeAttribute("inert");
            backdrop.setAttribute("aria-hidden", "true");
            toggle.setAttribute("aria-expanded", "false");
            toggle.setAttribute("aria-label", "Open navigation");
            if (label) {
                label.textContent = "Open navigation";
            }
            return;
        }

        drawer.setAttribute("aria-hidden", open ? "false" : "true");
        // It is a pointer-only scrim; the close button inside the drawer is
        // the keyboard/screen-reader equivalent.
        backdrop.setAttribute("aria-hidden", "true");
        if (open) {
            drawer.removeAttribute("inert");
        } else {
            // inert keeps off-canvas links out of the tab order in browsers
            // that support it; aria-hidden still communicates the same state.
            drawer.setAttribute("inert", "");
        }
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
        toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
        if (label) {
            label.textContent = open ? "Close navigation" : "Open navigation";
        }
    }

    function isOpen() {
        return document.body.classList.contains("mobile-nav-open");
    }

    function openDrawer() {
        if (!isPhoneLayout() || isOpen()) {
            return;
        }
        lastFocused = document.activeElement;
        document.body.classList.add("mobile-nav-open");
        updateAccessibility(true);

        window.setTimeout(function () {
            var items = focusableItems();
            if (items.length) {
                items[0].focus();
            }
        }, 0);
    }

    function closeDrawer(restoreFocus) {
        var wasOpen = isOpen();
        document.body.classList.remove("mobile-nav-open");
        updateAccessibility(false);

        if (wasOpen && restoreFocus !== false && lastFocused &&
                typeof lastFocused.focus === "function") {
            lastFocused.focus();
        }
        lastFocused = null;
    }

    toggle.addEventListener("click", function () {
        if (isOpen()) {
            closeDrawer(true);
        } else {
            openDrawer();
        }
    });

    backdrop.addEventListener("click", function () {
        closeDrawer(true);
    });

    if (close) {
        close.addEventListener("click", function () {
            closeDrawer(true);
        });
    }

    drawer.addEventListener("click", function (event) {
        // Close immediately when a navigation link is chosen. loader.js can
        // then keep doing its normal no-reload fetch and main replacement.
        if (event.target.closest("a[href]")) {
            closeDrawer(false);
        }
    });

    document.addEventListener("keydown", function (event) {
        if (!isOpen()) {
            return;
        }

        if (event.key === "Escape") {
            event.preventDefault();
            closeDrawer(true);
            return;
        }

        if (event.key !== "Tab") {
            return;
        }

        var items = focusableItems();
        if (!items.length) {
            event.preventDefault();
            toggle.focus();
            return;
        }

        var first = items[0];
        var last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    });

    function syncForViewport() {
        // A resize out of the phone layout must never leave scroll locked or
        // make the desktop sidebar inert.
        closeDrawer(false);
    }

    if (typeof query.addEventListener === "function") {
        query.addEventListener("change", syncForViewport);
    } else if (typeof query.addListener === "function") {
        query.addListener(syncForViewport);
    }

    // A history navigation can replace the page content after a drawer click;
    // keep its state closed even when the navigation was started elsewhere.
    document.addEventListener("standby:main-swapped", function () {
        closeDrawer(false);
    });

    syncForViewport();
})();
