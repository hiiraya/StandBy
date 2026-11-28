/*
 * Log-out confirmation
 * --------------------
 * A real form remains the no-JavaScript fallback. With JavaScript, every form
 * marked data-logout-form pauses in a native dialog so a stray icon click does
 * not immediately end the current session. The listener is delegated because
 * the desktop chrome remains mounted across loader.js soft navigation.
 */
(function () {
    "use strict";

    var activeForm = null;
    var invoker = null;

    function dialog() {
        return document.querySelector("[data-logout-dialog]");
    }

    function openDialog(form, source) {
        var modal = dialog();
        if (!modal) {
            return false;
        }

        activeForm = form;
        invoker = source || document.activeElement;

        if (typeof modal.showModal === "function") {
            if (!modal.open) {
                modal.showModal();
            }
        } else {
            modal.setAttribute("open", "");
        }

        var keepSignedIn = modal.querySelector('[value="cancel"]');
        if (keepSignedIn) {
            setTimeout(function () {
                keepSignedIn.focus();
            }, 0);
        }
        return true;
    }

    function closeDialog() {
        var modal = dialog();
        if (!modal) {
            return;
        }
        if (typeof modal.close === "function" && modal.open) {
            modal.close();
        } else {
            modal.removeAttribute("open");
        }
    }

    function restoreFocus() {
        if (invoker && typeof invoker.focus === "function" && document.contains(invoker)) {
            invoker.focus();
        }
        invoker = null;
    }

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!form || !form.matches || !form.matches("[data-logout-form]")) {
            return;
        }

        if (form.dataset.logoutConfirmed === "1") {
            delete form.dataset.logoutConfirmed;
            activeForm = null;
            invoker = null;
            return;
        }

        event.preventDefault();
        openDialog(form, event.submitter || document.activeElement);
    });

    document.addEventListener("click", function (event) {
        var confirm = event.target.closest("[data-confirm-logout]");
        if (confirm) {
            event.preventDefault();
            if (!activeForm) {
                closeDialog();
                return;
            }

            var form = activeForm;
            activeForm = null;
            form.dataset.logoutConfirmed = "1";
            closeDialog();

            if (typeof form.requestSubmit === "function") {
                form.requestSubmit();
            } else {
                form.submit();
            }
            return;
        }

        var modal = dialog();
        if (modal && event.target === modal) {
            event.preventDefault();
            closeDialog();
            restoreFocus();
        }
    });

    document.addEventListener("close", function (event) {
        if (event.target === dialog()) {
            activeForm = null;
            restoreFocus();
        }
    }, true);
}());
