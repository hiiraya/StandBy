/*
 * Shared report-photo helpers.
 *
 * Incident and Checklist can both attach a normal image or capture one from a
 * device camera. These listeners are delegated on purpose: loader.js swaps
 * only <main> during dashboard navigation, so page-local bindings would be
 * lost after a soft navigation.
 */
(function () {
    "use strict";

    var MAX_BYTES = 5 * 1024 * 1024;
    var ALLOWED = ["image/png", "image/jpeg"];
    var cameraDialog;
    var cameraVideo;
    var cameraCanvas;
    var cameraStatus;
    var cameraCaptureButton;
    var activeInput;
    var activeStream;
    var cameraRequest = 0;

    function closest(element, selector) {
        return element && element.closest ? element.closest(selector) : null;
    }

    function photoContainer(input) {
        return closest(input, "[data-photo-capture]");
    }

    function setCaptureState(input, hasFile, hasError) {
        var container = photoContainer(input);
        if (!container) {
            return;
        }
        container.classList.toggle("is-attached", Boolean(hasFile));
        container.classList.toggle("has-error", Boolean(hasError));
    }

    function setTriggerTitle(input, value) {
        var container = photoContainer(input);
        var title = container && container.querySelector("[data-photo-trigger] strong");
        if (!title) {
            return;
        }
        if (!title.hasAttribute("data-default-label")) {
            title.setAttribute("data-default-label", title.textContent);
        }
        title.textContent = value || title.getAttribute("data-default-label");
    }

    function fileHint(input) {
        var container = photoContainer(input);
        return container ? container.querySelector("[data-file-name]") : null;
    }

    function defaultHint(hint) {
        if (!hint) {
            return "";
        }
        if (!hint.hasAttribute("data-default-hint")) {
            hint.setAttribute("data-default-hint", hint.textContent);
        }
        return hint.getAttribute("data-default-hint");
    }

    function showHint(input, message, isError) {
        var hint = fileHint(input);
        if (!hint) {
            return;
        }
        var initial = defaultHint(hint);
        hint.textContent = message || initial;
        hint.classList.toggle("file-hint--error", Boolean(isError));
    }

    function formatSize(bytes) {
        if (bytes < 1024 * 1024) {
            return Math.ceil(bytes / 1024) + " KB";
        }
        return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    }

    function fileError(file) {
        if (!file) {
            return "";
        }
        // A few mobile native camera pickers omit File.type. Let a sensible
        // extension through in that case; the server still checks magic bytes.
        var hasAllowedType = ALLOWED.indexOf(file.type) !== -1;
        var hasAllowedFallbackName = !file.type && /\.(png|jpe?g)$/i.test(file.name || "");
        if (!hasAllowedType && !hasAllowedFallbackName) {
            return "That file is not a PNG or JPG image.";
        }
        if (file.size > MAX_BYTES) {
            return "That photo is larger than 5 MB.";
        }
        return "";
    }

    function clearPreview(input) {
        var container = photoContainer(input);
        var preview = container && container.querySelector("[data-photo-preview]");
        if (!preview) {
            return;
        }
        var image = preview.querySelector("[data-photo-preview-image]");
        var oldUrl = preview.getAttribute("data-preview-url");
        if (oldUrl && window.URL && window.URL.revokeObjectURL) {
            window.URL.revokeObjectURL(oldUrl);
        }
        preview.removeAttribute("data-preview-url");
        if (image) {
            image.removeAttribute("src");
        }
        preview.hidden = true;
    }

    function showPreview(input, file) {
        var container = photoContainer(input);
        var preview = container && container.querySelector("[data-photo-preview]");
        if (!preview || !file) {
            return;
        }
        var image = preview.querySelector("[data-photo-preview-image]");
        var name = preview.querySelector("[data-photo-preview-name]");
        clearPreview(input);
        if (image && window.URL && window.URL.createObjectURL) {
            var url = window.URL.createObjectURL(file);
            preview.setAttribute("data-preview-url", url);
            image.src = url;
        }
        if (name) {
            name.textContent = file.name + " · " + formatSize(file.size);
        }
        preview.hidden = false;
    }

    function setAttachment(input, file) {
        var error = fileError(file);
        if (error) {
            input.value = "";
            clearPreview(input);
            setCaptureState(input, false, true);
            setTriggerTitle(input, "");
            showHint(input, error, true);
            return false;
        }
        setCaptureState(input, true, false);
        setTriggerTitle(input, file.name);
        showHint(input, file.name + " · " + formatSize(file.size), false);
        showPreview(input, file);
        return true;
    }

    function stopStream() {
        if (activeStream) {
            activeStream.getTracks().forEach(function (track) {
                track.stop();
            });
        }
        activeStream = null;
        if (cameraVideo) {
            cameraVideo.srcObject = null;
        }
    }

    function setCameraStatus(message, isError) {
        if (!cameraStatus) {
            return;
        }
        cameraStatus.textContent = message;
        cameraStatus.classList.toggle("camera-dialog__status--error", Boolean(isError));
    }

    function hideCameraDialog() {
        if (!cameraDialog) {
            return;
        }
        if (typeof cameraDialog.close === "function" && cameraDialog.open) {
            cameraDialog.close();
        } else {
            cameraDialog.hidden = true;
            cameraDialog.removeAttribute("open");
        }
    }

    function dismissCamera() {
        cameraRequest += 1;
        stopStream();
        activeInput = null;
        hideCameraDialog();
    }

    function ensureCameraDialog() {
        if (cameraDialog) {
            return;
        }

        cameraDialog = document.createElement("dialog");
        cameraDialog.className = "camera-dialog";
        cameraDialog.setAttribute("role", "dialog");
        cameraDialog.setAttribute("aria-modal", "true");
        cameraDialog.setAttribute("aria-labelledby", "camera-dialog-title");
        cameraDialog.innerHTML = [
            '<div class="camera-dialog__card">',
                '<header class="camera-dialog__head">',
                    '<div>',
                        '<p class="eyebrow">Report photo</p>',
                        '<h2 id="camera-dialog-title">Capture with camera</h2>',
                    '</div>',
                    '<button class="camera-dialog__close" type="button" data-camera-close aria-label="Close camera">×</button>',
                '</header>',
                '<div class="camera-dialog__view">',
                    '<video data-camera-video playsinline muted aria-label="Live camera preview"></video>',
                    '<canvas data-camera-canvas hidden></canvas>',
                '</div>',
                '<p class="camera-dialog__status" data-camera-status aria-live="polite">Starting camera…</p>',
                '<div class="camera-dialog__actions">',
                    '<button class="btn-primary" type="button" data-camera-capture disabled>Capture photo</button>',
                    '<button class="btn-ghost" type="button" data-camera-choose>Choose a file instead</button>',
                '</div>',
            '</div>'
        ].join("");
        document.body.appendChild(cameraDialog);

        cameraVideo = cameraDialog.querySelector("[data-camera-video]");
        cameraCanvas = cameraDialog.querySelector("[data-camera-canvas]");
        cameraStatus = cameraDialog.querySelector("[data-camera-status]");
        cameraCaptureButton = cameraDialog.querySelector("[data-camera-capture]");

        cameraDialog.addEventListener("cancel", function (event) {
            event.preventDefault();
            dismissCamera();
        });
        cameraDialog.addEventListener("close", function () {
            stopStream();
            activeInput = null;
        });
        cameraDialog.addEventListener("click", function (event) {
            if (event.target === cameraDialog) {
                dismissCamera();
            }
        });
    }

    function showCameraDialog() {
        if (typeof cameraDialog.showModal === "function") {
            if (!cameraDialog.open) {
                cameraDialog.showModal();
            }
        } else {
            cameraDialog.hidden = false;
            cameraDialog.setAttribute("open", "");
        }
    }

    function chooseFileInstead() {
        var input = activeInput;
        dismissCamera();
        if (input) {
            input.click();
        }
    }

    function attachCapturedBlob(blob, quality) {
        if (!blob) {
            setCameraStatus("The camera could not create an image. Please try again.", true);
            return;
        }
        // One smaller re-encode gives high-resolution cameras a chance to stay
        // within the same 5 MB server-side validation limit as uploads.
        if (blob.size > MAX_BYTES && quality > 0.66) {
            encodeCameraFrame(0.66);
            return;
        }
        if (blob.size > MAX_BYTES) {
            setCameraStatus("That camera photo is still larger than 5 MB. Choose a smaller image instead.", true);
            return;
        }
        if (!activeInput) {
            return;
        }

        var file;
        var transfer;
        try {
            file = new File(
                [blob],
                "standby-camera-" + new Date().toISOString().replace(/[:.]/g, "-") + ".jpg",
                {type: "image/jpeg"}
            );
            transfer = new DataTransfer();
            transfer.items.add(file);
            activeInput.files = transfer.files;
        } catch (error) {
            setCameraStatus("Your browser captured the photo but cannot attach it automatically. Choose a file instead.", true);
            return;
        }

        if (setAttachment(activeInput, file)) {
            dismissCamera();
        }
    }

    function encodeCameraFrame(quality) {
        if (!cameraCanvas) {
            return;
        }
        cameraCanvas.toBlob(function (blob) {
            attachCapturedBlob(blob, quality);
        }, "image/jpeg", quality);
    }

    function capturePhoto() {
        if (!activeInput || !activeStream || !cameraVideo || cameraVideo.readyState < 2) {
            setCameraStatus("The camera is still getting ready. Please wait a moment.", true);
            return;
        }

        var sourceWidth = cameraVideo.videoWidth;
        var sourceHeight = cameraVideo.videoHeight;
        if (!sourceWidth || !sourceHeight) {
            setCameraStatus("The camera preview is not ready yet. Please try again.", true);
            return;
        }

        var longestSide = Math.max(sourceWidth, sourceHeight);
        var scale = longestSide > 1600 ? 1600 / longestSide : 1;
        cameraCanvas.width = Math.round(sourceWidth * scale);
        cameraCanvas.height = Math.round(sourceHeight * scale);
        var context = cameraCanvas.getContext("2d");
        context.drawImage(cameraVideo, 0, 0, cameraCanvas.width, cameraCanvas.height);
        setCameraStatus("Saving photo…", false);
        encodeCameraFrame(0.84);
    }

    function openCamera(input) {
        // Native capture remains useful on browsers without getUserMedia (and
        // is prompted by the capture="environment" input attribute).
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            showHint(input, "Camera preview is unavailable here. Your device may open its camera from the file chooser.", false);
            input.click();
            return;
        }

        ensureCameraDialog();
        activeInput = input;
        stopStream();
        cameraCaptureButton.disabled = true;
        setCameraStatus("Starting camera…", false);
        showCameraDialog();

        var requestId = ++cameraRequest;
        navigator.mediaDevices.getUserMedia({
            audio: false,
            video: {facingMode: {ideal: "environment"}}
        }).then(function (stream) {
            if (requestId !== cameraRequest || !activeInput) {
                stream.getTracks().forEach(function (track) { track.stop(); });
                return;
            }
            activeStream = stream;
            cameraVideo.srcObject = stream;
            return cameraVideo.play();
        }).then(function () {
            if (requestId !== cameraRequest || !activeInput) {
                return;
            }
            cameraCaptureButton.disabled = false;
            setCameraStatus("Frame the checklist or issue, then capture the photo.", false);
        }).catch(function (error) {
            if (requestId !== cameraRequest) {
                return;
            }
            stopStream();
            cameraCaptureButton.disabled = true;
            var message = error && error.name === "NotAllowedError"
                ? "Camera access was blocked. Allow it in your browser settings or choose a file instead."
                : "Camera unavailable. You can still choose an image from your device.";
            setCameraStatus(message, true);
        });
    }

    document.addEventListener("change", function (event) {
        var input = event.target;
        if (!input || !input.matches || !input.matches("[data-photo-input]")) {
            return;
        }
        var file = input.files && input.files[0];
        if (!file) {
            clearPreview(input);
            setCaptureState(input, false, false);
            setTriggerTitle(input, "");
            showHint(input, "", false);
            return;
        }
        setAttachment(input, file);
    });

    document.addEventListener("submit", function (event) {
        var input = event.target && event.target.querySelector
            ? event.target.querySelector("[data-photo-input]")
            : null;
        var file = input && input.files && input.files[0];
        var error = fileError(file);
        if (input && error) {
            event.preventDefault();
            // loader.js intentionally shows its page overlay for real submits.
            // Stop this invalid local submit before it reaches that listener.
            event.stopImmediatePropagation();
            input.value = "";
            clearPreview(input);
            showHint(input, error, true);
            input.focus();
        }
    }, true);

    document.addEventListener("click", function (event) {
        var openButton = closest(event.target, "[data-open-camera]");
        if (openButton) {
            var container = closest(openButton, "[data-photo-capture]");
            var input = container && container.querySelector("[data-photo-input]");
            if (input) {
                event.preventDefault();
                openCamera(input);
            }
            return;
        }

        if (!cameraDialog || !closest(event.target, ".camera-dialog")) {
            return;
        }
        if (closest(event.target, "[data-camera-close]")) {
            dismissCamera();
        } else if (closest(event.target, "[data-camera-choose]")) {
            chooseFileInstead();
        } else if (closest(event.target, "[data-camera-capture]")) {
            capturePhoto();
        }
    });

    document.addEventListener("visibilitychange", function () {
        if (document.hidden && activeStream) {
            dismissCamera();
        }
    });
    window.addEventListener("pagehide", stopStream);
}());
