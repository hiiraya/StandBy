/*
 * Calendar schedule: everything happens in place.
 *
 * - clicking a day selects it in place and swaps the context rail, calendar,
 *   editor, and add-slot dialog without moving the viewport
 * - saving a day, swapping a role, publishing, and removing a day post through
 *   fetch and swap the returned fragments instead of reloading
 *
 * Every form still works without JavaScript: the routes fall back to a normal
 * POST + redirect when the X-StandBy-Ajax header is missing.
 *
 * Month navigation goes through loader.js soft navigation, which replaces
 * <main>, so nothing here may cache element references across requests — every
 * handler looks the DOM up again.
 */
(function () {
    "use strict";

    var SELECTOR_ROOT = "[data-schedule-root]";

    function dom() {
        var root = document.querySelector(SELECTOR_ROOT);
        if (!root) {
            return null;
        }
        return {
            root: root,
            sidebar: root.querySelector("[data-schedule-sidebar]"),
            calendar: root.querySelector("[data-schedule-calendar]"),
            editor: root.querySelector("[data-schedule-editor]"),
            slotModal: root.querySelector("[data-schedule-slot-modal]"),
            actions: root.querySelector("[data-schedule-actions]"),
            dayUrl: root.getAttribute("data-day-url")
        };
    }

    function openDay() {
        var editor = document.querySelector("[data-schedule-editor] [data-day-editor]");
        return editor ? editor.getAttribute("data-day") : null;
    }

    /* ---------------------------------------------------------------- */
    /* Feedback                                                          */
    /* ---------------------------------------------------------------- */

    function toast(message, category) {
        if (!message) {
            return;
        }
        var container = document.querySelector(".toast-container");
        if (!container) {
            return;
        }

        var el = document.createElement("p");
        el.className = "toast " + (category || "info");
        el.setAttribute("role", "alert");
        el.textContent = message;
        container.appendChild(el);

        requestAnimationFrame(function () {
            el.classList.add("show");
        });
        setTimeout(function () {
            el.classList.remove("show");
            el.addEventListener("transitionend", function () {
                el.remove();
            }, { once: true });
            // Fallback for reduced motion, where no transition fires.
            setTimeout(function () {
                el.remove();
            }, 600);
        }, 4200);
    }

    function setBusy(busy) {
        var current = dom();
        if (!current) {
            return;
        }
        current.root.classList.toggle("is-busy", Boolean(busy));
        var editor = document.querySelector("[data-schedule-editor] [data-day-editor]");
        if (editor) {
            editor.setAttribute("aria-busy", busy ? "true" : "false");
        }
    }

    /* ---------------------------------------------------------------- */
    /* Fragment swapping                                                 */
    /* ---------------------------------------------------------------- */

    function applyFragments(data) {
        var current = dom();
        if (!current || !data) {
            return;
        }
        if (typeof data.sidebar_html === "string" && current.sidebar) {
            current.sidebar.innerHTML = data.sidebar_html;
        }
        if (typeof data.calendar_html === "string" && current.calendar) {
            current.calendar.innerHTML = data.calendar_html;
        }
        if (typeof data.actions_html === "string" && current.actions) {
            current.actions.innerHTML = data.actions_html;
        }
        if (typeof data.editor_html === "string" && current.editor) {
            current.editor.innerHTML = data.editor_html;
        }
        if (typeof data.slot_modal_html === "string" && current.slotModal) {
            current.slotModal.innerHTML = data.slot_modal_html;
        }

        document.dispatchEvent(
            new CustomEvent("standby:fragments-swapped", {
                detail: { calendar: current.calendar, editor: current.editor },
            })
        );
    }

    function formattedDay(day) {
        if (!day) {
            return "the selected date";
        }
        try {
            // Noon avoids the browser interpreting YYYY-MM-DD at UTC midnight
            // and shifting the spoken label in negative-offset time zones.
            return new Intl.DateTimeFormat(undefined, {
                weekday: "short",
                month: "short",
                day: "numeric",
                year: "numeric"
            }).format(new Date(day + "T12:00:00"));
        } catch (error) {
            return day;
        }
    }

    function updateSelectedDayControls(day) {
        if (!day) {
            return;
        }
        var label = formattedDay(day);
        document.querySelectorAll("[data-schedule-selected-date-value]").forEach(function (value) {
            value.textContent = label;
        });
        document.querySelectorAll("[data-open-schedule-slot]").forEach(function (button) {
            button.setAttribute("aria-label", "Add service slot for " + label);
            try {
                var nextUrl = new URL(button.href, window.location.href);
                nextUrl.searchParams.set("date", day);
                button.href = nextUrl.toString();
            } catch (error) {
                // The data-dialog trigger still works when URL is unavailable;
                // its server-rendered href remains the no-JavaScript fallback.
            }
        });
    }

    var slotModalInvoker = null;

    function slotDialog() {
        return document.querySelector("[data-schedule-slot-dialog]");
    }

    function restoreSlotModalFocus() {
        if (slotModalInvoker && document.contains(slotModalInvoker) && typeof slotModalInvoker.focus === "function") {
            slotModalInvoker.focus();
        }
        slotModalInvoker = null;
    }

    function openSlotDialog(invoker) {
        var modal = slotDialog();
        if (!modal) {
            return false;
        }
        slotModalInvoker = invoker || document.activeElement;
        if (typeof modal.showModal === "function") {
            if (!modal.open) {
                modal.showModal();
            }
        } else {
            modal.setAttribute("open", "");
        }
        var firstField = modal.querySelector('input:not([type="hidden"]), select, textarea');
        if (firstField) {
            setTimeout(function () {
                firstField.focus();
            }, 0);
        }
        var card = modal.querySelector("[data-modal-card]");
        if (card) {
            document.dispatchEvent(
                new CustomEvent("standby:modal-opened", { detail: { card: card } })
            );
        }
        return true;
    }

    function closeSlotDialog(restoreFocus) {
        var modal = slotDialog();
        if (modal) {
            if (typeof modal.close === "function" && modal.open) {
                modal.close();
            } else {
                modal.removeAttribute("open");
            }
        }
        if (restoreFocus) {
            restoreSlotModalFocus();
        }
    }

    function pushDayToUrl(day) {
        if (!day || !window.history || !window.history.pushState) {
            return;
        }
        var url = new URL(window.location.href);
        url.searchParams.set("date", day);
        history.pushState({ day: day }, "", url.toString());
    }

    /* ---------------------------------------------------------------- */
    /* Day selection                                                     */
    /* ---------------------------------------------------------------- */

    function loadDay(day, options) {
        var current = dom();
        if (!day || !current || !current.dayUrl) {
            return;
        }

        var settings = options || {};
        if (day === openDay() && !settings.force) {
            // Already selected: keep the viewport where the planner was opened.
            updateSelectedDayControls(day);
            return;
        }

        // Optimistic highlight so the click feels instant.
        document.querySelectorAll("[data-cal-day]").forEach(function (cell) {
            cell.classList.toggle(
                "cal-cell--selected",
                cell.getAttribute("data-cal-day") === day
            );
        });

        var calendar = current.calendar.querySelector("[data-calendar]");
        var year = calendar ? calendar.getAttribute("data-year") : "";
        var month = calendar ? calendar.getAttribute("data-month") : "";

        var url = current.dayUrl.replace("__DATE__", day);
        if (year && month) {
            url += "?year=" + encodeURIComponent(year) + "&month=" + encodeURIComponent(month);
        }

        var token = String(Date.now());
        current.root.dataset.dayRequest = token;
        setBusy(true);

        fetch(url, {
            credentials: "same-origin",
            headers: { "X-StandBy-Ajax": "1" }
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error("HTTP " + response.status);
                }
                return response.json();
            })
            .then(function (data) {
                var latest = dom();
                if (!latest || latest.root.dataset.dayRequest !== token) {
                    return; // a newer click won
                }
                applyFragments(data);
                var selectedDay = data.selected || day;
                updateSelectedDayControls(selectedDay);
                if (settings.push !== false) {
                    pushDayToUrl(selectedDay);
                }
                // Selecting a date deliberately stays in place. The freshly
                // swapped dialog now targets that day, so Add service slot
                // opens the crew-planning panel without a page jump.
            })
            .catch(function () {
                // Offline or server error: fall back to a plain navigation.
                window.location.assign(url);
            })
            .then(function () {
                setBusy(false);
            });
    }

    /* ---------------------------------------------------------------- */
    /* Delegated events                                                  */
    /* ---------------------------------------------------------------- */

    document.addEventListener("click", function (event) {
        if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
            return;
        }

        var root = document.querySelector(SELECTOR_ROOT);
        if (!root) {
            return;
        }

        var addSlot = event.target.closest("[data-open-schedule-slot]");
        if (addSlot && root.contains(addSlot)) {
            event.preventDefault();
            if (!openSlotDialog(addSlot)) {
                window.location.assign(addSlot.href);
            }
            return;
        }

        var closeSlot = event.target.closest("[data-close-schedule-slot]");
        if (closeSlot && root.contains(closeSlot)) {
            event.preventDefault();
            closeSlotDialog(true);
            return;
        }

        var modal = slotDialog();
        if (modal && event.target === modal) {
            event.preventDefault();
            closeSlotDialog(true);
            return;
        }

        var cell = event.target.closest("[data-cal-day]");
        if (!cell || !root.contains(cell)) {
            return;
        }

        event.preventDefault();
        loadDay(cell.getAttribute("data-cal-day"));
    });

    document.addEventListener("submit", function (event) {
        var form = event.target;
        var root = document.querySelector(SELECTOR_ROOT);
        if (!form || !root || !root.contains(form)) {
            return;
        }
        if (!form.hasAttribute("data-schedule-action")) {
            return;
        }

        event.preventDefault();

        if (form.dataset.busy === "1") {
            return;
        }

        var confirmMessage = form.getAttribute("data-confirm");
        if (confirmMessage && !window.confirm(confirmMessage)) {
            return;
        }

        var submitter = event.submitter || form.querySelector("button[type=submit]");
        var body = new FormData(form);
        if (submitter && submitter.name) {
            body.append(submitter.name, submitter.value);
        }

        var action = form.action;
        form.dataset.busy = "1";
        setBusy(true);
        var state = form.querySelector("[data-save-state]");
        if (state) {
            state.textContent = "Saving…";
        }

        fetch(action, {
            method: "POST",
            body: body,
            credentials: "same-origin",
            headers: { "X-StandBy-Ajax": "1" }
        })
            .then(function (response) {
                // 422 carries validation errors alongside fresh fragments.
                if (!response.ok && response.status !== 422) {
                    throw new Error("HTTP " + response.status);
                }
                return response.json();
            })
            .then(function (data) {
                var isModalForm = form.hasAttribute("data-schedule-modal-form");
                var modalInvoker = slotModalInvoker;
                if (isModalForm) {
                    // Always close the old native dialog before replacing its
                    // fragment. Errors reopen the fresh dialog below.
                    slotModalInvoker = null;
                    closeSlotDialog(false);
                }
                applyFragments(data);
                if (isModalForm && data.ok === false) {
                    // Keep validation feedback in the floating form instead of
                    // sending the admin down to the old inline editor.
                    openSlotDialog(modalInvoker || document.activeElement);
                }
                toast(data.message, data.ok === false ? "error" : data.category);
            })
            .catch(function () {
                // Anything unexpected: let the browser post normally so the
                // server's own flash + redirect still happens.
                form.removeAttribute("data-schedule-action");
                form.submit();
            })
            .then(function () {
                form.dataset.busy = "0";
                setBusy(false);
            });
    });

    document.addEventListener("close", function (event) {
        if (event.target && event.target.matches && event.target.matches("[data-schedule-slot-dialog]")) {
            restoreSlotModalFocus();
        }
    }, true);

    // Back/forward restores the day that was open. States pushed by loader.js
    // (month navigation) carry no `day`, so those keep its soft navigation.
    window.addEventListener("popstate", function (event) {
        var day = event.state && event.state.day;
        if (day) {
            loadDay(day, { push: false, scroll: false });
        }
    });
})();
