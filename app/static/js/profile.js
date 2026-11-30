/*
 * Account interactions
 * --------------------
 * The account page can arrive through loader.js soft navigation, so these
 * handlers are deliberately delegated from document instead of capturing a
 * one-time copy of the profile form or password dialog. Without this file,
 * native file selection and the ordinary account forms remain usable.
 */
(function () {
    "use strict";

    function toast(message, category) {
        if (!message) {
            return;
        }
        var container = document.querySelector(".toast-container");
        if (!container) {
            return;
        }

        var element = document.createElement("p");
        element.className = "toast " + (category || "info");
        element.setAttribute("role", "alert");
        element.textContent = message;
        container.appendChild(element);

        requestAnimationFrame(function () {
            element.classList.add("show");
        });
        setTimeout(function () {
            element.classList.remove("show");
            setTimeout(function () {
                element.remove();
            }, 600);
        }, 4200);
    }

    function passwordModal() {
        return document.querySelector("[data-password-modal]");
    }

    function openPasswordModal() {
        var modal = passwordModal();
        if (!modal) {
            return;
        }

        modal.hidden = false;
        modal.classList.add("modal--open");
        document.body.classList.add("modal-open");

        var card = modal.querySelector("[data-modal-card]");
        if (card) {
            document.dispatchEvent(
                new CustomEvent("standby:modal-opened", { detail: { card: card } })
            );
        }

        var firstField = modal.querySelector("input[type=password]");
        if (firstField) {
            setTimeout(function () {
                firstField.focus();
            }, 30);
        }
    }

    function closePasswordModal() {
        var modal = passwordModal();
        if (!modal || modal.classList.contains("modal--locked")) {
            return;
        }

        modal.classList.remove("modal--open");
        modal.hidden = true;
        document.body.classList.remove("modal-open");
    }

    function focusForcedPasswordModal() {
        var modal = passwordModal();
        if (!modal || !modal.classList.contains("modal--open")) {
            return;
        }

        document.body.classList.add("modal-open");
        var firstField = modal.querySelector("input[type=password]");
        if (firstField) {
            firstField.focus();
        }
    }

    function clearErrors(form) {
        form.querySelectorAll(".field-error").forEach(function (node) {
            node.remove();
        });
    }

    function showErrors(form, errors) {
        clearErrors(form);
        Object.keys(errors || {}).forEach(function (name) {
            var field = form.querySelector('[name="' + name + '"]');
            if (!field) {
                return;
            }
            var holder = field.closest(".field") || field.parentNode;
            (errors[name] || []).forEach(function (message) {
                var note = document.createElement("p");
                note.className = "field-error";
                note.textContent = message;
                holder.appendChild(note);
            });
        });
    }

    function setPasswordFormBusy(form, busy) {
        var button = form.querySelector("button[type=submit], input[type=submit]");
        form.dataset.busy = busy ? "1" : "0";
        if (!button) {
            return;
        }

        if (busy) {
            button.dataset.label = button.textContent;
            button.disabled = true;
            button.textContent = "Saving…";
        } else {
            button.disabled = false;
            button.textContent = button.dataset.label || "Update password";
        }
    }

    document.addEventListener("change", function (event) {
        var input = event.target;
        if (!input || !input.matches || !input.matches("[data-avatar-form] input[type=file]")) {
            return;
        }
        if (!input.files || !input.files.length) {
            return;
        }

        var form = input.closest("[data-avatar-form]");
        if (!form) {
            return;
        }
        form.classList.add("is-uploading");
        if (form.requestSubmit) {
            form.requestSubmit();
        } else {
            form.submit();
        }
    });

    document.addEventListener("click", function (event) {
        var target = event.target;
        if (!target || !target.closest) {
            return;
        }
        if (target.closest("[data-open-password]")) {
            event.preventDefault();
            openPasswordModal();
            return;
        }
        if (target.closest("[data-password-close]")) {
            event.preventDefault();
            closePasswordModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key !== "Escape") {
            return;
        }
        var modal = passwordModal();
        if (modal && modal.classList.contains("modal--open")) {
            closePasswordModal();
        }
    });

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!form || !form.matches || !form.matches("[data-password-form]")) {
            return;
        }

        event.preventDefault();
        if (form.dataset.busy === "1") {
            return;
        }

        setPasswordFormBusy(form, true);
        fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            credentials: "same-origin",
            headers: { "X-StandBy-Ajax": "1" }
        })
            .then(function (response) {
                if (!response.ok && response.status !== 422) {
                    throw new Error("HTTP " + response.status);
                }
                return response.json();
            })
            .then(function (data) {
                if (data.ok) {
                    clearErrors(form);
                    form.reset();
                    toast(data.message, "success");
                    if (data.redirect) {
                        // First sign-in: the gate is done, go into the site.
                        window.location.assign(data.redirect);
                        return;
                    }
                    closePasswordModal();
                } else {
                    showErrors(form, data.errors);
                    toast(data.message, "error");
                }
            })
            .catch(function () {
                // Anything unexpected: let the browser post it the normal way.
                setPasswordFormBusy(form, false);
                form.submit();
            })
            .then(function () {
                setPasswordFormBusy(form, false);
            });
    });

    function handleMainSwap() {
        var modal = passwordModal();
        if (!modal || !modal.classList.contains("modal--open")) {
            // A profile dialog belongs to <main>; do not leave the document
            // scroll-locked after that main has been replaced.
            document.body.classList.remove("modal-open");
        }
        focusForcedPasswordModal();
    }

    // A forced first-sign-in modal is already present at initial paint. The same
    // event also covers any future account shell that arrives through a soft swap.
    focusForcedPasswordModal();
    document.addEventListener("standby:main-swapped", handleMainSwap);
}());
