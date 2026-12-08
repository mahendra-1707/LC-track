
// Create map centred on Tumakuru
var map = null;
// Store the user's current location
var userLocation = null;

// Store all available route lines
var routeLayers = [];

// Store route information
var availableRoutes = [];

// Store the selected route
var selectedRouteIndex = 0;

// Prevent duplicate concurrent route requests
var isFindingRoute = false;
var requestedCrossing = null;
var routeVersion = 0;
var reroutePending = false;
const closureKey = "lc-track.simulated-closed.";
const simulatedGates = new Set();
function isSimulated(index) {
    return simulatedGates.has(String(index));
}
var resumeRealRoute = false;
var farSideRequested = false;
var farSideMarker = null;

function renderSimulation() {
    const destSelect = document.getElementById("destination");
    const button = document.getElementById("simulateGateBtn");
    if (!destSelect || !button) return;
    const selected = destSelect.value || "0";
    button.setAttribute("aria-pressed", String(isSimulated(selected)));
    button.textContent = isSimulated(selected) ? "Live" : "Simulate closed gate";
    let label = document.getElementById("simulatedGateLabel");
    if (!label) {
        label = document.createElement("span");
        label.id = "simulatedGateLabel";
        label.setAttribute("role","status");
        button.before(label);
    }
    label.textContent = isSimulated(selected) ? crossings[selected].name+" CLOSED (simulated)" : "";
    label.hidden = !isSimulated(selected);
    crossingMarkers.forEach((marker,i)=>marker.setPopupContent(buildCrossingPopupHtml(crossings[i],i)));
    document.dispatchEvent(new Event("lc-simulation-change"));
}

function setGateSimulation(index, active, persist = true) {
    index = String(index);
    if (isSimulated(index) === active) return;
    if (active) simulatedGates.add(index);
    else simulatedGates.delete(index);
    if (persist) {
        try {
            const key = closureKey + crossings[index].name;
            if (active) localStorage.setItem(key,"1");
            else localStorage.removeItem(key);
        } catch { /* Keep the override in memory if storage is unavailable. */ }
    }
    renderSimulation();
}

function toggleGateSimulation(gateName) {
    const select = document.getElementById("destination");
    const index = typeof gateName === "string" ? resolveCrossingIndex(gateName) : Number(select.value || "0");
    if (index < 0) return;
    if (typeof gateName !== "string" && select.value === "") select.value = String(index);
    const ending = isSimulated(index);
    if (!ending && select.value === String(index)) resumeRealRoute = requestedCrossing === select.value && !!userLocation;
    setGateSimulation(index,!ending);
    if (select.value !== String(index)) {
        if (requestedCrossing !== null) {
            ++routeVersion;
            clearDisplayedRoutes();
            if (isFindingRoute) reroutePending=true;
            else findRoute();
        }
        return;
    }
    ++routeVersion;
    clearDisplayedRoutes();
    const calculate = !ending || resumeRealRoute;
    requestedCrossing = calculate ? select.value : null;
    reroutePending = calculate && isFindingRoute;
    if (ending) routeMessage("Simulation ended. Current gate status restored.", "info");
    if (calculate && !isFindingRoute) findRoute();
}

function clearDisplayedRoutes() {
    if (farSideMarker) {
        farSideMarker.remove();
        farSideMarker = null;
    }
    routeLayers.forEach(layer => layer.remove());
    routeLayers = [];
    availableRoutes = [];
    selectedRouteIndex = -1;
    document.getElementById("routeOptions").replaceChildren();
    document.getElementById("distance").textContent = "";
}

function routeMessage(text, type) {
    setMapStatus(text,type);
    if (!document.getElementById("mapStatus")) document.getElementById("distance").textContent=text;
}

// Track pending initial fitBounds when container starts hidden
var needsInitialBounds = false;
var pendingCrossingFocus = null;

