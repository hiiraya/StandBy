/*
 * Inventory table search: filters rows by their pre-rendered search text.
 * Everything is server-rendered, so this only hides rows client-side.
 */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        var input = document.querySelector("[data-inventory-search]");
        var table = document.querySelector("[data-inventory-table]");
        if (!input || !table) {
            return;
        }

        var rows = Array.prototype.slice.call(table.querySelectorAll("tbody tr"));
        var empty = document.querySelector("[data-inventory-empty]");

        function apply() {
            var term = input.value.trim().toLowerCase();
            var shown = 0;

            rows.forEach(function (row) {
                var haystack = row.getAttribute("data-search-text") || "";
                var match = !term || haystack.indexOf(term) !== -1;
                row.hidden = !match;
                if (match) {
                    shown += 1;
                }
            });

            if (empty) {
                empty.hidden = shown !== 0;
            }
        }

        input.addEventListener("input", apply);
        input.addEventListener("search", apply);
    });
})();
