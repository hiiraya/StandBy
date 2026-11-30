/*
 * Accessible administrator More drawer.
 *
 * Administrators keep the role-aware overflow drawer on compact screens. It is
 * deliberately persistent outside <main> so loader.js can replace page content
 * without recreating its focus trap. Members render no matching controls and
 * this controller intentionally becomes a no-op for them.
 */
(function () {
    "use strict";

    var toggles = Array.prototype.slice.call(document.querySelectorAll("[data-mobile-nav-toggle]"));
    var drawer = document.querySelector("[data-mobile-nav]");
    var backdrop = document.querySelector("[data-mobile-nav-backdrop]");
    var closeButton = document.querySelector("[data-mobile-nav-close]");
    var labels = Array.prototype.slice.call(document.querySelectorAll("[data-mobile-nav-label]"));

    if (!toggles.length || !drawer || !backdrop || !closeButton) {
        return;
    }

    document.documentElement.classList.add("js");

    var isOpen = false;
    var lastFocused;
    var focusableSelector = [
        "a[href]",
        "button:not([disabled])",
        "input:not([disabled]):not([type='hidden'])",
        "select:not([disabled])",
        "textarea:not([disabled])",
        "[tabindex]:not([tabindex='-1'])"
    ].join(",");

    function setDrawerInert(shouldBeInert) {
        if ("inert" in drawer) {
            drawer.inert = shouldBeInert;
            return;
        }

        // Modern browsers support inert. This small fallback also removes the
        // hidden drawer from the tab order where that property is unavailable.
        Array.prototype.forEach.call(drawer.querySelectorAll(focusableSelector), function (element) {
            if (shouldBeInert) {
                if (!element.hasAttribute("data-drawer-tabindex")) {
                    element.setAttribute(
                        "data-drawer-tabindex",
                        element.hasAttribute("tabindex") ? element.getAttribute("tabindex") : "__none__"
                    );
                }
                element.setAttribute("tabindex", "-1");
            } else if (element.hasAttribute("data-drawer-tabindex")) {
                var previous = element.getAttribute("data-drawer-tabindex");
                if (previous === "__none__") {
                    element.removeAttribute("tabindex");
                } else {
                    element.setAttribute("tabindex", previous);
                }
                element.removeAttribute("data-drawer-tabindex");
            }
        });
    }

    function updateAccessibility() {
        toggles.forEach(function (toggle) {
            toggle.setAttribute("aria-expanded", String(isOpen));
            toggle.setAttribute("aria-label", isOpen ? "Close navigation" : "Open navigation");
        });
        labels.forEach(function (label) {
            label.textContent = isOpen ? "Close navigation" : "Open navigation";
        });
        drawer.setAttribute("aria-hidden", String(!isOpen));
        backdrop.setAttribute("aria-hidden", String(!isOpen));
        backdrop.tabIndex = isOpen ? 0 : -1;
        setDrawerInert(!isOpen);
    }

    function drawerFocusable() {
        return Array.prototype.slice.call(drawer.querySelectorAll(focusableSelector)).filter(function (element) {
            return !element.hasAttribute("hidden") && element.getClientRects().length > 0;
        });
    }

    function focusDrawer() {
        window.requestAnimationFrame(function () {
            var first = drawerFocusable()[0] || closeButton;
            first.focus();
        });
    }

    function openDrawer(invoker) {
        if (isOpen) {
            return;
        }
        lastFocused = invoker || document.activeElement;
        isOpen = true;
        document.body.classList.add("mobile-nav-open");
        updateAccessibility();
        focusDrawer();
    }

    function closeDrawer(restoreFocus) {
        if (!isOpen) {
            return;
        }
        isOpen = false;
        document.body.classList.remove("mobile-nav-open");
        updateAccessibility();
        if (restoreFocus !== false && lastFocused && typeof lastFocused.focus === "function") {
            lastFocused.focus();
        }
        lastFocused = null;
    }

    toggles.forEach(function (toggle) {
        toggle.addEventListener("click", function () {
            if (isOpen) {
                closeDrawer();
            } else {
                openDrawer(toggle);
            }
        });
    });
    closeButton.addEventListener("click", function () { closeDrawer(); });
    backdrop.addEventListener("click", function () { closeDrawer(); });

    drawer.addEventListener("click", function (event) {
        // Let navigations begin immediately; loader.js can then soft-swap main.
        if (event.target.closest("a[href]")) {
            closeDrawer(false);
        }
    });

    document.addEventListener("keydown", function (event) {
        if (!isOpen) {
            return;
        }
        if (event.key === "Escape") {
            event.preventDefault();
            closeDrawer();
            return;
        }
        if (event.key !== "Tab") {
            return;
        }

        var items = drawerFocusable();
        if (!items.length) {
            event.preventDefault();
            closeButton.focus();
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

    // A main swap or browser navigation must never leave the app scroll-locked.
    document.addEventListener("standby:main-swapped", function () { closeDrawer(false); });
    window.addEventListener("pagehide", function () { closeDrawer(false); });

    // Start closed before a user can tab into the navigation behind the drawer.
    updateAccessibility();
}());
