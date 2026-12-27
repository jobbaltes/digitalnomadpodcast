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

  // Newsletter: the form above the footer, and once the same form as a small card (never covers the page, so Google is fine with it).
  var NEWS = "https://extnjnmadbzwehddprvl.supabase.co/functions/v1/optin", form = document.querySelector(".news form");
  function remember(v) { try { localStorage.setItem("dnp_news", v); } catch (e) { /* private mode */ } }
  function resting() { try { var v = localStorage.getItem("dnp_news"); return v === "in" || Date.now() - (+v || 0) < 30 * 864e5; } catch (e) { return true; } }
  function wire(f, where, done) {
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var input = f.elements.email, msg = f.querySelector(".msg"), btn = f.querySelector("button"), email = input.value.trim().toLowerCase();
      if (f.elements.website.value) return; // a bot filled the hidden field
      input.setCustomValidity(""); input.removeAttribute("aria-invalid"); msg.className = "msg";
      if (!/^[a-z0-9._+\-]{1,64}@[a-z0-9.\-]{1,190}\.[a-z]{2,24}$/.test(email)) { msg.textContent = "Check your email address, something is missing."; msg.className = "msg bad"; input.setAttribute("aria-invalid", "true"); input.focus(); return; }
      btn.disabled = true; msg.textContent = "One moment...";
      fetch(NEWS, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: email, funnel: "newsletter", source: "utm:dnp-site/" + (location.pathname.split("/").pop() || "home") + " from:" + where }) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); hit("optin", "newsletter " + where); remember("in"); f.classList.add("done"); msg.textContent = "You're in. The next email comes to " + email + "."; if (done) done(); })
        .catch(function () { btn.disabled = false; msg.textContent = "That didn't work. Try again in a minute."; msg.className = "msg bad"; });
    });
  }
  if (form) {
    wire(form, "page");
    var card, seen = false, band = document.querySelector(".news");
    if ("IntersectionObserver" in window) new IntersectionObserver(function (x) { seen = x[0].isIntersecting; if (card) card.classList.toggle("away", seen); }).observe(band);
    var close = function () { if (card) { card.remove(); card = null; } };
    var open = function () {
      if (card || seen || resting() || document.querySelector(".player iframe") || (document.activeElement && document.activeElement.matches("input"))) return;
      card = document.createElement("aside"); card.className = "card-news"; card.setAttribute("aria-labelledby", "card-h");
      card.innerHTML = '<button type="button" class="x" aria-label="Close"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><path d="M4 4l12 12M16 4L4 16" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg></button>' + band.querySelector(".wrap").innerHTML.replace(/news-(h|e|m)/g, "card-$1");
      document.body.appendChild(card); remember(Date.now()); hit("cta", "Newsletter card shown");
      card.querySelector(".x").addEventListener("click", close);
      wire(card.querySelector("form"), "card", function () { setTimeout(close, 6000); });
    };
    document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") close(); });
    var late = false; setTimeout(function () { late = true; }, 12000); // reading first, then the question
    addEventListener("scroll", function () { if (late && !card && scrollY > (document.documentElement.scrollHeight - innerHeight) * 0.4) open(); }, { passive: true });
  }
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a"), box = document.querySelector(".player");
    if (!a) return;
    if (a.dataset.c) hit("cta", a.dataset.c);
    if (!box || ev.metaKey || ev.ctrlKey || ev.shiftKey || !(a.dataset.t || box.contains(a))) return;
    ev.preventDefault(); play(box, a);
  });
  function play(box, a) {
    document.querySelectorAll(".lessons .on").forEach(function (l) { l.classList.remove("on"); });
    if (a.closest && a.closest("li")) a.closest("li").classList.add("on"); // which lesson you are hearing
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + box.dataset.v + "?autoplay=1&rel=0&start=" + (a.dataset.t || 0);
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true; f.title = document.querySelector("h1").textContent;
    f.referrerPolicy = "strict-origin-when-cross-origin";
    box.replaceChildren(f);
    box.scrollIntoView({ block: "center" });
  }
  var from = q.get("t"), video = document.querySelector(".player"); // Google's key moments and the Bali page link to ?t=seconds
  if (video && /^\d{1,5}$/.test(from || "")) play(video, document.querySelector('.lessons a[data-t="' + from + '"]') || { dataset: { t: from } });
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
