/**
 * Live schedule-based gate status synchronization for LC Tracking System.
 * Polls the FastAPI backend (/api/gate-status/schedule-summary), which computes
 * CLOSED vs OPEN from train_schedules.arrival_time and syncs PostgreSQL gate_status.
 */
(function () {
    "use strict";

    var params = new URLSearchParams(window.location.search);
    var API_BASE_URL = (
        window.LC_API_BASE_URL ||
        params.get("api") ||
        "http://127.0.0.1:8000"
    ).replace(/\/+$/, "");

    var CROSSING_STATION_MAP = {
        "mydala": "KIAT",
        "maidala": "KIAT",
        "pandithanahalli": "KIAT",
        "baddihalli": "TK",
        "heggare": "TK",
        "heggere": "TK",
        "mallasandra": "TK"
    };

    var POLL_INTERVAL_MS = 10000;
    var isRefreshing = false;
    var lastStationStatuses = {};

    function formatTimeLabel(isoOrTime) {
        if (!isoOrTime) return "Not Available";
        if (/^\d{2}:\d{2}(:\d{2})?$/.test(isoOrTime)) {
            return isoOrTime.slice(0, 5);
        }
        var d = new Date(isoOrTime);
        if (isNaN(d.getTime())) return String(isoOrTime);
        return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }

    function resolveStationStatus(stationInfo) {
        if (!stationInfo) return "UNKNOWN";
        var raw = String(stationInfo.status || "UNKNOWN").toUpperCase();
        if (raw === "OPEN" || raw === "CLOSED") return raw;
        if (stationInfo.predicted_status) {
            return String(stationInfo.predicted_status).toUpperCase();
        }
        return raw;
    }

    function isCrossingSimulated(name) {
        if (typeof resolveCrossingIndex === "function" && typeof isSimulated === "function") {
            var idx = resolveCrossingIndex(name);
            if (idx >= 0) return isSimulated(idx);
        }
        try {
            var keyName = name.toLowerCase() === "mydala" ? "Maidala" :
                (name.toLowerCase() === "heggare" ? "Heggere" : name);
            return localStorage.getItem("lc-track.simulated-closed." + keyName) === "1";
        } catch (_) {
            return false;
        }
    }

    function applyStatusBadge(badgeEl, statusValue, simulated) {
        if (!badgeEl) return;
        var normalized = simulated ? "CLOSED" : String(statusValue || "UNKNOWN").toUpperCase();
        badgeEl.classList.remove("open", "closed", "pending", "unknown");
        if (normalized === "CLOSED") {
            badgeEl.textContent = simulated ? "CLOSED (simulated)" : "CLOSED";
            badgeEl.classList.add("closed");
        } else if (normalized === "OPEN") {
            badgeEl.textContent = "OPEN";
            badgeEl.classList.add("open");
        } else {
            badgeEl.textContent = "Status Pending";
            badgeEl.classList.add("unknown");
        }
    }

    function displayGate(name, badge) {
        if (!badge) return;
        var hasMapSim = (typeof resolveCrossingIndex === "function" &&
            typeof isSimulated === "function" &&
            typeof toggleGateSimulation === "function");

        var simulated = isCrossingSimulated(name);
        var stationCode = CROSSING_STATION_MAP[name.toLowerCase()] || "TK";
        var liveStatus = lastStationStatuses[stationCode];
        if (!liveStatus && typeof latestCrossingStatuses !== "undefined" && hasMapSim) {
            var idx = resolveCrossingIndex(name);
            if (idx >= 0) liveStatus = latestCrossingStatuses[idx] && latestCrossingStatuses[idx].status;
        }

        if (simulated || liveStatus) {
            applyStatusBadge(badge, liveStatus, simulated);
        }

    }

    function renderGateControls() {
        document.querySelectorAll("#gateContainer .gate-card").forEach(function (card) {
            var h3 = card.querySelector("h3");
            if (!h3) return;
            displayGate(
                h3.textContent.trim(),
                card.querySelector(".status")
            );
        });
        if (window.__lcDetailsCrossing) {
            displayGate(
                window.__lcDetailsCrossing,
                document.getElementById("gateStatus")
            );
        }
    }
    document.addEventListener("lc-simulation-change", renderGateControls);
    document.addEventListener("DOMContentLoaded", renderGateControls);

    function updateIndexPage(data) {
        var cards = document.querySelectorAll("#gateContainer .gate-card");
        if (!cards.length) return;

        var stations = (data && data.stations) || {};
        var syncTime = formatTimeLabel(data && data.evaluated_at);

        cards.forEach(function (card) {
            var titleEl = card.querySelector("h3");
            var badgeEl = card.querySelector(".status");
            if (!titleEl || !badgeEl) return;

            var name = titleEl.textContent.trim();
            var stationCode = CROSSING_STATION_MAP[name.toLowerCase()] || "TK";
            var stationInfo = stations[stationCode];
            if (!stationInfo) return;

            var effectiveStatus = resolveStationStatus(stationInfo);
            lastStationStatuses[stationCode] = effectiveStatus;
            applyStatusBadge(badgeEl, effectiveStatus, isCrossingSimulated(name));

            var updatedEl = card.querySelector(".updated");
            if (!updatedEl) {
                updatedEl = document.createElement("p");
                updatedEl.className = "updated";
                var actionsEl = card.querySelector(".card-actions");
                if (actionsEl) {
                    card.insertBefore(updatedEl, actionsEl);
                } else {
                    card.appendChild(updatedEl);
                }
            }

            if (effectiveStatus === "CLOSED" && stationInfo.active_train) {
                updatedEl.textContent =
                    "Train #" + stationInfo.active_train.train_number +
                    " arriving " + formatTimeLabel(stationInfo.active_train.arrival_time) +
                    " • Updated " + syncTime;
            } else if (stationInfo.next_train) {
                updatedEl.textContent =
                    "Next Train #" + stationInfo.next_train.train_number +
                    " at " + formatTimeLabel(stationInfo.next_train.arrival_time) +
                    " • Updated " + syncTime;
            } else {
                updatedEl.textContent = "No train near arrival • Updated " + syncTime;
            }
        });

        var syncBanner = document.getElementById("scheduleSyncText");
        if (syncBanner) {
            var beforeM = data.window_before_minutes != null ? data.window_before_minutes : 5;
            var afterM = data.window_after_minutes != null ? data.window_after_minutes : 5;
            syncBanner.textContent =
                "Live schedule sync active (CLOSED within -" + beforeM + "m / +" + afterM +
                "m of train_schedules.arrival_time, else OPEN) • Last checked: " + syncTime;
        }
    }

    function updateDetailsPage(data) {
        var nameEl = document.getElementById("name");
        var gateStatusEl = document.getElementById("gateStatus");
        if (!nameEl || !gateStatusEl) return;

        var crossingName = (window.__lcDetailsCrossing || nameEl.textContent || "").trim();
        var stationCode = CROSSING_STATION_MAP[crossingName.toLowerCase()] || "TK";
        var stationInfo = (data && data.stations && data.stations[stationCode]) || null;
        if (!stationInfo) return;

        var effectiveStatus = resolveStationStatus(stationInfo);
        lastStationStatuses[stationCode] = effectiveStatus;
        applyStatusBadge(gateStatusEl, effectiveStatus, isCrossingSimulated(crossingName));

        var lastUpdatedEl = document.getElementById("lastUpdatedVal");
        if (lastUpdatedEl) {
            lastUpdatedEl.textContent = formatTimeLabel(data.evaluated_at) + " (" + stationInfo.station_code + ")";
        }

        var trainInfo = stationInfo.active_train || stationInfo.next_train;
        var trainNameEl = document.getElementById("trainNameVal");
        var trainNumberEl = document.getElementById("trainNumberVal");
        var trainDirEl = document.getElementById("trainDirectionVal");
        var trainArrivalEl = document.getElementById("trainArrivalVal");
        var trainUpdatedEl = document.getElementById("trainUpdatedVal");

        if (trainInfo) {
            if (trainNameEl) trainNameEl.textContent = trainInfo.train_name || "Scheduled Train";
            if (trainNumberEl) trainNumberEl.textContent = trainInfo.train_number || "Not Available";
            if (trainDirEl) trainDirEl.textContent = trainInfo.direction || "Corridor Service";
            if (trainArrivalEl) trainArrivalEl.textContent = formatTimeLabel(trainInfo.arrival_time);
        } else {
            if (trainNameEl) trainNameEl.textContent = "No Upcoming Arrivals";
            if (trainNumberEl) trainNumberEl.textContent = "—";
            if (trainDirEl) trainDirEl.textContent = "—";
            if (trainArrivalEl) trainArrivalEl.textContent = "—";
        }
        if (trainUpdatedEl) {
            trainUpdatedEl.textContent = "Last updated: " + formatTimeLabel(data.evaluated_at) +
                " — " + (stationInfo.reason || "");
        }
    }

    async function refreshGateStatuses() {
        if (isRefreshing) return null;
        isRefreshing = true;

        var refreshBtn = document.getElementById("refreshGateStatusBtn");
        if (refreshBtn) refreshBtn.disabled = true;

        var data = null;
        try {
            var response = await fetch(API_BASE_URL + "/api/gate-status/schedule-summary", {
                cache: "no-store"
            });
            if (!response.ok) {
                throw new Error("Backend returned HTTP " + response.status);
            }
            data = await response.json();
        } catch (err) {
            console.warn("Unable to refresh schedule gate status:", err);
            var syncBanner = document.getElementById("scheduleSyncText");
            if (syncBanner) {
                syncBanner.textContent =
                    "Unable to reach backend API (" + API_BASE_URL + "). Ensure FastAPI server is running.";
            }
            isRefreshing = false;
            if (refreshBtn) refreshBtn.disabled = false;
            return null;
        }

        try {
            // Supply the same station-based gate states to all three map entry points.
            var routeStates = {};
            Object.keys(CROSSING_STATION_MAP).forEach(function (name) {
                var code = CROSSING_STATION_MAP[name];
                var station = data.stations && data.stations[code];
                if (station) {
                    var statusVal = resolveStationStatus(station);
                    lastStationStatuses[code] = statusVal;
                    routeStates[name] = {
                        status: statusVal,
                        train: station.active_train || station.next_train || null
                    };
                }
            });

            if (window.LCMap && typeof window.LCMap.updateGateStatuses === "function") {
                window.LCMap.updateGateStatuses(routeStates);
            }
            updateIndexPage(data);
            updateDetailsPage(data);
            renderGateControls();
        } catch (uiErr) {
            console.error("Error applying gate status UI update:", uiErr);
        } finally {
            isRefreshing = false;
            if (refreshBtn) refreshBtn.disabled = false;
        }
        return data;
    }

    window.LCGateStatus = {
        refresh: refreshGateStatuses,
        getApiBaseUrl: function () { return API_BASE_URL; }
    };

    document.addEventListener("DOMContentLoaded", function () {
        var refreshBtn = document.getElementById("refreshGateStatusBtn");
        if (refreshBtn) {
            refreshBtn.addEventListener("click", function () {
                refreshGateStatuses();
            });
        }

        refreshGateStatuses();
        setInterval(refreshGateStatuses, POLL_INTERVAL_MS);

        document.addEventListener("visibilitychange", function () {
            if (!document.hidden) {
                refreshGateStatuses();
            }
        });
    });
})();
