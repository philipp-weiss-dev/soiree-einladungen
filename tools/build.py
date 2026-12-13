"""Builds the GitHub Pages site: the app plus one preview page and preview image per event.

WhatsApp and other messengers do not run JavaScript, so each event gets its own static page
(/e/CODE/) with Open Graph tags and a title image. The page forwards visitors to the app (/#CODE).

Usage: python tools/build.py OUT_DIR
"""
import datetime as dt
import hashlib
import html
import json
import random
import shutil
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

PROJECT = "soiree-einladungen"
BASE = "https://philipp-weiss-dev.github.io/soiree-einladungen/"
ROOT = Path(__file__).resolve().parent.parent
FONTS = Path(__file__).resolve().parent / "fonts"
OCC = {"silvester": "Silvester", "geburtstag": "Geburtstag", "dinner": "Dinner", "sommer": "Gartenfest", "eigen": "Einladung"}
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


# ---------- Firestore (public read via REST) ----------
def fs_value(v):
    if "stringValue" in v: return v["stringValue"]
    if "integerValue" in v: return int(v["integerValue"])
    if "doubleValue" in v: return v["doubleValue"]
    if "booleanValue" in v: return v["booleanValue"]
    if "nullValue" in v: return None
    if "mapValue" in v: return {k: fs_value(x) for k, x in v["mapValue"].get("fields", {}).items()}
    if "arrayValue" in v: return [fs_value(x) for x in v["arrayValue"].get("values", [])]
    return None


def fetch_events():
    url = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/events?pageSize=300"
    out, token = [], None
    while True:
        u = url + (f"&pageToken={token}" if token else "")
        with urllib.request.urlopen(u, timeout=30) as r:
            data = json.load(r)
        for d in data.get("documents", []):
            ev = {k: fs_value(v) for k, v in d.get("fields", {}).items()}
            ev["code"] = d["name"].rsplit("/", 1)[1]
            out.append(ev)
        token = data.get("nextPageToken")
        if not token:
            return out


# ---------- text helpers ----------
def fmt_date(s):
    try:
        d = dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return ""
    return f"{DAYS[d.weekday()]}, {d.day}. {MONTHS[d.month - 1]} {d.year}"


def when_line(ev):
    parts = [fmt_date(ev.get("date"))]
    if ev.get("time"): parts.append(f"{ev['time']} Uhr")
    return " · ".join(p for p in parts if p)


def clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + " …"


def texts(ev):
    t = ev.get("texts") or {}
    title = clip(ev.get("title") or "Einladung", 80)
    host = clip(ev.get("hostName") or "", 50)
    og_title = f"{title} · Einladung von {host}" if host else f"{title} · Einladung"
    bits = [when_line(ev)]
    if ev.get("loc"): bits.append(clip(ev["loc"], 60))
    head = " · ".join(b for b in bits if b)
    body = clip(t.get("invite"), 150)
    desc = " – ".join(x for x in [head, body] if x) + " Jetzt zusagen!"
    return title, host, og_title, desc


# ---------- preview image ----------
def font(name, size, weight=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        try: f.set_variation_by_axes([weight])
        except Exception: pass
    return f


def hexrgb(h, fb=(220, 194, 142)):
    try:
        h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return fb


def fit(draw, text, name, weight, max_w, start, minimum):
    s = start
    while s > minimum:
        f = font(name, s, weight)
        if draw.textlength(text, font=f) <= max_w: return f, [text]
        s -= 4
    # wrap onto two lines at the smallest size
    f = font(name, minimum, weight)
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= max_w or not cur: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur)
    if len(lines) > 2: lines = [lines[0], clip(" ".join(lines[1:]), 40)]
    return f, lines


