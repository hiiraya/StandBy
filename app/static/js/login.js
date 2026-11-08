/*
 * Login page behaviour.
 *
 * The form posts through fetch so a rejected sign-in never reloads the page:
 * the error toast is swapped in place and the typed values stay put. Only a
 * successful sign-in (the server responds with a redirect) shows the full-page
 * loading overlay and navigates.
 */
(function () {
    "use strict";

    var TOAST_LIFETIME_MS = 3100;
    var TOAST_STAGGER_MS = 150;
    var SKIP_PAGE_LOADER_KEY = "standby:skip-page-loader";
    var DEFAULT_FAILURE = "The member ID, email, or password is incorrect.";

    function animateToasts(container) {
        if (!container) {
            return;
        }
        container.querySelectorAll(".toast").forEach(function (toast, index) {
            setTimeout(function () {
                toast.classList.add("show");
            }, 100 + index * TOAST_STAGGER_MS);

            setTimeout(function () {
                toast.classList.remove("show");
                toast.addEventListener(
                    "transitionend",
                    function () {
                        toast.remove();
                    },
                    { once: true }
                );
            }, TOAST_LIFETIME_MS + index * TOAST_STAGGER_MS);
        });
    }

    function replaceToasts(markupDocument) {
        var current = document.querySelector(".toast-container");
        if (!current) {
            return;
        }

        var incoming = markupDocument.querySelector(".toast-container");
        current.innerHTML = incoming ? incoming.innerHTML : "";
        animateToasts(current);
    }

    function setBusy(form, busy) {
        var button = form.querySelector(".login-btn");
        form.dataset.busy = busy ? "1" : "0";
        form.setAttribute("aria-busy", busy ? "true" : "false");

        if (button) {
            if (busy) {
                button.dataset.idleLabel = button.textContent;
                button.textContent = "Signing in\u2026";
                button.disabled = true;
            } else {
                button.textContent = button.dataset.idleLabel || "Login";
                button.disabled = false;
            }
        }
    }

    function showPageLoader(message) {
        var loader = document.querySelector("[data-loader]");
        if (!loader) {
            return;
        }
        var label = loader.querySelector("[data-loader-label]");
        if (label && message) {
            label.textContent = message;
        }
        loader.classList.remove("is-hidden");
        loader.removeAttribute("aria-hidden");
    }

    function flagNextPage() {
        try {
            sessionStorage.setItem(SKIP_PAGE_LOADER_KEY, "1");
        } catch (error) {
            /* private mode: the overlay just shows again, no harm */
        }
    }

    function handleSubmit(form) {
        return function (event) {
            event.preventDefault();

            if (form.dataset.busy === "1") {
                return;
            }

            var target = form.getAttribute("action") || window.location.href;
            setBusy(form, true);

            fetch(target, {
                method: "POST",
                body: new FormData(form),
                credentials: "same-origin"
            })
                .then(function (response) {
                    // A redirect means the credentials were accepted.
                    if (response.redirected) {
                        flagNextPage();
                        showPageLoader(
                            form.getAttribute("data-loader-message") || "Signing you in\u2026"
                        );
                        window.location.assign(response.url);
                        return;
                    }

                    return response.text().then(function (html) {
                        var page = new DOMParser().parseFromString(html, "text/html");

                        // Keep the form usable with the token the server just issued.
                        var freshToken = page.querySelector('input[name="csrf_token"]');
                        var currentToken = form.querySelector('input[name="csrf_token"]');
                        if (freshToken && currentToken) {
                            currentToken.value = freshToken.value;
                        }

                        replaceToasts(page);
                        setBusy(form, false);

                        var password = form.querySelector('input[type="password"]');
                        if (password) {
                            password.focus();
                        }
                    });
                })
                .catch(function () {
                    // Network trouble: fall back to a regular submit so the user
                    // still gets the server's response.
                    setBusy(form, false);
                    form.removeEventListener("submit", handleSubmit(form));
                    form.submit();
                });
        };
    }

    document.addEventListener("DOMContentLoaded", function () {
        animateToasts(document.querySelector(".toast-container"));

        var form = document.querySelector("form[data-ajax]");
        if (form) {
            form.addEventListener("submit", handleSubmit(form));
        }

        // Surface the credentials error immediately when it is already in the
        // markup (no reload happened, so nothing else would animate the toast).
        var firstToast = document.querySelector(".toast");
        if (firstToast && !firstToast.textContent.trim()) {
            firstToast.textContent = DEFAULT_FAILURE;
        }
    });
})();