// Railway crossing locations
var crossings = [
    {
        name: "Baddihalli",
        latitude: 13.320469,
        longitude: 77.136683
    },
    {
        name: "Maidala",
        latitude: 13.309191,
        longitude: 77.161319
    },
    {
        name: "Mallasandra",
        latitude: 13.336344,
        longitude: 77.021015
    },
    {
        name: "Pandithanahalli",
        latitude: 13.284971,
        longitude: 77.185381
    },
    {
        name: "Heggere",
        latitude: 13.341183,
        longitude: 77.049323
    }
];

var crossingLocations = crossings.map(function (crossing) {
    return [crossing.latitude, crossing.longitude];
});

// Permanent crossing markers indexed alongside crossings[]
var crossingMarkers = [];
var latestCrossingStatuses = {};

function escapePopupHtml(text) {
    if (text === null || text === undefined) return "";
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function buildCrossingPopupHtml(crossing, index) {
    var html =
        "<b>" + escapePopupHtml(crossing.name) + "</b><br>" +
        "Latitude: " + crossing.latitude + "<br>" +
        "Longitude: " + crossing.longitude;

    if (isSimulated(index)) return html + "<br><b>Simulation: CLOSED</b>";
    var statusInfo = latestCrossingStatuses[index];
    if (statusInfo && statusInfo.status) {
        var st = String(statusInfo.status).toUpperCase();
        var color = st === "CLOSED" ? "#b91c1c" : (st === "OPEN" ? "#15803d" : "#92400e");
        html += "<br>Gate Status: <b style='color:" + color + ";'>" + escapePopupHtml(st) + "</b>";
        if (st === "CLOSED" && statusInfo.train && statusInfo.train.arrival_time) {
            html += "<br>Train #" + escapePopupHtml(statusInfo.train.train_number || "") +
                " Arrival: " + escapePopupHtml(String(statusInfo.train.arrival_time).slice(0, 5));
        }
    }
    return html;
}

function updateGateStatuses(statusByName) {
    if (!statusByName || typeof statusByName !== "object") return;
    var changed = false;
    Object.keys(statusByName).forEach(function (nameKey) {
        var idx = resolveCrossingIndex(nameKey);
        if (idx !== -1) {
            const wasClosed = latestCrossingStatuses[idx]?.status === "CLOSED";
            changed ||= !isSimulated(idx) && wasClosed !== (statusByName[nameKey]?.status === "CLOSED");
            latestCrossingStatuses[idx] = statusByName[nameKey];
        }
    });
    crossings.forEach(function (crossing, idx) {
        if (crossingMarkers[idx]) {
            crossingMarkers[idx].setPopupContent(buildCrossingPopupHtml(crossing, idx));
        }
    });
    if (changed && requestedCrossing !== null && requestedCrossing === document.getElementById("destination").value) {
        ++routeVersion;
        clearDisplayedRoutes();
        if(isFindingRoute) reroutePending=true;
        else findRoute();
    }
}

// Variable to store the user's location marker
var userMarker;

// Map frontend spelling variants, LC codes, or numeric indices to crossings[]
function resolveCrossingIndex(identifier) {
    if (identifier === null || identifier === undefined || identifier === "") {
        return -1;
    }

    var strVal = String(identifier).trim();
    var numVal = Number(strVal);
    if (strVal !== "" && !isNaN(numVal) && numVal >= 0 && numVal < crossings.length) {
        return Math.floor(numVal);
    }

    var normalized = strVal.toLowerCase();
    var aliases = {
        "baddihalli": 0,
        "lc 38": 0,
        "lc_38": 0,
        "maidala": 1,
        "mydala": 1,
        "lc 35": 1,
        "lc_35": 1,
        "mallasandra": 2,
        "lc 46": 2,
        "lc_46": 2,
        "pandithanahalli": 3,
        "lc 33": 3,
        "lc_33": 3,
        "heggere": 4,
        "heggare": 4,
        "lc 44": 4,
        "lc_44": 4
    };

    if (Object.prototype.hasOwnProperty.call(aliases, normalized)) {
        return aliases[normalized];
    }

    for (var i = 0; i < crossings.length; i++) {
        if (crossings[i].name.toLowerCase() === normalized) {
            return i;
        }
    }
    return -1;
}

function setMapStatus(message, statusType) {
    var statusEl = document.getElementById("mapStatus");
    if (!statusEl) return;

    statusEl.textContent = message || "";
    statusEl.className = "lc-map-status";
    if (statusType) {
        statusEl.classList.add("is-" + statusType);
    }
}

function isMapContainerVisible(el) {
    return !!(el && el.clientWidth > 0 && el.clientHeight > 0);
}

function initLCMap(options) {
    var mapEl = document.getElementById("map");
    if (!mapEl) {
        return null;
    }

    if (map) {
        map.invalidateSize();
        return map;
    }

    map = L.map("map").setView([13.32, 77.12], 13);

    // Load OpenStreetMap
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors"
    }).addTo(map);

    // Add permanent markers
    crossingMarkers = [];
    crossings.forEach(function (crossing, idx) {
        var marker = L.marker([
            crossing.latitude,
            crossing.longitude
        ]).addTo(map);

        marker.bindPopup(buildCrossingPopupHtml(crossing, idx));

        crossingMarkers.push(marker);
    });

    // Display all five locations within the map if visible
    if (isMapContainerVisible(mapEl)) {
        map.fitBounds(crossingLocations, {
            padding: [30, 30]
        });
    } else {
        needsInitialBounds = true;
    }

    // Keep Leaflet sized properly across hidden toggles and viewport resizes
    if (typeof ResizeObserver !== "undefined") {
        var resizeObserver = new ResizeObserver(function () {
            if (!map || !isMapContainerVisible(mapEl)) return;
            map.invalidateSize();
            if (pendingCrossingFocus !== null) {
                var target = pendingCrossingFocus;
                pendingCrossingFocus = null;
                needsInitialBounds = false;
                focusCrossing(target);
            } else if (needsInitialBounds) {
                needsInitialBounds = false;
                map.fitBounds(crossingLocations, {
                    padding: [30, 30]
                });
            }
        });
        resizeObserver.observe(mapEl);
    }

    window.addEventListener("resize", function () {
        if (map && isMapContainerVisible(mapEl)) {
            map.invalidateSize();
        }
    });

    // Respect optional URL query param (?crossing=... or ?id=...)
    var params = new URLSearchParams(window.location.search);
    var requestedCrossing = (options && options.crossing) || params.get("crossing") || params.get("id");
    if (requestedCrossing !== null && requestedCrossing !== "") {
        var idx = resolveCrossingIndex(requestedCrossing);
        if (idx !== -1) {
            var destSelect = document.getElementById("destination");
            if (destSelect) {
                if (destSelect.value !== String(idx)) {
                destSelect.value = String(idx);
                destSelect.dispatchEvent(new Event("change"));
            }
            }
            if (isMapContainerVisible(mapEl)) {
                focusCrossing(idx);
            } else {
                pendingCrossingFocus = idx;
            }
        }
    }

    return map;
}

