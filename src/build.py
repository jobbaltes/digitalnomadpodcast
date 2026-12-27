"""episodes.json -> the whole site as static HTML in the repo root (Vercel serves it, no build step there).

  python3 src/build.py          write every page, sitemap, llms.txt; downloads missing thumbnails
  python3 src/build.py --check  the same, then test links, titles and structured data
Copy lives here, episode content in episodes.json (new ones are added by update.py)."""
import datetime, glob, html, io, json, os, re, sys, urllib.request
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://www.digitalnomadpodcast.com"  # www is the main address in Vercel (Domains); never redirect it here too: that loops
YT = "https://www.youtube.com/channel/UCGuTxZ7lqeH_eWMyeaqEBEw"
IG = "https://www.instagram.com/digital.nomad.podcast/"
EPS = json.load(open(os.path.join(ROOT, "src/episodes.json")))
e = lambda s: html.escape(str(s), quote=True)
mmss = lambda t: f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"
day = lambda d: datetime.date.fromisoformat(d).strftime("%-d %B %Y")
url = lambda ep: f"/episodes/{ep['slug']}"
name = lambda ep: ep["guest"] or "Job Baltes"
head = lambda ep: ep.get("h1") or ep["title"]  # place pages have a heading with the words people search for
month = lambda d: datetime.date.fromisoformat(d).strftime("%B %Y")
job = lambda path, campaign: f"https://jobbaltes.com{path}?utm_source=dnp-site&utm_campaign={campaign}"  # shows on the dashboard as dnp-site / <page>

TOPICS = {  # slug: (menu name, H1, intro)
    "clients": ("Getting clients", "How do you get clients?", "You don't need a big following for this. Most guests started with the people already in their phone."),
    "pricing": ("Pricing", "What should you charge?", "Almost every guest says the same thing: I asked too little for too long. This is what changed it."),
    "starting": ("Starting out", "How do you start a business?", "What the guests would do first, and what they'd skip if they could start again."),
    "working-from-anywhere": ("Working from anywhere", "How do you become a digital nomad?", "How people asked their boss, what they gave up, and what it's like once you're there."),
    "team-and-partners": ("Team and partners", "Who should you work with?", "Shares given away too early, friends who became employees, and the first hire."),
    "when-it-gets-hard": ("When it gets hard", "What do you do when it gets hard?", "Every guest had a moment where stopping made more sense. This is what they did."),
}
SEARCH = {  # the page title in Google: the words people type
    "clients": "How to get clients as a freelancer or digital nomad",
    "pricing": "How to price your services as a freelancer",
    "starting": "How to start a business as a digital nomad",
    "working-from-anywhere": "How to become a digital nomad: lessons from people who did",
    "team-and-partners": "Business partners and first hires: lessons from founders",
    "when-it-gets-hard": "What to do when your business gets hard",
}
REWORKED = "2026-12-27"  # the day all pages last changed (sitemap)
REGIONS = [("bali", "canggu"), ("lisbon", "madeira"), ("da-nang",), ("chiang-mai", "phuket", "koh-phangan", "bangkok"), ("lisbon", "valencia", "istanbul", "bansko"), ("bali", "canggu", "da-nang", "chiang-mai", "phuket", "koh-phangan", "bangkok")]
FREE = {  # one free thing per page, the closest to what someone just listened to
    "sales-call": ("/get/sales-call", "Want to be calmer on your sales calls?", "Yes, send me the Sales Call Framework"),
    "stack": ("/get/stack", "Want to see the 5 tools I run my business on?", "Yes, send me the free guide"),
    "book": ("/get/content-book", "Want people to know you before they talk to you?", "Yes, send me the free content book"),
}


FORMER = {"Fabio Vitto", "Michael Whittaker"}  # Job, 27 Dec 2026: their pages stay, with this said on top


def short(text, n=158):
    """As many whole sentences as Google shows."""
    out = ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(out) + len(s) + 1 > n: break
        out = f"{out} {s}".strip()
    return out or text[:n - 3].rsplit(" ", 1)[0].rstrip(",.:") + "..."


def near(ep):  # place pages point to places close by first
    mine = {i for i, r in enumerate(REGIONS) if any(w in ep["slug"] for w in r)}
    return lambda x: len(mine & {i for i, r in enumerate(REGIONS) if any(w in x["slug"] for w in r)})


