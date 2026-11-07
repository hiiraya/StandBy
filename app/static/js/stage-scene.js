/*
 * Image-led workspace scene rail.
 *
 * The admin overview uses the team's existing COG Lights photography as an
 * immersive, optional workspace backdrop. The first image is useful without
 * JavaScript; with JavaScript, the small image rail swaps it in place and
 * keeps a person's choice for the rest of the session. This is global because
 * loader.js replaces only <main> during soft navigation.
 */
(function () {
    "use strict";

    var STORAGE_KEY = "standby:workspace-scene";
    var reduceMotion =
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function scenesFor(root) {
        return Array.prototype.slice.call(root.querySelectorAll("[data-stage-scene]"));
    }

    function savedSceneIndex() {
        try {
            return window.sessionStorage.getItem(STORAGE_KEY);
        } catch (error) {
            // Storage is optional; the visible default scene still works.
            return null;
        }
    }

    function saveSceneIndex(index) {
        try {
            window.sessionStorage.setItem(STORAGE_KEY, index);
        } catch (error) {
            // Private browsing or disabled storage should not block the rail.
        }
    }

    function animateImage(image) {
        if (!image || reduceMotion) {
            return;
        }

        image.classList.remove("is-swapping");
        // Restart the CSS keyframe when a person selects the same scene twice.
        void image.offsetWidth;
        image.classList.add("is-swapping");
    }

    function applyScene(root, scene, shouldPersist) {
        if (!root || !scene) {
            return;
        }

        var image = root.querySelector("[data-stage-scene-image]");
        var caption = root.querySelector("[data-stage-scene-caption]");
        var index = root.querySelector("[data-stage-scene-index]");
        var scenes = scenesFor(root);
        var source = scene.getAttribute("data-stage-src");
        var imageChanged = image && source && image.getAttribute("src") !== source;

        if (image && source) {
            image.setAttribute("src", source);
            image.setAttribute("alt", scene.getAttribute("data-stage-alt") || "COG Lights worship stage.");
        }
        if (caption) {
            caption.textContent = scene.getAttribute("data-stage-caption") || "Workspace scene";
        }
        if (index) {
            index.textContent = (scene.getAttribute("data-stage-index") || "01") + " / " + scenes.length.toString().padStart(2, "0");
        }

        scenes.forEach(function (item) {
            var selected = item === scene;
            item.classList.toggle("is-active", selected);
            if (selected) {
                item.setAttribute("aria-current", "true");
            } else {
                item.removeAttribute("aria-current");
            }
        });

        if (imageChanged) {
            animateImage(image);
        }
        if (shouldPersist !== false) {
            saveSceneIndex(scene.getAttribute("data-stage-index") || "01");
        }
    }

    function initialise(root) {
        if (!root || root.getAttribute("data-stage-gallery-ready") === "true") {
            return;
        }

        var scenes = scenesFor(root);
        if (!scenes.length) {
            return;
        }

        root.setAttribute("data-stage-gallery-ready", "true");
        var storedIndex = savedSceneIndex();
        var storedScene = scenes.filter(function (scene) {
            return scene.getAttribute("data-stage-index") === storedIndex;
        })[0];

        if (storedScene) {
            applyScene(root, storedScene, false);
        }
        document.documentElement.classList.add("stage-gallery-ready");
    }

    function initialiseWithin(scope) {
        var root = scope && scope.matches && scope.matches("[data-stage-gallery]") ? scope : null;
        var galleries = root ? [root] : Array.prototype.slice.call((scope || document).querySelectorAll("[data-stage-gallery]"));
        galleries.forEach(initialise);
    }

    document.addEventListener("click", function (event) {
        var scene = event.target.closest && event.target.closest("[data-stage-scene]");
        if (!scene) {
            return;
        }

        var root = scene.closest("[data-stage-gallery]");
        if (!root) {
            return;
        }

        event.preventDefault();
        applyScene(root, scene);
    });

    document.addEventListener("keydown", function (event) {
        var scene = event.target.closest && event.target.closest("[data-stage-scene]");
        if (!scene || ["ArrowRight", "ArrowLeft", "Home", "End"].indexOf(event.key) === -1) {
            return;
        }

        var root = scene.closest("[data-stage-gallery]");
        var scenes = root && scenesFor(root);
        var currentIndex = scenes ? scenes.indexOf(scene) : -1;
        if (currentIndex === -1) {
            return;
        }

        var nextIndex = currentIndex;
        if (event.key === "ArrowRight") {
            nextIndex = (currentIndex + 1) % scenes.length;
        } else if (event.key === "ArrowLeft") {
            nextIndex = (currentIndex - 1 + scenes.length) % scenes.length;
        } else if (event.key === "Home") {
            nextIndex = 0;
        } else if (event.key === "End") {
            nextIndex = scenes.length - 1;
        }

        event.preventDefault();
        scenes[nextIndex].focus();
        applyScene(root, scenes[nextIndex]);
    });

    function ready() {
        initialiseWithin(document);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", ready, { once: true });
    } else {
        ready();
    }

    document.addEventListener("standby:main-swapped", function (event) {
        initialiseWithin((event.detail && event.detail.main) || document);
    });
})();