function focusCrossing(identifier, options) {
    if (!map) {
        initLCMap();
    }
    var idx = resolveCrossingIndex(identifier);
    if (idx === -1 || !map) return false;
    if (isSimulated(idx) && requestedCrossing === String(idx)) return true;

    var destSelect = document.getElementById("destination");
    if (destSelect) {
        if (destSelect.value !== String(idx)) {
                destSelect.value = String(idx);
                destSelect.dispatchEvent(new Event("change"));
            }
    }

    var mapEl = document.getElementById("map");
    if (!isMapContainerVisible(mapEl)) {
        pendingCrossingFocus = idx;
        return true;
    }

    needsInitialBounds = false;
    map.invalidateSize();

    var crossing = crossings[idx];
    var zoomLevel = (options && options.zoom) || 15;
    map.setView([crossing.latitude, crossing.longitude], zoomLevel);

    if (crossingMarkers[idx] && (!options || options.openPopup !== false)) {
        crossingMarkers[idx].openPopup();
    }

    setMapStatus("Focused on " + crossing.name + " crossing. Click My Current Location and Find Route for directions.", "info");
    return true;
}

function resetMapView() {
    if (!map) return;
    var mapEl = document.getElementById("map");
    if (!isMapContainerVisible(mapEl)) {
        needsInitialBounds = true;
        return;
    }
    needsInitialBounds = false;
    map.invalidateSize();
    map.fitBounds(crossingLocations, {
        padding: [30, 30]
    });
    setMapStatus("Showing all 5 Tumakuru railway crossings.", "info");
}