def free_for(ep):
    n = Counter(t for l in ep["lessons"] for t in l["topics"])
    if n["clients"] + n["pricing"] >= 2: return "sales-call"
    return "stack" if ep["kind"] == "place" or n["working-from-anywhere"] >= 2 else "book"


def ld(*graph):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": list(graph)}, ensure_ascii=False).replace("</", "<\\/") + "</script>"


HOST = {"@type": "Person", "@id": "https://jobbaltes.com/#job", "name": "Job Baltes", "url": "https://jobbaltes.com/", "sameAs": ["https://www.linkedin.com/in/jobbaltes/", "https://www.youtube.com/@jobbaltes", "https://www.instagram.com/job.baltes/"]}
SERIES = {"@type": "PodcastSeries", "@id": SITE + "/#podcast", "name": "Digital Nomad Podcast", "alternateName": "Digital Nomad Podcast with Job Baltes", "webFeed": SITE + "/feed.xml", "url": SITE + "/", "image": SITE + "/img/icon-512.png", "inLanguage": "en",
          "description": "Conversations with people who run a business while they travel, hosted by Job Baltes.", "author": {"@id": "https://jobbaltes.com/#job"}, "sameAs": [YT, IG]}
crumbs = lambda *c: {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(c)]}


def signup():  # -> edge function optin -> CRM + beehiiv ("Job Baltes Writes"); site.js also shows it once as a small card
    return """<section class="news"><div class="wrap"><div><h2 id="news-h">Want to follow the journey?</h2>
<p>Every week I send one email about what I'm building, what worked and what flopped, so we grow together.</p></div>
<form novalidate><label for="news-e">Your email address</label><div class="field"><input id="news-e" name="email" type="email" autocomplete="email" inputmode="email" required maxlength="254" placeholder="you@example.com" aria-describedby="news-m"><button class="btn">Yes, send me the emails</button></div>
<input class="trap" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<p class="msg" id="news-m" role="status"></p><p class="small">One email a week. Stop with one click. <a href="https://jobbaltes.com/privacy">Privacy</a></p></form></div></section>"""


def page(path, title, desc, body, data="", og="/img/og.jpg", robots=""):
    assert len(desc) <= 175, (path, len(desc))
    nav = "".join(f'<a href="{h}"{" aria-current=page" if path == h else " aria-current=true" if path.startswith(h + "/") else ""}>{t}</a>' for h, t in (("/episodes", "Episodes"), ("/lessons", "Lessons"), ("/places", "Places"), ("/how-its-made", "How it's made")) if h != "/places" or PLACES)
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">{robots}
<link rel="canonical" href="{SITE}{path if path != '/' else '/'}">
<meta name="robots" content="max-image-preview:large">
<meta name="google-site-verification" content="38lSwlChXGAHgCOx04i5E1SGeZhOR4OsfmbBnmbLKNA">
<meta name="theme-color" content="#120d0a">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" href="/img/icon-192.png" sizes="192x192">
<link rel="apple-touch-icon" href="/img/icon-180.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="Digital Nomad Podcast" href="/feed.xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Digital Nomad Podcast">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}{og}">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
<script>document.documentElement.classList.add("js")</script>
<script src="/site.js" defer></script>
{data}
</head>
<body>
<a class="skip" href="#main">Skip to the content</a>
<header class="top"><div class="wrap">
<a class="brand" href="/"><img src="/img/logo.webp" width="56" height="56" alt=""><span>Digital Nomad Podcast</span></a>
<nav aria-label="Menu">{nav}</nav>
</div></header>
<main id="main">
{body}
{signup() if path not in ("/how-its-made", "/404") else ""}
</main>
<footer><div class="wrap">
<nav aria-label="Links"><a href="{YT}">YouTube</a><a href="{IG}">Instagram</a><a href="https://www.linkedin.com/in/jobbaltes/">LinkedIn</a><a href="{job('/', 'footer')}">jobbaltes.com</a><a href="https://jobbaltes.com/privacy">Privacy</a></nav>
<p>Made by Job Baltes. This site counts visits without cookies.</p>
</div></footer>
</body>
</html>
"""
    f = os.path.join(ROOT, "index.html" if path == "/" else path.strip("/") + ".html")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    open(f, "w").write(doc)
    if not robots: URLS.append(path)


def card(ep, h="h3"):
    who = f"<b>{e(ep['guest'])}</b>" if ep["guest"] else "<b>Job Baltes</b>"
    return f"""<a class="ep" href="{url(ep)}"><img src="/img/{ep['id']}.webp" width="640" height="360" loading="lazy" alt=""><div>
