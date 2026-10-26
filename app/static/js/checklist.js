/*
 * Checklist page helpers: show the picked file name and stop the form from
 * submitting when the selected file is obviously the wrong type or too big.
 * The server validates again; this is just fast feedback.
 */
(function () {
    "use strict";

    var MAX_BYTES = 5 * 1024 * 1024;
    var ALLOWED = ["image/png", "image/jpeg"];

    document.addEventListener("DOMContentLoaded", function () {
        var input = document.querySelector(".file-input");
        var hint = document.querySelector("[data-file-name]");
        if (!input) {
            return;
        }

        var defaultHint = hint ? hint.textContent : "";
        var form = input.closest("form");

        function reset(message) {
            if (hint) {
                hint.textContent = message || defaultHint;
                hint.classList.toggle("file-hint--error", Boolean(message));
            }
        }

        input.addEventListener("change", function () {
            var file = input.files && input.files[0];
            if (!file) {
                reset();
                return;
            }
            if (ALLOWED.indexOf(file.type) === -1) {
                reset("That file is not a PNG or JPG image.");
                input.value = "";
                return;
            }
            if (file.size > MAX_BYTES) {
                reset("That photo is larger than 5 MB.");
                input.value = "";
                return;
            }
            reset(file.name + " \u00b7 " + Math.ceil(file.size / 1024) + " KB");
        });

        // The checklist form posts normally (full-page overlay), so no fetch here.
        form.addEventListener("submit", function () {
            var file = input.files && input.files[0];
            if (file && (ALLOWED.indexOf(file.type) === -1 || file.size > MAX_BYTES)) {
                input.value = "";
            }
        });
    });
})();
