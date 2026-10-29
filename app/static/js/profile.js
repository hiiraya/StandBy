/*
 * My Profile interactions:
 *
 * - clicking the picture opens the file picker (the <label> does that for us);
 *   choosing a file posts the form straight away, Discord-style
 * - "Change password" opens the password dialog and submits it with fetch, so
 *   nobody is bounced to another page
 *
 * Everything degrades: without this file the label still opens the picker (with
 * a <noscript> upload button) and the dialog's form posts normally.
 */
(function () {
    "use strict";

    /* ------------------------------------------------------------------ */
    /* Toasts                                                             */
    /* ------------------------------------------------------------------ */

    function toast(message, category) {
        if (!message) {
            return;
        }
        var container = document.querySelector(".toast-container");
        if (!container) {
            return;
        }

        var el = document.createElement("p");
        el.className = "toast " + (category || "info");
        el.setAttribute("role", "alert");
        el.textContent = message;
        container.appendChild(el);

        requestAnimationFrame(function () {
            el.classList.add("show");
        });
        setTimeout(function () {
            el.classList.remove("show");
            setTimeout(function () {
                el.remove();
            }, 600);
        }, 4200);
    }

    /* ------------------------------------------------------------------ */
    /* Avatar picker                                                      */
    /* ------------------------------------------------------------------ */

    var avatarForm = document.querySelector("[data-avatar-form]");

    if (avatarForm) {
        var fileInput = avatarForm.querySelector('input[type="file"]');

        fileInput.addEventListener("change", function () {
            if (!fileInput.files || !fileInput.files.length) {
                return;
            }
            avatarForm.classList.add("is-uploading");
            if (avatarForm.requestSubmit) {
                avatarForm.requestSubmit();
            } else {
                avatarForm.submit();
            }
        });
    }

    /* ------------------------------------------------------------------ */
    /* Password dialog                                                    */
    /* ------------------------------------------------------------------ */

    var modal = document.querySelector("[data-password-modal]");
    if (!modal) {
        return;
    }

    var dialogForm = modal.querySelector("[data-password-form]");
    var locked = modal.classList.contains("modal--locked");
    var firstField = dialogForm ? dialogForm.querySelector("input[type=password]") : null;

    function openModal() {
        modal.hidden = false;
        modal.classList.add("modal--open");
        document.body.classList.add("modal-open");

        var card = modal.querySelector("[data-modal-card]");
        if (card) {
            document.dispatchEvent(
                new CustomEvent("standby:modal-opened", { detail: { card: card } })
            );
        }

        if (firstField) {
            setTimeout(function () {
                firstField.focus();
            }, 30);
        }
    }

    function closeModal() {
        if (locked) {
            return;
        }
        modal.classList.remove("modal--open");
        modal.hidden = true;
        document.body.classList.remove("modal-open");
    }

    document.addEventListener("click", function (event) {
        if (event.target.closest("[data-open-password]")) {
            event.preventDefault();
            openModal();
        } else if (event.target.closest("[data-password-close]")) {
            closeModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && modal.classList.contains("modal--open")) {
            closeModal();
        }
    });

    if (!dialogForm) {
        return;
    }

    function clearErrors() {
        dialogForm.querySelectorAll(".field-error").forEach(function (node) {
            node.remove();
        });
    }

    function showErrors(errors) {
        clearErrors();
        Object.keys(errors || {}).forEach(function (name) {
            var field = dialogForm.querySelector('[name="' + name + '"]');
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

    dialogForm.addEventListener("submit", function (event) {
        event.preventDefault();
        if (dialogForm.dataset.busy === "1") {
            return;
        }

        var button = dialogForm.querySelector("button[type=submit], input[type=submit]");
        dialogForm.dataset.busy = "1";
        if (button) {
            button.dataset.label = button.textContent;
            button.disabled = true;
            button.textContent = "Saving…";
        }

        fetch(dialogForm.action, {
            method: "POST",
            body: new FormData(dialogForm),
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
                    clearErrors();
                    dialogForm.reset();
                    toast(data.message, "success");
                    if (data.redirect) {
                        // First sign-in: the gate is done, go into the site.
                        window.location.assign(data.redirect);
                        return;
                    }
                    closeModal();
                } else {
                    showErrors(data.errors);
                    toast(data.message, "error");
                }
            })
            .catch(function () {
                // Anything unexpected: let the browser post it the normal way.
                dialogForm.dataset.busy = "0";
                if (button) {
                    button.disabled = false;
                    button.textContent = button.dataset.label || "Update password";
                }
                dialogForm.submit();
            })
            .then(function () {
                dialogForm.dataset.busy = "0";
                if (button) {
                    button.disabled = false;
                    button.textContent = button.dataset.label || "Update password";
                }
            });
    });

    // The gate page opens the dialog already; make sure focus lands in it.
    if (modal.classList.contains("modal--open") && firstField) {
        firstField.focus();
    }
})();
