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
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + box.dataset.v + "?autoplay=1&rel=0&start=" + (a.dataset.t || 0);
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true; f.title = document.querySelector("h1").textContent;
    f.referrerPolicy = "strict-origin-when-cross-origin";
    box.replaceChildren(f);
    box.scrollIntoView({ block: "center" });
  });
})();