<{h}>{e(head(ep))}</{h}><p>{who} · {round(ep['seconds'] / 60)} min · {len(ep['lessons'])} lessons</p></div></a>"""


kind_of = lambda ep: "place" if ep["kind"] == "place" else "talk" if ep["guest"] else "solo"


def row(ep):
    return f"""<li data-kind="{kind_of(ep)}"><a class="row" href="{url(ep)}"><img src="/img/{ep['id']}.webp" width="640" height="360" loading="lazy" alt=""><div>
<h2>{e(head(ep))}</h2><p class="who"><b>{e(name(ep))}</b> · {day(ep['date'])} · {round(ep['seconds'] / 60)} min · {len(ep['lessons'])} lessons</p><p>{e(ep['intro'])}</p></div></a></li>"""


def engine(campaign):  # the bridge to Job's own offer: one link per page
    return f"""<section class="paper"><div class="wrap engine">
<img src="/img/doodle-present.webp" width="266" height="420" loading="lazy" alt="Doodle Job, the drawn version of Job">
<div><h2>Want to see how all of this is made?</h2>
<p>I record. The Content Engine, a system on my laptop, edits the videos, makes the shorts, plans the posts and keeps this website up to date. I set up the same system on other people's laptops.</p>
<p>Send me one raw video of yours. In a free 30-minute demo we watch it come back edited, and you keep it.</p>
<a class="btn" data-c="Free video edit" href="{job('/video-editing', campaign)}">Yes, I want to see my own video edited</a>
<a class="more" href="/how-its-made">First show me how it works</a></div>
</div></section>"""


def free(key, campaign):
    path, q, a = FREE[key]
    return f'<aside class="freebie"><p><strong>{q}</strong></p><a data-c="Free: {key}" href="{job(path, campaign)}">{a}</a></aside>'


def answer(a, href, attrs, at, label="", h="h3"):
    return f"""<li><{h}>{e(a['q'])}</{h}><p>{e(a['a'])}</p>
<a class="at" {attrs} href="{href}{at}"><span>{mmss(a['t'])}</span>{label or 'Hear it in the video'}</a></li>"""


def episode(ep, i):
    path, guest = url(ep), ep["guest"]
    watch = f"https://www.youtube.com/watch?v={ep['id']}"
    items = "".join(f"""<li id="t{l['t']}"><h3>{e(l['lesson'])}</h3>
<a class="at" data-t="{l['t']}" data-c="Play from a lesson" href="{watch}&amp;t={l['t']}s"><span>{mmss(l['t'])}</span>{e(l['moment'])}</a></li>""" for l in ep["lessons"])
    mine = {t for l in ep["lessons"] for t in l["topics"]}
    close = near(ep)
    same = sorted((x for x in EPS if x is not ep and x["kind"] == ep["kind"]), key=lambda x: (-close(x), -len(mine & {t for l in x["lessons"] for t in l["topics"]}), abs(EPS.index(x) - i)))[:3]
    chips = "".join(f'<a href="/lessons/{t}">{TOPICS[t][0]}</a>' for t in TOPICS if t in mine)
    asked = ep.get("answers", [])
    qa = f"""<h2>Quick answers</h2>
<p class="hint">Prices are what I paid or saw myself. This video is from {month(ep['date'])}.</p>
<ul class="lessons qa">{''.join(answer(a, watch, f'data-t="{a["t"]}" data-c="Play from an answer"', f"&amp;t={a['t']}s") for a in asked)}</ul>
{'<p class="follow">More about the island: <a href="/places/bali">Bali as a digital nomad</a></p>' if 'bali' in ep['slug'] or 'canggu' in ep['slug'] else ''}""" if asked else ""
    kicker = f"With {e(guest)}" if guest else ("Living there" if ep["kind"] == "place" else "Job Baltes")
    body = f"""<article class="wrap episode">
