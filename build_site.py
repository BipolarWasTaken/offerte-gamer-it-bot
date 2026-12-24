#!/usr/bin/env python3
"""Offerte Gamer IT - aggiornatore del sito statico.

La base del sito e' la cartella `site/` (HTML gia' pubblicato su Netlify).
Questo script NON rigenera tutto: parte da `site/` e
  1. rigenera /offerte-di-oggi/ e la striscia "Offerte di oggi" in home da data/righe.txt
  2. pubblica i nuovi articoli di content/*.md (solo se date <= ora, Europe/Rome)
     usando lo stesso markup degli articoli esistenti (+ immagine OG)
  3. aggiunge gli articoli a home, pagine categoria, sitemap.xml e feed.xml
Uso:  python3 build_site.py        -> scrive dist/
      NOW=2027-01-01T08:00 python3 build_site.py   (prova con una data diversa)
"""
import datetime as dt
import email.utils
import html
import json
import os
import re
import shutil
import sys
import zoneinfo

import markdown
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
DIST = os.path.join(ROOT, "dist")
ORIGIN = "https://offertegamerit.netlify.app"
TAG = "offertegameri-21"
NAME = "Offerte Gamer IT"
TZ = zoneinfo.ZoneInfo("Europe/Rome")
NOW = (dt.datetime.fromisoformat(os.environ["NOW"]).replace(tzinfo=TZ)
       if os.environ.get("NOW") else dt.datetime.now(TZ))
E = html.escape

CATS = {
    "gaming": "Gaming",
    "tech": "Tech e gadget",
    "casa-cucina": "Casa e cucina",
    "regali-natale": "Regali di Natale",
    "idee-regalo": "Idee regalo",
}
HOME_MAX_CARDS = 6          # card massime per categoria in home
OFFERS_MAX = 24             # offerte massime in /offerte-di-oggi/
OFFERS_MIN_PCT = 15         # sconto minimo (%)


def amz(asin):
    return f"https://www.amazon.it/dp/{asin}?tag={TAG}"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


# ---------------------------------------------------------------- template
SKEL = read(os.path.join(SITE, "regali-last-minute-gamer-tech", "index.html"))
CSS = SKEL[SKEL.index("<style>"):SKEL.index("</head>")]          # <style>..</style>
HEADER = SKEL[SKEL.index('<header class="s">'):SKEL.index("<main")]
FOOTER = SKEL[SKEL.index("</main>"):]
TG_BOX = ('<div class="tg"><strong>Le offerte migliori, appena escono</strong><p>Ogni giorno sul canale '
          'Telegram Offerte Gamer IT: prezzo e sconto controllati in ogni post.</p>'
          '<a class="btn" href="https://t.me/OfferteGamerIT" rel="noopener">Entra nel canale gratis</a></div>')


def head(title, desc, path, og_img, typ, jsonld=()):
    ld = "".join(f'<script type="application/ld+json">{json.dumps(o, ensure_ascii=False)}</script>\n' for o in jsonld)
    u = f"{ORIGIN}{path}"
    return (
        '<!doctype html><html lang="it"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>{E(title)}</title>\n"
        f'<meta name="description" content="{E(desc)}">\n'
        '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">\n'
        f'<link rel="canonical" href="{u}">\n'
        f'<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{ORIGIN}/feed.xml">\n'
        '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '<meta name="theme-color" content="#ffd60a">\n'
        f'<meta property="og:locale" content="it_IT"><meta property="og:site_name" content="{NAME}">\n'
        f'<meta property="og:type" content="{typ}"><meta property="og:title" content="{E(title)}">\n'
        f'<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{u}">\n'
        f'<meta property="og:image" content="{ORIGIN}{og_img}"><meta property="og:image:width" content="1200">'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f"{ld}{CSS}</head><body>\n"
    )


# ---------------------------------------------------------------- immagini prodotto
def load_images():
    """ASIN -> id immagine Amazon, ricavato dalle pagine gia' pubblicate."""
    imgs = {}
    for d, _, fs in os.walk(SITE):
        for f in fs:
            if not f.endswith(".html"):
                continue
            s = read(os.path.join(d, f))
            for m in re.finditer(r'<img src="https://m\.media-amazon\.com/images/I/([^"]+?)\._AC_SL160_\.jpg"[^>]*>'
                                 r'[^<]*</a></td><td>[^<]*</td><td><a class="btn" href="https://www\.amazon\.it/dp/([A-Z0-9]{10})', s):
                imgs.setdefault(m.group(2), m.group(1))
    return imgs