// Function to get the user's current location
async function getMyLocation() {
    if (!map) initLCMap();
    const button = document.getElementById("locationBtn");
    if (button) button.disabled = true;
    routeMessage("Detecting your current location...", "loading");
    try {
        if (!navigator.geolocation) throw Error("Geolocation is unavailable in this browser.");
        const position = await new Promise((resolve,reject) =>
            navigator.geolocation.getCurrentPosition(resolve,reject,{enableHighAccuracy:true,maximumAge:0,timeout:15000})
        );
        const {latitude,longitude} = position.coords;
        userLocation = [latitude,longitude];
        if (userMarker) userMarker.remove();
        userMarker = L.marker(userLocation).addTo(map)
            .bindPopup("<b>Your Current Location</b><br>Latitude: "+latitude.toFixed(6)+"<br>Longitude: "+longitude.toFixed(6));
        map.invalidateSize();
        map.setView(userLocation,15);
        routeMessage("Current location set. Choose a railway crossing to find a route.", "success");
        return userLocation;
    } catch (error) {
        const reason = error.code === 1 ? "Allow location access in your browser and try again." :
            "Your current location is unavailable. Check location services and try again.";
        routeMessage(reason, "error");
        return null;
    } finally {
        if (button) button.disabled = false;
    }
}

async function findFarSideFromLocation(crossingName) {
    const select = document.getElementById("destination");
    const index = resolveCrossingIndex(crossingName);
    if (index < 0) return;
    if (select.value !== String(index)) {
        select.value = String(index);
        select.dispatchEvent(new Event("change"));
    }
    const version = ++routeVersion;
    requestedCrossing = null;
    reroutePending = false;
    farSideRequested = true;
    clearDisplayedRoutes();
    const origin = await getMyLocation();
    if (!origin || version !== routeVersion) return;
    requestedCrossing = select.value;
    if (isFindingRoute) reroutePending = true;
    else await findRoute();
}

