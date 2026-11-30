/*
 * Loading behaviour for the StandBy dashboard.
 *
 * Three jobs:
 *
 * 1. Full-page overlay (first paint / hard loads):
 *    The overlay is in the HTML so it covers the page immediately; it fades out
 *    after the load event, with a minimum visible time so fast pages don't flash.
 *
 * 2. Soft navigation between dashboard pages:
 *    Internal links fetch the next page and replace only <main>, so the sidebar
 *    and window stay put. A spinner is shown inside <main> for the duration;
 *    the full-page overlay never appears.
 *
 * 3. Form submits and non-dashboard links:
 *    These still do a real navigation, so they show the full-page overlay.
 *    Forms marked data-ajax (the login form) handle their own feedback and
 *    opt out here.
 */
(function () {
    "use strict";

    // The responsive shell keeps its server-rendered sidebar visible until
    // JavaScript is known to be available. Once enabled, the direct mobile
    // dock and compact chrome take over without a drawer controller.
    document.documentElement.classList.add("js");

    var MIN_VISIBLE_MS = 700;
    var MIN_MAIN_VISIBLE_MS = 320;
    var STUCK_TIMEOUT_MS = 15000;
    var DEFAULT_LABEL = "Loading";
    var SKIP_PAGE_LOADER_KEY = "standby:skip-page-loader";

    var loader = document.querySelector("[data-loader]");
    var label = loader ? loader.querySelector("[data-loader-label]") : null;
    var main = document.querySelector("main.main");
    var startedAt = performance.now();
    var stuckTimer = null;

    /* ------------------------------------------------------------------ *
     * Full-page overlay
     * ------------------------------------------------------------------ */

    function showPageLoader(message) {
        if (!loader) {
            return;
        }
        if (label) {
            label.textContent = message || DEFAULT_LABEL;
        }
        loader.classList.remove("is-hidden");
        loader.removeAttribute("aria-hidden");

        clearTimeout(stuckTimer);
        stuckTimer = setTimeout(hidePageLoader, STUCK_TIMEOUT_MS);
    }

    function hidePageLoader() {
        if (!loader) {
            return;
        }
        clearTimeout(stuckTimer);
        loader.classList.add("is-hidden");
        loader.setAttribute("aria-hidden", "true");
    }

    // When a fetch-based flow is about to navigate (e.g. a successful sign-in),
    // it flags the next page so this overlay does not double up with the one it
    // already showed.
    var skipPageLoader = false;
    try {
        skipPageLoader = sessionStorage.getItem(SKIP_PAGE_LOADER_KEY) === "1";
        if (skipPageLoader) {
            sessionStorage.removeItem(SKIP_PAGE_LOADER_KEY);
        }
    } catch (error) {
        skipPageLoader = false;
    }

    if (skipPageLoader) {
        loader.classList.add("page-loader--instant", "is-hidden");
    } else {
        window.addEventListener("load", function () {
            var elapsed = performance.now() - startedAt;
            setTimeout(hidePageLoader, Math.max(MIN_VISIBLE_MS - elapsed, 0));
        });
    }

    window.addEventListener("pageshow", function (event) {
        if (event.persisted) {
            hidePageLoader();
        }
    });

    /* ------------------------------------------------------------------ *
     * In-main spinner
     * ------------------------------------------------------------------ */

    function mainLoader() {
        if (!main) {
            return null;
        }
        var spinner = main.querySelector(":scope > .main-loader");
        if (!spinner) {
            spinner = document.createElement("div");
            spinner.className = "main-loader";
            spinner.setAttribute("aria-hidden", "true");
            spinner.innerHTML = '<span class="main-loader__content" role="status" aria-live="polite"><span class="main-loader__spinner" aria-hidden="true"></span><span class="main-loader__label">Loading page</span></span>';
            main.appendChild(spinner);
        }
        return spinner;
    }

    function showMainLoader() {
        var spinner = mainLoader();
        if (spinner) {
            main.setAttribute("aria-busy", "true");
            spinner.classList.add("is-active");
            spinner.removeAttribute("aria-hidden");
        }
    }

    function hideMainLoader() {
        if (!main) {
            return;
        }
        var spinner = main.querySelector(":scope > .main-loader");
        main.removeAttribute("aria-busy");
        if (spinner) {
            spinner.classList.remove("is-active");
            spinner.setAttribute("aria-hidden", "true");
        }
    }

    /* ------------------------------------------------------------------ *
     * Soft navigation
     * ------------------------------------------------------------------ */

    var navigationToken = 0;

    function syncChrome(nextDocument, url) {
        var nextTitle = nextDocument.querySelector("title");
        if (nextTitle) {
            document.title = nextTitle.textContent;
        }

        // Mirror the active nav highlight from the page we just fetched. The
        // desktop header and compact mobile dock stay mounted while only <main>
        // is swapped, so they need the same update. Administrators also retain
        // a URL-less More drawer control in that dock.
        var navSelector = ".sidebar a, .workspace-nav-link, .workspace-alert, .workspace-more a, .mobile-tabbar a";
        var activeHrefs = [];
        nextDocument.querySelectorAll(navSelector).forEach(function (link) {
            if (link.classList.contains("active")) {
                activeHrefs.push(link.getAttribute("href"));
            }
        });

        document.querySelectorAll(navSelector).forEach(function (link) {
            var isActive = activeHrefs.indexOf(link.getAttribute("href")) !== -1;
            link.classList.toggle("active", isActive);
            if (isActive) {
                link.setAttribute("aria-current", "page");
            } else {
                link.removeAttribute("aria-current");
            }
        });

        // Member Account is an ordinary anchor and is synchronized above. The
        // administrator More control has no URL, so mirror its fetched state
        // independently when that role-specific control is present.
        var nextMore = nextDocument.querySelector("[data-mobile-nav-more]");
        document.querySelectorAll("[data-mobile-nav-more]").forEach(function (button) {
            button.classList.toggle("active", Boolean(nextMore && nextMore.classList.contains("active")));
        });

        document.querySelectorAll("details.workspace-more[open]").forEach(function (menu) {
            menu.removeAttribute("open");
        });

        window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
    }

    function softNavigate(url, options) {
        if (!main) {
            return false;
        }

        var settings = options || {};
        var token = ++navigationToken;
        var requestedAt = performance.now();

        showMainLoader();

        fetch(url, {
            credentials: "same-origin",
            headers: { "X-Standby-Navigation": "soft" }
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error("HTTP " + response.status);
                }
                var type = response.headers.get("content-type") || "";
                if (type.indexOf("text/html") === -1) {
                    throw new Error("Not an HTML response");
                }
                return response.text();
            })
            .then(function (html) {
                if (token !== navigationToken) {
                    return;
                }

                var nextDocument = new DOMParser().parseFromString(html, "text/html");
                var nextMain = nextDocument.querySelector("main.main");

                // Session expired or the server sent us somewhere else: let the
                // browser do a real navigation instead of a broken swap.
                if (!nextMain) {
                    window.location.assign(url);
                    return;
                }

                var remaining = MIN_MAIN_VISIBLE_MS - (performance.now() - requestedAt);
                setTimeout(function () {
                    if (token !== navigationToken) {
                        return;
                    }

                    hideMainLoader();
                    main.replaceWith(nextMain);
                    main = nextMain;
                    syncChrome(nextDocument, url);

                    document.dispatchEvent(
                        new CustomEvent("standby:main-swapped", { detail: { main: main, url: url } })
                    );

                    if (settings.push !== false) {
                        history.pushState({ soft: true }, "", url);
                    }
                }, Math.max(remaining, 0));
            })
            .catch(function () {
                if (token !== navigationToken) {
                    return;
                }
                // Offline, server error, or unexpected content: fall back to a
                // normal navigation so the user still gets where they clicked.
                window.location.assign(url);
            });

        return true;
    }

    function isSoftNavigationTarget(url) {
        if (!main) {
            return false;
        }
        if (url.origin !== window.location.origin) {
            return false;
        }
        if (url.pathname === window.location.pathname && url.search === window.location.search) {
            return false;
        }
        if (url.pathname === "/logout") {
            return false;
        }
        return true;
    }

    if (main && window.history && window.history.pushState) {
        history.replaceState({ soft: true }, "", window.location.href);

        window.addEventListener("popstate", function () {
            softNavigate(window.location.href, { push: false });
        });
    }

    /* ------------------------------------------------------------------ *
     * Delegated listeners
     * ------------------------------------------------------------------ */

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

        // In-page anchors move nothing, so skip those.
        var samePage = url.pathname === window.location.pathname &&
            url.search === window.location.search;
        if (url.hash && samePage) {
            return;
        }

        if (isSoftNavigationTarget(url)) {
            event.preventDefault();
            if (softNavigate(url.href, { push: true })) {
                return;
            }
        }

        showPageLoader(link.getAttribute("data-loader-message"));
    });

    document.addEventListener("submit", function (event) {
        if (event.defaultPrevented) {
            return;
        }
        var form = event.target;
        if (!form || form.nodeName !== "FORM") {
            return;
        }
        // The login form handles its own states so bad credentials don't
        // trigger a full-page spinner.
        if (form.hasAttribute("data-ajax")) {
            return;
        }
        showPageLoader(form.getAttribute("data-loader-message"));
    });
})();
