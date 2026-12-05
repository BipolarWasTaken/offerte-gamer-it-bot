#!/usr/bin/env python3
"""Controllo live del prezzo su amazon.it (dalla pagina prodotto) prima di pubblicare.

check(asin) -> dict(ok, price, old, avail, seller_amazon, why)   ok=False se la pagina non e' leggibile
Uso da shell:  python verify.py B07MTXLFXV B0B8HY28B3
"""
import re, sys, time, html, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def _num(s):
    s = html.unescape(s or "").replace("\xa0", " ")
    m = re.search(r"(\d{1,3}(?:\.\d{3})*|\d+),(\d{2})", s)
    if not m:
        return None
    return float(m.group(1).replace(".", "") + "." + m.group(2))


def fetch(asin, tries=2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request("https://www.amazon.it/dp/%s" % asin,
                                         headers={"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9", "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(2)
    raise last


def parse(page):
    out = {"ok": False, "price": None, "old": None, "avail": None, "seller_amazon": None, "why": ""}
    if re.search(r"captcha|Robot Check|api-services-support", page[:20000], re.I) and "productTitle" not in page:
        out["why"] = "captcha"
        return out
    if "productTitle" not in page:
        out["why"] = "pagina non prodotto"
        return out
    m = re.search(r'priceToPay[^>]*>\s*<span class="a-offscreen">([^<]+)</span>', page)
    out["price"] = _num(m.group(1)) if m else None
    m = re.search(r'basisPrice[^>]*>.*?<span class="a-offscreen">([^<]+)</span>', page, re.S)
    out["old"] = _num(m.group(1)) if m else None
    out["has_cart"] = 'id="add-to-cart-button"' in page
    m = re.search(r'id="availability"[^>]*>(.*?)</div>', page, re.S)
    av = re.sub(r"<[^>]+>", " ", m.group(1)) if m else ""
    out["avail"] = re.sub(r"\s+", " ", html.unescape(av)).strip()[:60]
    m = re.search(r'id="merchantInfoFeature_feature_div"(.*?)</div>\s*</div>', page, re.S)
    mer = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))) if m else ""
    out["seller_amazon"] = ("Venditore Amazon" in mer or "Venditore  Amazon" in mer or re.search(r"Venditore\s+Amazon\b", mer) is not None) if mer else None
    out["seller"] = mer.strip()[:60]
    out["ok"] = out["price"] is not None
    if not out["ok"]:
        out["why"] = "prezzo non trovato"
    return out


def check(asin):
    try:
        return parse(fetch(asin))
    except Exception as e:
        return {"ok": False, "price": None, "old": None, "avail": None, "seller_amazon": None, "why": "rete: " + type(e).__name__}


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(a, check(a))
        time.sleep(1.5)
