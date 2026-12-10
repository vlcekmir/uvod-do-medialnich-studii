#!/usr/bin/env python3
"""Sestaví statický web ze skript (Word .docx).

Použití:
    python3 tools/build.py [zdroj/skripta.docx] [výstupní složka]

Výchozí: zdroj/skripta.docx -> kořen repozitáře (index.html, kapitoly, img/).
Potřebuje: pandoc, Python balíčky beautifulsoup4 a Pillow.
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "zdroj" / "skripta.docx"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT

PORTRAIT_MAX_IN = 3.5          # obrázky užší než tohle (v palcích ve Wordu) = portrét na okraji
# Ruční umístění obrázků podle začátku popisku (má přednost před pravidlem šířky):
#   "portrait" = na okraji vedle textu, "center" = menší, doprostřed, "wide" = přes celou šířku textu
PLACEMENT = {
    "Peter L. Berger": "portrait",
    "Thomas Luckmann": "portrait",
    "Gaye Tuchman": "portrait",
    "David Morley": "portrait",
    "Edward S. Herman": "portrait",
    "Brooke Erin Duffy": "portrait",
    "Fotorealistická fotka z avatara": "center",
}
MAX_PX_WIDE, MAX_PX_PORTRAIT = 1400, 640
BAD_ALT = re.compile(r"Obsah generovaný pomocí AI|Není k dispozici|^!?\d+ |^\d{5,}_")
URL = re.compile(r"(https?://[^\s,;)]+)")


def slugify(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def width_in(img):
    m = re.search(r"width:([\d.]+)in", img.get("style", ""))
    return float(m.group(1)) if m else 6.5


# ---------------------------------------------------------------- převod
tmp = Path(tempfile.mkdtemp())
subprocess.run(["pandoc", str(SRC), "-t", "html", "--wrap=none",
                f"--extract-media={tmp}", "-o", str(tmp / "doc.html")], check=True)
soup = BeautifulSoup((tmp / "doc.html").read_text(encoding="utf-8"), "html.parser")

# prázdné nadpisy a odstavce pryč
for el in soup.find_all(["h1", "h2", "h3", "p"]):
    if not el.get_text(strip=True) and not el.find("img"):
        el.decompose()

# ---------------------------------------------------------------- obrázky
img_out = OUT / "img"
if img_out.exists():
    shutil.rmtree(img_out)
img_out.mkdir(parents=True)


def export_image(img, portrait):
    src = Path(img["src"])
    im = Image.open(src)
    limit = MAX_PX_PORTRAIT if portrait else MAX_PX_WIDE
    name = src.name
    if getattr(im, "is_animated", False):
        shutil.copy(src, img_out / name)
        return name, im.size
    if im.width > limit:
        im = im.resize((limit, round(im.height * limit / im.width)), Image.LANCZOS)
    # velké PNG fotky bez průhlednosti -> JPEG
    opaque = im.mode in ("RGB", "L") or (im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 255)
    if src.suffix.lower() == ".png" and src.stat().st_size > 250_000 and opaque:
        name = src.stem + ".jpg"
        im.convert("RGB").save(img_out / name, quality=82, optimize=True)
    elif src.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(img_out / name, quality=82, optimize=True)
    else:
        im.save(img_out / name, optimize=True)
    return name, im.size


def caption_from(nodes):
    """Popisek: „Jméno. Zdroj: …“ -> jméno normálně, zdroj drobně, URL jako odkazy."""
    cap = soup.new_tag("figcaption")
    for n in nodes:
        cap.append(n)
    text = cap.decode_contents().strip()
    m = re.search(r"Zdroj:", text)
    if m:
        head, tail = text[:m.start()].rstrip(), text[m.start():]
        # zdroj: odkazy z holých URL (jen mimo existující <a>)
        tail_soup = BeautifulSoup(tail, "html.parser")
        for s in list(tail_soup.find_all(string=True)):
            if s.parent.name != "a" and URL.search(s):
                pieces = URL.split(str(s))  # liché položky = URL
                frag = BeautifulSoup("".join(
                    f'<a href="{html.escape(x)}">{html.escape(x)}</a>' if i % 2 else html.escape(x, quote=False)
                    for i, x in enumerate(pieces)), "html.parser")
                s.replace_with(frag)
        text = (f'<span class="cap">{head}</span> ' if head else "") + f'<span class="src">{tail_soup}</span>'
    cap.clear()
    cap.append(BeautifulSoup(text, "html.parser"))
    plain = BeautifulSoup(text, "html.parser").find(class_="cap")
    plain = plain or cap
    return cap, plain.get_text(" ", strip=True).rstrip(" .:")


def is_caption_text(nodes):
    t = "".join(n.get_text() if isinstance(n, Tag) else str(n) for n in nodes).strip()
    first = next((n for n in nodes if not (isinstance(n, NavigableString) and not n.strip())), None)
    return bool(t) and ("Zdroj:" in t or (isinstance(first, Tag) and first.name == "strong"))


# obrázek s popiskem oddělený od okolního textu jen zalomením řádku (Shift+Enter):
#  - v nadpisu: „Nadpis<br>[obr] Popisek“ -> nadpis + nový odstavec s obrázkem
#  - v odstavci: „[obr] Popisek<br>Text…“ -> odstavec s obrázkem + nový odstavec s textem
for el in list(soup.find_all(["h1", "h2", "h3", "h4", "p"])):
    img, br = el.find("img", recursive=False), el.find("br", recursive=False)
    if not img or not br:
        continue
    in_heading = el.name != "p"
    if not in_heading and img not in br.find_previous_siblings():
        continue
    after = [n.extract() for n in list(br.next_siblings)]
    br.extract()
    np_ = soup.new_tag("p")
    for n in after:
        np_.append(n)
    if np_.get_text(strip=True) or np_.find("img"):
        el.insert_after(np_)

# odstavec s více obrázky, kde každý má vlastní popisek („[obr] Jméno. Zdroj: … [obr] Jméno. Zdroj: …“)
# -> rozdělit na samostatné odstavce
for p in list(soup.find_all("p")):
    imgs = p.find_all("img", recursive=False)
    if len(imgs) < 2 or p.get_text().count("Zdroj:") < 2:
        continue
    segments, cur = [], []
    for c in list(p.children):
        if isinstance(c, Tag) and c.name == "img" and cur:
            segments.append(cur)
            cur = []
        cur.append(c.extract())
    segments.append(cur)
    for seg in segments:
        np_ = soup.new_tag("p")
        for c in seg:
            np_.append(c)
        p.insert_before(np_)
    p.decompose()

for p in list(soup.find_all("p")):
    if not p.find("img", recursive=False) or p.parent is None:
        continue
    children = list(p.children)
    imgs = [c for c in children if isinstance(c, Tag) and c.name == "img"]
    rest = [c for c in children if c not in imgs]
    has_text = any((isinstance(c, Tag) and c.get_text(strip=True)) or (isinstance(c, NavigableString) and c.strip()) for c in rest)

    cap_nodes, body_nodes = [], []
    if has_text:
        if is_caption_text(rest):
            cap_nodes = [c.extract() for c in rest]
        else:
            body_nodes = rest
    else:
        nxt = p.find_next_sibling()
        if nxt is not None and nxt.name == "p" and not nxt.find("img") and (
                (len(nxt.get_text()) < 600 and is_caption_text(list(nxt.children)))
                or len(nxt.get_text(strip=True)) < 140):
            cap_nodes = [c.extract() for c in list(nxt.children)]
            nxt.decompose()

    caption, cap_plain = (caption_from(cap_nodes) if cap_nodes else (None, ""))
    if len(imgs) > 1:
        kind = "row"
    else:
        kind = "portrait" if width_in(imgs[0]) < PORTRAIT_MAX_IN else "wide"
        norm = " ".join(cap_plain.split())  # i nezlomitelné mezery z Wordu
        kind = next((v for k, v in PLACEMENT.items() if norm.startswith(k)), kind)
    fig = soup.new_tag("figure", attrs={"class": kind})
    for im in imgs:
        name, (w, h) = export_image(im, kind in ("portrait", "center"))
        alt = im.get("alt", "")
        if not alt or BAD_ALT.search(alt):
            alt = cap_plain
        new = soup.new_tag("img", attrs={"src": f"img/{name}", "alt": alt, "width": w, "height": h, "loading": "lazy"})
        if len(imgs) > 1:
            new["style"] = f"--w:{width_in(im):.2f}"
        fig.append(new)
    if caption:
        fig.append(caption)

    # obrázek v citaci (blockquote) vytáhnout ven
    anchor = p.parent if p.parent.name == "blockquote" and len(p.parent.find_all("p")) == 1 else p
    anchor.insert_before(fig)
    if body_nodes:
        np_ = soup.new_tag("p")
        for c in body_nodes:
            np_.append(c.extract())
        anchor.insert_before(np_)
    anchor.decompose()

# ---------------------------------------------------------------- členění
body = soup  # top-level sekvence prvků
parts, chapters, intro = [], [], []
current_part, current = None, None
for el in list(body.children):
    if isinstance(el, NavigableString):
        continue
    if el.name == "h1":
        if current_part is None and not parts and not chapters and el.get_text(strip=True).startswith("Úvod do"):
            continue  # titul dokumentu
        current_part = {"title": el.get_text(strip=True), "intro": [], "chapters": []}
        parts.append(current_part)
        current = None
        continue
    if el.name == "h2":
        title = el.get_text(strip=True)
        m = re.match(r"(\d+)\.\s*(.+)", title)
        if m:
            current = {"num": int(m.group(1)), "title": m.group(2), "part": current_part, "body": []}
            chapters.append(current)
            current_part["chapters"].append(current)
        else:
            current = {"num": 0, "title": title, "part": None, "body": intro}
        continue
    if current is not None:
        current["body"].append(el)
    elif current_part is not None:
        current_part["intro"].append(el)
    else:
        intro.append(el)  # titulní řádky (Zpracoval, místo, rok)

meta_lines = []
while intro and intro[0].name == "p" and not intro[0].find("a") and len(intro[0].get_text()) < 120:
    meta_lines.append(intro.pop(0).get_text(strip=True))

for ch in chapters:
    ch["slug"] = f"{ch['num']:02d}-{slugify(ch['title'])}"


def render_body(elements, prefix="", shift=0):
    """Nadpisy h3/h4 -> h2/h3 (s posunem `shift`) a s kotvami; sekce četby označit."""
    out, toc, used = [], [], set()
    reading = False
    for el in elements:
        el = BeautifulSoup(str(el), "html.parser").find()
        if el.name in ("h3", "h4"):
            top = el.name == "h3"
            text = el.get_text(" ", strip=True)
            sid = prefix + (slugify(text) or "sekce")
            while sid in used:
                sid += "-2"
            used.add(sid)
            el.name = f"h{(2 if top else 3) + shift}"
            el["id"] = sid
            if top:
                toc.append((sid, text))
                was = reading
                reading = bool(re.match(r"(Četba|Zdroje)", text))
                if was:
                    out.append("</section>")
                if reading:
                    out.append('<section class="reading">')
        out.append(str(el))
    if reading:
        out.append("</section>")
    html_ = "\n".join(out)
    # první odstavec = perex
    html_ = re.sub(r"^<p>", '<p class="lead">', html_, count=1)
    return html_, toc


# ---------------------------------------------------------------- šablona
SITE = "Úvod do mediálních studií"
# řádek v patičce všech stránek – při každé větší aktualizaci textu upravte
UPDATED = "Aktualizováno 10. 12. 2026 – zveřejněná kompletní verze textu a rozeslaná studujícím."


def page(title, main, desc="", body_class="", script=""):
    full_title = SITE if title == SITE else f"{title} — {SITE}"
    return f"""<!DOCTYPE html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="robots" content="noindex, nofollow">
