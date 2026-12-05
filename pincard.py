"""Pin Pinterest v5: foto prodotto reale + prezzo/sconto grandi + invito al canale Telegram.

Uso:
  python pincard.py demo                 # layout di prova con foto finta (nessuna rete)
  python pincard.py gen [N] [ORE]        # genera N pin dalle offerte inviate nelle ultime ORE ore
Scrive pins/v5-<ASIN>.jpg e aggiunge le righe a pins-bulk-v5.csv (formato creazione in blocco).
"""
import csv, datetime, io, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import card

W, H = 1200, 1800
ANTON, POP = "fonts/Anton-Regular.ttf", "fonts/Poppins-Bold.ttf"
YEL, RED, WHT, BLK, GRY = (255, 214, 10), (230, 57, 70), (255, 255, 255), (17, 17, 17), (165, 165, 165)
LINK = "https://t.me/OfferteGamerIT"
SITE_LINK = "https://offertegamerit.netlify.app/offerte/?pin="
CSV_OUT = "pins-bulk-v5.csv"
BOARDS = {
    "giochi": "Giochi PS5 e Xbox in offerta", "console": "Giochi PS5 e Xbox in offerta",
    "controller": "Controller e accessori gaming in offerta", "gaming": "Controller e accessori gaming in offerta",
    "cuffie": "TV, cuffie e audio in offerta", "audio": "TV, cuffie e audio in offerta", "tv": "TV, cuffie e audio in offerta",
    "smartphone": "Smartphone e tablet in offerta", "tablet": "Smartphone e tablet in offerta",
    "pc": "Offerte PC e tecnologia", "laptop": "Offerte PC e tecnologia", "monitor": "Offerte PC e tecnologia", "storage": "Offerte PC e tecnologia",
    "casa": "Gadget e smart home in offerta", "gadget": "Gadget e smart home in offerta",
    "cucina": "Casa e cucina in offerta", "bellezza": "Bellezza e cura della persona in offerta",
    "giocattoli": "LEGO e giocattoli in offerta",
}
PRIORITY = {"giochi": 5, "console": 5, "controller": 5, "gaming": 5, "cuffie": 4, "audio": 3, "tv": 3, "pc": 4, "laptop": 4,
            "monitor": 4, "storage": 3, "smartphone": 3, "tablet": 3, "gadget": 2, "casa": 2, "giocattoli": 2, "cucina": 1, "bellezza": 0}


def F(p, s):
    return ImageFont.truetype(p, s)


def num(s):
    return float(str(s).replace(".", "").replace(",", ".")) if s else 0.0


def wrap(d, text, font, maxw, maxlines=2):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        while d.textlength(lines[-1] + "…", font=font) > maxw and " " in lines[-1]:
            lines[-1] = lines[-1].rsplit(" ", 1)[0]
        lines[-1] += "…"
    return lines


