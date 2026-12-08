# Video Download — pravila za agente

## Jezik

Sve što agent piše Ahmedu (odgovori, izvještaji, pitanja, sažeci) i komentari u
kodu: bosanski/srpski, isključivo latinica. Identifikatori i nazivi fajlova
ostaju tehnički (engleski). Izvor: vault `CLAUDE.md`, odjeljak „Jezik i stil".

## Kontekst

- Globalna memorija: `C:/Users/ahmed/OneDrive/Прилози/Документи/AHMED/PROJECT A/AGENTS.md`
  (Obsidian vault `C:/Users/ahmed/OneDrive/AHMED STUF/Ahmed Stuf`).
- Projektna memorija u vaultu: `02 Posao/Video Download.md` — status, odluke,
  sledeći korak. Dopuni je poslije materijalne odluke ili verifikovanog rezultata.
- Lokacija (Ahmed, 26.9.2026): `C:\Video Downloader\` — `Projekat\` (ovaj repo), `Build\` (gotovi
  instaleri u `Build\installer`, pripremljeni ffmpeg u `Build\ffmpeg`, radni fajlovi), `Rezervne kopije\`
  (git bundle-ovi), `PROCITAJ.txt`. Van OneDrive-a i van AppData (Claude desktop je MSIX i agentove upise u
  %LOCALAPPDATA% sakrije od Ahmeda). Privatni ključ za potpis ostaje u `%USERPROFILE%\.videodl`, NIKAD ovdje.
- `00_plan/plan_projekta.md` je izvor istine za faze, Definition of Done i exit
  gate-ove. Faza se ne proglašava završenom bez dokaza ili Ahmedovog izuzetka.

## Stanje 9.11.2026 (poslije izdanja 1.0.8) — čitati prije starijih zapisa ispod

- Kanonski radni folder: `C:\Video Downloader\Projekat-podrska`, grana `main`. Glavni repo `Projekat\` stoji na
  staroj, već spojenoj grani `browser-host-novo-ime` i ne koristi se za novi rad. Nove izmjene idu u zasebnu
  granu i radnu kopiju `C:\Video Downloader\Build\wt-*`; commit, push i objava tek na Ahmedovu riječ.
- 1.0.8 je objavljen 8.11.2026 na svim kanalima: GitHub Latest (Windows, Mac i Linux potpisani, Android
  versionCode 20), sajt i Microsoft Store (Submission 8 = paket 1.0.8.0; `tools/check_store_browser_link.py` prolazi
  na 1.0.8.0, provjereno 9.11.2026). Store stranica je osvježena 8.11.2026 (Submission 9, bez novog paketa): opis i
  12 mogućnosti na 5 jezika, 6 snimaka, licencni uslovi GPL-3.0, podrška abnpsdev@gmail.com; novi snimci su u
  `Build\store-snimci-108`. Dodatak za browser je 1.0.4 (Edge i Firefox); njegov `version` se povećava samo kad se
  dodatak mijenja. winget: PR #456435 (nov paket, 1.0.4) prošao je validaciju i čeka moderatore; poslije spajanja
  ide PR za novu verziju i `LIVE = True` (`tools/winget` već navodi GPL-3.0).
- Licenca (Ahmed 8.11.2026): Video Download je slobodan softver pod GNU GPL-3.0 (`LICENSE`). Licencni ugovor
  (`videodl/assets/eula_*.txt`, tačke 1, 2 i 7) je usklađen s njom; ime „Video Download" i logo nisu dio licence
  (GPL-3.0, član 7). README, „O programu", Android Licence, sajt (stranica licenci) i Store to navode. Korisnici
  novi ugovor i „O programu" dobijaju od 1.0.9. Profil organizacije (`abnps/.github`): README s Linuxom, Storeom i
  dodacima, `SECURITY.md`; Ahmed još treba zakačiti repozitorije i postaviti logo.
- Novo u 1.0.7 (logika bez Qt-a, s testovima): `videodl/pacing.py` (razmaci i predasi za stroge sajtove; blokada
  429 / „nisi bot" → stavka čeka 5/10/15 min i sama nastavlja; poslije blokade 7 dana opreznije), `videodl/recap.py`
  (mjesečni pregled, samo brojke, lokalno) i pravila poruke o podršci u `videodl/support.py` (najviše jednom
  sedmično, dvaput sedmično uz čestu upotrebu, „Već sam podržao" = 90 dana tišine). Prikaz: `videodl/gui_pause.py`
  (PauseMixin: kartica pauze, nastavak reda, „Gotovo: 50/50"), `videodl/recap_dialog.py`; Android `Pacing.kt`,
  `Recap.kt`, `PauseUi.kt`. Isključivanje zaštite od blokade traži potvrdu s upozorenjem (Ahmed 2.11.2026).
- Build: `tools/build_release.py` traži Node 24.14.1 (`tools/build-lock.json`), a globalni Node na računaru je
  noviji; prije builda staviti `C:\Video Downloader\Build\node-24.14.1\node-v24.14.1-win-x64` na početak PATH-a.
- Za 1.0.9 (u main, još nije objavljeno; plan i bilješke: `00_plan/plan_1.0.9.md`): izgled „Sada i sljedeće"
  (Ahmed 8.11.2026) — boje sajta (`videodl/theme.py`), kartica „Sada preuzima" i pozadina (`videodl/now_panel.py`),
  statusna traka sa stanjem zaštite i „Danas". Kartica ima puni i sažeti oblik (prozor niži od 600 px); najmanju
  visinu prozora računa `MainWindow._sync_min_height` (Qt je ne računa tačno kad se tekst traka prelama).
  Standardni prozor je 900×640. Poruku o pauzi zaštite daje `gui_pause._announce_pace` (jednom po pauzi, i za link
  dodat usred pauze); isključivanje zaštite odmah prekida razmake i predahe (`Pacer.drop_soft`, Android
  `Pacing.dropSoft`), čekanje poslije stvarne blokade ostaje.
- Testovi koji prave `MainWindow` moraju proslijediti `data_dir_path` (privremeni folder): bez toga čitaju i pišu
  korisnikov stvarni red preuzimanja (`%LOCALAPPDATA%\VideoDownload\queue.json`), kao što se desilo 8.11.2026.
- Grana `brojac-posjeta` (brojač posjeta sajta, 28.10.2026) nije spojena i čeka Ahmedovu odluku. Spojene radne
  kopije u `Build\wt-*` se ne brišu bez Ahmedovog pristanka.

## Nastavak rada 27.10.2026

- Kanonski radni folder je `C:\Video Downloader\Projekat-podrska`, grana `main`. Prema Ahmedovoj
  primopredaji, ranije grane `browser-host-novo-ime` i `quality-review-20261021` već su spojene;
  ne koristiti stare radne kopije za novi rad niti ih brisati bez njegovog pristanka.
- Prema istoj primopredaji, GitHub izdanje 1.0.4 i Store 1.0.3.0 su javni. Raniji zapisi ispod o
  privatnoj grupi Proba i čekanju Submission 4 predstavljaju istoriju, a ne aktuelni status.
  Submission 5 s paketom 1.0.4.0 pripremljen je kao nacrt; slanje na certifikaciju radi Ahmed.
  Microsoftova objava nakon certifikacije podešena je automatski. U ovom koraku status nije provjeravan uživo.
- Ahmed je odobrio preusmjeravanje postojeće dnevne automatizacije na Submission 5 / 1.0.4.0.
  Praćenje ostaje jednom dnevno; agent ne šalje prijavu, ne klikće Publish now i ne objavljuje sajt.
  Push na main, izdanja, PR-ovi i slanje u prodavnice traže novo Ahmedovo „objavi”.
- Lokalno ispravljen odsječeni link „Ordner öffnen”: `retranslate_ui` odmah osvježava raspored ugaonog
  widgeta menija, koji je zadržavao širinu prethodnog prevoda. Regresiona provjera obuhvata svih 5 jezika,
  obje teme, širine 640/860/1366 i aktiviranje linka; prošla je i pri skaliranju 125/150/200%.
  Obnovljeno je 10 snimaka sajta; novih 10 Store snimaka je u
  `C:\Video Downloader\Build\ordner-oeffnen-20261027\store-snimci`, odvojeno od pripremljene prijave.
  Verzija i instalacioni paketi nisu mijenjani; ništa nije objavljeno.
- Provjere ove popravke: 454 Python testa (2 preskočena) i 31 Node test prolaze. Puni Python discover
  morao je biti ponovljen izvan Codex sandboxa, koji je blokirao lokalne HTTP veze (`WinError 10013`);
  izvan tog ograničenja prolazi. Dnevnici su u `Build\ordner-oeffnen-20261027` pored projekta.

## Obim i upotreba

- Bez zaobilaženja DRM-a i bez piratskih izvora. Prodaja i sajt traže pravnu provjeru;
  repo i izdanja su javni od 22.9.2026.
- NIŠTA PLAĆENO dok program ne donosi zaradu (Ahmed 3.10.2026): advokat (§ 95a UrhG), potpis koda (Trusted
  Signing), Apple nalog (Mac ostaje beta) — tek uz zaradu; ne predlagati ranije. IZUZETAK: puni Google nalog
  za Android provjeru (25 $ JEDNOM, Ahmed 3.10.2026: „Ako je jednom onda u redu"), kad pravilo krene (2027); nalog
  otvara Ahmed, a dokaz potpisa pravi agent lokalno (ključ nikad ne napušta %USERPROFILE%\.videodl).
- yt-dlp logika ostaje u `videodl/presets.py`, `probe.py`, `download.py` i
  `jobs.py`, bez Qt-a. `gui.py` samo prikazuje stanje i pokreće poslove.
  Raspored preuzimanja (ko kreće, ko čeka, isti izlazni fajl) je u `videodl/scheduler.py` (bez Qt-a, test_scheduler).
  Pozadinski poslovi (Qt niti) su u `videodl/workers.py`; Android ekrani su po fajlovima (`HomeScreen.kt`,
  `QualityScreen.kt`, `DownloadsScreen.kt`, `SettingsScreen.kt`, `PlaylistScreen.kt`; zajedničko u `Screens.kt`).
- Prekid preuzimanja briše samo privremene fajlove tog pokušaja, nikad ranije
  preuzete fajlove.

## Browser integracija — sigurnosna pravila

- Put: ekstenzija → native host (browser dozvoljava samo `EXTENSION_ID` iz
  `native_messaging.py`, koji proizlazi iz `key` u `extension/manifest.json`) →
  lokalni most u aplikaciji (samo 127.0.0.1, tajni token iz `bridge.json`, provjera
  `Host` zaglavlja). Nijednu od ovih provjera ne slabiti.
- Promjena `key` u manifestu mijenja ID ekstenzije i prekida vezu.
- Registracija piše samo u HKCU (`NativeMessagingHosts` za Chrome i Edge).
- Kolačići/prijava (Ahmed izričito potvrdio 17.9.2026, za Instagram stories i
  sadržaj iza prijave): `cookies` je OPCIONA dozvola koju browser traži dijalogom.
  Šalju se samo kolačići sajta sa kog se preuzima (aplikacija dodatno odbacuje tuđe
  domene), drže se samo u memoriji, a yt-dlp ih dobija kroz privremeni fajl koji se
  briše odmah poslije čitanja/preuzimanja. Vrijednosti kolačića nikad u log, poruke,
  `repr`, podešavanja ili server log testa. Ne proširivati bez Ahmedove potvrde.
- Proširenje (Ahmed 29.10.2026, Faza 3): Postavke → Prijava na sajtove — yt-dlp sam čita kolačiće iz
  izabranog browsera (`cookiesfrombrowser`: Firefox, Edge, Chrome, Brave) ili iz korisnikovog cookies.txt
  (`browser.cookie_options`). Isključeno dok ga korisnik ne izabere; u podešavanjima se čuva samo izbor
  browsera ili putanja fajla, nikad vrijednosti. cookies.txt ide kao privremena kopija (yt-dlp pri zatvaranju
  prepisuje svoj cookies fajl). Kolačići iz dodatka imaju prednost (samo sajt s kog se preuzima).
- DRM se ne zaobilazi; ekstenzija ga samo prepoznaje i označava.
- Sadržaj 18+ (Ahmed 26.9.2026): video s yt-dlp `age_limit >= 18` traži potvrdu „Imam 18 ili više godina" PRI
  SVAKOM preuzimanju (dugme Preuzmi, dugme u redu, Pokušaj ponovo, dodatak); više videa = jedan prozor; bez
  potvrde video čeka, ostali idu. Potvrda (`adult_ok`) važi samo za to preuzimanje i nikad se ne čuva na disku;
  oznaka (`adult`) se čuva u redu. Sličica 18+ je uvijek zamućena s oznakom „18+". NE ide u bilješke o verziji
  (Ahmedova odluka). YouTube je IZUZET (Ahmed: „YT treba isključiti“; `probe.is_youtube`: adresa ili
  yt-dlp extractor). Nije pravna provjera starosti (JMStV) — ne predstavljati je tako. Roditeljska zaštita (PIN,
  blokada 18+) je UKLONJENA (Ahmed 29.10.2026) na računaru i Androidu; stara podešavanja (`parental/*`,
  `parental_enabled`/`parental_pin`) program briše pri pokretanju. Potvrda 18+ ostaje kao gore.

## Okruženje

- Globalni Python 3.14 (paketi iz `requirements.txt`). Ne praviti `.venv` u folderu projekta
  (nepotrebno; globalni Python je dovoljan i zaključan u `tools/build-lock.json`).
- Potrebni su `ffmpeg` i JavaScript runtime (Node.js ili Deno) na PATH-u; bez JS
  runtime-a YouTube često ne radi.
- Preuzeti mediji nikad ne idu u folder projekta. Živi testovi preuzimaju u privremeni
  folder van projekta.

## Jezici, instaler i ažuriranje

- Pouzdanost reda (Codex pregled 27.9.2026): `_output_key` računa identitet izlaza po ISTIM pravilima kao ime
  fajla (`presets.direct_output_name`, `title_identity`, ID videa iz čitanja linka) — kad nije sigurno, isti
  ključ (posao sačeka), nikad dva pisanja u isti fajl. Poslije potvrde zatvaranja (`_closing`) ništa novo ne
  kreće. Red se sam čuva 0,5 s poslije svake izmjene. „Ukloni sve" ne dira red koji se pretvara u MP3. Novi
  pokušaj poslije pucanja veze poštuje rok (`_retry_at`) na svim putevima pokretanja. Testovi: `tests/test_reliability.py`.
- MP3/M4A (proba instalera 27.9.2026): yt-dlp za zvuk prvo preuzme „Naslov [id].mp4" i poslije ga BRIŠE, pa je
  brisao korisnikov MP4 istog imena. Zvučni posao zato radi u skrivenom podfolderu `.videodl-<hash>` i pored
  videa premjesti samo gotov zvuk (`download._download_audio`); postojeći se ne prepisuje. Test: `test_audio_keeps_video.py`.
- Greške yt-dlp-a se u redu i statusnoj traci prikazuju razumljivo (`widgets.friendly_error`, ključevi
  `error.friendly.*`); original ostaje u oblačiću i u izvještaju o problemu. Nepoznata greška ostaje kakva jeste.
- 5 jezika (bs, en, de, es, fr): svaki novi tekst ide u `videodl/i18n.py` i, za popup,
  u `extension/i18n.js`, na svih 5 jezika; testovi padaju ako prevod fali.
  Tekstovi iz radnih niti su ključevi prevoda, prevode se tek pri prikazu.
- Instaler: `python tools/build_release.py` (PyInstaller + Inno Setup); izlaz u
  `C:\Video Downloader\Build` (folder `Build` pored projekta; bez njega `%LOCALAPPDATA%\VideoDownload-build`). `installer/Bosnian.isl` i `.iss` moraju ostati UTF-8 sa BOM-om.
- Repo je JAVAN (Ahmedova odluka 22.9.2026, mijenja odluku od 17.9.2026): kod i izdanja su
  javno dostupni. Sajt i prodaja i dalje traže novu odluku i pravnu provjeru
  (§95a UrhG, LG Hamburg/Uberspace). Program se ne prilagođava piratskim izvorima ni DRM-u.
- Zvanični sajt (Ahmedova odluka 25.9.2026: objava na GitHub Pages, `abnps.github.io/video-download`,
  program ostaje besplatan uz dobrovoljne priloge): folder `site/`, objavljuje ga `.github/workflows/pages.yml`
  pri svakom push-u na `main`. Pravne stranice, „Šta je novo" i verziju pravi `python tools/build_site.py`
  iz istih izvora kao aplikacija (poziva ga i `build_release.py`); `tests/test_site.py` pada ako sajt nije
  ažuran ili ako početna/dodatak sadrže zabranjene izraze (npr. imena platformi). Impressum (Ahmed 3.10.2026:
  „napravi to", bez pravnika): `tools/site_impressum.py`, stranica i link u podnožju nastaju tek kad se `DATA` popuni
  Ahmedovim podacima (ime, adresa za dostavu, drugi kontakt); e-pošta samo `CONTACT_EMAIL`. Test: `test_impressum.py`.
- 25.9.2026 Ahmed: repo je prebačen iz naloga `npgamy` u organizaciju `abnps` (nalog `npgamy` ostaje,
  da GitHub-ovo preusmjeravanje starih linkova za programe v0.9.0 i starije ostane sigurno; u nalogu
  `npgamy` se NIKAD ne smije napraviti repo `video-download`).
- Sajt je na više jezika: ENGLESKI je glavni (`site/`, Ahmedova odluka 25.9.2026), ostali su u
  `site/{bs,de,es,fr}/` (26.9.2026, isti jezici kao program). Početna stranica (redizajn 26.9.2026, Ahmed: „po uzoru na windows.com, interaktivan sa animacijama") se
  NE piše ručno: pravi je šablon `tools/site_home.py` (HOME = tekstovi po jeziku; nazivi dugmadi u demou iz
  `videodl/i18n.py`), ostale stranice `tools/build_site.py` (TEXTS). Stil i animacije: `site/assets/site.css` +
  `site.js` (bez biblioteka, kolačića i tuđih skripti; `prefers-reduced-motion` gasi pokret; sadržaj vidljiv i bez JS).
  Demo NEMA vidljivu oznaku ni dugme iznad prozora (Ahmed 27.9.2026: „ukloniti"); pauza postoji samo za
  tastaturu (vidi se na Tab), čitaču ekrana demo javlja samo dodano/završeno; na uskom
  ekranu meni ☰ (i na podstranicama). Sajt ima 404.html (apsolutne putanje /video-download/). Tvrdnje na sajtu moraju biti tačne za oba sistema (potpisana
  ažuriranja samo na Windowsu, Mac za sada ručno) — pregled 26.9.2026.
  Preuzimanja na sajtu (ABNP, Ahmed „kreni" 6.12.2026): dugmad NE vode na `/releases/latest/`, nego na tačan fajl
  jednog izdanja iz spiska `tools/release_files.json` (platforma, tag, naziv, URL, SHA-256 = GitHubov digest);
  `verify.html` ima karticu po fajlu (isti naziv i link, cijeli SHA-256, „Kopiraj SHA-256", .sha256 na GitHubu), a
  „✓ Zvanični fajl" s početne vodi na tu karticu (`#file-<platforma>`). Uputa provjerava baš izabrani fajl i kopiju
  „… (1).exe" bez džokera (Windows: „Kopiraj kao putanju" + `Get-FileHash -LiteralPath `; Mac/Linux: naredba +
  prevučen fajl). Spisak: `python tools/release_files.py --tag v<verzija>` (samo javno izdanje), `--check` ga uporedi
  s GitHubom (i `pages.yml` prije objave); poslije objave `pages.yml` pokrene `tools/check_live_site.py` (javne
  stranice, ponavlja dok Pages ne osvježi). Prethodno izdanje ide u nacrt tek kad ta provjera prođe
  (`publish_release.py --retire-previous`), inače bi dugmad starog sajta vodila u prazno. Verzija i veličina uz
  dugme su takođe iz spiska, pa poslije podizanja verzije sajt cijeli ostaje na javnom izdanju. Ovo je samo za
  sajt; ažuriranje programa ide preko release.json kao i ranije.
  Stranica dodatka uz svaku prodavnicu piše njenu verziju (`tools/store_versions.json`, `tools/store_versions.py`).
  Vodiči (27.9.2026, SEO po uzoru na konkurenciju, bez imena platformi): `tools/site_guides.py` → `<slug>.html` +
  `guides.html` na svih 5 jezika; nazivi menija/dugmadi se pune iz `videodl/i18n.py`, tvrdnje moraju odgovarati
  programu (npr. kolačići se koriste samo za to preuzimanje — NE „samo u memoriji", program piše privremeni fajl).
  Sve verzije su na `changelog.html` (iz `videodl/changelog.py`); početna nosi obećanje „bez naloga · bez dnevnog
  ograničenja · linkovi ne idu nama".
  Bez Microsoftovih znakova i slika. Novi jezik = unos u HOME i TEXTS + snimci
  programa `site/assets/screenshot-{light,dark}-<jezik>.png`.
- Kontakt na sajtu (Ahmedova odluka 26.9.2026): javno se prikazuje SAMO `abnpsdev@gmail.com`
  (`CONTACT_EMAIL` u `tools/build_site.py`, podnožje svih stranica + stavka u privatnosti). Ahmedov lični
  e-mail ne ide na sajt (test: jedina e-adresa je CONTACT_EMAIL). Ime, adresa i telefon su SAMO u Impressumu
  (Ahmed 3.10.2026: „Objavi"; `tools/site_impressum.py`). Commiti idu s GitHub noreply adresom.
- Mac verzija (beta, grana `macos`, 26.9.2026; Ahmed: bez Appleovog potpisa za sada): isti kod, razlike su
  u `runtime.py` (user_data_base, bundle_dir = Contents/Frameworks), `native_messaging.py` (manifest u
  ~/Library/Application Support/<browser>/NativeMessagingHosts, samo za postojeće browsere), `native_host.py`
  (na Macu je host SAMA aplikacija: pokreni.pyw prepozna poziv browsera), Finder (`open -R`), ~/Movies,
  ažuriranje (od 0.9.8, plan 1.0 tačka 7): Mac SAM preuzme .dmg potpisan u `release-macos.json`+`.sig`
  (pravi ih `tools/sign_macos.py --tag vX` kod vlasnika ključa, poslije posla „Mac paket”; `publish_release.py`
  bez njih odbija nacrt), `updater.prepare_mac_app` kopira .app pored instalirane i provjeri ID/verziju/codesign,
  `launch_mac_swap` zamijeni poslije gašenja. Bez potpisa, iz .dmg-a, App Translocation ili bez prava pisanja:
  otvara se .dmg link kao ranije. Build: `tools/build_macos.py` (samo na arm64 Macu; alati iz `macos_tools` u
  lock-u), CI `.github/workflows/macos.yml` pravi .dmg kao artefakt. Ad-hoc potpis poslije izmjene Info.plist-a
  je obavezan. Testovi koji zavise od sistema zadaju `platform=`/`updater.PLATFORM`/`i18n.PLATFORM` sami.
- Mac beta je JAVNA od 26.9.2026 (Ahmed: „Beta je dobra ideja"): blok na početnoj stranici (MAC_TEXT u
  `tools/build_site.py`, oznaka `<!-- mac -->`), link na stalnu kopiju `VideoDownload-macOS-arm64.dmg` u
  posljednjem izdanju. Zato SVAKO izdanje mora imati i Mac .dmg: dodaje ga sam posao „Mac paket" na
  `release: published` (provjeri da je prošao) — vidi README.
  Mac tekstovi u programu: ključ + `_mac` (MAC_VARIANTS u `i18n.py`), prečice Ctrl/Strg → ⌘.
- Firefox dodatak (26.9.2026, „nastaviti ekstenziju"): isti kod iz `extension/`, manifest pravi
  `python tools/build_firefox.py` (gecko ID `video-download@abnps.github.io`, background.scripts umjesto
  service_worker, Firefox 140+, Android 142+). Native host se registruje i pod `HKCU\Software\Mozilla\NativeMessagingHosts`
  s posebnim manifestom (`allowed_extensions`). Chromium-only opcije (npr. webRequest `extraHeaders`) samo uz
  provjeru postojanja. Potpis: Ahmed predaje ZIP na addons.mozilla.org kao „On your own" (nelistano) sa
  svog naloga. Potpisan .xpi ide u `site/firefox/`, a unos (verzija, link, sha256) u
  `site/firefox/updates.json` i `FIREFOX_XPI` u `tools/build_site.py`; test provjerava da se slažu.
  Nova verzija dodatka = veći `version` u `extension/manifest.json` (AMO ne prima isti broj dvaput).
- Android (prototip, `android/`; plan `00_plan/android_plan.md`): ključ za potpis je
  `%USERPROFILE%/.videodl/android-release.jks` + `android-release.properties` (nasumična lozinka), napravljen
  27.9.2026; Ahmed ima rezervnu kopiju u OneDrive Personal Vault. NIKAD novi ključ, nikad u repo/vault/logove:
  Android ne prima ažuriranje potpisano drugim ključem. Gradle ga čita iz tog foldera; bez njega release je
  nepotpisan. APK za dijeljenje: `C:/Video Downloader/Build/android/VideoDownload-android-<verzija>.apk`
  (+ .sha256); svaka nova verzija = veći `versionCode` u `android/app/build.gradle.kts`.
  Android je JAVNA beta od 27.9.2026 (Ahmed: „kao Mac beta, na GitHubu"): SVAKO izdanje mora imati i Android
  fajlove — `python tools/publish_android.py` (APK s verzijom, stalni `VideoDownload-android.apk` za sajt,
  `android.json` za ažuriranje u aplikaciji). Aplikacija sama ažurira i yt-dlp (isti `videodl/ytdlp_update.py`
  kao desktop, kopira se pri gradnji) i sebe (AppUpdater: SHA-256 + isti potpis + Androidov instaler).
- Stranica dobrodošlice dodatka (27.9.2026): `extension/welcome.html` se otvara SAMO pri prvoj instalaciji
  (`install.js` → `shouldWelcome`), spakovana je u dodatak (ništa s interneta, bez ID-a), stvarno pita program
  za vezu (`app-status`) i daje uputstvo za kačenje ikone po browseru. E2E (`tools/e2e_browser/run.mjs`) je provjerava.
  Firefox nije instaliran na razvojnom računaru; provjereno 26.9.2026 raspakovanim Firefoxom 156 (Marionette,
  `-remote-allow-system-access`): dodatak aktivan i potpisan, popup preko native messaging-a javlja „aplikacija radi".
- Microsoft Store (Ahmed 19.10.2026: „uskladiti naša ažuriranja sa MS Store"): aplikacija „Video Download by abnps"
  (Store ID 9NT46S6L7KGN, Partner Center nalog na abnpsdev@gmail.com; nalog i prijave mijenja Ahmed ili uz njegovu
  potvrdu). SVAKO izdanje ide i u Store: `tools/build_msix.py` (MSIX, Store potpisuje; isti broj verzije + „.0").
  Program u paketu sam sebe prepozna (`runtime.is_store_package`) i ne nudi naše ažuriranje. Paket isključuje
  virtualizaciju registra/fajlova (`unvirtualizedResources`) zbog veze s browserom — mora se obrazložiti pri
  provjeri. Pravila Storea 7.20: rizik je 10.2.2 (preuzimanje koda = naše ažuriranje yt-dlp-a), objasniti u napomeni.
- Rjeđa izdanja (Ahmedova odluka 25.9.2026): instaler nije digitalno potpisan, a SmartScreen ugled se
  skuplja po fajlu, pa svako novo izdanje kreće od nule. Izmjene se skupljaju i izdaju otprilike jednom
  sedmično ili kad je nešto važno; hitne popravke odmah. Popravke za sajtove idu preko ažuriranja
  yt-dlp-a, bez novog izdanja programa. Potpis koda se kupuje tek kad ga prilozi pokriju.
- Izdanje uz instaler s verzijom nosi i kopiju `VideoDownload-Setup.exe` (link na sajtu vodi na
  `releases/latest/download/VideoDownload-Setup.exe`); ažuriranje u aplikaciji tu kopiju ne koristi.
- Pravni dokumenti su u `videodl/assets/{eula,terms,privacy}_<jezik>.txt` (UTF-8 sa BOM-om, 5 jezika).
  Instaler: licencni ugovor + uslovi na stranici za prihvatanje, privatnost prije nje; aplikacija:
  Pomoć → Ugovori i licence. Izmjena jednog jezika traži izmjenu svih; testovi provjeravaju.
- Nova komponenta u paketu = novi unos u `videodl/legal.py` (COMPONENTS) i tekst licence; build pada
  ako za neku komponentu nema teksta u folderu `licenses`. Politika privatnosti mora pratiti svaku
  novu mrežnu vezu ili novi lokalni fajl.
- Svaka nova verzija dobija kratku bilješku u `videodl/changelog.py` na svih 5 jezika (Pomoć → Šta je
  novo); test pada ako je nema. Opis izdanja na GitHub-u je `changelog.release_notes(verzija)`.
- Javno je samo POSLJEDNJE izdanje (Ahmedova odluka 23.9.2026): prethodno se prebacuje u nacrt
  (`gh release edit <tag> --draft=true`), ne briše se. Od 6.12.2026 (ABNP, Ahmed „kreni") to NE radi `--publish`,
  nego poseban korak `publish_release.py --tag <tag> --retire-previous`, tek kad je sajt na novom izdanju i provjera
  javnog sajta prošla (dugmad vode na tačne fajlove iz `tools/release_files.json`; README, koraci 6–6c).
- Javna distribucija instalera nosi GPL obavezu za ffmpeg: uz izdanje mora stajati link na
  izvorni kod tog builda (vidi THIRD-PARTY-NOTICES u `tools/build_release.py`).
- Ažuriranje čita posljednje izdanje repoa `abnps/video-download` običnim HTTPS-om (od v0.6.2,
  bez GitHub naloga); `gh` prijava je samo rezerva ako GitHub odbije pristup (privatan repo)
  (bez tokena u .exe); izdanje mora imati `VideoDownload-Setup-<verzija>.exe`, `.exe.sha256`,
  `release.json` i `release.json.sig`.
- Potpis izdanja (v0.9.6, Paket 3): `videodl/release_signing.py`, Ed25519 (Cryptodome, već u paketu uz
  yt-dlp). `release.json` = {app, version, installer, size, sha256}; aplikacija ga provjeri javnim ključem
  iz `PUBLIC_KEYS` PRIJE preuzimanja instalera i odbija nepotpisano (`update.unsigned`). Privatni ključ je
  SAMO kod Ahmeda: `%USERPROFILE%\.videodl\release-signing-key.pem` — nikad u repo, vault ili log; bez
  njega (ili rezervne kopije) instalirane verzije 0.9.6+ više ne mogu dobiti ažuriranje. Zamjena ključa:
  novi javni ključ se doda u `PUBLIC_KEYS` u jednom izdanju potpisanom STARIM ključem.
- Build (`tools/build_release.py`): tačne verzije paketa i SHA-256 alata su u `tools/build-lock.json`
  (`requirements-lock.txt` za pip); neslaganje = build staje. Prije pakovanja pokreće sve testove
  (`VIDEODL_SKIP_CHECKS=1` samo u nuždi), u paket upisuje `BUILD-MANIFEST.json`. GitHub Actions
  (`.github/workflows/tests.yml`) pokreće testove na svaki push; sajt se objavljuje tek kad `test_site` prođe.
- yt-dlp: verzija koja RADI se nikad ne briše (`prune` je uvijek čuva); nova se aktivira tek pri
  sljedećem pokretanju i mora napraviti `YoutubeDL` (ne samo pročitati broj verzije). Ako ne može, briše
  se, dobija oznaku `<verzija>.neispravna` (više se ne preuzima) i radi prethodna ispravna.
- Stabilizaciono izdanje v0.9.4 (26.9.2026, Ahmed: „kreni" na pregled Codex-a): prije novih funkcija
  ispravljaju se problemi iz pregleda (Paket 1 gotov; Paket 2: imena fajlova po kvalitetu, prekid
  konverzije, provjera gotovog fajla; Paket 3 (v0.9.6): CI, zaključane verzije, potpisan opis izdanja,
  ograničen most, čišćenje zaostalih kolačića, obavijest o praćenju clipboarda, dijalozi u `dialogs.py`).
- yt-dlp se ažurira odvojeno od aplikacije (`videodl/ytdlp_update.py`): wheel sa PyPI-ja uz
  SHA-256, raspakuje se u `%LOCALAPPDATA%\VideoDownload\yt-dlp\<verzija>`, a `activate()` iz
  `pokreni.pyw` mora ostati PRIJE prvog `import yt_dlp` (inače radi verzija iz paketa).
- Red i istorija (`videodl/store.py`) se upisuju u folder podataka; u te fajlove NIKAD ne smiju
  ući kolačići. Izvještaj o problemu (`videodl/diagnostics.py`) skraćuje linkove na ime sajta.
- ffmpeg za paket: `python tools/build_release.py` uzima „essentials“ build iz
  `%LOCALAPPDATA%\VideoDownload-ffmpeg\x-ffmpeg-*-essentials_build\*\bin` (ili `VIDEODL_FFMPEG_DIR`);
  bez njega pada na ffmpeg sa PATH-a. Izvor: gyan.dev / github.com/GyanD/codexffmpeg, SHA-256 sa gyan.dev.
- Instalirana verzija koristi alate iz `tools/` pored `.exe`-a (ffmpeg, ffprobe, node);
  razvoj koristi PATH (`videodl/runtime.py`).

## Rad

- Testovi: `python -m unittest discover -s tests` (GUI testovi rade offscreen) i
  `node --test "tests/extension/*.test.mjs" "tests/site/*.test.mjs"`.
- Provjera sajtova (plan 1.0, 3.10.2026): `.github/workflows/sites.yml` svako jutro pokreće `tools/site_check.py`
  s najnovijim yt-dlp-om (YouTube, TikTok, Instagram, X, Dailymotion). Blokada GitHub servera = upozorenje; pad =
  sajt se promijenio. Mrtav testni video zamijeni drugim javnim (lista SITES).
- Poslije izmjene ekstenzije, hosta ili mosta: `node tools/e2e_browser/run.mjs`
  (pravi Edge sa privremenim profilom i `--load-extension`; ne dira Ahmedov profil).
- Najmanja izmjena koja rješava zahtjev; bez refaktorisanja nepovezanog koda.
- Commit samo poslije zelenih testova; push na `origin/main`.

## Primopredaja Claude → Codex (27.9.2026)

Claude pauzira do resetovanja tokena; dotle Ahmed radi s Codex-om. Ovo su dogovori iz Claudeovih sesija
koji nisu (ili nisu jasno) zapisani gore. Važe za svakog agenta.

### Dogovori s Ahmedom (ne mijenjati bez njegove izričite riječi)

- Izdanje (GitHub release, verzija u `videodl/__init__.py`, Android `versionCode`) se objavljuje SAMO kad
  Ahmed kaže „objavi". Povećanje verzije se ne commituje prije toga.
- Dva agenta rade u istom folderu: prije rada `git log -5` i `git status`; tuđe commite i izmjene nikad ne
  vraćati (revert) niti prepisivati — ako smetaju, pitati Ahmeda.
- Agent nikad ne šalje novac, ne unosi lozinke/pristupne podatke, ne pravi naloge; izmjena podešavanja
  naloga (GitHub, Google, PayPal…) samo uz Ahmedovu potvrdu. Brisanje GitHub izdanja/nacrta samo uz potvrdu.
- Privatni ključevi (`%USERPROFILE%\.videodl\release-signing-key.pem`, `android-release.jks`,
  `android-release.properties`) nikad u repo, vault, log ili poruku. Ahmed ih ima u OneDrive Personal Vault.
  NIKAD ne praviti novi Android ključ.
- Izgled sajta ostaje kakav jeste (Ahmed odbio „svjetlije, manje sjaja i naginjanja"). Bez Microsoftovih i
  Appleovih logotipa (pravno); dugmad i kartice su tekst: „Windows · macOS · Android" (u tekuć tekst može „Mac").
- PayPal dugme s oznakom „7.99" je namjerno. Dugmad za plaćanje koja ne rade se uklanjaju.
- 18+ se ne pominje u bilješkama o verziji; YouTube je izuzet od provjere 18+.
- Vault: bilješke se ne brišu, ne premještaju i ne preimenuju bez dozvole; dopisuje se, ne prepisuje.

### Android — tehničke činjenice

- Alati (van repoa): `C:\Video Downloader\Alati\` — `jdk-21`, `android-sdk` (build-tools 37.0.0, platforma
  android-37.0, NDK 29), `gradle-9.8.0`. `sdkmanager.bat` pokretati iz PowerShell-a (razmak u putanji lomi Bash).
- Stack: Kotlin + Jetpack Compose, AGP 9.2.1, Chaquopy 17 (Python 3.14, `yt-dlp==2026.8.19` preko pip-a),
  minSdk 29, targetSdk 36. Odluka B iz plana: bez GPL biblioteka (nema ffmpeg-a) — video (H.264) i zvuk (AAC)
  spaja Androidov MediaMuxer (`Muxer.kt`).
- `vd_core.py`: jedna yt-dlp sesija po preuzimanju, ali ponovno čitanje (re-extract) za svaki dio i novi
  `format_selector` po dijelu — ponovna upotreba pročitanih podataka daje YouTube 403. Prekid:
  `Cancelled(DownloadCancelled)`. Ograničeni dijagnostički događaji su u `cache/zadnji-log.txt`; nikad ne
  upisivati pun URL, zaglavlja ni sadržaj stranice. Stari dnevnik se čisti pri pokretanju i pri kopiranju izvještaja.
- `vd_net.py`: TikTok traži impersonaciju; zahtjevi idu kroz Kotlin `NativeHttp` s DESKTOP Chrome UA
  (mobilni UA ne radi).
- Desktop `videodl/{__init__,runtime,ytdlp_update}.py` se kopiraju u APK pri gradnji (Gradle `sharedPython`) —
  izmjena tih fajlova utiče i na Android.
- Prijava na sajt (`SiteLogin.kt`; Instagram 1.10.2026, TikTok i X 3.10.2026, `LoginSite` po linku; svaki sajt dobija
  SAMO svoje kolačiće). Prvobitno: Instagram prijava (`SiteLogin.kt`, 1.10.2026): korisnik se sam prijavi u ugrađenom WebView-u (Postavke →
  Instagram nalog ili dugme uz grešku „traži prijavu"); kolačići ostaju u WebView-u, a za svako čitanje/preuzimanje
  ide privremeni Netscape fajl (`cookie_file` u `vd_core.probe/download`) koji se briše na kraju. Nikad u dnevnik.
- Ažuriranje u aplikaciji (`AppUpdater.kt`): čita `releases/latest/download/android.json`, provjeri SHA-256 i
  da je potpis isti kao instaliran, instalira preko PackageInstaller-a.
- Objava: `python tools/publish_android.py --tag v<verzija>` postavlja APK samo u tačan postojeći nacrt
  izdanja; `--dry-run` samo gradi. Mac workflow se ručno pokreće za isti tag. `tools/publish_release.py`
  provjerava sve tri platforme; `--publish` tek po Ahmedovom nalogu „objavi“. Detalji su u `README.md`.
- Licence (2.10.2026): komponente APK-a su `ANDROID_COMPONENTS` u `videodl/legal.py`; tekstovi u
  `android/app/src/main/assets/licenses` (`python tools/android_licenses.py`), prikaz u Postavke → Licence otvorenog
  koda i na sajtu (licenses.html). Nova biblioteka u APK-u = novi unos + tekst; `test_android_licenses` pada inače.
- Test telefon: Ahmedov Samsung S26 Ultra. Bežični adb: `adb mdns services` → `adb connect <ip:port>`;
  Samsung gasi bežično otklanjanje grešaka kad se ekran zaključa. Ne tapkati automatski dok Ahmed koristi
  telefon — pitati ga ili ga pustiti da testira ručno. Na Samsungu Auto Blocker mora biti isključen prije
  USB otklanjanja grešaka i instalacije APK-a.
- Google provjera programera (DE/RS od 2027): $25 pun nalog ili besplatan ograničen (20 uređaja) — odluka
  čeka Ahmeda; vidi `00_plan/android_plan.md`.
  5.10.2026: nalog verifikovan (i broj telefona); paket `io.github.abnps.videodownload` prijavljen s ključem
  SHA-256 83:C2:…:72:30, dokaz poslan (mali APK s istim ključem i `assets/adi-registration.properties`);
  status „Registrovano" 5.10.2026 — APK se instalira i na certificiranim telefonima kad provjera krene. Fragment ostaje.

### Stanje 2.10.2026

- Objavljeno: Windows 0.9.7, macOS 0.9.7 (beta, .dmg pravi CI), Android 0.2.3 (beta, 3.10.2026: plejliste, 18+, MP3, prijava problema) u izdanju v0.9.7;
  dodatak 0.5.3 (Chrome/Edge). Sajt: Windows · macOS · Android, vodiči, changelog, 404. CI zelen (i Android posao).
- Android 0.2.1: Instagram prijava (SiteLogin.kt), dijeljenje iz prvog puta, licence, „Preuzmi video", zupčanik.
  Ažuriranje iz aplikacije (0.2.0-proba → 0.2.1) Ahmed potvrdio na S26 Ultra 2.10.2026.
- Android plejliste i 18+ (3.10.2026): `vd_core.probe` vraća spisak (extract_flat) → PlaylistScreen; 18+ po
  istim pravilima kao računar (`vd_core.is_adult` = `probe.is_adult`, test), potvrda `Job.adultOk` samo u memoriji
  (nikad u pending_jobs/istoriju); bez potvrde `ADULT_CONFIRM` → posao čeka (Phase.NEEDS_ADULT), ostali idu.
- winget (Ahmed 3.10.2026: „Da, uradi oboje"): paket `abnps.VideoDownload`, instaleri trajno u javnom repou
  `abnps/video-download-installers` (glavni repo javno drži samo posljednje izdanje, a winget traži stalni link).
  Prva prijava: microsoft/winget-pkgs#445943 (s naloga npgamy), zatvorena 20.10.2026 greškom (grana poslana bez
  prethodnika iz plitkog klona; ne može se ponovo otvoriti) → nova prijava #456435 za 1.0.2, ista grana
  `npgamy:abnps.VideoDownload-0.9.7`. Postupak za nove verzije: README korak 7. PAŽNJA: winget-pkgs klonirati bar s
  --depth 2 i commit praviti s roditeljem prethodnog commita grane (ne `--amend` na plitkom klonu).
- Instalacija s računara: `adb install --user 0 -r …` — bez `--user 0` APK ode i u Samsungov Dual Messenger
  profil (druga ikona sa značkom).

### Otvoreno (redom kako je predloženo Ahmedu)

1. Android: MP3 pored M4A (bez ffmpeg-a — riješiti bez GPL biblioteka ili pitati Ahmeda).
2. Android: plejliste i potvrda 18+ (ista pravila kao desktop, YouTube izuzet).
3. Android: razumljive poruke o greškama na 5 jezika (kao `widgets.friendly_error`).
4. Pravi test ažuriranja u aplikaciji: nova Android verzija (npr. 0.2.1, veći `versionCode`) → Ahmed u
   aplikaciji Postavke → Provjeri ažuriranje. Objava samo uz „objavi".
5. Android licence trećih strana (Material ikone, Chaquopy, yt-dlp, Python) u aplikaciji i na sajtu.
6. Firefox dodatak 0.5.3: ZIP za AMO (`python tools/build_firefox.py`); Ahmed ga sam predaje.

### Čeka Ahmeda

PayPal probna uplata 1 €; izvještaj prijatelja s Macom i prvi utisci s Androidom; Search Console provjera;
brisanje starih nacrta 0.9.4/0.9.5 (traži potvrdu); čišćenje e-maila u `abnps/.github` i GitHub privatnost
e-maila; prazan stari OneDrive folder (briše Ahmed); Trusted Signing (ponuđeno istraživanje).
Kasnije: privatni repo, Video Toolkit.
Video Toolkit (Ahmed 5.10.2026): na Google Play TEK POSLIJE Video Download 1.0.0; prvo potpuno besplatan
(rezanje, MP3, smanjivanje fajlova s telefona; bez preuzimanja sa sajtova — Play to ne prima ni bez YouTubea),
„Pro" (npr. titlovi bez interneta) tek poslije poreskog savjetnika. Play Console (25 $, odluka Ahmeda), ime
programera „abnps", kao ne-trgovac dok nema prodaje (trgovac = javno ime, adresa, telefon po EU DSA).
Video Download ostaje van Playa (sajt, GitHub, Obtainium); 12 testera × 14 dana skupljati unaprijed.
Dopuna (Ahmed 5.10.2026): bez reklama; savjetnik trenutno nije moguć → Toolkit samo besplatan, bez prodaje
(ne-trgovac). U Play aplikaciji NEMA PayPal/Ko-fi/Stripe dugmadi (Play traži Googleovo plaćanje i za napojnice);
dozvoljen samo link na naš sajt. Poreska pitanja: samo pisano (detalji van repoa).

## Provjera kvaliteta poslije 1.0.3 (21.10.2026)

- Grana `quality-review-20261021`, radni folder `C:\Video Downloader\Projekat-provjera`; verzije nisu povećane.
  Androidov sistemski dnevnik koristi samo očišćenu kategoriju greške; desktop izvještaj ne otkriva putanje alata.
  Oštećen zapis dostignuća ne ruši učitavanje niti ponavlja čestitke. Popup dodatka otključava dugmad i prikazuje
  grešku kada se veza s pozadinom prekine. Sajt više ne potvrđuje neuspjelo kopiranje, razlikuje ručnu Edge/Chrome
  instalaciju od Firefox stranice i nudi APK prije uputa. Detalji i prijedlozi: `00_plan/pregled_kvaliteta_2026-10-21.md`.
- Python discover: 445 testova, 2 preskočena; poslije posljednje izmjene dijagnostike i fokusirana provjera 67/67.
  Node dodatak i sajt: 28/28. Android lint/testDebugUnitTest/assembleDebug uspješni (4 Kotlin testa, bez lint grešaka).
  E2E u privremenom Edge profilu prošao; za tu probu korišten je omotač iz `Build/quality-review-tests` koji čuva
  i vraća postojeće native-host fajlove i svih šest HKCU vrijednosti. Pokretanje samog starog E2E runnera i dalje
  registruje razvojni host: prije takve probe zaštititi postojeću Store registraciju. Nema nove probe na telefonu.
- Nastavak istog pregleda: Android `MainState` (ViewModel) čuva ekran i rezultat tokom rotacije/promjene jezika;
  čitanje nije vezano za uništenu aktivnost. Mali Bundle obnavlja link/navigaciju poslije gašenja procesa i po
  potrebi ponovo čita link, bez automatskog preuzimanja. Isti Share intent se ne obrađuje opet pri obnovi;
  nova dijeljenja poništavaju stare rezultate. Izbor kvaliteta, zvuka/isječka i stavki plejliste je saveable;
  potvrda 18+ nije. Prevelik unos (>8192 znakova) ne ide u Bundle i ne skraćuje se u drugi URL.
- Početna sajta ima automatski i ručni izbor Windows/macOS/Android: glavno/malo dugme, zahtjevi i kartica uputa
  ostaju usklađeni. Bez JS-a vidljiva su sva tri stvarna linka. Samo Windows prikazuje veličinu EXE instalera;
  postojeća animacija ostaje desktop demo. Privatnost na svih 5 jezika opisuje lokalno čuvanje Android stanja.
  Završni Python discover: 447 testova (2 preskočena); Node 31/31; naknadno sajt/pravni dokumenti 35/35.
  Stvarni lokalni Edge prikaz provjeren na 320/390/1280/1440 px, bez JS-a i uz smanjeno kretanje.
  Konačni Android lint/test/debug build: 10 Kotlin testova, 0 lint grešaka, 35 ranijih upozorenja.
  Sačuvani izbor plejliste provjerava otisak redoslijeda URL-ova; promjena liste poništava stare indekse.
  Izmjene ostaju lokalne u istoj grani do Ahmedove potvrde spajanja/objave.

## Sakuplja se za sljedeće izdanje (Ahmed 15.10.2026: izdanje tek kad se skupi puno izmjena)

Ne praviti izdanje za svaku sitnicu; izmjene idu na main, a izdanje se objavljuje tek na Ahmedovo „objavi".
1.0.12 spojeno (Ahmed 8.12.2026: „oboje kao 1.0.12", lokalno pa stani): grana `izdanje-1.0.12-spojeno` u
`C:\Video Downloader\Build\wt-proba-1012` = `sljedeca-verzija` (833e9aa, c5df0b3, 85bd948, od maina 84a9e61) +
necommitovana priprema iz `wt-velicina` (ispod). Na sajtu ostaje animacija s maina, a iPhone dio iz pripreme ide uz nju;
`.phone-stage`/`.phone-actions` izbačeni. Verzija 1.0.12 (Android versionCode 24, dodatak 1.0.6) i „Šta je novo"
nisu commitovani do „objavi". `build_release.same_version`: yt-dlp sa PyPI-ja u METADATA piše „2026.12.06", a
spisak „2026.12.6"; bez toga build staje. Store tekst: `00_plan/store_opis_1.0.12.md`.
Za 1.0.12 (grana `izdanje-1.0.12` u `C:\Video Downloader\wt-velicina`, od maina 898b0dc; nije commitano):
- „Šta je novo" po platformi (Ahmed 6.12.2026: „od sad svaka platforma za sebe"): `changelog.PLATFORM_TAGS` daje za
  svaku stavku platformu (windows, mac, linux, android, desktop = sva tri računara; None = sve). Program na računaru
  prikazuje samo svoj sistem (`current_platform`), Android dobija samo svoje (`tools/android_changelog.py`), GitHub i
  sajt sve s natpisom („Android: …"). Od 1.0.12 oznake su obavezne (test). Store tekst piši samo s Windows stavkama.
- yt-dlp 2026.12.6 traži yt-dlp-ejs==0.9.0, a 1.0.11 nosi 0.8.0. Updater u programu skida samo yt-dlp, pa kod
  korisnika 1.0.11 novi yt-dlp odbija stari ejs („lib script version 0.8.0 is not supported … n challenge solving
  failed"); proba 6.12.2026 na probnom videu: 28 formata umjesto 38, preuzimanje radi. Ispravka u
  `videodl/ytdlp_update.py`: `ejs_pin` čita pin iz `requires_dist` (noćna: s `…/yt-dlp/<v>/json`), `_install_ejs`
  preuzme taj wheel (SHA-256 sa PyPI-ja) u isti folder, `_Finder` uvozi i `yt_dlp_ejs` iz tog foldera (inače iz
  paketa); neuspio ejs ne zaustavlja ažuriranje. Prava proba sa PyPI-ja: „Using challenge solver … v0.9.0", 38
  formata. Zaključano: yt-dlp 2026.12.6, yt-dlp-ejs 0.9.0 (i Android/Chaquopy yt-dlp).
- Sajt (Ahmed 6.12.2026): SHA-256 linkovi više nisu ispod dugmadi; tamo je samo zelena oznaka „✓ Zvanični fajl"
  (`site_verify.badge`) koja vodi na vodič `verify.html` (5 jezika: objašnjenje, tabela .sha256 tačne verzije za
  sve fajlove, naredbe Get-FileHash / shasum / sha256sum). Prenosiva verzija je samo link na .zip.
- Codexov pregled 1.0.11 (6.12.2026), ispravke s testovima:
  računar: folder poglavlja „%(title).100B [%(id)s]" (dva videa istog naslova više ne prepisuju poglavlja);
  titl isječka se reže na raspon i pomjera na početak (`download.clip_subtitle_file`, PP poslije pretvaranja u SRT);
  updater dopunjava yt-dlp-ejs koji prvi put nije stigao (bez ponovnog skidanja yt-dlp-a).
  Android: titl koji izvor oglasi a ne da ne ruši video (`vd_core._run` ponovi bez titla, 6. polje "1" →
  „Završeno, bez titla"); brze ikone poštuju nevažeći isječak (`canStart`); obavještenje novog posla ne mijenja
  naslov posla koji radi; veličina se mjeri poslije upisa titla u sliku.
  Dodatak: klik nalazi isti snimak i kad mu je potpis osvježen (`detect.findMedia`).
  Sajt: „preuzimanja odjednom na računaru" (Android redom); na iPhoneu/iPadu dugmad za računar skrivena dok se
  sistem ne izabere, „Pošalji link" je dugme. Vodič verify.html: zamijenjeno paketom za sajt (ABNP 6.12.2026,
  isto kao na mainu): dugmad i vodič iz `tools/release_files.json`, kartica po fajlu, uputa za tačno izabrani fajl.
  Android „Ponovi samo titl": kad titl izostane (`subtitles_not_saved`), istorija pamti link videa
  (`HistoryItem.url`), a kartica nudi dugme (`SubtitleRetry.canRetry`). `SubtitleRetry.run` zove
  `vd_core.subtitles_only` (skip_download, isti izbor jezika; titl koji ni sada ne stiže → prazna lista), titl
  ide u Preuzimanja pod imenom videa iz MediaStore-a, a uspjeh briše poruku (`History.replace`). Video se ne
  dira (ni titl u slici). Testovi: `test_android_core.AndroidSubtitlesOnlyTest`, `SubtitleRetryTest.kt`.
  Nije probano na telefonu.
- Nastavak pregleda 6.12.2026 (Ahmed: „nastavi"):
  otisak direktnog toka ponovo kodira %, & i = u parametrima (`presets._query_part`): „?x=a%26y%3Db" i
  „?x=a&y=b" više ne daju isto ime; obični linkovi zadržavaju stari otisak. Program i dodatak imaju isti spisak
  privremenih parametara (`presets.VOLATILE_PARAM_NAMES` = `VOLATILE_PARAMS` u detect.js, test).
  Ponovljen zadatak s titlom u slici: titl preuzet iznova više se ne računa kao novo preuzimanje videa
  (`download._SUBTITLE_EXTS` u `_Attempt.progress_hook`), pa se titl ne upisuje dvaput i stoji „Već preuzeto".
  Stranica dodatka: uz dugme Firefox/Edge „Verzija u ovoj prodavnici: …" iz `tools/store_versions.json`;
  osvježava ga `python tools/store_versions.py` (AMO API, Edge getproductdetailsbycrxid) kad prodavnica odobri.
  „Prikaži sve fajlove ovog preuzimanja": `DownloadResult.extra_files` (`download.companion_files`: titlovi
  „stem.*.srt/vtt/ass/ssa/lrc" pored videa i folder poglavlja iz `info["chapters"][i]["filepath"]`) → `QueueItem.extra_files`;
  dugme s folderom na gotovom redu zove `desktop.reveal_all`: na Windowsu SHOpenFolderAndSelectItems označi
  video (i MP3), titlove i folder poglavlja odjednom (proba 6.12.2026 u pravom Exploreru); Mac/Linux i greška →
  kao ranije samo glavni fajl. Tooltip `row.reveal_all_tip` samo na Windowsu. Test: `test_all_files.py`.
Za 1.0.11 (Ahmed 22.11.2026: „odloži dok se sakupi još izmjena"; lokalna grana `velicina-pretraga`, ideje iz
analize konkurencije Video Downloader XT i VidBee):
- Procjena veličine prije preuzimanja (`videodl/sizes.py`): pri čitanju jednog videa za svaki format isti izbor
  formata kao preuzimanje (yt-dlp `FormatSorter` + `build_format_selector`), red piše „Čeka · ~156 MB"; MP3 iz
  trajanja (192 kb/s), AVI za auto bez procjene; procjena se čuva u redu (`store._QUEUE_FIELDS`). Test: `test_sizes.py`.
- Pretraga u glavnoj listi (`FilterBar.search`, `widgets.search_matches`): sve riječi, bez velikih slova i kvačica
  (`fold_text`, đ→d), zajedno s karticama filtera; bez pogotka poruka `filter.no_match`. Test: `test_list_search.py`.
- Sajt: SHA-256 link (`.sha256` tačne verzije) ispod svakog dugmeta za preuzimanje i rečenica o zvaničnim izvorima
  (`site_home.VERIFY_TEXT`, `build_site.checksum_urls`); „Sve besplatno" u obećanjima; titl iz govora i za bs/hr/sr.
  Tekst za Store je spreman u `00_plan/store_opis_1.0.11.md`.
- Prenosiva Windows verzija (Ahmed 26.11.2026): `VideoDownload-Windows-portable-<v>.zip` (+ `.sha256` i stalna kopija
  `VideoDownload-Windows-portable.zip`) pravi `build_release.make_portable_zip`; isti paket kao instaler uz oznaku
  `portable.txt`. Tada `runtime.enable_portable_mode` (u `launch.run`) postavlja `VIDEODL_DATA_DIR` na „Podaci" pored
  programa (podešavanja kao INI, red, istorija, yt-dlp, model); host za browser oznaku traži i iznad `host\`
  (`native_host.data_dir`). Ažuriranje ne pokreće instaler nego otvara stalni .zip (`updater.PORTABLE_URL`,
  `update.portable`). Veza s browserom: prenosiva verzija se upisuje samo kad drugog ispravnog hosta nema
  (`native_messaging.portable_may_register`; proba 26.11.2026: bez toga je probni .zip preuzeo vezu od instalirane
  Store verzije). `publish_release.required_assets` traži sva tri fajla; Windows workflow ih dodaje nacrtu. Test:
  `test_portable.py`.
- Sigurnost (Ahmed 26.11.2026: „ubaci sigurnosne ispravke u 1.0.11"): curl_cffi 0.16.3 → 0.17.0 (ugrađeni brotli
  1.2.1 protiv „http2shell" i izbačen kompromitovan eMudhra certifikat; yt-dlp 2026.11.23 podržava curl_cffi do 0.17.x),
  certifi 2026.10.23 → 2026.11.20, Node.js v24.14.1 → v24.22.3 (tri sigurnosna izdanja; Node izvršava YouTubeov JS
  za yt-dlp) za Windows, Mac i Linux, i yt-dlp u paketu 2026.8.19 → 2026.11.23 (računar i Android/Chaquopy);
  PyInstaller 6.22.2 → 6.22.3 (zakrpa iste serije); PySide6/shiboken6 6.11.2 → 6.11.3 (Ahmed 3.12.2026, zakrpa
  iste serije; 6.12 namjerno ne, nova serija).
  Lokalni build: Node u `C:\Video Downloader\Build\node-24.22.3` (zip provjeren po SHASUMS256 s nodejs.org).
- Android pretraga na ekranu Preuzimanja (Ahmed 26.11.2026: „ubaci sve 1-4"): polje iznad filter čipova,
  isto pravilo kao na računaru (`foldText`, `searchMatches` u DownloadsScreen.kt: sve riječi u naslovu ili linku,
  đ→d, bez kvačica), bez pogotka `search_no_match`; ikona `ic_search` (Material). Test: `SearchTest.kt`.
- Folder po kanalu (Postavke, isključeno dok se ne uključi): jedan video dobije `subfolder` = kanal ili autor
  (`probe._channel`: channel, uploader, creator, artist); plejlista ostaje u svom folderu. `QueueItem.channel_folder`
  (čuva se u redu) isključuje takav podfolder iz dostignuća za plejlistu. Test: `test_channel_folder.py`, `test_gui`.
- Proces izdanja: `publish_release.tools_folder()` traži folder „Alati" (Android SDK, JDK 21) iznad projekta, pa
  provjera radi i iz worktreeja bez ANDROID_HOME/JAVA_HOME; završna poruka nabraja i Linux i prenosivu verziju.
- Ispravke iz Codexovog pregleda 1.0.10 (Ahmed 3.12.2026: „ubaci sve po prijedlogu"), sve s testovima:
  računar: MP3 pored praznog/oštećenog fajla istog imena dobija slobodno ime (`download.free_path`), ne lažno
  „Već preuzeto"; prekinut titl iz govora ostavlja `speech_pending`, pa „Pokušaj ponovo" pravi titl iz postojećeg
  videa; dostignuća i mjesečni pregled za isječak broje njegovo trajanje (`QueueItem.played_duration`) i stvarni
  titl (`DownloadResult.subtitles`); model govora iste veličine se provjerava po SHA-256 prije nastavka; samostalni
  host.py (instalacija iz izvora na Linuxu) više ne uvozi `.runtime`; `publish_release` poslije uspješne objave
  javlja `PublishedWithErrors` („JE objavljen…", uz `--installers-only`), ne „Izdanje nije objavljeno".
  Dodatak 1.0.5 (objaviti na Edge Add-ons i AMO uz 1.0.11): snimci iste putanje s različitim `?id=` ostaju odvojeni
  (ključ zanemaruje samo potpise i rokove, `VOLATILE_PARAMS`), HTML stranica na `.m3u8` adresi nije video.
  Android: neuspio upis titla se javlja („Završeno, bez titla", napomena na kartici), prekid briše i titlove;
  titl se ne može uključiti uz isječak; isječak u istoriji/pregledu/dostignućima ima svoje trajanje; „Pokušaj
  ponovo" ne briše crvenu karticu unaprijed (`History.addReplacingFailed`); Android 15 rok od 6 sati za dataSync:
  `onTimeout` zaustavlja servis, poslovi ostaju kao prekinuti („Android je zaustavio…"), a pad `startForeground`
  poslije roka se hvata. Sajt: iPhone/iPad (i iPadOS kao „MacIntel" s dodirom) dobijaju poruku i „Pošalji link"
  (`site_home.IOS_TEXT`). README počinje tabelom platformi. Za kasnije: zbir veličine plejliste, istorija po fajlu.
- Drugi prijedlog iz pregleda (3.12.2026): Android posao pamti odredište (`Job.location`, `saveLocation` u
  DownloadState.kt; promjena postavke dok posao čeka ga ne mijenja), ekran kvaliteta unaprijed kaže da uz titl i
  video ide u Downloads, a gotova kartica i obavještenje pokazuju stvarni folder (`HistoryItem.location`).
  Računar: grupa s neuspjelim stavkama pokaže karticu „Sačuvano 18 od 20" s „Ponovi neuspjele (2)" samo za tu
  grupu (`_note_batch_partial`, `_retry_items`). Sajt: uz Store dugme instaler piše „Preuzmi .exe za Windows 10 i
  11" (`site_home.EXE_BUTTON`).
- Treći prijedlog (sajt, 3.12.2026): „Mac" u vodičima vodi na `index.html#panel-mac`; Firefox i Edge na stranici
  dodatka u dva koraka (`build_site.STORE_STEPS`: 1. program s linkom, 2. dodatak); izbor Android na vrhu pokaže
  telefon (postojeći snimak) i „1. Podijeli · 2. Video Download · 3. Izaberi kvalitet" umjesto demoa za računar, a
  „Kako radi" korake za telefon (`site_home.ANDROID_HERO`, `[data-how]`); kartice „Samo zvuk" i „Plejliste" vode na
  vodiče (`TILE_GUIDES`). Promo stranice i dalje bez riječi YouTube/TikTok (`build_site` to provjerava).
- Priprema 1.0.11 (Ahmed 3.12.2026: „pripremi 1.0.11"): `__version__` 1.0.11, Android versionCode 23 / 1.0.11,
  dodatak 1.0.5, „Šta je novo" na 5 jezika (`changelog.py`, `android_changelog.py`). Povećanje verzije se ne
  commituje prije „objavi".
Za 1.0.3:
- Android: podsjetnik za prilog kao na računaru (Support.kt, SupportUi.kt): traka na Početnoj svakih 10 preuzimanja,
  prozor jednom sedmično (prvi put poslije 5), „Već sam podržao" 90 dana, najviše jedan poziv dnevno zajedno s
  čestitkom. Postavke → Verzija otvara „Šta je novo" (posljednje 3 verzije) iz assets/changelog.json; poslije
  izmjene videodl/changelog.py pokrenuti `python tools/android_changelog.py` (test pada ako nije osvježeno).
- Store verzija, veza s browserom (Claudeova lokalna proba 20.10.2026, Windows 11 26300):
  Store 1.0.2.0 već ima ispravan stalni alias i JSON manifest, ali stari HKCU ključ
  `com.videodl.bridge` ostaje u privatnom registru paketa.
  `virtualization:ExcludedKeys` + `unvirtualizedResources` s glavnom aplikacijom
  `EntryPoint="Windows.FullTrustApplication"` upisuje ključeve u stvarni HKCU za probna imena
  `abnps.registry.probe` i `com.videodl.bridge2`, s tri ključa, aliasom i ExcludedDirectory.
  Za tačno `com.videodl.bridge` upis ipak ostaje u privatnom registru čak i pod novim probnim identitetom paketa.
  Dodatne probe 20.10.2026 nakon uključivanja Developer Modea: prethodno nekorišteno ime
  `io.github.abnps.videodownload4` sa šest ExcludedKey unosa prvi put je dalo tri `Test-Path=True` van paketa.
  Nakon uklanjanja paketa i brisanja ta tri ključa, ponavljanje s ISTIM imenom dalo je Chrome=True,
  Edge=False, Mozilla=False. Svježe ime `...videodownload5` u odvojenom PyInstaller paketu pokrenulo je
  stvarni `install_native_host`: `is_store_package=True`, alias postoji, sva tri HKCU ključa su vidljiva
  van paketa i status kroz alias je vratio `ok=true`. I taj paket/ključevi su uklonjeni. Nalaz snažno
  povezuje neuspjeh s ponovnom upotrebom obrisane putanje; unutrašnji Windows uzrok nije dokazan i
  AppModel/StateRepository/Helium se ne smiju ručno čistiti. `win32App` nije potreban.
  Završno ime hosta `io.github.abnps.videodownload.bridge` nije korišteno ni brisano u probi.
  Program registruje i staro ime radi starih dodataka; novi dodatak pokušava staro samo kad novi host
  nije pronađen. Tri ExcludedKey su za novo, tri za staro ime. Alias ostaje na glavnoj aplikaciji jer
  je Microsoft odbio skrivenu drugu aplikaciju bez `HeadlessAppBypass`. Upute i sirovi rezultati su u
  `00_plan/store_browser_link_probe.md`. Store ostaje privatan do Ahmedove zasebne
  odluke o javnoj objavi. Ahmed nema Windows 10 za probu, pa novi Store MSIX
  za sada traži Windows 11 (`TargetDeviceFamily MinVersion=10.0.22000.0`). Ako se Windows 10
  kasnije želi vratiti u Store, prije toga treba zasebno potvrditi registraciju hosta na njemu.
  Dodatna provjera 20.10: zatečene vrijednosti `probe` u starim Chrome/Firefox HKCU ključevima
  zamijenjene su putanjama postojećih ispravnih manifesta (rezervne `.reg` kopije u
  `Build\store-legacy-key-repair-20261020`); Edge nije mijenjan. Izolovani Edge s trenutnim
  dodatkom preko starog imena dobio je od instalirane Store 1.0.2 odgovor `ok=true`.
  Ovo potvrđuje kompatibilni put, ne registraciju završnog novog imena poslije ažuriranja.
  Svjež lokalni build pune aplikacije i MSIX iz grane prošao je `--self-test` (verzija nije
  mijenjana); nije instaliran niti poslan. Pri buildu iz Codexa ukloniti njegove `poppler/libheif`
  putanje iz `PATH`-a, inače PyInstaller pokupi tuđe DLL-ove i QtCore ne može da se učita.
  `tools/check_store_browser_link.py` je read-only provjera za period poslije privatnog
  Store ažuriranja: traži najmanje 1.0.3.0, sva tri stvarna HKCU ključa novog imena,
  ispravne JSON manifeste i status odgovor aliasa. `--legacy` prolazi na 1.0.2.0;
  osnovni poziv nije prolazio na 1.0.2.0. Završni rezultat za 1.0.3.0 je zapisan ispod.
  Izolovana proba 20.10.2026: posebna nepotpisana kopija punog paketa (s testnim
  Publisher OID-om) u Windows Sandboxu 11/b26100 upisala je novo ime u stvarni
  HKCU za Chrome, Edge i Firefox; sva tri manifesta i alias su ispravni, status
  preko aliasa je `ok=true`. Detalji su u `00_plan/store_browser_link_probe.md`.
  Ovo je bio test prije Store-potpisanog ažuriranja; zasebna privatna proba je sada obavljena.
  Dodatna proba u čistom Sandboxu: Edge s trenutnim raspakovanim dodatkom je,
  bez starih HKCU ključeva, preko novog hosta preuzeo lokalni sintetički MP4.
  Isto je uspjelo kad je program bio zatvoren (alias ga je pokrenuo) i nakon
  lokalne nadogradnje probnog paketa 1.0.2.0 → 1.0.2.1; SHA-256 sva tri
  preuzeta fajla odgovara izvoru. Detalji u `00_plan/store_browser_link_probe.md`.
  To tada još nije bilo stvarno Store-potpisano ažuriranje. Ahmed je 20.10.2026 uslovio
  1.0.3 time da sve radi; privatna Store proba je potom prošla. Završni Windows build
  prošao je 440 Python testova (2 preskočena), 24 Node testa i self-test spakovane
  aplikacije. MSIX
  1.0.3.0 je u Partner Centeru validiran i poslan kao Submission 3, uz publiku
  samo u grupi „Proba” i bez datuma automatskog javnog otvaranja. Certifikacija
  je prošla 20.10.2026; poslije Ahmedovog „kreni” pokrenuta je ručna privatna
  objava. Partner Center zatim je prikazao „Your product is now updated” i
  Submission 3 kao aktivnu. Store je zatim na Ahmedovom računaru preuzeo privatno
  ažuriranje: `Get-AppxPackage` pokazuje 1.0.3.0, Status=Ok. Prvo pokretanje
  programa samo je registrovalo novo ime `io.github.abnps.videodownload.bridge`
  u stvarni HKCU za Chrome, Edge i Firefox. `tools/check_store_browser_link.py`
  prošao je prije i poslije ponovnog pokretanja programa. Privremeni Edge profil
  s trenutnim dodatkom dobio je `ok=true` preko novog imena; kad je program bio
  zatvoren, zahtjev ga je ponovo pokrenuo (`launched=true`). Edge je zatim
  prepoznao lokalni sintetički MP4, poslao ga Store aplikaciji i gotov fajl je
  imao isti SHA-256 kao izvor. Dva probna reda i fajla uklonjena su nakon provjere.
  Detalji su u `00_plan/store_browser_link_probe.md`. Windows 10 i instalirani
  dodatak iz Edge prodavnice nisu direktno testirani na ovom računaru; novi Store
  MSIX i dalje traži Windows 11. Ahmed je potom odobrio javnu dostupnost i puno
  izdanje 1.0.3 za postojeće kanale. GitHub 1.0.3 je javno objavljen 21.10.2026
  s Windows, Mac i Android paketima; Firefox dodatak 1.0.3 je odobren na AMO,
  a winget PR #456435 je ažuriran na 1.0.3. Store Submission 4 poslan je s javnom
  publikom, samo provjerenim paketom 1.0.3.0 i ručnom objavom poslije certifikacije.
  Dok certifikacija ne završi i ne klikne se Publish now, Store ostaje privatan za
  grupu Proba; `STORE_LIVE` na sajtu ostaje False. Edge dodatak 1.0.3 je pripremljen
  u Partner Centeru, ali slanje čeka završetak otkazivanja prethodne 1.0.2 prijave.
PRAVILO (Ahmed 25.10.2026): Microsoft Store se ažurira RJEĐE od GitHuba (certifikacija dugo traje): nova Store prijava
tek kad se skupi više ispravki; male izmjene idu samo na GitHub/sajt. Android izmjene (npr. „Bez zvuka") Store ionako ne dira.
PRAVILO (Ahmed 18.10.2026): na ovaj spisak i u bilješke izdanja (`changelog.py`) idu samo VEĆE promjene
(nova funkcija, primjetno poboljšanje, važna ispravka). Sitnice (izgled, poravnanje, mali popravci) samo commit na main.

### Objavljeno u 1.0.2 (20.10.2026; winget PR #456435; Store i Edge prijave poslije objave)
- Microsoft Store verzija (obavezno prije javne objave u Storeu): veza s browserom. Provjereno 19.10.2026 na Store
  1.0.1.0: fajl manifesta ide na pravo mjesto, ali ključevi HKCU\...\NativeMessagingHosts\com.videodl.bridge ostaju
  u mjehuru paketa uprkos desktop6:RegistryWriteVirtualization=disabled (vide se samo unutar paketa). Uz ručno
  upisane ključeve dodatak javlja „aplikacija radi" (videodl-host.exe iz WindowsApps radi). Popravka: u
  build_msix.py virtualization:ExcludedKeys za tri NativeMessagingHosts putanje (ili upis preko procesa izvan
  paketa); i native_host.launch_app za Store verziju pokretati preko shell:AppsFolder\<PFN>!VideoDownload (direktan
  VideoDownload.exe radi bez identiteta paketa pa bi nudio naše ažuriranje). Prije slanja probati lokalno.
  URAĐENO u kodu 19.10.2026 (makeappx prihvata manifest, testovi): build_msix.py dodaje virtualization:
  ExcludedKeys (3 ključa) + ExcludedDirectory $(KnownFolder:LocalAppData)\VideoDownload; native_host.
  store_launch_command (host iz ...\WindowsApps\<ime>_..._<izdavač>\ → explorer.exe shell:AppsFolder\...).
  JOŠ NIJE PROBANO na pravom Store paketu: provjera tek s 1.0.2 u privatnoj grupi „Proba" (ključevi vidljivi
  u regedit van paketa, dodatak „aplikacija radi", klik iz browsera otvara Store verziju bez ponude ažuriranja).
  Ako ključevi i dalje ostanu u mjehuru: upis registra iz procesa koji izlazi iz paketa (breakaway).
  Dodano: App Execution Alias „abnps-videodl-host.exe" (pokreće videodl-host.exe) na GLAVNOJ aplikaciji; posebna
  skrivena aplikacija BrowserHost (AppListEntry=none) je 20.10.2026 odbijena pri postavljanju (traži „HeadlessAppBypass");
  Store verzija u registraciju upisuje %LOCALAPPDATA%\Microsoft\WindowsApps\abnps-videodl-host.exe (stalna
  putanja; folder paketa nosi verziju i mijenja se pri Store ažuriranju). Pri probi provjeriti i da browser
  pokreće host preko aliasa (stdin/stdout).
  Windows 10 (Codex pregled 20.10.2026): ExcludedKeys/ExcludedDirectory važe tek od Windowsa 11; na Win10 važi
  desktop6 „disabled" (nije provjereno da li tamo pušta HKCU). Proba na Win10 nije moguća bez takvog računara;
  ako prijave stignu s Win10, rješenje je upis registra iz procesa izvan paketa.
  Napomena za provjeru (Notes for certification) uz 1.0.2: unvirtualizedResources sada samo za 3 ključa
  HKCU\Software\{Google\Chrome,Microsoft\Edge,Mozilla}\NativeMessagingHosts\com.videodl.bridge i
  %LOCALAPPDATA%\VideoDownload; alias abnps-videodl-host.exe na glavnoj aplikaciji (pokreće videodl-host.exe) daje
  browseru stalnu putanju.
  Poznato: Store ne briše te ključeve pri deinstalaciji (dodatak tada javlja da program nije povezan); ako su
  instalirane obje verzije (instaler i Store), browser koristi onu koja je zadnja pokrenuta.
- Edge Add-ons: program prihvata i ID dodatka iz Edge prodavnice (glikmhiifcloegaachgkhinigmnhnjpo). Nacrt u
  Partner Centeru (Edge → Video Download) je popunjen; pri izdanju: `python tools/build_edge.py`, Packages →
  Replace, pa Publish (tek kad je 1.0.2 objavljen, inače stari program odbija dodatak iz prodavnice).
  Opis u prodavnici: EN, DE, ES, FR (jezike prodavnica čita iz extension/_locales; bosanski Chrome/Edge ne
  podržava kao jezik dodatka). Ime i kratki opis dodatka sada su __MSG_extName__/__MSG_extDescription__.
- Sajt: dugme „Microsoft Store" uz Windows dugme i rečenica u Windows uputstvu (5 jezika) su spremni u
  `tools/site_home.py`; kad Store verzija postane javna: `STORE_LIVE = True`, `python tools/build_site.py`, commit.
- Program: dostignuća (Ahmed 19.10.2026). Čestitka na 10, 50, 100… novih preuzimanja (`support.MILESTONES`) i 18
  dostignuća u `videodl/achievements.py` (zvuk, cijela lista 10+, isječak, 4K, iz browsera, format za auto, titlovi,
  video 2 h+, 4 istovremeno, uspjeh poslije ponovnog pokušaja, noću 0–4 h, 5/25 sajtova, 1/10/100 GB, 7 dana zaredom,
  godinu dana). Čestitka tek kad ništa ne radi, više njih u jednom prozoru; poruka i dugme za prilog najviše jednom
  dnevno i ne poslije „Već sam podržao". Pomoć → Moja dostignuća (spisak, ukupno preuzimanja i GB). Sve samo lokalno
  (`achievements/state` u podešavanjima). Ahmed: bez prekidača za isključivanje čestitki.
- Android: dostignuća (20.10.2026, `Achievements.kt`, `AchievementsScreen.kt`): isti broj preuzimanja i ista pravila
  kao računar, bez „auto" i „4 istovremeno"; dodatno Podijeljeno, widget, pločica, Pozovi prijatelja. Čestitka
  (kartica s ikonom u krugu) kad ništa ne preuzima; Postavke → Podrška → Moja dostignuća. Provjereno na S26 Ultra.

### Objavljeno u 1.0.1 (18.10.2026; winget PR #445943 prebačen na 1.0.1)
- Program: Pomoć → „Discord zajednica" (`DISCORD_URL` u `videodl/dialogs.py`, ista pozivnica kao na sajtu).
- Android: Postavke → „Discord zajednica"; na ekranu kvaliteta brza dugmad ♪/🎥 gore desno (prekrivala trajanje).
- Android: meni gotovog preuzimanja (⋮) → „Izbriši s uređaja" (crveno, uz potvrdu): briše fajl preko MediaStore-a i
  stavku s liste; fajl iz ranije instalacije Android briše tek uz sistemsku potvrdu (`createDeleteRequest`).
  Kompajlirano i lint OK 17.10.2026; NIJE još probano na telefonu.
- Politika privatnosti (program + sajt): rečenica o Discordu (otvara se samo na klik, program ništa ne šalje).
- Firefox: `tools/build_firefox.py --listed` pravi AMO paket bez `update_url`.
- Program: formati „Video – za auto (AVI, 720×480)" (`car`) i „Samo zvuk – MP3 za auto (44,1 kHz)" (`mp3car`) za
  starije auto-sisteme (prijateljev Audi Q5 / MMI). Video = tačno kao uzorak koji tamo radi: AVI, MPEG-4 Part 2
  (koder `mpeg4`, oznaka FMP4, ne libxvid — ima ga svaki ffmpeg), 720×480 s crnim trakama, 25 fps, MP3 192k
  44,1 kHz stereo. MP3 za auto: 44,1 kHz stereo, ID3v2.3, bez omota/poglavlja, ime s „[car]". Provjereno ffprobe-om
  18.10.2026; u autu RADI (prijatelj, oba formata, 19.10.2026). Android ih još nema.
- Brže pokretanje: yt-dlp se aktivira i uvozi u pozadini (`ytdlp_update.start_background()` u `launch.py`).
  PRAVILO: nijedan modul ne uvozi yt-dlp na vrhu fajla; ko ga treba, uvozi ga u funkciji POSLIJE
  `ytdlp_update.ensure_ready()` (inače pobjedi aktivaciju preuzete verzije). Test: `tests/test_startup.py`.
- Manji instaler (provjereno 15.10.2026): „shared" ffmpeg (gyan full_build-shared) NIJE manji — komprimovano
  65,6 MB naspram 56,7 MB za statički essentials, a instaler već koristi SolidCompression (ffmpeg i ffprobe se
  sažmu zajedno). Ostaje essentials. Stvarna ušteda tek uz vlastiti uži ffmpeg build — ne isplati se sada.

## Izdanje 1.0.0 (objavljeno 8.10.2026, Ahmed: „objavi" → 1.0.0)

- Program, Android i dodatak 1.0.0 istog dana; stranica „Video Download 1.0" (`version-1.html`) uključena sama.
- Android APK 29 MB (bio 61): R8 (`android/app/proguard-rules.pro` čuva klase koje Python zove po imenu:
  NativeHttp, NativeResponse, DownloadService$Listener) i samo arm64. Proba na S26 Ultra prije objave: MP3 iz
  videa radi, bez rušenja. Nova klasa koju Python zove = novo pravilo u proguard-rules.pro.
- Snimci za kataloge (5 jezika, svijetla/tamna): `Videos\Video Download\snimci-1.0` (van repoa).
- Sljedeće: prijave u kataloge (00_plan/lansiranje_1_0.md, naloge otvara Ahmed), Firefox ZIP 1.0.0 za AMO,
  poslije 1.0: manji Windows instaler (ffmpeg shared), brži start (yt-dlp kasnije), Video Toolkit za Play.

## Put do 1.0.0 (Ahmed 5.10.2026)

- Pretplate na kanale: NE za sada. Do 1.0.0 samo poliranje (greške, tekstovi, izgled, sitnice), bez novih
  velikih funkcija. Android 0.2.7 (5.10.2026) broji nove instalacije i „Pozovi prijatelja" (izdanje „brojac"
  u repou za winget; tools/statistika.py).

## Izdanje 0.9.10 / Android 0.2.6 (objavljeno 5.10.2026, Ahmed: „objavi")

- Novo: poglavlja u MP4/MP3 (uključeno), SponsorBlock za YouTube (isključeno; privatnost dopunjena), Android MP3 i
  bez posebnog zvuka (iz videa), „Dodaj u Obtainium" na sajtu, Pitanja na sajtu osvježena; v0.9.9 vraćena u nacrt.
- Naučeno: changelog ide i na reklamne stranice — bez imena YouTube/TikTok (`FORBIDDEN` u build_site); prije
  build_release pokrenuti `python tools/build_site.py`. `gh release download` zna puknuti na velikim fajlovima —
  samo ponoviti `publish_release.py`. Zaključan `Build\dist` folder: obrisati ga pa ponoviti build.
- Winget opis za 0.9.10 tek kad Microsoft spoji PR #445943.

## Izdanje 0.9.8 / Android 0.2.4 (objavljeno 3.10.2026, Ahmed: „kreni")

- Javno: v0.9.8 sa 14 fajlova (Windows, Mac + `release-macos.json`, Android 0.2.4); v0.9.7 vraćena u nacrt;
  winget repo ima 0.9.8. Winget PR za 0.9.7 (#445943) još čeka moderatora; opis za 0.9.8 tek poslije njega.
- Naučeno: GitHub `releases/tags/<tag>` NE vraća nacrte (popravljeno u `publish_release.draft` i `macos.yml`).
  Skripte objave traže HEAD = commit taga; ako popravka alata dođe poslije taga, tag se pomjera (to radi Ahmed,
  agentu je force push zabranjen). Kopija za winget se ponavlja s `--installers-only`.
- Prvo samostalno ažuriranje na Macu: 0.9.8 → sljedeće izdanje (pratiti izvještaje).
- Winget vodič na sajtu (`tools/site_winget.py`, `winget.html`, 5 jezika) je spreman ali SKRIVEN (`LIVE = False`).
  Kad Microsoft spoji PR #456435: `LIVE = True`, `python tools/build_site.py`, commit (Ahmed 3.10.2026).

