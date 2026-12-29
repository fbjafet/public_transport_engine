/* Live dispatch feed.
 * All server-supplied text is written with textContent, never innerHTML, so
 * nothing in an event (driver notes, model output) can inject markup or script. */
(function () {
  "use strict";

  var feed = document.getElementById("live-feed");
  var statusEl = document.getElementById("sse-status");
  if (!feed || !statusEl || !window.EventSource) return;

  var MAX_ITEMS = 30;

  var STATUS_CLASSES = {
    "badge-normal": "inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-900 ring-1 ring-inset ring-emerald-300",
    "badge-delayed": "inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900 ring-1 ring-inset ring-amber-300",
    "badge-suspended": "inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-900 ring-1 ring-inset ring-red-300"
  };

  function setStatus(text, cls) {
    statusEl.textContent = text;
    statusEl.className = STATUS_CLASSES[cls] || STATUS_CLASSES["badge-normal"];
  }

  function prependEvent(title, body) {
    var empty = document.getElementById("feed-empty");
    if (empty) empty.remove();

    var li = document.createElement("li");
    li.className = "rounded-md border border-slate-200 bg-slate-50 p-3.5";
    var header = document.createElement("div");
    header.className = "flex flex-wrap items-center justify-between gap-2";
    var strong = document.createElement("strong");
    strong.className = "text-xs font-semibold uppercase tracking-wide text-slate-900";
    strong.textContent = title;
    header.appendChild(strong);
    li.appendChild(header);
    var p = document.createElement("p");
    p.className = "mt-1.5 text-sm text-slate-800";
    p.textContent = body;
    li.appendChild(p);

    feed.prepend(li);
    while (feed.children.length > MAX_ITEMS) feed.removeChild(feed.lastChild);
  }

  function parse(e) {
    try {
      var msg = JSON.parse(e.data);
      return msg && msg.data ? msg : null;
    } catch (err) {
      return null;
    }
  }

  var source = new EventSource(feed.getAttribute("data-stream-url"));

  source.addEventListener("connected", function () {
    setStatus("Live", "badge-normal");
  });

  source.addEventListener("disruption_created", function (e) {
    var msg = parse(e);
    if (!msg) return;
    prependEvent(
      "NEW DISRUPTION · " + msg.data.route_code + " (" + msg.timestamp + ")",
      msg.data.severity + " severity, route " + msg.data.route_status +
        ". Review the drafted alerts before publishing."
    );
  });

  source.addEventListener("alert_published", function (e) {
    var msg = parse(e);
    if (!msg) return;
    prependEvent(
      "PUBLISHED " + String(msg.data.channel).toUpperCase() + " · " +
        msg.data.route_code + " (" + msg.timestamp + ")",
      msg.data.message
    );
  });

  source.addEventListener("disruption_resolved", function (e) {
    var msg = parse(e);
    if (!msg) return;
    prependEvent(
      "RESOLVED · " + msg.data.route_code + " (" + msg.timestamp + ")",
      "Route status is now " + msg.data.route_status + "."
    );
  });

  // The server could not replay everything we missed: reload to get current state.
  source.addEventListener("resync", function () {
    window.location.reload();
  });

  source.onerror = function () {
    if (source.readyState === EventSource.CLOSED) {
      setStatus("Disconnected — reload the page", "badge-suspended");
    } else {
      setStatus("Reconnecting...", "badge-delayed");
    }
  };
})();