IMGS = load_images()


# ---------------------------------------------------------------- articoli
def parse_date(v):
    if isinstance(v, dt.datetime):
        d = v
    else:
        d = dt.datetime.fromisoformat(str(v))
    return d.replace(tzinfo=TZ)


def load_posts():
    posts = []
    d = os.path.join(ROOT, "content")
    for f in sorted(os.listdir(d)):
        if not f.endswith(".md"):
            continue
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", read(os.path.join(d, f)), re.S)
        fm = yaml.safe_load(m.group(1))
        fm["body"] = m.group(2)
        fm["date"] = parse_date(fm["date"])
        fm["updated"] = parse_date(fm.get("updated", fm["date"]))
        fm["slug"] = f[:-3]
        posts.append(fm)
    return posts


def md(text):
    return markdown.markdown(text, extensions=["extra"])


def plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"<[^>]+>", "", s)


def card_html(p):
    t = E(p["title"])
    return (f'<div class="card"><a href="/{p["slug"]}/"><img src="/og/{p["slug"]}.png" alt="{t}" width="1200" '
            f'height="630" loading="lazy"></a><div><a class="chip" href="/categoria/{p["category"]}/">{CATS[p["category"]]}</a>'
            f'<h3><a href="/{p["slug"]}/">{t}</a></h3><p>{E(p["description"])}</p></div></div>')


def render_post(p, others):
    slug, cat = p["slug"], p["category"]
    u = f"{ORIGIN}/{slug}/"
    og = f"/og/{slug}.png"
    prods = p["products"]
    pre, post = p["body"].split("<!--PRODUCTS-->")
    pre_h, post_h = md(pre), md(post)

    toc = ('<nav class="toc" aria-label="Indice"><strong>In questa guida</strong><ol>'
           + "".join(f'<li><a href="#p-{i}">{E(x["name"])}</a></li>' for i, x in enumerate(prods, 1)) + "</ol></nav>")
    rows = ""
    for i, x in enumerate(prods, 1):
        im = IMGS.get(x["asin"])
        thumb = (f'<img src="https://m.media-amazon.com/images/I/{im}._AC_SL160_.jpg" alt="" width="48" height="48" '
                 f'loading="lazy">' if im else "")
        rows += (f'<tr><td><strong>{E(x["tag"])}</strong></td><td><a class="qt" href="#p-{i}">{thumb}{E(x["name"])}</a></td>'
                 f'<td>{E(x["for"])}</td><td><a class="btn" href="{amz(x["asin"])}" rel="sponsored nofollow noopener" '
                 f'target="_blank">Vedi su Amazon</a></td></tr>')
    pick = ('<div class="pick"><table><tr><th>Categoria</th><th>Prodotto</th><th>Per chi è</th><th></th></tr>'
            + rows + "</table></div>")
    secs = ""
    for i, x in enumerate(prods, 1):
        im = IMGS.get(x["asin"])
        pimg = (f'<a class="pimg" href="{amz(x["asin"])}" rel="sponsored nofollow noopener" target="_blank"><img '
                f'src="https://m.media-amazon.com/images/I/{im}._AC_SL500_.jpg" alt="{E(x["name"])}" width="260" '
                f'height="260" loading="lazy"></a>' if im else "")
        body = "\n".join(f"<p>{E(par.strip())}</p>" for par in x["body"].strip().split("\n\n"))
        pros = "".join(f"<li>{E(t)}</li>" for t in x["pros"])
        cons = "".join(f"<li>{E(t)}</li>" for t in x["cons"])
        secs += (f'<section class="prod" id="p-{i}"><span class="tag">{E(x["tag"])}</span><br><h2>{i}. {E(x["name"])}</h2>'
                 f'<p class="for">{E(x["for"])}</p>{pimg}{body}<div class="pc"><div><strong>Punti di forza</strong>'
                 f'<ul>{pros}</ul></div><div><strong>Da tenere presente</strong><ul>{cons}</ul></div></div>'
                 f'<p><a class="btn" href="{amz(x["asin"])}" rel="sponsored nofollow noopener" target="_blank">'
                 f'Controlla il prezzo su Amazon</a></p></section>')
    faq = ""
    if p.get("faq"):
        faq = '<h2 id="faq">Domande frequenti</h2>' + "".join(
            f'<details><summary>{E(f["q"])}</summary>'
            f'{re.sub(r"^<p>|</p>$", lambda m: "<p>" if m.group(0) == "<p>" else "</p>", md(f["a"]).strip())}</details>'
            for f in p["faq"])
    rel = sorted(others, key=lambda q: (q["category"] != cat, -q["date"].timestamp()))[:3]
    related = '<h2>Leggi anche</h2><div class="grid">' + "".join(card_html(q) for q in rel) + "</div>"

    words = len(re.sub(r"<[^>]+>", " ", pre_h + secs + post_h).split())
    mins = max(3, round(words / 200))
    title = p["title"]
    desc = p["description"]
    art = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
           "image": [ORIGIN + og], "datePublished": p["date"].isoformat(), "dateModified": p["updated"].isoformat(),
           "author": {"@type": "Organization", "name": NAME, "url": f"{ORIGIN}/chi-siamo/"},
           "publisher": {"@type": "Organization", "name": NAME, "url": f"{ORIGIN}/",
                         "logo": {"@type": "ImageObject", "url": f"{ORIGIN}/og/default.png"}},
           "mainEntityOfPage": u, "inLanguage": "it-IT"}
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{ORIGIN}/"},
        {"@type": "ListItem", "position": 2, "name": CATS[cat], "item": f"{ORIGIN}/categoria/{cat}/"},
        {"@type": "ListItem", "position": 3, "name": title, "item": u}]}
    il = {"@context": "https://schema.org", "@type": "ItemList", "name": title, "itemListElement": [
        {"@type": "ListItem", "position": i, "name": x["name"]} for i, x in enumerate(prods, 1)]}
    lds = [art, bc, il]
    if p.get("faq"):
        lds.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": plain(f["a"])}}
            for f in p["faq"]]})
    top = (f'<main><article class="n">\n<div class="crumbs"><a href="/">Home</a> › <a href="/categoria/{cat}/">{CATS[cat]}</a></div>\n'
           f'<h1>{E(title)}</h1>\n<p class="meta">Di {NAME} · Pubblicato il {p["date"]:%d/%m/%Y} · Aggiornato il '
           f'{p["updated"]:%d/%m/%Y} · {mins} min di lettura</p>\n'
           f'<img class="hero-img" src="{og}" alt="{E(title)}" width="1200" height="630">\n'
           '<div class="disc"><strong>Trasparenza:</strong> alcuni link portano ad Amazon e, se acquisti, riceviamo una piccola '
           'commissione senza costi per te. In qualità di Affiliato Amazon ricevo un guadagno dagli acquisti idonei. Come '
           'scegliamo i prodotti: <a href="/come-scegliamo/">leggi il metodo</a>.</div>\n')
    page = (head(p.get("seo_title", title), desc, f"/{slug}/", og, "article", lds) + HEADER + top + pre_h + toc + pick
            + secs + post_h + faq + TG_BOX + related + "\n</article>" + FOOTER)
    return page