<meta name="tdm-reservation" content="1">
<link rel="stylesheet" href="assets/style.css">
<script src="assets/site.js" defer></script>
</head>
<body class="{body_class}">
<header class="site">
  <a class="home" href="index.html">{SITE}</a>
  <a class="to-contents" href="index.html#obsah">Obsah</a>
</header>
{main}
<footer class="site">
  <p>{html.escape(" · ".join(meta_lines))}</p>
  <p class="updated">{html.escape(UPDATED)}</p>
</footer>
{script}
</body>
</html>
"""


def toc_block(toc):
    items = [f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in toc]
    return f'<nav class="toc" aria-label="V této kapitole"><p class="label">V této kapitole</p><ol>{"".join(items)}</ol></nav>'


def ch_link(ch, cls):
    label = "Předchozí" if cls == "prev" else "Další"
    num = f'{ch["num"]}. ' if ch["num"] else ""
    return (f'<a class="{cls}" href="{ch["slug"]}.html"><span class="label">{label}</span>'
            f'<span>{num}{html.escape(ch["title"])}</span></a>')


# ---------------------------------------------------------------- přílohy: literatura a rejstřík
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prilohy  # noqa: E402

by_num = {ch["num"]: ch for ch in chapters}
sections = {ch["num"]: prilohy.chapter_sections(ch, render_body(ch["body"])[1]) for ch in chapters}
reading = prilohy.collect_reading(chapters)
index_data, missing = prilohy.build_index(
    prilohy.load_entries(Path(__file__).resolve().parent / "rejstrik.txt"), chapters, sections)
if missing:
    print("Hesla rejstříku, která se v textu nenašla:", ", ".join(missing))

APPX = [{"num": None, "slug": "literatura", "title": "Literatura"},
        {"num": None, "slug": "rejstrik", "title": "Rejstřík"}]
# odkazy pro samostatné stránky (mobil) a pro celý text na úvodní stránce (počítač)
pages_ch = lambda n: f'{by_num[n]["slug"]}.html'  # noqa: E731
pages_sec = lambda n, sid: pages_ch(n) + (f"#{sid}" if sid else "")  # noqa: E731
full_ch = lambda n: f"#kapitola-{n}"  # noqa: E731
full_sec = lambda n, sid: f"#k{n}-{sid}" if sid else full_ch(n)  # noqa: E731
APPX[0]["pages"] = prilohy.render_reading(reading, pages_ch)
APPX[0]["full"] = prilohy.render_reading(reading, full_ch)
APPX[1]["pages"] = prilohy.render_index(index_data, pages_sec)
APPX[1]["full"] = prilohy.render_index(index_data, full_sec)

for i, ap in enumerate(APPX):
    prev_ = ch_link(chapters[-1] if i == 0 else APPX[i - 1], "prev")
    next_ = ch_link(APPX[i + 1], "next") if i + 1 < len(APPX) else ""
    main = f"""<main class="chapter appendix">
