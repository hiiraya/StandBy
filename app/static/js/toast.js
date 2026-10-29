/*
 * Slide-in / slide-out for flash messages rendered into .toast-container.
 * Pages other than login (which animates its own toasts when swapping them in
 * after an AJAX sign-in attempt) include this file.
 */
(function () {
    "use strict";

    var LIFETIME_MS = 4200;
    var STAGGER_MS = 150;

    document.addEventListener("DOMContentLoaded", function () {
        var toasts = document.querySelectorAll(".toast");
        toasts.forEach(function (toast, index) {
            setTimeout(function () {
                toast.classList.add("show");
            }, 100 + index * STAGGER_MS);

            setTimeout(function () {
                toast.classList.remove("show");
                toast.addEventListener(
                    "transitionend",
                    function () {
                        toast.remove();
                    },
                    { once: true }
                );
            }, LIFETIME_MS + index * STAGGER_MS);
        });
    });
})();