<p class="crumb"><a href="/episodes">Episodes</a></p>
<h1>{e(head(ep))}</h1>
<p class="meta">{kicker} · {day(ep['date'])} · {round(ep['seconds'] / 60)} minutes</p>
<div class="player" data-v="{ep['id']}"><a data-c="Play video" href="{watch}"><img src="/img/{ep['id']}.webp" width="640" height="360" alt="Watch: {e(ep['title'])}" fetchpriority="high"><span class="play" aria-hidden="true"></span></a></div>
<p class="lead">{e(ep['intro'])}</p>
{f'<p class="note">{e(guest)} is a former business partner of mine. Do you want help with something you hear in this talk? Go to <a data-c="jobbaltes.com" href="{job("/", ep["slug"])}">jobbaltes.com</a>.</p>' if guest in FORMER else ''}
{qa}
<h2>{len(ep['lessons'])} lessons from this {'talk' if guest else 'video'}</h2>
<p class="hint">Click a time to hear it in the video.</p>
<ol class="lessons">{items}</ol>
{f'<p class="chips">More about {chips}</p>' if chips else ''}
{free(free_for(ep), ep['slug'])}
<p class="follow">Want to hear the next one first? <a data-c="YouTube" href="{YT}?sub_confirmation=1">Subscribe on YouTube</a> or <a data-c="Instagram" href="{IG}">follow the shorts on Instagram</a>.</p>
</article>
{engine(ep['slug'])}
<section class="wrap"><h2>Watch next</h2><div class="grid">{''.join(card(x) for x in same)}</div></section>"""
    v = {"@type": "VideoObject", "@id": SITE + path + "#video", "name": ep["title"], "description": ep["intro"], "thumbnailUrl": f"https://i.ytimg.com/vi/{ep['id']}/hqdefault.jpg", "uploadDate": ep["date"] + "T08:00:00+00:00",
         "duration": f"PT{ep['seconds']}S", "embedUrl": f"https://www.youtube.com/embed/{ep['id']}", "sameAs": watch,
         "hasPart": [{"@type": "Clip", "name": l["moment"], "startOffset": l["t"], "endOffset": (ep["lessons"][n + 1]["t"] if n + 1 < len(ep["lessons"]) else ep["seconds"]), "url": f"{SITE}{path}?t={l['t']}"} for n, l in enumerate(ep["lessons"])]}
    pod = {"@type": "PodcastEpisode", "name": ep["title"], "url": SITE + path, "datePublished": ep["date"], "description": ep["intro"], "partOfSeries": {"@id": SITE + "/#podcast"}, "associatedMedia": {"@id": SITE + path + "#video"}}
    if guest: pod["actor"] = {"@type": "Person", "name": guest}
    title = ep.get("search") or (f"{ep['title']} | {guest}" if guest and guest not in ep["title"] else ep["title"])
    desc = short((asked[0]["q"] + " " + asked[0]["a"] + " " if asked else "") + ep["intro"])
    page(path, title if len(title) <= 70 else ep["title"], desc, body, ld(pod, v, SERIES, HOST, crumbs(("Episodes", "/episodes"), (head(ep), path))), f"/img/share/{ep['id']}.jpg")


def topic(slug):
    nm, h1, intro = TOPICS[slug]
    rows = [(ep, l) for ep in EPS for l in ep["lessons"] if slug in l["topics"]]
    items = "".join(f"""<li><h2>{e(l['lesson'])}</h2><p><a href="{url(ep)}#t{l['t']}">{e(l['moment'])}</a><br>{e(name(ep))}, {mmss(l['t'])} into the {'talk' if ep['guest'] else 'video'}</p></li>""" for ep, l in rows)
    others = "".join(f'<a href="/lessons/{t}">{TOPICS[t][0]}</a>' for t in TOPICS if t != slug)
    who = len({name(ep) for ep, _ in rows})
    page(f"/lessons/{slug}", SEARCH[slug], f"{intro} {len(rows)} short lessons, each with the moment in the video."[:175], f"""<div class="wrap episode">
<p class="crumb"><a href="/lessons">Lessons</a></p><h1>{e(h1)}</h1><p class="lead">{e(intro)}</p>
<p class="hint">{len(rows)} lessons from {who} people. Every one links to the moment it was said.</p>
<ol class="lessons">{items}</ol>
{free('sales-call' if slug in ('clients', 'pricing') else 'stack' if slug == 'working-from-anywhere' else 'book', 'lessons-' + slug)}
<p class="chips">Other subjects {others}</p></div>
{engine('lessons-' + slug)}""", ld(SERIES, HOST, crumbs(("Lessons", "/lessons"), (nm, f"/lessons/{slug}"))))
    return len(rows)


def bali():  # one page that joins the Bali videos: nobody searches for "part 3"
    said = sorted(((ep, a) for ep in EPS for a in ep.get("answers", []) if a.get("bali")), key=lambda x: x[1]["bali"])
    items = "".join(answer(a, url(ep), 'data-c="Bali: to the video"', f"?t={a['t']}", f"From my video of {month(ep['date'])}", "h2") for ep, a in said)
    path = "/places/bali"
    page(path, "Bali digital nomad guide: costs, areas and coworking", short(said[0][1]["q"] + " " + said[0][1]["a"] + " Where to stay, where to work and what the traffic is like, by someone who lived there."), f"""<div class="wrap episode">