<p class="kicker">Přílohy</p>
<h1>{ap['title']}</h1>
<article>
{ap['pages']}
</article>
<nav class="pager">{prev_}{next_}</nav>
</main>"""
    (OUT / f"{ap['slug']}.html").write_text(page(ap["title"], main), encoding="utf-8")

# ---------------------------------------------------------------- kapitoly
for i, ch in enumerate(chapters):
    content, toc = render_body(ch["body"])
    part = ch["part"]
    part_intro = ""
    if part["chapters"][0] is ch and part["intro"]:
        part_intro = ('<aside class="part-intro"><p class="label">Úvod k části</p>'
                      + "\n".join(str(e) for e in part["intro"]) + "</aside>")
    prev_ = ch_link(chapters[i - 1], "prev") if i > 0 else '<a class="prev" href="index.html"><span class="label">Předchozí</span><span>Úvod</span></a>'
    next_ = ch_link(chapters[i + 1], "next") if i + 1 < len(chapters) else ch_link(APPX[0], "next")
    main = f"""<main class="chapter">
<p class="kicker">{html.escape(part['title'])} · Kapitola {ch['num']}</p>
<h1>{html.escape(ch['title'])}</h1>
{part_intro}
{toc_block(toc)}
<article>
{content}
</article>
<nav class="pager">{prev_}{next_}</nav>
</main>"""
    (OUT / f"{ch['slug']}.html").write_text(page(ch["title"], main), encoding="utf-8")

# ---------------------------------------------------------------- úvodní stránka
# Mobil: obsah + úvod, kapitoly na samostatných stránkách.
# Počítač (CSS ≥ 64rem): boční navigace + celý text na jedné stránce.
intro_html, intro_toc = render_body(intro)
toc_parts = []
for part in parts:
    lis = "".join(
        f'<li><a href="{c["slug"]}.html"><span class="num">{c["num"]}</span>{html.escape(c["title"])}</a></li>'
        for c in part["chapters"])
    toc_parts.append(f'<section><h3>{html.escape(part["title"])}</h3><ol>{lis}</ol></section>')
toc_parts.append('<section><h3>Přílohy</h3><ol>' + "".join(
    f'<li><a href="{a["slug"]}.html"><span class="num"></span>{a["title"]}</a></li>' for a in APPX) + '</ol></section>')

full, side = [], []
for pi, part in enumerate(parts, 1):
    pid = f"cast-{pi}"
    part_intro = "\n".join(str(e) for e in part["intro"])
    full.append(f'<section class="part" id="{pid}"><p class="part-title">{html.escape(part["title"])}</p>'
                + (f'<div class="part-intro">{part_intro}</div>' if part_intro else "") + "</section>")
    side.append(f'<li class="side-part"><a href="#{pid}">{html.escape(part["title"])}</a></li>')
    for ch in part["chapters"]:
        cid = f"kapitola-{ch['num']}"
        content, toc = render_body(ch["body"], prefix=f"k{ch['num']}-", shift=1)
        full.append(f"""<section class="full-chapter" id="{cid}">
