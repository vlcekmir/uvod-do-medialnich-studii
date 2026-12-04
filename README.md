# Úvod do mediálních studií — web skript

Statický web vygenerovaný ze skript ve Wordu (`zdroj/skripta.docx`).
Žádný framework, žádný JavaScript: jen HTML, jedno CSS a obrázky.

## Struktura

- `index.html` – titulní strana, obsah a úvod
- `01-….html` až `12-….html` – jedna stránka na kapitolu
- `assets/style.css` – veškerý vzhled
- `img/` – obrázky vytažené z dokumentu (zmenšené)
- `tools/build.py` – skript, který web znovu sestaví z .docx
- `zdroj/` – sem patří zdrojový dokument `skripta.docx` (do repozitáře se nenahrává, viz `.gitignore`)

## Úprava textu

1. Upravte skripta ve Wordu a uložte je jako `zdroj/skripta.docx`.
2. Spusťte `python3 tools/build.py` (potřebuje `pandoc` a Python balíčky `beautifulsoup4`, `Pillow`).
3. Změny nahrajte na GitHub.

Struktura dokumentu, se kterou skript počítá: Nadpis 1 = část („Část první“),
Nadpis 2 = kapitola („1. Komunikace a média“), Nadpis 3 = podkapitola.
Obrázek s popiskem „Jméno. Zdroj: …“ za ním se zobrazí jako obrázek s popiskem;
obrázky užší než cca 9 cm se berou jako portréty a zobrazí se na okraji.

## Zveřejnění přes GitHub Pages

1. Na GitHubu založte nový repozitář a nahrajte do něj obsah této složky.
2. V repozitáři otevřete *Settings → Pages*.
3. V části *Build and deployment* zvolte *Deploy from a branch*, větev `main` a složku `/ (root)`.
4. Po minutě až dvou bude web na adrese `https://<uživatel>.github.io/<repozitář>/`.