# ---------------------------------------------------------------- immagine OG
def og_image(title, path, cat_name):
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), (255, 214, 10))
    d = ImageDraw.Draw(im)
    for k in range(-H, W + H, 140):          # strisce diagonali
        d.polygon([(k, 0), (k + 70, 0), (k + 70 - 330, H), (k - 330, H)], fill=(240, 200, 0))
    d.rectangle([0, H - 14, W, H], fill=(17, 17, 17))
    fa = lambda s: ImageFont.truetype(os.path.join(SITE, "fonts", "anton-regular.ttf"), s)
    fp = lambda s: ImageFont.truetype(os.path.join(SITE, "fonts", "poppins-bold.ttf"), s)
    # chip categoria
    f = fp(26)
    tw = d.textlength(cat_name.upper(), font=f)
    d.rounded_rectangle([50, 46, 50 + tw + 40, 96], radius=25, fill=(17, 17, 17))
    d.text((70, 71), cat_name.upper(), font=f, fill=(255, 214, 10), anchor="lm")
    # titolo
    words, size = title.upper().split(), 118
    while True:
        f = fa(size)
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= 1100:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        if len(lines) <= 3 or size <= 60:
            break
        size -= 4
    y = 150 + (3 - len(lines)) * 50
    for ln in lines:
        d.text((55, y), ln, font=f, fill=(17, 17, 17))
        y += int(size * 1.12)
    d.text((55, 568), "OFFERTE GAMER IT", font=fp(26), fill=(17, 17, 17), anchor="lm")
    im.save(path)