<p class="crumb"><a href="/places">Places</a></p><h1>Bali as a digital nomad: what it costs, where to stay and where to work</h1>
<p class="lead">I lived and worked in Bali more than once, in Canggu and in the quieter villages around it. These are the things you want to know before you go, with what I paid myself.</p>
<p class="hint">Prices are from the month of each video. Visa rules change, so check those at the official source.</p>
<ul class="lessons qa">{items}</ul>
{free('stack', 'places-bali')}</div>
<section class="wrap"><h2>All episodes about Bali</h2><div class="grid">{''.join(card(x) for x in EPS if 'bali' in (x['slug'] + x['title']).lower())}</div></section>{engine('places-bali')}""", ld(SERIES, HOST, crumbs(("Places", "/places"), ("Bali", path))))


def topic_cards():
    return '<div class="topics">' + "".join(f'<a href="/lessons/{t}"><strong>{e(q)}</strong><span>{sum(t in l["topics"] for ep in EPS for l in ep["lessons"])} lessons</span></a>' for t, (_, q, _) in TOPICS.items()) + "</div>"


def thumbs():
    from PIL import Image
    for ep in EPS:
        f = os.path.join(ROOT, f"img/{ep['id']}.webp")
        share = os.path.join(ROOT, f"img/share/{ep['id']}.jpg")
        if os.path.exists(f) and os.path.exists(share): continue
        for size in ("maxresdefault", "sddefault", "hqdefault"):
            try: raw = urllib.request.urlopen(f"https://i.ytimg.com/vi/{ep['id']}/{size}.jpg", timeout=30).read()
            except OSError: continue
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            w, h = im.size
            if h > w * 9 / 16 + 2: im = im.crop((0, int((h - w * 9 / 16) / 2), w, int((h + w * 9 / 16) / 2)))  # hq/sd have black bars
            im.resize((640, 360), Image.LANCZOS).save(f, quality=78)
            os.makedirs(os.path.dirname(share), exist_ok=True)  # WhatsApp and LinkedIn do not always show webp
            im.resize((1200, 675), Image.LANCZOS).save(share, quality=80, optimize=True, progressive=True)
            break
        else: raise SystemExit(f"no thumbnail for {ep['id']}")


def build():
    for f in glob.glob(ROOT + "/episodes/*.html") + glob.glob(ROOT + "/lessons/*.html") + glob.glob(ROOT + "/places/*.html"): os.remove(f)
    thumbs()
    guests = {x["guest"] for x in EPS if x["guest"]}
    new = EPS[:6] if EPS[0]["kind"] != "place" else [x for x in EPS if x["kind"] != "place"][:6]
    places = f"""<section class="wrap"><h2>Where should I go?</h2><p class="sub">I lived and worked in these places. You hear what it costs you, not only what it looks like.</p>
<div class="grid">{''.join(card(x) for x in PLACES[:3])}</div><p><a class="more" href="/places">All {len(PLACES)} places</a></p></section>""" if PLACES else ""
    page("/", "Digital Nomad Podcast with Job Baltes: living and working abroad", "Honest talks with digital nomads who run a business while they travel, and what places like Bali, Lisbon and Da Nang really cost. Hosted by Job Baltes.", f"""<div class="wrap hero"><div>