def make_pin(title, price, old, photo, date_txt):
    pct = round((1 - price / old) * 100) if old else 0
    save = old - price if old else 0
    img = Image.new("RGB", (W, H), BLK)
    d = ImageDraw.Draw(img)
    # sfondo: leggero gradiente scuro con alone giallo dietro il prodotto
    glow = Image.new("RGB", (W, H), BLK)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-200, 60, W + 200, 1180], fill=(52, 44, 6))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(120)), 0.9)
    d = ImageDraw.Draw(img)
    # fascia brand
    d.rectangle([0, 0, W, 104], fill=YEL)
    d.text((48, 52), "OFFERTE GAMER IT", font=F(POP, 46), fill=BLK, anchor="lm")
    tag = "OFFERTE DI NATALE"
    d.text((W - 48, 52), tag, font=F(POP, 40), fill=BLK, anchor="rm")
    # card bianca con foto
    cx0, cy0, cx1, cy1 = 70, 140, W - 70, 905
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([cx0, cy0 + 16, cx1, cy1 + 16], 56, fill=(0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    img.paste(sh, (0, 0), sh)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([cx0, cy0, cx1, cy1], 56, fill=WHT)
    ph = photo.copy()
    ph.thumbnail((cx1 - cx0 - 120, cy1 - cy0 - 90), Image.LANCZOS)
    img.paste(ph, ((W - ph.width) // 2, cy0 + ((cy1 - cy0) - ph.height) // 2))
    # badge sconto (angolo in alto a destra della card)
    if pct:
        bx, by, r = W - 175, 290, 122
        d.ellipse([bx - r - 8, by - r - 8, bx + r + 8, by + r + 8], fill=WHT)
        d.ellipse([bx - r, by - r, bx + r, by + r], fill=RED)
        d.text((bx, by - 4), f"-{pct}%", font=F(ANTON, 100), fill=WHT, anchor="mm")
    # titolo
    ft = F(POP, 62)
    y = 950
    for ln in wrap(d, title, ft, W - 140, 2):
        d.text((70, y), ln, font=ft, fill=WHT)
        y += 78
    # prezzo
    py = 1350
    p = f"{card.fmt(price)}€"
    fp = F(ANTON, 220)
    d.text((60, py), p, font=fp, fill=YEL, anchor="ls")
    pw = d.textlength(p, font=fp)
    if old:
        o = f"{card.fmt(old)}€"
        fo = F(POP, 56)
        x = 70
        d.text((x, py + 112), o, font=fo, fill=GRY, anchor="ls")
        ow = d.textlength(o, font=fo)
        d.line([x - 6, py + 89, x + ow + 6, py + 89], fill=RED, width=7)
        if save >= 5:
            sv = f"RISPARMI {card.fmt(save)}€"
            fs = F(POP, 44)
            sw = d.textlength(sv, font=fs)
            sx = x + ow + 40
            d.rounded_rectangle([sx, py + 50, sx + sw + 48, py + 122], 36, fill=(46, 160, 90))
            d.text((sx + 24, py + 86), sv, font=fs, fill=WHT, anchor="lm")
    d.text((70, py + 178), f"Prezzo del {date_txt} su Amazon.it · può variare", font=F(POP, 32), fill=GRY, anchor="lm")
    # CTA
    d.rounded_rectangle([60, 1560, W - 60, 1730], 85, fill=YEL)
    d.text((W // 2, 1620), "ALTRE OFFERTE OGNI GIORNO", font=F(ANTON, 66), fill=BLK, anchor="mm")
    d.text((W // 2, 1688), "SUL CANALE TELEGRAM · t.me/OfferteGamerIT", font=F(POP, 38), fill=BLK, anchor="mm")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=90)
    return out.getvalue()


def clean_title(t):
    t = t.replace(" in offerta", "").strip()
    return t


def desc(title, price, old, pct, date_txt, hashtags=""):
    pr = f"{card.fmt(price)}€"
    s = f"{title} a {pr}"
    if old and pct:
        s += f" invece di {card.fmt(old)}€ (-{pct}%)"
    s += f" su Amazon.it. Prezzo del {date_txt}, può cambiare durante il giorno. Tutte le offerte e le guide regali di Natale su offertegamerit.netlify.app, ogni giorno nuove offerte gratis sul canale Telegram: t.me/OfferteGamerIT. Link affiliato Amazon."
    return s


def demo():
    ph = Image.new("RGB", (700, 700), (225, 232, 245))
    ImageDraw.Draw(ph).rounded_rectangle([120, 160, 580, 540], 60, fill=(40, 60, 120))
    data = make_pin("Sony PlayStation 5 DualSense Edge controller wireless", 169.99, 239.99, ph, "29/11")
    open("/tmp/pin_demo.jpg", "wb").write(data)
    print("ok")


def gen(n=12, hours=36):
    rows = list(csv.DictReader(open("queue.csv", encoding="utf-8", newline="")))
    done = set()
    if os.path.exists(CSV_OUT):
        done = {r["Link"] for r in csv.DictReader(open(CSV_OUT, encoding="utf-8", newline=""))} | \
               {r.get("Media URL", "").rsplit("v5-", 1)[-1][:10] for r in csv.DictReader(open(CSV_OUT, encoding="utf-8", newline=""))}
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=1)
    cand = []
    for r in rows:
        if r["status"] != "sent" or not r["price"] or not r["old_price"]:
            continue
        try:
            sent = datetime.datetime.strptime(r["sent_at"][:16], "%Y-%m-%d %H:%M")
        except Exception:
            continue
        if (now - sent).total_seconds() > hours * 3600 or r["asin"] in done:
            continue
        p, o = num(r["price"]), num(r["old_price"])
        if not (p and o and p < o):
            continue
        pct = round((1 - p / o) * 100)
        if pct < 25:
            continue
        cand.append((PRIORITY.get(r["category"], 1) * 10 + min(pct, 60) / 6, r, p, o, pct))
    cand.sort(key=lambda x: -x[0])
    os.makedirs("pins", exist_ok=True)
    new_file = not os.path.exists(CSV_OUT)
    f = open(CSV_OUT, "a", encoding="utf-8", newline="")
    w = csv.writer(f)
    if new_file:
        w.writerow(["Title", "Media URL", "Pinterest board", "Description", "Link", "Publish date", "Keywords"])
    slots = []
    d0 = now.replace(minute=0, second=0, microsecond=0)
    for dd in range(0, 3):
        for h in [8, 9, 10, 11, 12, 13, 15, 17, 18, 19, 20, 21, 22]:
            t = (d0 + datetime.timedelta(days=dd)).replace(hour=h)
            if t > now + datetime.timedelta(minutes=90):
                slots.append(t)
    made = 0
    for _, r, p, o, pct in cand:
        if made >= n:
            break
        log = []
        photo = card.product_image(r["asin"], r["img"], log)
        if photo is None:
            print("senza foto, salto", r["asin"], log[-1:])
            continue
        title = clean_title(r["title"])
        date_txt = (r["priced_at"] or now.strftime("%Y-%m-%d"))[8:10] + "/" + (r["priced_at"] or now.strftime("%Y-%m-%d"))[5:7]
        data = make_pin(title, p, o, photo, date_txt)
        name = f"pins/v5-{r['asin']}.jpg"
        open(name, "wb").write(data)
        when = slots[made]
        pin_title = f"{title} a {card.fmt(p)}€ (-{pct}%) | Offerta Amazon"[:100]
        kw = ", ".join([title.split(",")[0].lower()[:40], "offerte amazon", "offerte natale 2026", "idee regalo", "sconti"])
        w.writerow([pin_title, f"https://raw.githubusercontent.com/BipolarWasTaken/offerte-gamer-it-bot/main/{name}",
                    BOARDS.get(r["category"], "Offerte PC e tecnologia"), desc(title, p, o, pct, date_txt)[:495], LINK + "?pin=" + r["asin"],
                    when.strftime("%Y-%m-%dT%H:%M:%S"), kw])
        made += 1
        print("pin", r["asin"], title[:40], p, o, pct)
    f.close()
    print("creati", made)


def reprice(csv_in="pins-reprice.csv", csv_out="pins-bulk-v6.csv", slot_spec=",".join("2026-12-06T%02d"%h for h in range(8,21))):
    """Rifa col design v5 pin di prodotti gia' presenti in coda con prezzi riletti a mano su Amazon (colonne asin,price,old_price)."""
    rows = list(csv.DictReader(open("queue.csv", encoding="utf-8", newline="")))
    by = {}
    for r in rows:
        if r["asin"] not in by or (r["img"] and not by[r["asin"]]["img"]) or r["sent_at"] > by[r["asin"]]["sent_at"]:
            by[r["asin"]] = r
    slots = [datetime.datetime.strptime(s, "%Y-%m-%dT%H") for s in slot_spec.split(",")]
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=1)).strftime("%Y-%m-%d")
    os.makedirs("pins", exist_ok=True)
    f = open(csv_out, "w", encoding="utf-8", newline="")
    w = csv.writer(f)
    w.writerow(["Title", "Media URL", "Pinterest board", "Description", "Link", "Publish date", "Keywords"])
    made = 0
    for x in csv.DictReader(open(csv_in, encoding="utf-8", newline="")):
        r = by.get(x["asin"])
        if not r or made >= len(slots):
            print("manca", x["asin"]); continue
        p, o = num(x["price"]), num(x["old_price"])
        pct = round((1 - p / o) * 100)
        log = []
        photo = card.product_image(r["asin"], x.get("img") or r["img"], log)
        if photo is None:
            print("senza foto, salto", r["asin"], log[-1:]); continue
        title = clean_title(r["title"])
        date_txt = today[8:10] + "/" + today[5:7]
        name = f"pins/v5-{r['asin']}.jpg"
        open(name, "wb").write(make_pin(title, p, o, photo, date_txt))
        pin_title = f"{title} a {card.fmt(p)}\u20ac (-{pct}%) | Offerta Amazon"[:100]
        kw = ", ".join([title.split(",")[0].lower()[:40], "offerte amazon", "offerte natale 2026", "idee regalo", "sconti"])
        w.writerow([pin_title, f"https://raw.githubusercontent.com/BipolarWasTaken/offerte-gamer-it-bot/main/{name}",
                    BOARDS.get(r["category"], "Offerte PC e tecnologia"), desc(title, p, o, pct, date_txt)[:495], SITE_LINK + r["asin"],
                    slots[made].strftime("%Y-%m-%dT%H:%M:%S"), kw])
        made += 1
        print("pin", r["asin"], title[:40], p, o, pct)
    f.close()
    print("creati", made)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "reprice":
        reprice()
    else:
        gen(int(sys.argv[2]) if len(sys.argv) > 2 else 12, int(sys.argv[3]) if len(sys.argv) > 3 else 36)