def render(ev, path):
    S = 2  # draw at 2x, then downscale for smooth edges
    W, H = 1200 * S, 630 * S
    acc = hexrgb((ev.get("theme") or {}).get("acc"))
    rnd = random.Random(ev.get("code", "x"))
    img = Image.new("RGB", (W, H), (15, 13, 21))

    # glow and bokeh
    glow = Image.new("RGB", (W, H), (0, 0, 0)); g = ImageDraw.Draw(glow)
    g.ellipse((W * .55, -H * .5, W * 1.35, H * .7), fill=tuple(int(c * .35) for c in acc))
    g.ellipse((-W * .3, H * .55, W * .45, H * 1.6), fill=(46, 30, 66))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(160 * S)), .9)
    dots = Image.new("RGB", (W, H), (0, 0, 0)); dd = ImageDraw.Draw(dots)
    for _ in range(140):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H); r = rnd.choice([1, 1, 1.5, 2, 3]) * S
        c = rnd.choice([acc, (255, 241, 208), (255, 255, 255), (232, 180, 174)]); k = rnd.uniform(.35, 1)
        dd.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v * k) for v in c))
    for _ in range(10):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H); r = rnd.uniform(30, 70) * S
        dd.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v * .12) for v in acc))
    img = ImageChops.lighter(img, dots.filter(ImageFilter.GaussianBlur(1.2 * S)))

    d = ImageDraw.Draw(img)
    # card with shadow
    cw, ch = 760 * S, 520 * S; cx, cy = (W - cw) // 2, (H - ch) // 2 + 6 * S
    sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle((cx + 10 * S, cy + 30 * S, cx + cw + 10 * S, cy + ch + 34 * S), 12 * S, fill=170)
    img.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(28 * S)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((cx, cy, cx + cw, cy + ch), 10 * S, fill=(248, 242, 228))
    # paper grain
    grain = Image.effect_noise((cw, ch), 18).point(lambda v: 128 + (v - 128) // 3)
    paper = img.crop((cx, cy, cx + cw, cy + ch)); paper = Image.blend(paper, Image.merge("RGB", (grain,) * 3), .06)
    m = Image.new("L", (cw, ch), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), 10 * S, fill=255)
    img.paste(paper, (cx, cy), m); d = ImageDraw.Draw(img)
    gold, gold2 = (194, 160, 101), (217, 192, 138)
    i1 = 18 * S; d.rectangle((cx + i1, cy + i1, cx + cw - i1, cy + ch - i1), outline=gold, width=2 * S)
    i2 = 25 * S; d.rectangle((cx + i2, cy + i2, cx + cw - i2, cy + ch - i2), outline=gold2, width=1 * S)

    title, host, _, _ = texts(ev)
    occ = OCC.get(ev.get("occ"), "Einladung")
    mid = W // 2
    k = font("Manrope.ttf", 22 * S, 700); kt = f"{occ} · Einladung" if occ != "Einladung" else "Einladung"
    tf, lines = fit(d, title, "Cormorant.ttf", 600, cw - 120 * S, 92 * S, 60 * S)
    lh = int(tf.size * 1.04)
    df = font("Cormorant.ttf", 34 * S, 600); lf = font("Manrope.ttf", 24 * S, 500); hf = font("Cormorant-Italic.ttf", 36 * S, 600)
    rows = [("k", 34 * S), ("orn", 44 * S)] + [("t", lh)] * len(lines) + [("gap", 14 * S)]
    if when_line(ev): rows.append(("d", 46 * S))
    if ev.get("loc"): rows.append(("l", 38 * S))
    if host: rows += [("gap", 12 * S), ("h", 46 * S)]
    total = sum(h for _, h in rows)
    y = cy + (ch - 40 * S - total) // 2  # leave room for the seal at the bottom edge
    ti = 0
    for kind, h in rows:
        c = y + h // 2
        if kind == "k": d.text((mid, c), kt, font=k, fill=(138, 109, 59), anchor="mm")
        elif kind == "orn":
            d.line((mid - 90 * S, c, mid - 20 * S, c), fill=(176, 144, 79), width=2 * S); d.line((mid + 20 * S, c, mid + 90 * S, c), fill=(176, 144, 79), width=2 * S)
            r = 8 * S; d.polygon([(mid, c - r), (mid + r * .45, c), (mid, c + r), (mid - r * .45, c)], fill=(176, 144, 79))
        elif kind == "t": d.text((mid, c), lines[ti], font=tf, fill=(36, 28, 43), anchor="mm"); ti += 1
        elif kind == "d": d.text((mid, c), clip(when_line(ev), 60), font=df, fill=(42, 34, 48), anchor="mm")
        elif kind == "l": d.text((mid, c), clip(ev["loc"], 52), font=lf, fill=(90, 79, 96), anchor="mm")
        elif kind == "h": d.text((mid, c), f"– {host}", font=hf, fill=(58, 47, 64), anchor="mm")
        y += h
    # wax seal at the bottom edge of the card
    sr = 48 * S; sx, sy = mid, cy + ch - 8 * S
    ss = Image.new("L", (W, H), 0); ImageDraw.Draw(ss).ellipse((sx - sr + 4 * S, sy - sr + 10 * S, sx + sr + 4 * S, sy + sr + 10 * S), fill=150)
    img.paste((0, 0, 0), (0, 0), ss.filter(ImageFilter.GaussianBlur(10 * S))); d = ImageDraw.Draw(img)
    d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(109, 24, 36))
    for i in range(sr - 4 * S, 0, -2):
        t = i / sr; o = int((1 - t) * 14 * S)  # highlight drifts up-left
        c = (int(176 - 62 * t), int(58 - 30 * t), int(71 - 32 * t))
        d.ellipse((sx - i - o, sy - i - o, sx + i - o, sy + i - o), fill=c)
    d.ellipse((sx - sr * .62, sy - sr * .62, sx + sr * .62, sy + sr * .62), outline=(140, 34, 48), width=3 * S)  # embossed ring, no letter

    img = img.resize((1200, 630), Image.LANCZOS)
    img.save(path, "JPEG", quality=86, optimize=False, progressive=True)


