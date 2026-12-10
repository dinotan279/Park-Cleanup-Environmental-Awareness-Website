(function () {
  var el = document.getElementById("map");
  if (!el || typeof L === "undefined") return;

  var center = el.dataset.center.split(",").map(Number);
  var b = el.dataset.bounds.split(",").map(Number); // south, west, north, east
  var bounds = L.latLngBounds([b[0], b[1]], [b[2], b[3]]);
  var STATUS_LABEL = { unsolved: "Unsolved", pending: "Pending", solved: "Solved" };

  var map = L.map(el, {
    center: center, zoom: 16, minZoom: 12, maxZoom: 19,
    maxBounds: bounds.pad(0.05), maxBoundsViscosity: 1,
  });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  L.rectangle(bounds, { color: "#2f3e2a", weight: 1, dashArray: "6 6", fill: false, interactive: false }).addTo(map);

  var cluster = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 45 });
  map.addLayer(cluster);

  var issues = [];
  var activeStatuses = { unsolved: true, pending: true, solved: true };
  var activeCategory = "";

  function icon(status) {
    return L.divIcon({
      className: "pin pin-" + status,
      html: '<svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><use href="#pin-' + status + '"/></svg>',
      iconSize: [34, 34], iconAnchor: [17, 17], popupAnchor: [0, -16],
    });
  }

  function node(tag, className, text) {
    var n = document.createElement(tag);
    if (className) n.className = className;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function photo(src, label) {
    var fig = node("figure", "popup-photo");
    var img = node("img");
    img.src = src; img.alt = label + " photo"; img.loading = "lazy";
    fig.appendChild(img);
    fig.appendChild(node("figcaption", "", label));
    return fig;
  }

  function popupFor(issue) {
    var root = node("div", "popup");
    var head = node("div", "popup-head");
    head.appendChild(node("strong", "", issue.categoryLabel));
    var badge = node("span", "badge-status badge-" + issue.status);
    badge.textContent = STATUS_LABEL[issue.status];
    head.appendChild(badge);
    root.appendChild(head);

    var pics = node("div", "popup-photos" + (issue.after ? " two" : ""));
    pics.appendChild(photo(issue.before, issue.after ? "Before" : "Photo"));
    if (issue.after) pics.appendChild(photo(issue.after, "After"));
    root.appendChild(pics);

    root.appendChild(node("p", "popup-text", issue.description));
    root.appendChild(node("p", "popup-meta", "Reported " + issue.date));

    var actions = node("div", "popup-actions");
    var flagBtn = node("button", "btn btn-outline-secondary btn-sm", "Report this");
    flagBtn.type = "button";
    actions.appendChild(flagBtn);
    if (issue.manage) {
      var manage = node("a", "btn btn-outline-success btn-sm", "Manage");
      manage.href = issue.manage;
      actions.appendChild(manage);
    }
    root.appendChild(actions);

    var flagForm = node("form", "popup-flag");
    flagForm.hidden = true;
    var select = node("select", "form-select form-select-sm");
    select.setAttribute("aria-label", "Reason for reporting");
    [["", "Reason..."], ["image", "Inappropriate image"], ["spam", "Spam"],
     ["location", "Wrong location"], ["other", "Other"]].forEach(function (o) {
      var opt = node("option", "", o[1]); opt.value = o[0]; select.appendChild(opt);
    });
    var send = node("button", "btn btn-clay btn-sm", "Send");
    send.type = "submit";
    var note = node("p", "popup-note"); note.setAttribute("role", "status");
    flagForm.appendChild(select); flagForm.appendChild(send); flagForm.appendChild(note);
    root.appendChild(flagForm);

    flagBtn.addEventListener("click", function () {
      flagForm.hidden = !flagForm.hidden;
      if (!flagForm.hidden) select.focus();
    });
    flagForm.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!select.value) { note.textContent = "Choose a reason first."; return; }
      var data = new FormData();
      data.append("csrf_token", el.dataset.csrf);
      data.append("reason", select.value);
      send.disabled = true;
      fetch(el.dataset.flagUrl + issue.id + "/flag", { method: "POST", body: data })
        .then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
        .then(function (res) {
          note.textContent = "Thank you. The team will check this.";
          flagBtn.disabled = true; select.disabled = true;
          if (res.hidden) { setTimeout(load, 1200); }
        })
        .catch(function () { note.textContent = "Could not send. Please try again."; send.disabled = false; });
    });
    return root;
  }

  function render() {
    cluster.clearLayers();
    var shown = 0;
    issues.forEach(function (issue) {
      if (!activeStatuses[issue.status]) return;
      if (activeCategory && issue.category !== activeCategory) return;
      var m = L.marker([issue.lat, issue.lng], {
        icon: icon(issue.status),
        title: issue.categoryLabel + ", " + STATUS_LABEL[issue.status],
        alt: issue.categoryLabel + ", " + STATUS_LABEL[issue.status],
      });
      m.bindPopup(function () { return popupFor(issue); }, { maxWidth: 300, minWidth: 220 });
      cluster.addLayer(m);
      shown++;
    });
    document.getElementById("map-empty").hidden = shown > 0 || issues.length === 0;
  }

  function load() {
    fetch(el.dataset.issuesUrl)
      .then(function (r) { return r.json(); })
      .then(function (data) { issues = data; render(); });
  }
  load();

  document.querySelectorAll(".chip").forEach(function (chip) {
    chip.addEventListener("click", function () {
      var on = chip.getAttribute("aria-pressed") !== "true";
      chip.setAttribute("aria-pressed", String(on));
      activeStatuses[chip.dataset.status] = on;
      render();
    });
  });
  document.getElementById("filter-category").addEventListener("change", function (e) {
    activeCategory = e.target.value; render();
  });

  // Reporting: place a draggable draft pin by tapping the map or using the device location.
  var latInput = document.getElementById("lat");
  var lngInput = document.getElementById("lng");
  var status = document.getElementById("location-status");
  var draft = null;

  function place(latlng, source) {
    if (!bounds.contains(latlng)) {
      status.textContent = "That spot is outside the map area (Cyberjaya and Putrajaya).";
      return;
    }
    latInput.value = latlng.lat.toFixed(6);
    lngInput.value = latlng.lng.toFixed(6);
    if (!draft) {
      draft = L.marker(latlng, { draggable: true, keyboard: true, title: "Your report. Drag to adjust." }).addTo(map);
      draft.on("dragend", function () { place(draft.getLatLng(), "moved"); });
    } else {
      draft.setLatLng(latlng);
    }
    status.textContent = "Pin placed" + (source === "gps" ? " at your location" : "") +
      ". Drag it to adjust.";
  }

  map.on("click", function (e) { place(e.latlng, "tap"); });

  function useLocation() {
    if (!navigator.geolocation) {
      status.textContent = "Your browser cannot share its location. Tap the map instead.";
      return;
    }
    status.textContent = "Finding your location...";
    navigator.geolocation.getCurrentPosition(function (pos) {
      var ll = L.latLng(pos.coords.latitude, pos.coords.longitude);
      place(ll, "gps");
      if (bounds.contains(ll)) map.setView(ll, 18);
    }, function () {
      status.textContent = "Location is blocked. Tap the map to place the pin.";
    }, { enableHighAccuracy: true, timeout: 10000 });
  }
  document.getElementById("use-location").addEventListener("click", useLocation);
  document.getElementById("photo").addEventListener("change", function () {
    if (!latInput.value) useLocation();
  });

  document.getElementById("report-form").addEventListener("submit", function (e) {
    if (!latInput.value) {
      e.preventDefault();
      status.textContent = "Place the pin on the map first.";
      document.getElementById("use-location").focus();
    }
  });
})();
