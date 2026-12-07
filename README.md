# Video Download

Besplatna aplikacija otvorenog koda (PySide6, yt-dlp, FFmpeg) za preuzimanje videa i zvuka (MP4, MP3)
preko linka ili direktno iz browsera. Bez naloga, reklama i praćenja. Namijenjena za ličnu upotrebu.
Zvanični sajt: https://abnps.github.io/video-download/

| Platforma | Zahtjevi | Službena instalacija |
|---|---|---|
| Windows 10 i 11 | 64-bit | Instaler `VideoDownload-Setup-<verzija>.exe` ili prenosiva verzija bez instalacije `VideoDownload-Windows-portable-<verzija>.zip` |
| Windows 11 | | [Microsoft Store](https://apps.microsoft.com/detail/9NT46S6L7KGN) (ažurira ga Store) |
| macOS (beta) | macOS 13+, Apple M1 ili noviji | `VideoDownload-macOS-arm64-<verzija>.dmg` |
| Linux (beta) | Ubuntu 22.04+ ili sličan, x86_64 | `VideoDownload-linux-x86_64-<verzija>.AppImage` |
| Android (beta) | Android 10+, ARM64 | `VideoDownload-android-<verzija>.apk` |
| Dodatak za browser | aplikacija na računaru | [Edge Add-ons](https://microsoftedge.microsoft.com/addons/detail/glikmhiifcloegaachgkhinigmnhnjpo), [Firefox Add-ons](https://addons.mozilla.org/firefox/addon/video-download-abnps/); Chrome: učitava se iz foldera aplikacije |

Fajlovi su na sajtu i na stranici [posljednjeg izdanja](https://github.com/abnps/video-download/releases/latest);
uz svaki je `.sha256` za provjeru. Drugi sajtovi koji nude Video Download nisu naši.

## Mogućnosti

- Kopiraj link pa klikni zeleno **„Zalijepi"** (ili Ctrl+V, ili prevuci link u
  prozor), izaberi format i klikni plavo **„Preuzmi"**.
- Plejliste i kanali se razvijaju u listu (svaka plejlista dobija svoj podfolder).
- Svaki red ima sličicu i trajanje; plavi link formata mijenja format samo tog
  videa, strelica preuzima samo taj video, × ga uklanja.
- Formati: MP4 najbolji / do 4K / 1440p / 1080p / 720p / 480p, samo zvuk MP3 ili M4A.
- Ukupan napredak, brzina i preostalo vrijeme; „Zaustavi" prekida preuzimanje, a sačuvani
  dijelovi ostaju, pa se nastavlja od mjesta prekida (brišu se kad se red završi ili ukloni);
  neuspjeli red ima dugme „Pokušaj ponovo".
- Završen red ima dugme koje otvara fajl u Exploreru.
- Fajl › Pretvori fajlove s diska (MP4, MP3, za auto), Fajl › Uvezi/Izvezi linkove (TXT),
  Preuzimanja › Pokreni preuzimanje u…, Postavke › Veza i prijava › Proxy.
- Ekstenzija za Edge/Chrome: prepoznaje video koji stranica pušta (MP4/WebM,
  HLS, DASH) i šalje ga aplikaciji; ako aplikacija nije pokrenuta, pokreće je.

## Instalacija (instaler)

Aplikacija je za ličnu upotrebu. Instaler `VideoDownload-Setup-<verzija>.exe` je u
izdanjima repoa `abnps/video-download` (GitHub → Releases).

- Instaler je na 5 jezika: bosanski, engleski, njemački, španski, francuski.
  Izabrani jezik postaje i jezik aplikacije (mijenja se u **Pomoć → Jezik**).
- Instalira se samo za tvog korisnika (`%LOCALAPPDATA%\Programs\Video Download`),
  bez administratorskih prava. Python, ffmpeg i Node su u paketu.
- **Pomoć → Provjeri ažuriranje** ili tiha provjera pri pokretanju (najviše jednom
  dnevno): nova verzija se preuzme običnim HTTPS-om sa javnih GitHub izdanja (bez naloga
  i bez `gh`), provjeri potpis izdanja (`release.json` + `release.json.sig`, Ed25519) i SHA-256
  i instalira preko postojeće. Nepotpisano ili tuđe izdanje se odbija (od v0.9.6).
- Instaler nije digitalno potpisan, pa Windows SmartScreen može pitati
  „Više informacija → Ipak pokreni" — za svaki novi instaler preuzet iz browsera; ažuriranje
  iz same aplikacije to ne traži.

## Sajt

Zvanični sajt: https://abnps.github.io/video-download/ (folder `site/`, objavljuje ga GitHub Actions
pri svakoj izmjeni). Poslije izmjene changeloga ili pravnih tekstova: `python tools/build_site.py`.
Kad Firefox Add-ons ili Edge Add-ons odobri novu verziju dodatka: `python tools/store_versions.py`, pa
`python tools/build_site.py` (verzija iz svake prodavnice stoji uz njeno dugme na stranici dodatka).
Dugmad za preuzimanje i vodič `verify.html` čitaju spisak izdanja `tools/release_files.json` (tačan fajl,
SHA-256): `python tools/release_files.py --tag v<verzija>` ga pravi iz javnog izdanja, `--check` ga uporedi s
GitHubom, a poslije objave sajta `python tools/check_live_site.py` provjeri javne stranice (oboje radi i `pages.yml`).
Glavni jezik je engleski; bosanski, njemački, španski i francuski su u `site/bs/`, `site/de/`, `site/es/`, `site/fr/`. Lokalni pregled: `python -m http.server 8765 --directory site`.
Snimci dostignuća za svih 5 jezika nastaju komandom `python tools/site_achievement_screenshots.py`
iz stvarnih dijaloga s izmišljenim napretkom; ništa se ne preuzima.

## Izdavanje nove verzije

1. Povećaj `__version__` u `videodl/__init__.py`. `version` u `extension/manifest.json` se povećava samo kad se
   dodatak mijenja (nova verzija dodatka ide na provjeru u Edge i Firefox prodavnicu).
   Ako je Android APK izmijenjen, povećaj i `versionCode` u `android/app/build.gradle.kts`.
2. `python tools/build_release.py` (build u folder `Build` pored projekta, npr. `C:\Video Downloader\Build`;
   gotovi instaler je u `Build\installer`;
   uključuje self-test spakovane aplikacije). Build odbija da radi ako se paketi ili alati ne slažu
   sa `tools/build-lock.json`, prvo pokreće sve testove, a na kraju potpisuje `release.json` ključem
   `%USERPROFILE%\.videodl\release-signing-key.pem` (ključ nikad ne ide u repo; bez njega nema izdanja).
3. Build osvježi i sajt (`site/`: „Šta je novo"); te izmjene idu u commit izdanja. Dugmad za preuzimanje,
   verzija i veličina na sajtu ostaju iz spiska izdanja (`tools/release_files.json`) do koraka 6b, pa sajt do tada
   cijeli nudi prethodno, javno izdanje.
   Pošalji taj commit i tag `v<verzija>`. Napravi **nacrt** izdanja sa Windows fajlovima; nacrt
   nije javni `latest` i ne mijenja linkove na sajtu:

```
gh release create v<verzija> "<instaler>.exe" "<instaler>.exe.sha256" "<folder instalera>\release.json" "<folder instalera>\release.json.sig" "<folder instalera>\VideoDownload-Setup.exe" "<folder instalera>\VideoDownload-Windows-portable-<verzija>.zip" "<folder instalera>\VideoDownload-Windows-portable-<verzija>.zip.sha256" "<folder instalera>\VideoDownload-Windows-portable.zip" --repo abnps/video-download --draft --title "Video Download <verzija>" --notes-file "<folder instalera>\release-notes.md"
```

   **Ili na GitHubu (Faza 5):** napravi nacrt bez fajlova (`gh release create v<verzija> --draft --title
   "Video Download <verzija>" --notes ""`), pa `gh workflow run windows.yml --repo abnps/video-download --ref
   v<verzija> -f tag=v<verzija>`. Posao „Windows paket" pokreće sve testove, gradi instaler i MSIX bez privatnog
   ključa i dodaje instaler, `.sha256`, `VideoDownload-Setup.exe`, prenosivu verziju (`.zip`, njen `.sha256` i
   `VideoDownload-Windows-portable.zip`) i bilješke nacrtu (MSIX je artefakt posla).
   Zatim lokalno: `python tools/sign_windows.py --tag v<verzija>` (dodaje `release.json` i `.sig`).

4. Pokreni Mac paket za taj nacrt: `gh workflow run macos.yml --repo abnps/video-download
   --ref main -f tag=v<verzija>`. Posao gradi iz taga, provjerava verziju i da je izdanje nacrt,
   pa dodaje `.dmg`, `.sha256` i `VideoDownload-macOS-arm64.dmg`. Sačekaj uspješan završetak
   (`gh run list --workflow macos.yml`); grešku popravi prije objave. Zatim na računaru s ključem za
   potpis izdanja: `python tools/sign_macos.py --tag v<verzija>` (dodaje `release-macos.json` i `.sig`;
   bez njih Mac verzija ne može sama preći na novo izdanje, pa objava odbija nacrt).

4b. **Linux (beta)** isto: `gh workflow run linux.yml --repo abnps/video-download --ref v<verzija> -f tag=v<verzija>`.
   Posao gradi AppImage na Ubuntu 22.04 (svi testovi, self-test paketa i hosta) i dodaje
   `VideoDownload-linux-x86_64-<verzija>.AppImage`, `.sha256` i stalnu kopiju `VideoDownload-linux-x86_64.AppImage`.
   Zatim `python tools/sign_linux.py --tag v<verzija>` (dodaje `release-linux.json` i `.sig`).

5. Na računaru sa Android ključem (`%USERPROFILE%/.videodl/android-release.*`) pokreni
   `python tools/publish_android.py --tag v<verzija>`. Skripta provjerava lint, testove, potpis,
   paket i verziju, pa dodaje APK, `.sha256`, stalnu kopiju i `android.json` samo tom nacrtu.

   Samo Android (bez novog desktop izdanja): poveća se `versionCode`/`versionName`, commit i push, pa
   `python tools/publish_android.py --android-update` (APK u postojeće javno izdanje; provjerava potpis i veći versionCode).
   Sajt i dalje nudi raniji APK (ostaje u izdanju) dok se ne osvježi spisak: `python tools/release_files.py --tag
   <javni tag>` (uzme najnoviji APK), `python tools/build_site.py`, commit i push.

6. Pokreni `python tools/publish_release.py --tag v<verzija>` da provjeri svih 19 fajlova,
   hashove, Windows manifest, Android potpis, verzije i nepromijenjen nacrt. Tek po odluci za
   objavu pokreni istu naredbu uz `--publish`; ona ponovi provjere i zatim objavi cjelinu kao `latest`.
   Prethodno izdanje tada OSTAJE javno: dugmad na sajtu još vode na njegove fajlove.

6b. **Sajt na novo izdanje** (ABNP 6.12.2026): `python tools/release_files.py --tag v<verzija>` (spisak iz javnog
   izdanja: tačni fajlovi i SHA-256), `python tools/build_site.py`, pa commit i push `tools/release_files.json` i
   `site/`. Posao „Sajt" (`pages.yml`) prije objave uporedi spisak s GitHubom, a poslije objave provjeri javne
   stranice (`tools/check_live_site.py`).

6c. Kad je posao „Sajt" zelen: `python tools/publish_release.py --tag v<verzija> --retire-previous`. Još jednom
   provjeri spisak i javni sajt i tek tada vrati prethodno izdanje u nacrt (javno je samo posljednje izdanje,
   Ahmedova odluka 23.9.2026; ne briše se). Ako provjera ne prođe, ništa ne dira: prethodno ostaje javno.

7. **winget** (`winget install abnps.VideoDownload`): `--publish` sam kopira instaler u
   `abnps/video-download-installers` (stalni link). Ako ta kopija pukne poslije objave, ponovi samo nju:
   `python tools/publish_release.py --tag v<verzija> --installers-only` (dopuni postojeće izdanje, ne pravi drugo).
   Provjera bez `--publish` poslije objave uvijek pada: izdanje tada više nije nacrt (nije kvar). Zatim novi opis paketa: kopiraj `tools/winget/*.yaml`, promijeni
   `PackageVersion`, `ReleaseDate`, `InstallerUrl` i `InstallerSha256`, provjeri s `winget validate --manifest <folder>`
   i pošalji pull request u `microsoft/winget-pkgs` (folder `manifests/a/abnps/VideoDownload/<verzija>`).

8. **Microsoft Store** (aplikacija „Video Download by abnps", Store ID `9NT46S6L7KGN`): `python tools/build_msix.py`
   od istog builda pravi `Build\msix\VideoDownloadbyabnps-<verzija>.0-x64.msix`. U Partner Centeru: nova prijava
   (Update) → Packages → postavi .msix → pošalji. Microsoft ga potpisuje i provjerava (obično 1–3 dana), pa ga
   Store sam ažurira kod korisnika. Store verzija ne nudi naše ažuriranje programa (`runtime.is_store_package`);
   yt-dlp se i dalje osvježava sam (u napomeni za provjeru objašnjeno). Store paket za sada traži Windows 11
   (build 22000 ili noviji), jer registracija hosta iz MSIX-a nije provjerena na Windowsu 10.

9. **Dodatak u prodavnicama** (samo kad se dodatak mijenjao; `version` u `extension/manifest.json` mora biti veći):
   Firefox: `python tools/build_firefox.py --listed` → addons.mozilla.org → nova verzija, samo za Firefox na računaru
   (Firefox za Android nema vezu s programom). Edge: `python tools/build_edge.py`
   → Partner Center → Edge → Video Download → Packages → Replace → Publish. Edge dodatak ima svoj ID
   (`EDGE_STORE_EXTENSION_ID` u `videodl/native_messaging.py`), pa se objavljuje tek kad je program s tim ID-em izašao.

## Podrži projekat

Video Download je besplatan, bez reklama i bez praćenja. Ako ti koristi, možeš dobrovoljno
podržati razvoj: **[PayPal — Support for Video Download](https://www.paypal.com/ncp/payment/PY6SBUFD6V7JQ)**
ili bez PayPal naloga: **[karticom, Apple Pay ili Google Pay](https://buy.stripe.com/14A4gA9GnfcSgjVdAV8Vi00)** ili **[Ko-fi](https://ko-fi.com/abnps)**. Prilog ništa ne otključava;
program je isti za sve.

<img src="videodl/assets/support-qr.png" alt="QR kod za prilog preko PayPal-a" width="160">

## Uslovi korištenja

Program je namijenjen preuzimanju sadržaja koji korisnik ima pravo da preuzme, prije svega
**vlastitih videa** (npr. videa koje je sam objavio na nekoj video platformi), sadržaja uz dozvolu nosioca
prava i sadržaja pod slobodnom licencom. Zabranjeno je preuzimanje tuđeg zaštićenog sadržaja bez
dozvole i dijeljenje preuzetog. DRM se ne zaobilazi. Korisnik odgovara za ono što preuzima.
Program nije povezan sa YouTube-om ni Google-om.

Pravni dokumenti (5 jezika; u instaleru se prihvataju licencni ugovor i uslovi, prije toga se
prikazuje politika privatnosti; u aplikaciji su u Pomoć → Ugovori i licence):

| | bs | en | de | es | fr |
|---|---|---|---|---|---|
| Licencni ugovor | [bs](videodl/assets/eula_bs.txt) | [en](videodl/assets/eula_en.txt) | [de](videodl/assets/eula_de.txt) | [es](videodl/assets/eula_es.txt) | [fr](videodl/assets/eula_fr.txt) |
| Uslovi korištenja | [bs](videodl/assets/terms_bs.txt) | [en](videodl/assets/terms_en.txt) | [de](videodl/assets/terms_de.txt) | [es](videodl/assets/terms_es.txt) | [fr](videodl/assets/terms_fr.txt) |
| Privatnost | [bs](videodl/assets/privacy_bs.txt) | [en](videodl/assets/privacy_en.txt) | [de](videodl/assets/privacy_de.txt) | [es](videodl/assets/privacy_es.txt) | [fr](videodl/assets/privacy_fr.txt) |

**Licenca:** Video Download je slobodan softver pod licencom [GNU GPL-3.0](LICENSE) (od 8.11.2026). Ime
„Video Download" i logo nisu dio licence (GPL-3.0, član 7): izmijenjena verzija se dijeli pod drugim imenom.

Licence komponenti (FFmpeg GPL-3.0, Qt LGPL-3.0, Node.js, yt-dlp i ostale) instaler stavlja u folder
`licenses` pored programa, a spisak u `THIRD-PARTY-NOTICES.txt` (`videodl/legal.py`).

## Zahtjevi (razvoj)

- Python 3.14
- `ffmpeg` na PATH-u (spajanje videa i zvuka, MP3/M4A, HLS)
- Node.js ili Deno na PATH-u (neki sajtovi traže JavaScript za čitanje linkova)

```
python -m pip install --user -r requirements.txt
```

## Pokretanje

Dvoklik na `pokreni.bat`, ili:

```
python -m videodl
```

Podrazumijevani folder za preuzimanja je `%USERPROFILE%\Videos\Video Download`.
Druga instanca se ne otvara: samo se podigne prozor već pokrenute.

## Preuzimanje iz browsera

Program registruje native messaging host pod imenima `io.github.abnps.videodownload.bridge` i
`com.videodl.bridge` (kompatibilnost sa starim dodacima). Novi dodatak koristi novo ime,
a staro pokušava samo kada browser javi da novi host nije pronađen. Store paket koristi
stalni App Execution Alias `abnps-videodl-host.exe`. Privatni Store paket 1.0.3.0
provjeren je na Windowsu 11: nova tri HKCU ključa vidljiva su browserima van paketa,
a Edge dodatak je preuzeo probni lokalni video i kada je program bio zatvoren.
Postupak i granice te probe su u `00_plan/store_browser_link_probe.md`.

Poslije **privatnog Store ažuriranja na 1.0.3.0 ili novije**, pokreni aplikaciju jednom,
pa iz običnog PowerShella pokreni `python tools/check_store_browser_link.py`. Sve stavke
(Store verzija, Chrome, Edge, Firefox i alias) moraju biti `OK`. Zatim učitaj trenutni
`extension/` u Edge/Chrome i provjeri stvarni status u dodatku. Na starijoj Store 1.0.2.0
verziji možeš provjeriti samo kompatibilni stari host naredbom
`python tools/check_store_browser_link.py --legacy`; to nije zamjena za novu provjeru.

1. Pokreni aplikaciju jednom. Ona registruje vezu sa browserom samo za tvog
   Windows korisnika (HKCU, Chrome, Edge i Firefox).
2. Edge: otvori `edge://extensions`, uključi „Developer mode", klikni
   „Load unpacked" i izaberi folder `extension` iz ovog projekta.
   Chrome: isto preko `chrome://extensions`.
3. Pokreni video (i u feedu društvenih mreža) i klikni
   ikonu Video Download:
   - **„Preuzmi video koji se pušta"** nađe video koji se pušta i link njegove
     objave (npr. `/status/…` na X-u, `/video/…` na TikToku), pa preuzme baš njega;
   - „Preuzmi link ove stranice" šalje link taba;
   - „Preuzmi" pored pronađenog toka (MP4/HLS/DASH) za sajtove koje yt-dlp ne poznaje.

Poslije izmjene ekstenzije klikni „Reload" kod nje u `edge://extensions`.

Video ide u red sa formatom i folderom koji su trenutno izabrani u aplikaciji i
odmah se preuzima (bez klika na „Preuzmi").

Ograničenja:
- Video zaštićen DRM-om (Netflix, Disney+, Prime Video…) se ne može preuzeti;
  ekstenzija to označi sa „DRM".
- Video iza prijave (Instagram stories, privatni nalozi): pri prvom preuzimanju
  browser pita za dozvolu pristupa kolačićima. Ako se popup pri tome zatvori, klikni
  ponovo. Šalju se samo kolačići tog sajta, ne čuvaju se, a privremeni fajl za
  yt-dlp se briše odmah. Dozvola se uklanja u `edge://extensions` → Detalji.

Ako se projekat premjesti u drugi folder, pokreni aplikaciju ponovo (registracija
se osvježi) i ponovo učitaj ekstenziju. Uklanjanje registracije:

```
python -m videodl.native_messaging --uninstall
```

## Testovi

```
python -m unittest discover -s tests
node --test "tests/extension/*.test.mjs" "tests/site/*.test.mjs"
node tools/e2e_browser/run.mjs
```

Zadnja komanda je E2E u pravom Edge-u (privremeni profil, lokalni test sajt,
izlaz u `%TEMP%\videodl-e2e`); pokreće i gasi test instancu aplikacije.

## Struktura

- `videodl/presets.py` — formati i yt-dlp opcije
- `videodl/probe.py` — čitanje linka (video, plejlista, kanal)
- `videodl/download.py` — preuzimanje, napredak, prekid, čišćenje
- `videodl/jobs.py` — red čekanja
- `videodl/gui.py` — glavni prozor (meni, traka, red, tema)
- `videodl/dialogs.py`, `videodl/desktop.py` — pomoćni prozori (istorija, podrška, ugovori, uputstvo
  za dodatak) i otvaranje fajlova/foldera u Windowsu
- `videodl/release_signing.py` — potpis i provjera opisa izdanja (Ed25519)
- `tools/build_macos.py`, `.github/workflows/macos.yml` — Mac (Apple Silicon, beta) paket `.dmg`
- `videodl/widgets.py`, `videodl/icons.py` — red sa sličicom, prazan ekran, ikone
- `videodl/browser.py` — provjera zahtjeva iz browsera
- `videodl/bridge.py` — lokalni most u aplikaciji (127.0.0.1 + token)
- `videodl/native_host.py` — native messaging host (browser ↔ aplikacija)
- `videodl/native_messaging.py` — registracija hosta za Chrome/Edge
- `videodl/i18n.py`, `extension/i18n.js` — prevodi (BS, EN, DE, ES, FR)
- `videodl/updater.py` — provjera i instalacija nove verzije
- `videodl/runtime.py` — putanje u razvoju i u instaliranoj verziji
- `extension/` — Edge/Chrome ekstenzija (Manifest V3)
- `installer/` — Inno Setup skripta i bosanski prevod instalera
- `tools/` — ikone, build instalera i browser E2E
- `00_plan/plan_projekta.md` — faze i exit gate-ovi