<p class="kicker">Kapitola {ch['num']}</p>
<h2 class="chapter-title">{html.escape(ch['title'])}</h2>
{toc_block(toc)}
{content}
</section>""")
        subs = "".join(f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in toc)
        side.append(f'<li class="side-ch"><a href="#{cid}"><span class="num">{ch["num"]}</span>'
                    f'{html.escape(ch["title"])}</a><ol>{subs}</ol></li>')

full.append('<section class="part" id="prilohy"><p class="part-title">Přílohy</p></section>')
side.append('<li class="side-part"><a href="#prilohy">Přílohy</a></li>')
for a in APPX:
    body_ = a["full"].replace("<h2", "<h3").replace("</h2>", "</h3>")
    full.append(f'<section class="full-chapter appendix" id="{a["slug"]}">'
                f'<h2 class="chapter-title">{a["title"]}</h2>{body_}</section>')
    subs = ""
    if a["slug"] == "rejstrik":
        subs = '<ol><li><a href="#jmena">Jmenný rejstřík</a></li><li><a href="#pojmy">Věcný rejstřík</a></li></ol>'
    side.append(f'<li class="side-ch"><a href="#{a["slug"]}"><span class="num"></span>{a["title"]}</a>{subs}</li>')

first = chapters[0]
main = f"""<div class="home-layout">
<nav class="sidebar desktop-only" aria-label="Obsah">
<p class="label">Obsah</p>
<ol>
<li class="side-ch"><a href="#uvod"><span class="num">0</span>Úvod</a><ol>{"".join(f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in intro_toc)}</ol></li>
{"".join(side)}
</ol>
</nav>
<main class="home">
<h1>{SITE}</h1>
<p class="meta">{"<br>".join(html.escape(l) for l in meta_lines)}</p>
<nav id="obsah" class="contents mobile-only" aria-label="Obsah">
<h2>Obsah</h2>
<ol class="intro-link"><li><a href="#uvod"><span class="num">0</span>Úvod</a></li></ol>
{"".join(toc_parts)}
</nav>
<article id="uvod">
<h2 class="section-title">Úvod</h2>
{intro_html}
</article>
<nav class="pager mobile-only"><span></span>{ch_link(first, "next")}</nav>
<div class="full-text desktop-only">
{"".join(full)}
</div>
</main>
</div>"""
script = """<script>
/* zvýraznění aktuální kapitoly a podkapitoly v boční navigaci */
(function () {
  var side = document.querySelector('.sidebar');
  if (!side || !window.matchMedia) return;
  var links = [].slice.call(side.querySelectorAll('a[href^="#"]'));
  var items = links.map(function (a) { return [a, document.getElementById(a.hash.slice(1))]; })
                   .filter(function (x) { return x[1]; });
  var current = null, ticking = false;
  function update() {
    ticking = false;
    if (getComputedStyle(side).display === 'none') return;
    var hit = null;
    for (var i = 0; i < items.length; i++) {
      if (items[i][1].getBoundingClientRect().top < 140) hit = items[i][0]; else break;
    }
    if (hit === current) return;
    side.querySelectorAll('.current, .open').forEach(function (el) { el.classList.remove('current', 'open'); });
    current = hit;
    if (!hit) return;
    hit.classList.add('current');
    var ch = hit.closest('.side-ch');
    if (ch) ch.classList.add('open');
    var r = hit.getBoundingClientRect(), s = side.getBoundingClientRect();
    if (r.top < s.top + 40 || r.bottom > s.bottom - 40) side.scrollTop += r.top - s.top - s.height / 3;
  }
  window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
  window.addEventListener('resize', update);
  update();
})();
</script>"""
(OUT / "index.html").write_text(page(SITE, main, "Skripta ke kurzu Úvod do mediálních studií.", "home-page", script), encoding="utf-8")
(OUT / ".nojekyll").write_text("")
shutil.rmtree(tmp)
print(f"Hotovo: {len(chapters)} kapitol, {len(list(img_out.iterdir()))} obrázků -> {OUT}")