async function findRoute() {
    if (isFindingRoute) {
        return;
    }
    if (!map) {
        initLCMap();
    }

    // Check user's location
    if (!userLocation && !isSimulated(document.getElementById("destination").value)) {
        setMapStatus("Please click My Current Location first.", "error");
        alert("Please click My Current Location first.");
        return;
    }

    // Get selected crossing
    var selectedIndex = document.getElementById("destination").value;

    if (selectedIndex === "") {
        setMapStatus("Please select a railway crossing.", "error");
        alert("Please select a railway crossing.");
        return;
    }

    var destination = crossings[selectedIndex];
    if (!destination) {
        setMapStatus("Please select a valid railway crossing.", "error");
        alert("Please select a railway crossing.");
        return;
    }

    requestedCrossing = selectedIndex;
    const version = ++routeVersion;
    const simulation = isSimulated(selectedIndex);
    const closed = crossings.filter((gate,i)=>latestCrossingStatuses[i]?.status==="CLOSED" || isSimulated(i));
    const divert = farSideRequested || closed.includes(destination);
    if (divert && !closed.includes(destination)) closed.push(destination);
    clearDisplayedRoutes();
    var findBtn = document.getElementById("findRouteBtn");
    isFindingRoute = true;
    if (findBtn) {
        findBtn.disabled = true;
        findBtn.textContent = "Finding Route...";
    }
    setMapStatus((simulation ? "Simulation: finding a diversion to " : "Finding alternative driving routes to ") + destination.name + "...", "loading");

    try {
        let routes;
        if(divert){
            const {closedGateRoutes,simulationApproach}=await import("./closed-routes.mjs?v=20261208-routes3");
            const start = userLocation || await simulationApproach(destination.name);
            routes=await closedGateRoutes(start,destination.name,closed);
        } else {
            // OSRM uses longitude,latitude format
            var start = userLocation[1] + "," + userLocation[0];
            var end = destination.longitude + "," + destination.latitude;
        
            // Request alternative routes
            var url = "https://router.project-osrm.org/route/v1/driving/"
                + start + ";" + end
                + "?overview=full&geometries=geojson&alternatives=true";
            const response=await fetch(url,{signal:AbortSignal.timeout(15000)});
            if(!response.ok) throw Error("Regional road routing is unavailable.");
            routes=(await response.json()).routes || [];
        }
        if(version!==routeVersion || selectedIndex!==document.getElementById("destination").value) return;
        if(!routes.length){
            routeMessage(simulation ? "Simulation: no mapped diversion reaches the opposite side of "+destination.name+"." : divert ? "No mapped diversion to the other side of "+destination.name+" was found." : "No road route found.", "error");
            return;
        }
        if (divert) routes.forEach(route=>{route.farSide=true;});
        availableRoutes=routes;

        var colors = ["#16a34a", "#2563eb", "#dc2626"];

        // Display every returned route
        routes.forEach(function (route, index) {
            var routeLayer = L.geoJSON(route.geometry, {
                style: {
                    color: colors[index % colors.length],
                    weight: 5,
                    opacity: 0.7
                }
            }).addTo(map);

            routeLayers.push(routeLayer);

            // Create route information card
            var distance = (route.distance / 1000).toFixed(2);

            var routeCard = document.createElement("div");

            routeCard.className = "route-option";

            routeCard.innerHTML =
                "<b style='color:" + colors[index % colors.length] + "'>" + (divert ? (index === 0 ? "Shortest diversion " : "Alternative diversion ") : "Route ") + (index + 1) + "</b><br>" +
                "Distance: " + distance + " km<br>" +
                "<button type='button'>Select this route</button>";

            // Select route when button is clicked
            routeCard.querySelector("button").onclick = function (event) {
                event.stopPropagation();
                selectRoute(index);
            };

            // Also allow clicking the card container to select route
            routeCard.onclick = function () {
                selectRoute(index);
            };

            document.getElementById("routeOptions").appendChild(routeCard);

            // Click route line to select it
            routeLayer.on("click", function () {
                selectRoute(index);
            });
        });

        // Select first route initially
        selectRoute(0);

        // Zoom to show all routes
        map.invalidateSize();
        var allRouteBounds = L.featureGroup(routeLayers).getBounds();

        map.fitBounds(allRouteBounds, {
            padding: [30, 30]
        });

        setMapStatus(
            simulation ? "Simulation: "+destination.name+" is CLOSED. Found "+routes.length+" route(s) to the other side. Select a route to highlight it." : divert ? "Found "+routes.length+" route(s) from your current location to the opposite approach, avoiding "+destination.name+" gate." : "Found "+routes.length+" route(s) to "+destination.name+".",
            "success"
        );
    } catch (error) {
        if(version===routeVersion && selectedIndex===document.getElementById("destination").value){
            routeMessage(simulation ? "Simulation: "+error.message : divert ? "No confirmed diversion to the other side. "+error.message : error.message, "error");
        }
    } finally {
        isFindingRoute = false;
        if (findBtn) {
            findBtn.disabled = false;
            findBtn.textContent = "Find Route";
        }
        if(reroutePending){
            reroutePending=false;
            if(requestedCrossing===document.getElementById("destination").value) findRoute();
        }
    }
}

