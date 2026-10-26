/*
 * Background motion, driven by anime.js.
 *
 * The palette glows behind the dashboard drift around the screen, breathe, and
 * lean slightly with the pointer. The CSS `pulse-breathe` animation is the
 * fallback: it stays in charge when anime.js is missing or the visitor asked
 * for reduced motion, and is switched off the moment JS takes over.
 */
(function () {
    "use strict";

    var field = document.querySelector(".pulse-field");
    var pulses = Array.prototype.slice.call(document.querySelectorAll(".pulse"));
    if (!field || !pulses.length) {
        return;
    }

    var reduceMotion =
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reduceMotion || typeof window.anime !== "function") {
        document.documentElement.classList.add("no-background-motion");
        return;
    }

    document.documentElement.classList.add("js-background");

    // Hand the elements over from CSS to anime.js.
    pulses.forEach(function (pulse) {
        pulse.style.animation = "none";
        pulse.style.willChange = "transform, opacity";
    });

    // Each glow gets its own route across the screen: a series of waypoints it
    // travels through, one after another, then back again. The values are fixed
    // (not random) so the scene looks the same on every visit.
    var routes = [
        { x: [220, -110], y: [150, 60], scale: [1.25, 0.85], duration: 14000 },
        { x: [-200, 90], y: [-120, 100], scale: [0.8, 1.2], duration: 17000 },
        { x: [150, -190], y: [-100, 40], scale: [1.3, 0.9], duration: 19000 },
        { x: [-120, 150], y: [90, -70], scale: [0.9, 1.15], duration: 13000 },
        { x: [110, -160], y: [140, -50], scale: [1.2, 0.95], duration: 16000 },
    ];

    pulses.forEach(function (pulse, index) {
        var route = routes[index % routes.length];
        var step = Math.round(route.duration / 2);

        // Each keyframe is a destination: the glow is already at its CSS spot,
        // so the first hop moves it somewhere new straight away.
        var waypoints = function (values, extra) {
            return values.map(function (value) {
                return Object.assign({ value: value, duration: step }, extra || {});
            });
        };

        window.anime({
            targets: pulse,
            translateX: waypoints(route.x),
            translateY: waypoints(route.y),
            scale: waypoints(route.scale),
            opacity: [
                { value: 0.2, duration: step },
                { value: 0.09, duration: step },
            ],
            // The loop walks forwards then backwards, so every path is smooth.
            direction: "alternate",
            loop: true,
            easing: "easeInOutSine",
            delay: index * 420,
        });
    });

    /* Keep the glows inside the viewport on large screens by nudging the whole
       field with the pointer. Throttled, and skipped for touch input. */
    var drift = null;
    var pending = null;

    function followPointer(event) {
        if (event.pointerType === "touch" || window.innerWidth < 900) {
            return;
        }

        pending = {
            x: (event.clientX / window.innerWidth - 0.5) * 34,
            y: (event.clientY / window.innerHeight - 0.5) * 26,
        };

        if (drift) {
            return;
        }

        drift = window.setTimeout(function () {
            drift = null;
            if (!pending) {
                return;
            }
            window.anime({
                targets: field,
                translateX: pending.x,
                translateY: pending.y,
                duration: 1400,
                easing: "easeOutQuad",
            });
        }, 90);
    }

    window.addEventListener("pointermove", followPointer, { passive: true });

    // Stop burning frames on a hidden tab.
    document.addEventListener("visibilitychange", function () {
        if (document.hidden) {
            window.anime.running.forEach(function (animation) {
                animation.pause();
            });
        } else {
            window.anime.running.forEach(function (animation) {
                animation.play();
            });
        }
    });
})();