<h1>Digital Nomad Podcast: what living and working abroad is really like</h1>
<p>I'm Job Baltes. In this free podcast I talk with digital nomads who run a business while they travel, and I ask what went wrong too. Every episode has its lessons written out, so you can start with the one you need.</p>
<a class="btn" href="/episodes">Pick an episode</a> <a class="more" data-c="YouTube" href="{YT}">Or watch on YouTube</a></div>
<img class="photo" src="/img/job.webp" width="800" height="1000" alt="Job Baltes at work at a table in the sun" fetchpriority="high"></div>
<section class="wrap"><h2>Newest episodes</h2><div class="grid">{''.join(card(x) for x in new)}</div><p><a class="more" href="/episodes">All {len(EPS)} episodes</a></p></section>
<section class="paper"><div class="wrap ask"><div><h2>What do you want to know?</h2><p>{len(guests)} guests, sorted by the question you came with.</p>{topic_cards()}</div>
<img src="/img/doodle-think.webp" width="194" height="420" loading="lazy" alt="Doodle Job thinking"></div></section>
{places}
{engine('home').replace('class="paper"', 'class="glow"')}
<section class="wrap host"><h2>What is the Digital Nomad Podcast?</h2>
<p>The Digital Nomad Podcast is a free podcast in English, hosted by Job Baltes. It has {len(EPS)} episodes: talks with {len(guests)} guests about clients, prices and working from abroad, and {len(PLACES)} videos about living in places like Bali, Lisbon, Chiang Mai and Da Nang. The rest is about my own life and business on the road. New episodes come out on YouTube.</p>
<h2>Who is asking the questions?</h2>
<p>I'm Job, from the Netherlands. I film the podcast wherever I am. I've been broke in a nice place, so I don't only ask about the good months.</p>
<p>My paid work is the <a data-c="jobbaltes.com" href="{job('/', 'home-host')}">Content Engine</a>, a system I set up on your own laptop, so people keep seeing you, also when you're busy with clients.</p></section>""", ld(SERIES, HOST, {"@type": "WebSite", "@id": SITE + "/#website", "name": "Digital Nomad Podcast", "alternateName": ["DNP", "digitalnomadpodcast.com"], "url": SITE + "/", "inLanguage": "en", "publisher": {"@id": SITE + "/#org"}},
        {"@type": "Organization", "@id": SITE + "/#org", "name": "Digital Nomad Podcast", "url": SITE + "/", "logo": {"@type": "ImageObject", "url": SITE + "/img/icon-512.png", "width": 512, "height": 512}, "founder": {"@id": "https://jobbaltes.com/#job"}, "sameAs": [YT, IG]}))
    kinds = Counter(map(kind_of, EPS))
    tabs = "".join(f'<button type="button" data-kind="{k}" aria-pressed="{"true" if k == "all" else "false"}">{t} <span>{c}</span></button>' for k, t, c in (("all", "All", len(EPS)), ("talk", "Talks with guests", kinds["talk"]), ("place", "Places", kinds["place"]), ("solo", "Only me", kinds["solo"])) if c)
    page("/episodes", "All episodes of the Digital Nomad Podcast, with lessons", f"All {len(EPS)} episodes with the lessons written out: founders, freelancers, salespeople and creators on running a business from abroad.", f"""<section class="wrap first list"><h1>All episodes</h1>
<p class="sub">Every episode has a page with the lessons and the moments they were said.</p>
<div class="tools"><div class="tabs" role="group" aria-label="Show">{tabs}</div><label class="find"><span>Find a guest, place or subject</span><input type="search" autocomplete="off" placeholder="Lisbon, clients, Joe Che"></label></div>
<div class="bar"><p class="count" role="status">{len(EPS)} episodes, newest first</p><div class="jump" hidden><button type="button" data-by="-1">Previous</button><button type="button" data-by="1">Next</button></div></div>
<ol class="rows">{''.join(row(x) for x in EPS)}</ol>
<p class="none" hidden>Nothing found. Try another word, or <button type="button">show all episodes</button>.</p>
<nav class="pages" aria-label="Pages of episodes" hidden></nav></section>{engine('episodes')}""", ld(SERIES, HOST, crumbs(("Episodes", "/episodes"))))
    n = sum(any(t in TOPICS for t in l["topics"]) for x in EPS for l in x["lessons"])  # only what the topic pages show
    page("/lessons", f"{n} business lessons from the Digital Nomad Podcast", "Business lessons from people who work while they travel, sorted by question: clients, pricing, starting, working abroad, partners and hard times.", f"""<section class="wrap first"><h1>What do you want to know?</h1>
<p class="sub">{n} lessons from {len(guests)} guests and my own videos. Pick your question, and every lesson takes you to the moment it was said. The rest is on the episode pages.</p>{topic_cards()}</section>{engine('lessons')}""", ld(SERIES, HOST, crumbs(("Lessons", "/lessons"))))
    for i, ep in enumerate(EPS): episode(ep, i)
    for t in TOPICS: topic(t)
    if PLACES: bali()
    if PLACES: page("/places", "Digital nomad places: Bali, Chiang Mai, Lisbon and more", "What living and working in Bali, Chiang Mai, Lisbon, Da Nang and other nomad places is really like, by someone who stayed there.", f"""<section class="wrap first"><h1>Where should you go?</h1>
<p class="sub">I stayed in all of these places and worked from them. Prices and visa rules change, so check those before you book. Going to Bali? <a href="/places/bali">Here are my answers about costs, areas and coworking.</a></p><div class="grid">{''.join(card(x, 'h2') for x in PLACES)}</div></section>{engine('places')}""", ld(SERIES, HOST, crumbs(("Places", "/places"))))
    page("/how-its-made", "How this podcast is made, from recording to post", "I record, and a system on my laptop edits the video, makes the shorts, plans the posts and updates this site. See how it works.", f"""<div class="wrap episode">
<h1>I record. The rest happens on my laptop.</h1>
<p class="lead">Most people record something good and then leave it on their phone, because editing is a day of work. I built a system for that part, the Content Engine. It runs on my laptop, and I can set it up on yours.</p>
<ol class="steps">
<li><h2>I talk</h2><p>A guest, a camera and an hour. That's the part I like, and the part nobody can do for me.</p></li>
<li><h2>The engine edits</h2><p>It cuts out the silences and mistakes, matches the colours, and adds captions, drawings and B-roll in my own style.</p></li>
<li><h2>One talk becomes many posts</h2><p>The best moments become shorts. The same talk also turns into carousels and LinkedIn posts.</p></li>
<li><h2>It gets planned and counted</h2><p>Posts go out on their own day. I see which ones bring people in, and make more of those.</p></li>
<li><h2>This website writes itself</h2><p>A new video on the channel gets its own page here, with the lessons and the times. You're looking at the result.</p></li>
</ol>
<img class="wide" src="/img/doodle-workshop.webp" width="1280" height="800" loading="lazy" alt="Job teaching a workshop, with Doodle Job helping">
<h2>Does it work for you too?</h2>
<p class="lead">I set it up on your own laptop, together with you. After that you record, and you tell it in normal words what to make.</p>
<blockquote class="quote"><p>"By the end of the onboarding I had just recorded a random selfie video, and it did all the editing. I was just sitting here chatting."</p><cite>Sarah Rapp, founder of Global Human</cite></blockquote>
<p>Want to see it first? Send me one raw video from your phone. In a free 30-minute demo we watch it come back edited, and you keep the video. If you want the system after that, I tell you what it costs. If not, you still have your video.</p>
<p><a class="btn" data-c="Free video edit" href="{job('/video-editing', 'how-its-made')}">Yes, I want to see my own video edited</a></p>
<p class="follow">Not ready for that? <a data-c="AI roadmap" href="{job('/ai-report', 'how-its-made')}">Talk to my AI for 5 minutes and get 3 next steps for your business.</a></p>
</div>""", ld(SERIES, HOST, crumbs(("How it's made", "/how-its-made"))))
    page("/404", "This page took a different flight", "This page doesn't exist.", f"""<div class="wrap lost"><img src="/img/doodle-shrug.webp" width="287" height="420" alt="Doodle Job shrugging"><div><h1>This page took a different flight.</h1>
<p>Try the <a href="/episodes">episodes</a> or the <a href="/lessons">lessons</a>.</p></div></div>""", robots='\n<meta name="robots" content="noindex">')
    last = max(x["date"] for x in EPS)
    mod = {url(x): max(x["date"], REWORKED) for x in EPS}
    open(ROOT + "/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{mod.get(u, max(last, REWORKED))}</lastmod></url>\n" for u in URLS) + "</urlset>\n")
    feed()
    talks = [x for x in EPS if x["kind"] != "place"]
    open(ROOT + "/llms.txt", "w").write(f"""# Digital Nomad Podcast

> The Digital Nomad Podcast with Job Baltes is a free English podcast about living and working abroad. {len(EPS)} episodes: talks with {len(guests)} guests who run a business while they travel, and {len(PLACES)} first-hand videos about living in nomad places, with what they cost, and videos about Job's own life and business on the road.

Host: Job Baltes, from the Netherlands (https://jobbaltes.com). Watch: {YT}. Not the same show as other podcasts with "digital nomad" in the name.
Prices are what Job paid or saw in the month of the video. Every answer and lesson has the time it is said in the video.

## Places
- [Bali as a digital nomad: costs, areas and coworking]({SITE}/places/bali)
""" + "".join(f"- [{head(x)}]({SITE}{url(x)}) ({month(x['date'])}): {x['intro']}\n" + "".join(f"  - {a['q']} {a['a']}\n" for a in x.get("answers", [])) for x in PLACES)
        + "\n## Lessons by question\n" + "".join(f"- [{q}]({SITE}/lessons/{t}): {i}\n" for t, (_, q, i) in TOPICS.items())
        + "\n## Talks\n" + "".join(f"- [{x['title']}]({SITE}{url(x)}), {name(x)}, {month(x['date'])}: {x['intro']}\n" for x in talks))