# ---------------------------------------------------------------- offerte di oggi
def num(s):
    return float(s.replace(".", "").replace(",", "."))


def eur(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def load_offers(path):
    rows, seen = [], set()
    for ln in read(path).splitlines():
        parts = ln.strip().split("|")
        if len(parts) < 6 or not re.fullmatch(r"[A-Z0-9]{10}", parts[2]):
            continue
        flag, hhmm, asin, price, old, name = parts[0], parts[1], parts[2], parts[3], parts[4], "|".join(parts[5:])
        h, mi = map(int, hhmm.split(":"))
        t = NOW.replace(hour=h, minute=mi, second=0, microsecond=0)
        if flag == "Y":
            t -= dt.timedelta(days=1)
        if t > NOW:
            t -= dt.timedelta(days=1)
        if NOW - t > dt.timedelta(hours=24):
            continue
        try:
            p, o = num(price), num(old)
        except ValueError:
            continue
        if o <= 0 or p >= o:
            continue
        pct = round((1 - p / o) * 100)
        if pct < OFFERS_MIN_PCT or asin in seen:
            continue
        seen.add(asin)
        rows.append(dict(asin=asin, price=p, old=o, pct=pct, name=name.strip(), t=t))
    rows.sort(key=lambda r: -r["pct"])
    return rows[:OFFERS_MAX]


def offer_cards(rows):
    out = ""
    for r in rows:
        out += (f'<div class="vc"><div class="vb"><h3>{E(r["name"])}</h3><div class="vp"><strong>{eur(r["price"])}</strong>'
                f'<s>{eur(r["old"])}</s> <span class="vbadge" style="position:static;display:inline-block">-{r["pct"]}%'
                f'</span></div><a class="btn" href="{amz(r["asin"])}" rel="sponsored nofollow noopener" target="_blank">'
                f'Vedi su Amazon</a></div></div>')
    return out


def vnote(stamp):
    return (f'<div class="vnote"><strong>Offerte segnalate il {stamp:%d/%m/%Y} alle {stamp:%H:%M}.</strong> Le offerte '
            "arrivano da canali di segnalazione e non sono verificate da noi sulla pagina Amazon: prezzi e disponibilità "
            "cambiano in fretta e il prezzo valido è quello mostrato su Amazon al momento dell'acquisto. In qualità di "
            "Affiliato Amazon ricevo un guadagno dagli acquisti idonei.</div>")


def update_offers(rows):
    if not rows:
        print("ATTENZIONE: nessuna offerta valida, pagine offerte invariate")
        return
    stamp = NOW
    # pagina dedicata
    p = os.path.join(DIST, "offerte-di-oggi", "index.html")
    s = read(p)
    s = re.sub(r'<div class="vnote">.*?</div>', lambda m: vnote(stamp), s, count=1, flags=re.S)
    i = s.index('<div class="vgrid">')
    j = s.index('<div class="tg">', i)
    s = s[:i] + '<div class="vgrid">' + offer_cards(rows) + "</div>" + s[j:]
    write(p, s)
    # striscia in home
    p = os.path.join(DIST, "index.html")
    s = read(p)
    a = s.index('<h2 class="sec">Offerte di oggi</h2>')
    b = s.index('<div class="sech">', a + 10)
    seg = s[a:b]
    n = len(re.findall(r'<div class="vc">', seg)) or 6
    gi = seg.index('<div class="vgrid">')
    new = seg[:gi]
    new = re.sub(r'<div class="vnote">.*?</div>', lambda m: vnote(stamp), new, count=1, flags=re.S)
    new += '<div class="vgrid">' + offer_cards(rows[:n]) + "</div></div>"
    s = s[:a] + new + s[b:]
    write(p, s)
    print(f"offerte: {len(rows)} (home: {min(n, len(rows))})")


# ---------------------------------------------------------------- inserimento card
def insert_cards(path, posts, home=False):
    s = read(path)
    for cat in sorted({q["category"] for q in posts}):
        mine = [q for q in posts if q["category"] == cat]
        if home:
            m = re.search(r'<h2 class="sec" style="font-size:26px">' + re.escape(CATS[cat]) + r"</h2>", s)
        else:
            m = re.search(r'<div class="crumbs">.*?<div class="grid">', s, re.S) if f"/categoria/{cat}/" in path.replace("\\", "/") else None
        if not m:
            continue
        gs = s.index('<div class="grid">', m.start())
        ge = len(s)
        for mk in ('<div class="sech">', '<div class="tg">', "</main>"):
            k = s.find(mk, gs)
            if k != -1:
                ge = min(ge, k)
        inner = s[gs + len('<div class="grid">'):ge]
        inner = inner[:inner.rindex("</div>")]
        cards = re.split(r'(?=<div class="card">)', inner)
        cards = [c for c in cards if c.strip()]
        known = {re.search(r'<h3><a href="/([^/]+)/"', c).group(1) for c in cards}
        add = [card_html(q) for q in sorted(mine, key=lambda q: -q["date"].timestamp()) if q["slug"] not in known]
        cards = add + cards
        if home:
            cards = cards[:HOME_MAX_CARDS]
        s = s[:gs] + '<div class="grid">' + "".join(cards) + "</div>" + s[ge:]
    write(path, s)


# ---------------------------------------------------------------- sitemap / feed
def update_sitemap(posts, touched):
    p = os.path.join(DIST, "sitemap.xml")
    s = read(p)
    today = NOW.strftime("%Y-%m-%d")
    for path in touched:
        loc = f"{ORIGIN}{path}"
        pat = re.compile(r"<url><loc>" + re.escape(loc) + r"</loc><lastmod>[^<]*</lastmod></url>")
        s = pat.sub(f"<url><loc>{loc}</loc><lastmod>{today}</lastmod></url>", s)
    for q in posts:
        loc = f"{ORIGIN}/{q['slug']}/"
        if loc not in s:
            s = s.replace("</urlset>", f"<url><loc>{loc}</loc><lastmod>{q['updated']:%Y-%m-%d}</lastmod></url></urlset>")
    write(p, s)


def update_feed(posts):
    p = os.path.join(DIST, "feed.xml")
    s = read(p)
    items = ""
    for q in sorted(posts, key=lambda q: q["date"]):
        loc = f"{ORIGIN}/{q['slug']}/"
        if loc in s:
            continue
        pub = email.utils.format_datetime(q["date"].astimezone(dt.timezone.utc), usegmt=False).replace("-0000", "+0000")
        items = (f"<item><title>{E(q['title'])}</title><link>{loc}</link><guid>{loc}</guid><pubDate>{pub}</pubDate>"
                 f"<description>{E(q['description'])}</description></item>") + items
    k = s.index("<item>")
    write(p, s[:k] + items + s[k:])


# ---------------------------------------------------------------- main
def main():
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(SITE, DIST)
    posts_all = load_posts()
    pubs = [q for q in posts_all if q["date"] <= NOW]
    fut = [q for q in posts_all if q["date"] > NOW]
    # articoli esistenti (per "Leggi anche") letti dalle card della home
    existing = []
    home = read(os.path.join(SITE, "index.html"))
    for m in re.finditer(r'<div class="card"><a href="/([^/]+)/"><img[^>]*alt="([^"]*)"[^>]*></a><div><a class="chip" '
                         r'href="/categoria/([^/]+)/">[^<]*</a><h3><a[^>]*>[^<]*</a></h3><p>([^<]*)</p>', home):
        slug, title, cat, desc = m.groups()
        existing.append(dict(slug=slug, title=html.unescape(title), category=cat, description=html.unescape(desc),
                             date=dt.datetime(2026, 12, 1, tzinfo=TZ)))
    seen = set()
    existing = [q for q in existing if not (q["slug"] in seen or seen.add(q["slug"]))]
    for q in pubs:
        others = [x for x in existing + pubs if x["slug"] != q["slug"]]
        write(os.path.join(DIST, q["slug"], "index.html"), render_post(q, others))
        og_image(q["title"], os.path.join(DIST, "og", q["slug"] + ".png"), CATS[q["category"]])
    touched = ["/", "/offerte-di-oggi/"]
    if pubs:
        insert_cards(os.path.join(DIST, "index.html"), pubs, home=True)
        for cat in {q["category"] for q in pubs}:
            insert_cards(os.path.join(DIST, "categoria", cat, "index.html"), pubs)
            touched.append(f"/categoria/{cat}/")
        update_feed(pubs)
    update_sitemap(pubs, touched)
    rows_path = os.path.join(ROOT, "data", "righe.txt")
    if os.path.exists(rows_path):
        update_offers(load_offers(rows_path))
    print(f"articoli nuovi pubblicati: {[q['slug'] for q in pubs]}; programmati: {[(q['slug'], q['date'].isoformat()) for q in fut]}")
    print("ora:", NOW.isoformat())


if __name__ == "__main__":
    main()
