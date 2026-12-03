# SignPath Foundation: prijava za besplatan potpis (pripremljeno 26.11.2026)

**Stanje: prijava POSLATA 26.11.2026** (formular na signpath.org/apply popunio Claude, reCAPTCHA riješio Ahmed;
kontakt i SignPath nalog: abnpsdev@gmail.com; „Download URL" ostavljen prazan jer stranica još ne spominje SignPath).
Odgovor čekati na abnpsdev@gmail.com.

Cilj: Windows fajlovi (VideoDownload.exe, videodl-host.exe, instaler, prenosiva verzija) potpisani certifikatom
„SignPath Foundation", da Windows SmartScreen i browseri ne upozoravaju pri preuzimanju. Besplatno za otvoreni kod.
Uslovi: https://signpath.org/terms · Prijava: https://signpath.org/apply (formular s reCAPTCHA-om, popunjava Ahmed).

## 1. Prije prijave: Ahmed (5 minuta)

- [ ] Uključi dvofaktorsku prijavu (2FA) na GitHub nalogu `npgamy`, ako već nije:
      GitHub → Settings → Password and authentication → Two-factor authentication. SignPath to traži za sve članove.
- [ ] (Preporuka) U organizaciji `abnps` uključi obaveznu 2FA: Settings → Authentication security →
      „Require two-factor authentication". Ti si jedini član, pa niko ne ostaje bez pristupa.
- [ ] Za prijavu koristi projektni e-mail **abnpsdev@gmail.com** (lični e-mail ne ide u prijavu).

## 2. Odgovori za formular (engleski, za lijepljenje)

Formular nije bilo moguće pročitati automatski (učitava se u zaštićenom okviru), pa su ovo odgovori na pitanja koja
SignPath obično postavlja. Ako formular pita nešto drugo, javi pa dopišem.

**Project name:** Video Download

**Repository URL:** https://github.com/abnps/video-download

**Project website / download page:** https://abnps.github.io/video-download/

**License:** GPL-3.0 (OSI-approved, no dual licensing)

**Short description:**
Video Download is a free, open-source desktop app (Windows, macOS, Linux) and Android app for saving videos as MP4
and audio as MP3 from links, built on yt-dlp and FFmpeg. It has a download queue, playlists, subtitles (including
subtitles generated from speech on the user's computer), a browser extension for Chrome, Edge and Firefox, and
signed automatic updates. It has no accounts, no ads and no tracking. It does not bypass DRM. The app is
available in 5 languages (English, Bosnian, German, Spanish, French).

**Why do you need code signing?**
Our Windows installer is downloaded directly from GitHub Releases and our website, and every new version shows
SmartScreen and browser warnings until it builds reputation. Our users are mostly non-technical, so the warnings
look like a security problem and stop many installations. A SignPath Foundation certificate would give users a
verifiable link between the published binary and this public repository.

**Reputation / users:**
- 45 releases since September 2026, 348 commits, actively maintained (latest release 1.0.10 on 22 November 2026).
- Published in the Microsoft Store (product ID 9NT46S6L7KGN; the Store version is signed by Microsoft).
- Browser extension published on Microsoft Edge Add-ons and Firefox Add-ons (AMO).
- winget manifest submitted (microsoft/winget-pkgs pull request 456435, automated validation passed).
- Over 1,100 release asset downloads on GitHub.

**What should be signed:**
Windows PE files we build ourselves: VideoDownload.exe (main app), videodl-host.exe (native messaging host for the
browser extension), the Inno Setup installer VideoDownload-Setup-<version>.exe and the same files inside the
portable ZIP. Bundled upstream open-source tools (FFmpeg, Node.js, Python runtime and libraries) are included
unsigned and will not be signed with our certificate.

**Build system:**
GitHub Actions (workflow `.github/workflows/windows.yml` in the repository): runs the full test suite, builds the app
with PyInstaller and the installer with Inno Setup from the tagged source. Build dependencies and bundled tools are
pinned with SHA-256 hashes (`requirements-lock.txt`, `tools/build-lock.json`). Each release is approved manually.

**Team / roles:**
Single maintainer: Ahmed Biševac (GitHub `npgamy`, owner of the organization `abnps`) is the author, reviewer and
approver. There are no outside committers; any external pull request is reviewed by the maintainer before merging.

**Privacy:**
The app sends no telemetry or user data to the developer. It only connects to the sites whose links the user adds,
to GitHub to check for updates, to PyPI to update yt-dlp, and to Hugging Face only when the user turns on
subtitles from speech. Privacy policy (shown in the installer): https://abnps.github.io/video-download/privacy.html

**Code signing policy page:** prepared at https://abnps.github.io/video-download/code-signing.html (published as soon
as the project is accepted, linked from the footer of every page including the home and download page).

**Contact e-mail:** abnpsdev@gmail.com

## 3. Šta je već urađeno u kodu (grana `velicina-pretraga`, za 1.0.11)

- `VideoDownload.exe` i `videodl-host.exe` imaju podatke o verziji (naziv „Video Download", ista verzija u svim
  fajlovima): `build_release.write_version_file`. SignPath to traži na svakom potpisanom fajlu.
- Stranica „Code signing policy" na 5 jezika (`tools/site_codesigning.py`): rečenica o SignPathu, uloge u timu,
  privatnost. Isključena (`ACTIVE = False`) dok SignPath ne odobri, jer bi prije toga tvrdnja bila netačna.
  Kad se uključi, link je u podnožju svake stranice i u bilješkama izdanja na GitHubu.
- Prenosiva verzija ima uputu za uklanjanje u `portable.txt` (uslov „Provide uninstallation").
- Instaler već prikazuje politiku privatnosti i ima deinstalaciju.

## 4. Kad SignPath odobri (Claude radi, uz Ahmedovo odobrenje za push)

1. SignPath napravi projekat; u njemu podesiti: GitHub kao „trusted build system", artifact configuration (ZIP s
   `VideoDownload.exe` i `host\videodl-host.exe` za potpis unutar paketa, i posebno instaler), signing policy
   „release-signing" s ručnim odobrenjem, ograničenja metapodataka (ProductName „Video Download", ista verzija).
2. U repou dodati tajnu `SIGNPATH_API_TOKEN` i varijable (organization ID, project slug) — to unosi Ahmed.
3. `windows.yml`: poslije PyInstallera poslati paket na potpis (`signpath/github-action-submit-signing-request`),
   preuzeti potpisane fajlove, pa Inno Setup i drugi zahtjev za potpis instalera; isti potpisani paket ide u
   prenosivi .zip i MSIX ne mijenja (Store potpisuje Microsoft).
4. Windows izdanje se od tada gradi na GitHubu (ne lokalno), jer SignPath potpisuje samo fajlove iz CI-ja.
5. `site_codesigning.ACTIVE = True`, provjeriti tekst, prvo potpisano izdanje.

## Rizik

SignPath za izvršne programe traži „provjerljiv ugled". Projekat je mlad (1 zvjezdica na GitHubu), pa mogu tražiti
dopunu ili odbiti. Prednosti u prijavi: Microsoft Store, Edge i Firefox dodatak, redovna izdanja, otvoren i
provjerljiv build. Ako odbiju, ostaje prijava svakog instalera Microsoftu (https://www.microsoft.com/wdsi/filesubmission).
