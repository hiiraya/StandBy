/*
 * Page-level motion, driven by anime.js.
 *
 * Cards, panels and lists ease in with a stagger; the same helper is reused
 * after a soft navigation (loader.js swaps <main>) and after the schedule
 * calendar swaps its fragments, so the motion never feels like it stopped.
 *
 * If anime.js is missing, or the visitor prefers reduced motion, nothing here
 * runs and the page is simply static — no element is ever left hidden.
 */
(function () {
    "use strict";

    var anime = window.anime;

    var reduceMotion =
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (!anime || reduceMotion) {
        document.documentElement.classList.add("no-page-motion");
        return;
    }

    document.documentElement.classList.add("js-animations");

    var ENTRANCE = [
        ".welcome-card",
        ".stat-card",
        ".panel",
        ".member-card",
        ".sched-card",
        ".slot-editor",
        ".member-roster-card",
        ".overview-section",
    ].join(", ");

    var DISTANCE = 16;

    function enter(nodes, options) {
        var settings = options || {};
        var targets = Array.prototype.slice
            .call(nodes || [])
            .filter(function (node) {
                return node.nodeType === 1 && !node.hasAttribute("data-animated");
            });

        if (!targets.length) {
            return;
        }

        targets.forEach(function (node) {
            node.setAttribute("data-animated", "1");
        });

        anime.remove(targets);
        anime({
            targets: targets,
            opacity: [0, 1],
            translateY: [DISTANCE, 0],
            duration: settings.duration || 520,
            delay: anime.stagger(settings.stagger || 55),
            easing: "easeOutCubic",
        });
    }

    function enterMain(main) {
        if (!main) {
            return;
        }
        // The welcome card leads, then everything else follows.
        enter(main.querySelectorAll(".welcome-card"), { stagger: 0, duration: 620 });
        enter(main.querySelectorAll(ENTRANCE));
    }

    /* ---------------------------------------------------------------- */
    /* First paint                                                        */
    /* ---------------------------------------------------------------- */

    var main = document.querySelector("main.main");
    if (main) {
        enterMain(main);
    }

    /* ---------------------------------------------------------------- */
    /* After a soft navigation (loader.js replaced <main>)                */
    /* ---------------------------------------------------------------- */

    document.addEventListener("standby:main-swapped", function (event) {
        enterMain((event.detail && event.detail.main) || document.querySelector("main.main"));
    });

    /* ---------------------------------------------------------------- */
    /* Dialogs and calendar fragments                                     */
    /* ---------------------------------------------------------------- */

    document.addEventListener("standby:modal-opened", function (event) {
        var card = event.detail && event.detail.card;
        if (!card) {
            return;
        }
        anime.remove(card);
        anime({
            targets: card,
            opacity: [0, 1],
            scale: [0.96, 1],
            translateY: [12, 0],
            duration: 320,
            easing: "easeOutCubic",
        });
    });

    document.addEventListener("standby:fragments-swapped", function (event) {
        var editor = (event.detail && event.detail.editor) || document.querySelector("[data-schedule-editor]");
        var calendar = (event.detail && event.detail.calendar) || document.querySelector("[data-schedule-calendar]");
        if (calendar) {
            anime.remove(calendar);
            anime({
                targets: calendar,
                opacity: [0.55, 1],
                duration: 260,
                easing: "easeOutQuad",
            });
        }
        if (editor) {
            editor.removeAttribute("data-animated");
            anime.remove(editor);
            anime({
                targets: editor,
                opacity: [0, 1],
                translateY: [10, 0],
                duration: 320,
                easing: "easeOutCubic",
            });
        }
    });

    // A small, reusable entrance for anything added later.
    window.standbyAnimate = {
        enter: enter,
        main: enterMain,
    };
})();
