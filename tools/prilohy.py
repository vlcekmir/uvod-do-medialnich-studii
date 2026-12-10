"""Přílohy webu: souhrnná literatura a rejstřík (jmenný a věcný).

Používá tools/build.py. Rejstřík se sestavuje ze seznamu hesel v tools/rejstrik.txt.
"""
import html
import re
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, Tag

# ---------------------------------------------------------------- české řazení
_ALPHABET = ["a", "b", "c", "č", "d", "e", "f", "g", "h", "ch", "i", "j", "k", "l", "m", "n", "o",
             "p", "q", "r", "ř", "s", "š", "t", "u", "v", "w", "x", "y", "z", "ž"]
_RANK = {ch: i for i, ch in enumerate(_ALPHABET)}
_KEEP = set("čřšž")  # samostatná písmena; ostatní diakritika se při řazení ignoruje


def _base(c):
    if c in _KEEP:
        return c
    return unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode() or c


def cz_key(text):
    t = text.lower()
    out, i = [], 0
    while i < len(t):
        if t[i:i + 2] == "ch":
            out.append(_RANK["ch"] + 1)
            i += 2
            continue
        b = _base(t[i])
        if b in _RANK:
            out.append(_RANK[b] + 1)
        elif b.isdigit():
            out.append(0)
        i += 1
    return (out, t)


def cz_letter(text):
    t = text.strip().lower()
    if t.startswith("ch"):
        return "Ch"
    b = _base(t[0]) if t else "#"
    return b.upper() if b in _RANK else "#"


# ---------------------------------------------------------------- literatura
READING_GROUPS = [
    ("Klíčová", ["Klíčová"]),
    ("Základní", ["Základní"]),
    ("Rozšiřující", ["Rozšiřující"]),
    ("Doporučená", ["Doporučená"]),
    ("Další četba", [None, "Další četba"]),
    ("Zdroje citací a zmíněné zdroje", ["Zdroje citací", "Zmíněné zdroje"]),
    ("Promítané ukázky", ["Promítané ukázky"]),
]


def collect_reading(chapters):
    """Položky četby ze všech kapitol: {skupina: {normalizovaný text: [html, {čísla kapitol}]}}."""
    groups = {g: {} for g, _ in READING_GROUPS}
    label_to_group = {lab: g for g, labs in READING_GROUPS for lab in labs}
    for ch in chapters:
        in_reading, label = False, None
        for el in ch["body"]:
            if not isinstance(el, Tag):
                continue
            if el.name == "h3":
                in_reading = bool(re.match(r"(Četba|Zdroje)", el.get_text(strip=True)))
                label = None
                continue
            if not in_reading:
                continue
            txt = el.get_text(" ", strip=True)
            if el.name == "p" and txt.endswith(":") and len(txt) < 40:
                label = txt.rstrip(":").strip()
                continue
            if el.name in ("ul", "ol"):
                group = label_to_group.get(label, "Zdroje citací a zmíněné zdroje" if label else "Bez určené úrovně")
                for li in el.find_all("li", recursive=False):
                    inner = li.decode_contents().strip()
                    inner = re.sub(r"^<p>(.*)</p>$", r"\1", inner, flags=re.S)
                    key = " ".join(li.get_text(" ", strip=True).split())
                    item = groups[group].setdefault(key, [inner, set()])
                    item[1].add(ch["num"])
    return groups


def render_reading(groups, ch_href):
    out = ['<p class="appendix-note">Četba ze všech kapitol na jednom místě, rozdělená podle úrovní, '
           'jak je uvádějí jednotlivé kapitoly. U každé položky je odkaz na kapitolu, ke které patří.</p>']
    for g, _ in READING_GROUPS:
        items = groups.get(g) or {}
        if not items:
            continue
        lis = []
        for key in sorted(items, key=cz_key):
            inner, nums = items[key]
            refs = ", ".join(f'<a href="{ch_href(n)}">{n}</a>' for n in sorted(nums))
            lis.append(f'<li>{inner} <span class="refs">kap. {refs}</span></li>')
        out.append(f'<h2>{html.escape(g)}</h2><ul class="biblio">{"".join(lis)}</ul>')
    return "\n".join(out)