# ---------- pages ----------
def page(ev, img_url):
    title, host, og_title, desc = texts(ev)
    code = ev["code"]; url = f"{BASE}e/{code}/"
    e = lambda s: html.escape(s, quote=True)
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(og_title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Soirée Einladungen">
<meta property="og:locale" content="de_DE">
<meta property="og:url" content="{e(url)}">
<meta property="og:title" content="{e(og_title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{e(img_url)}">
<meta property="og:image:secure_url" content="{e(img_url)}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e('Einladung: ' + title)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0f0d15">
<meta http-equiv="refresh" content="0;url=../../#{code}">
<script>location.replace('../../#{code}')</script>
</head><body style="margin:0;background:#0f0d15;color:#f4eee3;font:16px system-ui;display:grid;place-items:center;min-height:100vh">
<a href="../../#{code}" style="color:#dcc28e">Zur Einladung</a>
</body></html>
"""


GENERIC = {"code": "SOIREE", "title": "Du bist eingeladen", "occ": "eigen", "texts": {"invite": "Öffne deine Einladung, sag zu und trag dich in die Mitbringliste ein."}}


def main(out):
    out = Path(out)
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy(ROOT / "index.html", out / "index.html")
    shutil.copy(ROOT / "404.html", out / "404.html")
    (out / ".nojekyll").write_text("")
    render(GENERIC, out / "og.jpg")
    events = fetch_events()
    for ev in events:
        code = ev["code"]
        if not code.isalnum(): continue
        d = out / "e" / code; d.mkdir(parents=True, exist_ok=True)
        render(ev, d / "og.jpg")
        v = hashlib.sha1((d / "og.jpg").read_bytes()).hexdigest()[:10]
        (d / "index.html").write_text(page(ev, f"{BASE}e/{code}/og.jpg?v={v}"), encoding="utf-8")
    print(f"{len(events)} Events, Seiten gebaut in {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_site")