def feed():
    """feed.xml for Spotify, Apple and the rest: every talk that has audio (feed.py). They look here themselves for new episodes."""
    stamp = lambda d: datetime.datetime.fromisoformat(d + "T08:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
    yes = lambda b: "true" if b else "false"
    shows = [x for x in EPS if "audio" in x]
    items = "".join(f"""<item><title>{e(x['title'] + (' | ' + x['guest'] if x['guest'] and x['guest'] not in x['title'] else ''))}</title><link>{SITE}{url(x)}</link><guid isPermaLink="false">{x['id']}</guid><pubDate>{stamp(x['date'])}</pubDate>
<description>{e(x['intro'] + chr(10) + chr(10) + 'All lessons with their times: ' + SITE + url(x))}</description>
<enclosure url="{SITE}/audio/{x['id']}.mp3" length="{x['audio']['bytes']}" type="audio/mpeg"/><itunes:duration>{x['audio']['seconds']}</itunes:duration><itunes:explicit>{yes(x['audio']['explicit'])}</itunes:explicit><itunes:episodeType>full</itunes:episodeType></item>
""" for x in shows)
    open(ROOT + "/feed.xml", "w").write(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>Digital Nomad Podcast with Job Baltes</title><link>{SITE}/</link><language>en</language><copyright>Job Baltes</copyright>
<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>
<description>Honest talks with people who run a business while they travel: how they get clients, what they charge, and what went wrong. Hosted by Job Baltes, from wherever he is.</description>
<itunes:author>Job Baltes</itunes:author><itunes:owner><itunes:name>Job Baltes</itunes:name><itunes:email>info@jobbaltes.com</itunes:email></itunes:owner>
<itunes:image href="{SITE}/img/podcast-cover.jpg"/><itunes:category text="Business"><itunes:category text="Entrepreneurship"/></itunes:category><itunes:category text="Society &amp; Culture"><itunes:category text="Places &amp; Travel"/></itunes:category>
<itunes:explicit>{yes(any(x['audio']['explicit'] for x in shows))}</itunes:explicit><itunes:type>episodic</itunes:type>
{items}</channel></rss>
""")


def check():
    import xml.etree.ElementTree as ET
    assert len(ET.parse(ROOT + "/feed.xml").findall("channel/item")) == sum("audio" in x for x in EPS)
    pages = {("/" if f == "index.html" else "/" + f[:-5]): open(os.path.join(ROOT, f)).read() for f in ["index.html"] + [os.path.relpath(p, ROOT) for p in glob.glob(ROOT + "/**/*.html", recursive=True) if not p.endswith("/index.html")]}
    titles = Counter()
    for p, h in pages.items():
        assert h.count("<h1") == 1, (p, "h1")
        t = re.search("<title>(.*?)</title>", h).group(1); titles[t] += 1
        assert len(html.unescape(t)) <= 70, (p, "title too long for Google", t)
        assert "\u2014" not in h, (p, "long dash")
        for link in re.findall(r'(?:href|src)="(/[^"]*)"', h):
            path, _, frag = link.partition("#"); path = path.partition("?")[0]
            assert path in pages or os.path.exists(ROOT + path), (p, "dead link", link)
            if frag: assert f'id="{frag}"' in pages[path], (p, "dead anchor", link)
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h): json.loads(block)
    assert max(titles.values()) == 1, [t for t, c in titles.items() if c > 1]
    assert len({x["slug"] for x in EPS}) == len(EPS) == len({x["id"] for x in EPS})
    for x in EPS: assert all(0 <= l["t"] < x["seconds"] and set(l["topics"]) <= set(TOPICS) for l in x["lessons"]) and len(x["lessons"]) >= 3, x["slug"]
    print(len(pages), "pages ok,", len(URLS), "in the sitemap,", sum(len(x["lessons"]) for x in EPS), "lessons")


EPS.sort(key=lambda x: x["date"], reverse=True)
PLACES = [x for x in EPS if x["kind"] == "place"]
URLS = []
if __name__ == "__main__":
    build()
    if "--check" in sys.argv: check()