# ---------------------------------------------------------------- rejstřík
def load_entries(path):
    """tools/rejstrik.txt: sekce [jmena] / [pojmy], řádky „Heslo = vzor|vzor“.

    Vzor je regulární výraz hledaný od začátku slova (stačí kmen: „Baudrillard“ najde
    i „Baudrillardovi“). Vzor s velkým písmenem rozlišuje velikost písmen, jinak ne.
    """
    entries, section = {"jmena": [], "pojmy": []}, None
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[(\w+)\]", line)
        if m:
            section = m.group(1)
            continue
        head, _, pat = line.partition("=")
        pat = pat.strip()
        flags = 0 if any(c.isupper() for c in pat) else re.IGNORECASE
        entries[section].append((head.strip(), [re.compile(r"(?<!\w)(?:" + pat + ")", flags)]))
    return entries


def chapter_sections(ch, toc):
    """[(id sekce | None, nadpis, text)] — bez četby a popisků obrázků."""
    secs = [(None, ch["title"], [])]
    i, skip = 0, False
    for el in ch["body"]:
        if not isinstance(el, Tag):
            continue
        if el.name == "h3":
            sid, title = toc[i]
            i += 1
            skip = bool(re.match(r"(Četba|Zdroje)", title))
            secs.append((sid, title, []))
            continue
        if skip or el.name == "figure":
            continue
        secs[-1][2].append(el.get_text(" ", strip=True))
    return [(sid, title, " ".join(t)) for sid, title, t in secs]


def build_index(entries, chapters, sections):
    """{sekce rejstříku: [(heslo, [(číslo kapitoly, id sekce, nadpis, hlavní?)])]}"""
    result, missing = {}, []
    for part, items in entries.items():
        rows = []
        for head, regs in items:
            locs = []
            for ch in chapters:
                main = first = None
                for sid, title, text in sections[ch["num"]]:
                    if any(r.search(title) for r in regs):
                        main = main or (sid, title)
                    if not first and any(r.search(text) or r.search(title) for r in regs):
                        first = (sid, title)
                hit = main or first
                if hit:
                    locs.append((ch["num"], hit[0], hit[1], bool(main)))
            if locs:
                rows.append((head, locs))
            else:
                missing.append(head)
        result[part] = rows
    return result, missing


def render_index(index, sec_href):
    titles = {"jmena": "Jmenný rejstřík", "pojmy": "Věcný rejstřík"}
    out = ['<p class="appendix-note">Čísla odkazují na kapitoly; odkaz vede na první podkapitolu, '
           'kde se heslo objevuje. <strong>Tučně</strong> je kapitola, kde má heslo vlastní podkapitolu nebo které je přímo věnovaná.</p>']
    for part in ("jmena", "pojmy"):
        rows = sorted(index.get(part, []), key=lambda r: cz_key(r[0]))
        if not rows:
            continue
        out.append(f'<h2 id="{part}">{titles[part]}</h2><div class="index-cols">')
        letter = None
        for head, locs in rows:
            l = cz_letter(head)
            if l != letter:
                if letter:
                    out.append("</ul>")
                out.append(f'<p class="index-letter">{l}</p><ul class="index">')
                letter = l
            refs = ", ".join(
                f'<a href="{sec_href(n, sid)}" title="{html.escape(t)}">' + (f"<strong>{n}</strong>" if main else str(n)) + "</a>"
                for n, sid, t, main in locs)
            out.append(f'<li><span class="term">{html.escape(head)}</span> <span class="refs">{refs}</span></li>')
        out.append("</ul></div>")
    return "\n".join(out)
