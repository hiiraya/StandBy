/*
 * Purposeful interface feedback.
 *
 * StandBy only animates when information actually changes: a soft-navigated
 * page, an in-place schedule update, or an opened dialog. Initial page content
 * is stable on arrival, so people can read it without waiting through a staged
 * entrance. Every effect is skipped when reduced motion is requested.
 */
(function () {
    "use strict";

    var anime = window.anime;
    var motionQuery = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");

    function reducedMotion() {
        return Boolean(motionQuery && motionQuery.matches);
    }

    if (!anime || reducedMotion()) {
        document.documentElement.classList.add("no-page-motion");
        return;
    }

    document.documentElement.classList.add("js-animations");

    function enter(nodes, options) {
        var settings = options || {};
        var targets = Array.prototype.slice.call(nodes || []).filter(function (node) {
            return node && node.nodeType === 1;
        });

        if (!targets.length || reducedMotion()) {
            return;
        }

        anime.remove(targets);
        anime({
            targets: targets,
            opacity: [0.72, 1],
            translateY: [settings.distance || 6, 0],
            duration: settings.duration || 220,
            delay: settings.delay || 0,
            easing: "easeOutCubic",
        });
    }

    function enterMain(main) {
        if (main) {
            enter([main], { duration: 220, distance: 6 });
        }
    }

    document.addEventListener("standby:main-swapped", function (event) {
        enterMain((event.detail && event.detail.main) || document.querySelector("main.main"));
    });

    document.addEventListener("standby:modal-opened", function (event) {
        var card = event.detail && event.detail.card;
        if (!card) {
            return;
        }
        anime.remove(card);
        anime({
            targets: card,
            opacity: [0, 1],
            scale: [0.985, 1],
            translateY: [8, 0],
            duration: 180,
            easing: "easeOutCubic",
        });
    });

    document.addEventListener("standby:fragments-swapped", function (event) {
        var detail = event.detail || {};
        enter([detail.calendar, detail.editor], { duration: 180, distance: 4 });
    });

    window.standbyAnimate = {
        enter: enter,
        main: enterMain,
    };
})();
