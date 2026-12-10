# Úvod do mediálních studií — web skript

Statický web vygenerovaný ze skript ve Wordu (`zdroj/skripta.docx`).
Žádný framework: jen HTML, jedno CSS a obrázky. JavaScript slouží jen ke zvětšení obrázků po kliknutí a na úvodní stránce ke zvýraznění aktuálního místa v boční navigaci.

## Struktura

- `index.html` – na počítači celý text na jedné stránce s boční navigací; na mobilu (okno užší než asi 1090 px) titulní strana s obsahem a úvodem, kapitoly se otevírají jako samostatné stránky
- `01-….html` až `12-….html` – jedna stránka na kapitolu
- `literatura.html` – četba ze všech kapitol podle úrovní (sestavuje se automaticky ze sekcí četby)
- `rejstrik.html` – jmenný a věcný rejstřík
- `assets/style.css` – veškerý vzhled; `assets/site.js` – zvětšení obrázků po kliknutí
- `img/` – obrázky vytažené z dokumentu (zmenšené)
- `tools/build.py` – skript, který web znovu sestaví z .docx
- `zdroj/` – sem patří zdrojový dokument `skripta.docx` (do repozitáře se nenahrává, viz `.gitignore`)

## Úprava textu

1. Upravte skripta ve Wordu a uložte je jako `zdroj/skripta.docx`.
2. Spusťte `python3 tools/build.py` (potřebuje `pandoc` a Python balíčky `beautifulsoup4`, `Pillow`).
3. Změny nahrajte na GitHub.

Datum v patičce se mění v `tools/build.py` (proměnná `UPDATED`).

## Rejstřík

Hesla jsou v `tools/rejstrik.txt` (sekce `[jmena]` a `[pojmy]`), jeden řádek = jedno heslo:
`Heslo = vzor|vzor`. Vzor stačí jako kmen slova („Baudrillard“ najde i „Baudrillardovi“),
čímž se obchází české skloňování. Odkazy na kapitoly a podkapitoly se dopočítají při sestavení;
heslo, které se v textu nenajde, skript vypíše.

Struktura dokumentu, se kterou skript počítá: Nadpis 1 = část („Část první“),
Nadpis 2 = kapitola („1. Komunikace a média“), Nadpis 3 = podkapitola.
Obrázek s popiskem „Jméno. Zdroj: …“ za ním se zobrazí jako obrázek s popiskem;
obrázky užší než cca 9 cm se berou jako portréty a zobrazí se na okraji.

## Zveřejnění přes GitHub Pages

1. Na GitHubu založte nový repozitář a nahrajte do něj obsah této složky.
2. V repozitáři otevřete *Settings → Pages*.
3. V části *Build and deployment* zvolte *Deploy from a branch*, větev `main` a složku `/ (root)`.
4. Po minutě až dvou bude web na adrese `https://<uživatel>.github.io/<repozitář>/`.

## Výhrada proti AI tréninku a indexaci

- `robots.txt` – zákaz pro jmenované AI roboty a (`User-agent: *`) pro všechny ostatní včetně vyhledávačů
- `.well-known/tdmrep.json` – výhrada vytěžování podle TDM Reservation Protocol pro celý web
- každá stránka má v `<head>` `<meta name="robots" content="noindex, nofollow">` a `<meta name="tdm-reservation" content="1">`;
  tagy vkládá šablona v `tools/build.py` (funkce `page`), takže je mají i nově vygenerované stránky
- HTTP hlavičky (`TDM-Reservation`, `X-Robots-Tag`) GitHub Pages nastavit neumí

Pozor: web běží jako projektová stránka na `vlcekmir.github.io/uvod-do-medialnich-studii/`.
Roboti hledají `robots.txt` a `.well-known/tdmrep.json` jen v kořeni domény (`vlcekmir.github.io/…`),
soubory v tomto repozitáři proto fungují až po přesunu webu na vlastní doménu nebo do repozitáře `vlcekmir.github.io`.
Účinné jsou zatím meta tagy ve stránkách.