// Function to select a particular route
function selectRoute(index) {
    if (!availableRoutes[index]) return;

    selectedRouteIndex = index;
    if (farSideMarker) farSideMarker.remove();
    farSideMarker = null;
    const route = availableRoutes[index];
    if (route.farSide) {
        const [lon,lat] = route.geometry.coordinates.at(-1);
        farSideMarker = L.circleMarker([lat,lon],{radius:7,color:"#166534",fillOpacity:1})
            .addTo(map).bindTooltip("Other side of the gate",{permanent:true,direction:"top"});
    }

    // Highlight the selected route
    routeLayers.forEach(function (layer, i) {
        layer.setStyle({
            color: ["#16a34a", "#2563eb", "#dc2626"][i % 3],
            weight: i === index ? 7 : 4,
            opacity: i === index ? 1 : 0.8,
            dashArray: i === index ? null : "8 6"
        });
    });

    if (routeLayers[index]) {
        routeLayers[index].bringToFront();
    }

    // Get selected route distance
    var distance = (
        availableRoutes[index].distance / 1000
    ).toFixed(2);

    // Display selected route
    document.getElementById("distance").innerText =
        "Selected Route " + (index + 1) +
        " - Distance: " + distance + " km";

    // Highlight selected route card
    var cards = document.querySelectorAll(".route-option");

    cards.forEach(function (card, i) {
        card.classList.toggle("selected", i === index);
    });
}

document.getElementById("destination")?.addEventListener("change",()=>{
    renderSimulation();
    resumeRealRoute=false;
    farSideRequested=false;
    requestedCrossing=null;
    reroutePending=false;
    ++routeVersion;
    clearDisplayedRoutes();
});

function loadGateSimulations() {
    crossings.forEach((gate,i)=>{
        try {
            if (localStorage.getItem(closureKey+gate.name)==="1") simulatedGates.add(String(i));
            else simulatedGates.delete(String(i));
        } catch { /* Use the current in-memory state. */ }
    });
    renderSimulation();
}
document.addEventListener("DOMContentLoaded",loadGateSimulations);
window.addEventListener("storage",event=>{
    if (event.key!==null && !event.key.startsWith(closureKey)) return;
    loadGateSimulations();
    if (requestedCrossing!==null) {
        ++routeVersion;
        clearDisplayedRoutes();
        if(isFindingRoute) reroutePending=true;
        else if(userLocation || isSimulated(requestedCrossing)) findRoute();
        else requestedCrossing=null;
    }
});

// Public bridge for integrated frontend pages
window.LCMap = {
    init: initLCMap,
    getMap: function () { return map; },
    getCrossings: function () { return crossings; },
    getMarkers: function () { return crossingMarkers; },
    getUserLocation: function () { return userLocation; },
    getAvailableRoutes: function () { return availableRoutes; },
    getSelectedRouteIndex: function () { return selectedRouteIndex; },
    resolveCrossingIndex: resolveCrossingIndex,
    focusCrossing: focusCrossing,
    resetMapView: resetMapView,
    invalidateSize: function () {
        if (map) {
            map.invalidateSize();
        }
    },
    findFarSideFromLocation: findFarSideFromLocation,
    getMyLocation: getMyLocation,
    findRoute: findRoute,
    selectRoute: selectRoute,
    updateGateStatuses: updateGateStatuses
};

// Auto-initialize when #map is already present in DOM (standalone & integrated pages)
if (document.getElementById("map")) {
    initLCMap();
} else {
    document.addEventListener("DOMContentLoaded", function () {
        if (document.getElementById("map") && !map) {
            initLCMap();
        }
    });
}
