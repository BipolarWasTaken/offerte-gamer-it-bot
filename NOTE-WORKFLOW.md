# Offerte Gamer IT - sito (offertegamerit.netlify.app)

Sorgenti del sito. Il sito e' su Netlify (piano gratuito, deploy a mano con zip).

## Struttura
- `site/`  HTML live del 20/12 (base). NON e' generato: lo script lo copia in `dist/` e lo modifica.
- `content/*.md`  nuovi articoli (front matter: title, seo_title, description, category, date, updated, products, faq; corpo con `<!--PRODUCTS-->`). Pubblicati solo se `date <= ora` (Europe/Rome).
- `data/righe.txt`  offerte del giorno, righe `T|HH:MM|ASIN|prezzo|prezzo_listino|nome` (T=oggi, Y=ieri). Si tengono solo righe < 24 h, sconto >= 15%, max 24.
- `build_site.py`  rigenera `/offerte-di-oggi/`, la striscia in home, gli articoli, le card in home/categorie, sitemap e feed -> `dist/`.
- `redeploy.sh`  esegue lo script e crea `site_new.zip` (index.html alla radice).

## Ciclo di pubblicazione
1. Leggere le offerte da Telegram Web (cartella "offerte": Alien Sales, Space Coupon, AREA 51, CosmoTech hanno link /dp/ASIN) -> `data/righe.txt`.
2. `./redeploy.sh`
3. Netlify -> Deploys -> input "Choose files for a new version" -> `site_new.zip` -> "Publish new version".
4. Verifica con fetch dal sito: /, /offerte-di-oggi/, nuovi articoli, sitemap, 0 occorrenze Black Friday/Cyber Monday, solo tag `offertegameri-21`.
5. Dopo ogni deploy aggiornare `site/` con il contenuto di `dist/` (altrimenti il prossimo build riparte dall'HTML vecchio) - vedi sotto.

## Regole
- Un deploy costa ~15 crediti Netlify (24/12: 69 prima del deploy). Avvisare se < 30.
- Nei testi degli articoli niente prezzi ne' specifiche non verificate: rimandano a /offerte-di-oggi/.
- Solo tag `offertegameri-21`. Mai copiare testi/tag di altri canali. Prezzi da altri canali = "segnalato".
- Tema dicembre/Natale; dopo il 25/12 fine anno / Capodanno / Epifania. Mai Black Friday/Cyber Monday.
- Date articoli pianificate: cuffie 24/12, lego-funko 28/12, casa-smart 01/01.
- Amazon (amazon.it) e' bloccato per i browser di Claude: non aggirare.
