/*
 * Member-directory search survives soft navigation by initializing each fresh
 * directory <main> after loader.js swaps it into the persistent app shell.
 */
(function () {
    "use strict";

    function initMemberSearch() {
        var input = document.querySelector("[data-member-search]");
        var cards = Array.prototype.slice.call(document.querySelectorAll("[data-member-card]"));
        var empty = document.querySelector("[data-member-empty]");
        var count = document.querySelector("[data-member-count]");

        if (!input || !cards.length || input.dataset.memberSearchReady === "true") {
            return;
        }
        input.dataset.memberSearchReady = "true";

        function apply() {
            var term = input.value.trim().toLowerCase();
            var shown = 0;
            cards.forEach(function (card) {
                var match = !term || card.getAttribute("data-search").indexOf(term) !== -1;
                card.hidden = !match;
                if (match) {
                    shown += 1;
                }
            });
            if (empty) {
                empty.hidden = shown !== 0;
            }
            if (count) {
                count.textContent = term ? shown + " of " + cards.length + " shown" : "";
            }
        }

        input.addEventListener("input", apply);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initMemberSearch);
    } else {
        initMemberSearch();
    }
    document.addEventListener("standby:main-swapped", initMemberSearch);

    // Destructive account removal remains a normal POST/no-JS flow, but JS
    // adds a clear final confirmation before loader.js begins navigation.
    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!form || !form.matches || !form.matches("[data-member-remove-form]")) {
            return;
        }
        var message = form.getAttribute("data-confirm") || "Remove this member?";
        if (!window.confirm(message)) {
            event.preventDefault();
        }
    });
}());
