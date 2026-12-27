// Cookieless visit count (same edge function as jobbaltes.com, own site label) + the video plays in the page after a click.
(function () {
  var HIT = "https://extnjnmadbzwehddprvl.supabase.co/functions/v1/hit", q = new URLSearchParams(location.search);
  function hit(kind, label) {
    try {
      if (q.get("internal") === "1") localStorage.setItem("jb_internal", "1"); // Job's own devices, once; ?internal=0 undoes it
      if (q.get("internal") === "0") localStorage.removeItem("jb_internal");
      if (localStorage.getItem("jb_internal") === "1" || window.self !== window.top || !/digitalnomadpodcast/.test(location.hostname)) return;
      var a = { referrer: document.referrer, ref: q.get("ref") };
      ["source", "medium", "campaign"].forEach(function (k) { a["utm_" + k] = q.get("utm_" + k); });
      navigator.sendBeacon(HIT, new Blob([JSON.stringify({ k: kind, p: location.pathname.replace(/(.)\/$/, "$1"), l: label, a: a })], { type: "text/plain" }));
    } catch (e) { /* counting never breaks the page */ }
  }
  hit("view");
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a"), box = document.querySelector(".player");
    if (!a) return;
    if (a.dataset.c) hit("cta", a.dataset.c);
    if (!box || ev.metaKey || ev.ctrlKey || ev.shiftKey || !(a.dataset.t || box.contains(a))) return;
    ev.preventDefault();
    document.querySelectorAll(".lessons .on").forEach(function (l) { l.classList.remove("on"); });
    if (a.dataset.t) a.closest("li").classList.add("on"); // which lesson you are hearing
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + box.dataset.v + "?autoplay=1&rel=0&start=" + (a.dataset.t || 0);
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true; f.title = document.querySelector("h1").textContent;
    f.referrerPolicy = "strict-origin-when-cross-origin";
    box.replaceChildren(f);
    box.scrollIntoView({ block: "center" });
  });
})();

// All episodes: 5 on a page, with search and tabs. Everything is in the HTML, so Google and visitors without JavaScript get the full list.
(function () {
  var list = document.querySelector(".rows"); if (!list) return;
  var SIZE = 5, rows = [].slice.call(list.children), tabs = [].slice.call(document.querySelectorAll(".tabs button")), find = document.querySelector(".find input"),
    count = document.querySelector(".count"), none = document.querySelector(".none"), nav = document.querySelector(".pages"), jump = document.querySelector(".jump"), s;
  var plain = function (t) { return t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); };
  var text = rows.map(function (r) { return plain(r.textContent); });
  function read() { var q = new URLSearchParams(location.search); s = { page: parseInt(q.get("page"), 10) || 1, kind: q.get("show") || "all", q: q.get("q") || "" }; if (!tabs.some(function (t) { return t.dataset.kind === s.kind; })) s.kind = "all"; }
  function link(p) { // keeps utm_ and ref in the address
    var q = new URLSearchParams(location.search);
    [["page", p > 1 && p], ["show", s.kind !== "all" && s.kind], ["q", s.q]].forEach(function (x) { if (x[1]) q.set(x[0], x[1]); else q.delete(x[0]); });
    q = q.toString(); return location.pathname + (q ? "?" + q : "");
  }
  function step(label, p, name, cls) {
    var a = document.createElement(p ? "a" : "span"); a.textContent = label; a.className = cls || "";
    if (p) { a.href = link(p); a.dataset.page = p; a.setAttribute("aria-label", name); } else a.setAttribute("aria-hidden", "true");
    nav.appendChild(a); return a;
  }
  function draw() {
    var want = plain(s.q).split(/\s+/).filter(Boolean);
    var hit = rows.filter(function (r, i) { return (s.kind === "all" || r.dataset.kind === s.kind) && want.every(function (w) { return text[i].indexOf(w) > -1; }); });
    var last = Math.max(1, Math.ceil(hit.length / SIZE)); s.page = Math.min(Math.max(1, s.page), last);
    var from = (s.page - 1) * SIZE, show = hit.slice(from, from + SIZE);
    rows.forEach(function (r) { r.hidden = show.indexOf(r) < 0; });
    tabs.forEach(function (t) { t.setAttribute("aria-pressed", t.dataset.kind === s.kind); });
    if (find.value !== s.q && document.activeElement !== find) find.value = s.q;
    count.textContent = !hit.length ? "" : hit.length <= SIZE ? hit.length + (hit.length === 1 ? " episode" : " episodes") : "Episodes " + (from + 1) + " to " + (from + show.length) + " of " + hit.length;
    none.hidden = !!hit.length; nav.hidden = last < 2; nav.textContent = "";
    step("Previous", s.page > 1 && s.page - 1, "Previous page", "step");
    for (var p = 1; p <= last; p++) {
      if (p === s.page) { var c = step(p, 0, "", "num"); c.removeAttribute("aria-hidden"); c.setAttribute("aria-current", "page"); }
      else step(p, p, "Page " + p, "num");
    }
    var at = step("Page " + s.page + " of " + last, 0, "", "at-page"); at.removeAttribute("aria-hidden");
    step("Next", s.page < last && s.page + 1, "Next page", "step");
    jump.hidden = last < 2; jump.children[0].disabled = s.page === 1; jump.children[1].disabled = s.page === last;
    list.classList.add("ready");
  }
  nav.addEventListener("click", function (ev) {
    var a = ev.target.closest("a"); if (!a || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
    ev.preventDefault(); s.page = +a.dataset.page; history.pushState(null, "", link(s.page)); draw();
    var first = list.querySelector("li:not([hidden]) a"); first.focus({ preventScroll: true });
    document.querySelector(".tools").scrollIntoView({ block: "start", behavior: "instant" });
  });
  jump.addEventListener("click", function (ev) { // stays in place: skip, skip, skip
    if (!ev.target.dataset.by) return;
    s.page += +ev.target.dataset.by; history.pushState(null, "", link(s.page)); draw();
  });
  tabs.forEach(function (t) { t.addEventListener("click", function () { s.kind = t.dataset.kind; s.page = 1; history.replaceState(null, "", link(1)); draw(); }); });
  find.addEventListener("input", function () { s.q = find.value.trim(); s.page = 1; history.replaceState(null, "", link(1)); draw(); });
  none.querySelector("button").addEventListener("click", function () { s = { page: 1, kind: "all", q: "" }; find.value = ""; history.replaceState(null, "", link(1)); draw(); find.focus(); });
  addEventListener("popstate", function () { read(); find.value = s.q; draw(); });
  read(); draw();
})();
