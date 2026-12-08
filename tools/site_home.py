"""Početna stranica sajta (redizajn 26.9.2026, Ahmed: „po uzoru na windows.com, interaktivan sa animacijama").

Jedan šablon za svih 5 jezika; tekstovi su u HOME, nazivi dugmadi programa dolaze iz videodl/i18n.py (isti kao u
programu). Sajt nema kolačiće ni tuđe skripte: animacije su CSS + assets/site.js, i gase se kod
`prefers-reduced-motion`. Bez Microsoftovih znakova i slika — samo stil.
"""

import html

import site_platforms  # odjeljak „Na svakoj platformi" u Funkcijama
import site_verify  # „✓ Zvanični fajl" ispod dugmadi i vodič s SHA-256 (verify.html)

import site_winget

# Ikona u zaglavlju (Ahmed 2.10.2026: „animiraj ikonicu kao simulacija downloada"): isti oblik i boja kao
# assets/icon.png, ali SVG — strelica se spusti u crtu, crta se napuni kao traka preuzimanja, pa iznova.
# Animacija je samo CSS (.brand-icon u site.css); bez nje, i uz prefers-reduced-motion, ikona miruje.
BRAND_ICON = ('<svg class="brand-icon" viewBox="0 0 128 128" width="28" height="28" aria-hidden="true">'
              '<rect width="128" height="128" rx="28" fill="#6c4ce0"/>'
              '<g class="bi-arrow" fill="none" stroke="#fff" stroke-width="13" stroke-linecap="round" '
              'stroke-linejoin="round"><path d="M64 27V80"/><path d="M38 56 64 82 90 56"/></g>'
              '<path class="bi-track" d="M35.5 99.5H92.5" stroke="#fff" stroke-width="13" stroke-linecap="round"/>'
              '<path class="bi-fill" d="M35.5 99.5H92.5" stroke="#fff" stroke-width="13" stroke-linecap="round" '
              'pathLength="100"/></svg>')
import hashlib
import json
from pathlib import Path

# Sidra sekcija (ista na svim jezicima; nazivi su u HOME[lang]["nav"]).
ANCHORS = ("features", "extension", "install", "news", "help", "support")

ICONS = {
    "download": '<path d="M12 4v11m0 0-4.5-4.5M12 15l4.5-4.5M5 19h14"/>',
    "mp4": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m10 9 5 3-5 3z"/>',
    "audio": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    "copy": '<rect x="8" y="3" width="8" height="4" rx="1"/><path d="M8 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/>',
    "playlists": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "clips": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
    "theme": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "safe": '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
    "platforms": '<rect x="2" y="4" width="14" height="10" rx="1.5"/><path d="M6 18h6M9 14v4"/>'
                 '<rect x="17" y="8" width="5" height="11" rx="1"/>',
}

# Pločica „Radi skoro svuda": imena sistema i browsera su ista na svim jezicima.
PLATFORM_NAMES = ("Windows", "macOS", "Linux", "Android", "Chrome", "Edge", "Firefox")

# Boje sličica u demou (iste na svim jezicima); naslovi su u HOME[lang]["demo_titles"].
DEMO_ROWS = (("12:34", 46.0, 9.6, "#3d7a5a", "#2b5a82", "best", False),
             ("52:01", 38.2, 11.2, "#7a3d5c", "#a0306d", "1080p", False),
             ("45:10", 28.4, 8.1, "#3d5c7a", "#5b3fd1", "720p", False),
             ("1:13:08", 7.1, 2.8, "#7a6a3d", "#7a3d5c", "mp3", True))

HOME = {
    "en": {
        "promise": ('No account', 'No daily limit', 'Everything free', 'Your links never reach us'),
        "a11y": ('Demo', 'Pause animation', 'Play animation', 'Menu', 'Added: {t}', 'Finished: {t}', 'Demo of the app window (not a real download)'),
        "share": ('Share', 'Copy', 'Copied', 'Tell a friend who needs it.', 'Share Video Download', 'More…', 'Close'),
        "title": "Video Download — MP4/MP3 for Windows; Mac, Linux and Android beta",
        "description": "Free video and audio downloader for Windows, with Mac, Linux and Android in beta. MP4, MP3, no ads or tracking, in 5 languages.",
        "nav": ("Features", "Extension", "Install", "What's new", "Help", "♥ Support"),
        "download_short": "Download", "new": "New", "eyebrow": "<b>Android, macOS and Linux</b> in beta",
        "h1": ("Video and audio.", "In one click."),
        "lead": "A free app for Windows, Mac, Linux and Android. Save video as MP4 or audio as MP3 from a link. On your computer, you can also send videos straight from the browser extension.",
        "platform_label": "Choose your platform", "mac_btn": "Download for macOS", "android_btn": "Download for Android",
        "mac_req": "macOS 13+ · Apple M1 or newer · Beta", "linux_btn": "Download for Linux", "linux_req": "Ubuntu 22.04+ or similar · x86_64 · Beta",
        "android_req": "Android 10+ · ARM64 · Beta",
        "support_card": "Card / Apple Pay", "win_btn": "Download for Windows", "win_req": "Windows 10 and 11 (64-bit)", "install_help": "installation help",
        "note": "The app is meant for your own videos, content you have the author's permission for, and content under a free "
                "license. By downloading you accept the <a href=\"terms.html\">Terms of use</a>. DRM-protected content is not downloaded.",
        "try_it": "Try it: click <b>{paste}</b>.",
        "stats": ("supported sites", "languages", "ads and trackers", "downloads at once on a computer"),
        "features": ("Features", "Everything you need,<br>nothing you don't.",
                     "A simple window, with everything you expect from a good downloader underneath."),
        "tiles": {
            "mp4": ("MP4 up to the best quality", "Best, 1080p, 720p or 480p, and on a computer also 4K and 1440p. Picture and sound are merged into an MP4 (H.264/AAC when the site offers it) that plays on most devices."),
            "audio": ("Audio only: MP3 or M4A", "For lectures, podcasts and music. A finished MP4 turns into an MP3 with one button. On a computer, files from your disk convert to MP3, MP4 or a format for the car."),
            "copy": ("Copy a link, done", "The app notices a copied link and adds it to the queue. On a computer, a long list of links comes in from a TXT file."),
            "playlists": ("Playlists, several at once", "Whole playlists or just the videos you pick, up to 4 downloads at the same time on a computer (one after another on Android), automatic retry when the connection drops."),
            "clips": ("Clips, subtitles, cover art", "Just a part of a video, subtitles in the app's language or English in the MP4, and the thumbnail as the file's cover. No subtitles? The app "
                      "can create them from speech on your computer, also in Bosnian, Croatian and Serbian."),
            "theme": ("Light and dark theme", "Or same as your system. Progress on the taskbar and a notification at the end."),
            "platforms": ('Works almost everywhere', 'Windows 10 and 11, macOS (Apple chip), Linux and Android, plus the browser extension for Chrome, Edge and Firefox. Mac, Linux and Android are in beta.'),
            "safe": ("Always up to date, and safe", "The app checks for new versions itself, updates the part that reads websites without "
                     "reinstalling. On Windows, Mac and Linux it installs only updates digitally signed by us."),
        },
        "chips": ("5 languages", "No account", "No ads", "No tracking", "Signed updates"),
        "shot_alt": "The Video Download window with four downloads",
        "extension": ("Browser extension", "Download what's playing.",
                      "Play a video, click the icon, done. Or right-click any link or video. The app starts by itself if it isn't running.",
                      ("Firefox: one click, signed by Mozilla, updates itself",
                       "Edge: one click from Edge Add-ons; Chrome: loaded once from the app folder",
                       "Live streams and DRM-protected video are not downloaded"),
                      "How to install the extension →"),
        "popup": ("the app is running", "Download the playing video", "Download as MP3 (audio only)", "Detected video streams",
                  "Video Download extension"),
        "how": ("How it works", "Your first file in a few minutes.", "Install once, then just copy links.",
                (("Install", "No administrator needed, adds nothing else to your computer."),
                 ("Add a link", "Copy a link, click “Paste”, or use the extension."),
                 ("Download", "MP4 or MP3, then “Download”. The file waits in the Video&nbsp;Download folder."))),
        "install": ("Install", "First start, step by step.",
                    "The app isn't signed with a paid certificate yet, so your system asks once. Updates from inside the app don't.",
                    "System",
                    "<b>Windows may show “Windows protected your PC”.</b> Make sure the file comes from this site, then click "
                    "<b>More info</b> and <b>Run anyway</b>."),
        "dialog": ("Windows protected your PC", "SmartScreen prevented an unrecognized app from starting.", "More info",
                   "Don't run", "App: VideoDownload-Setup.exe<br>Publisher: Unknown publisher", "Run anyway"),
        "news": ("What's new", "Better every week.", "The same list as in the app (Help → What's new)."),
        "support": ("Free, for everyone", "The app is free.",
                    "No ads, no tracking and no “premium” version. If it's useful to you, you can support its development "
                    "voluntarily. A contribution unlocks nothing: the app is the same for everyone.",
                    "♥ Support via PayPal", "QR code for a PayPal contribution", "Scan with your phone camera"),
        "help": ("Help", "Questions?",
                 "If something doesn't work: in the app use Help → Save a problem report, then <a href=\"{issue}\">report the "
                 "problem</a>. Reports are public: don't include passwords or personal data."),
        "faq": (("A video suddenly won't download.", "Websites change often. Help → Update the site reader (yt-dlp), then try again. If it still fails, the app offers the "
                 "nightly yt-dlp with the newest fixes."),
                ("Why aren't live streams downloaded?", "A live stream has no end, so the download would never finish. Download it "
                 "after it ends and the recording is published."),
                ("What does the app send to the internet?", "Only what's needed: the link you download goes to that website, and "
                 "update checks go to GitHub and PyPI. SponsorBlock is asked only if you turn it on, and then only with 4 "
                 "characters of an encoded video ID. No accounts, statistics or tracking."),
                ("How is it different from download websites?", "Download websites run everything on their server: your link and IP address go to them and to ad networks, and they pay for it with pop-ups, fake buttons and often a lower quality. Video Download works on your own computer or phone, without ads or accounts, in full quality, and your links go to no one but the site you download from."),
                ("Is there a paid or Pro version?", "No. Everything is free for everyone, with no trial period and no daily limit: 4K, subtitles in your language, subtitles from speech, the browser extension, a list of links from a TXT file, a start at a set time, resuming a stopped download and converting files from your disk. A contribution unlocks nothing."),
                ("Is it safe?", "The code is public on GitHub, every installer has a SHA-256 checksum, and the app installs only "
                 "updates digitally signed by us, on Windows, Mac, Linux and Android.")),
        "demo_titles": ("Mountain hike – Prokosko lake (4K)", "My live concert – filmed from the crowd",
                        "Lecture: photography basics", "Podcast #12 – a talk about travel"),
        "demo": ("Downloading · {p}% · {v} MB/s · {s} s left", "."),
    },
    "bs": {
        "promise": ('Bez naloga', 'Bez dnevnog ograničenja', 'Sve besplatno', 'Tvoji linkovi ne idu nama'),
        "a11y": ('Demonstracija', 'Pauziraj animaciju', 'Pokreni animaciju', 'Meni', 'Dodano: {t}', 'Završeno: {t}', 'Demonstracija prozora programa (nije pravo preuzimanje)'),
        "share": ('Podijeli', 'Kopiraj', 'Kopirano', 'Javi prijatelju kome treba.', 'Podijeli Video Download', 'Više…', 'Zatvori'),
        "title": "Video Download — MP4/MP3 za Windows; Mac, Linux i Android beta",
        "description": "Besplatan program za preuzimanje videa i zvuka na Windowsu; Mac, Linux i Android su u beta fazi. MP4, MP3, bez reklama i praćenja, na 5 jezika.",
        "nav": ("Funkcije", "Dodatak", "Instalacija", "Šta je novo", "Pomoć", "♥ Podrži"),
        "download_short": "Preuzmi", "new": "Novo", "eyebrow": "<b>Android, macOS i Linux</b> u probnoj fazi",
        "h1": ("Video i zvuk.", "Jednim klikom."),
        "lead": "Besplatan program za Windows, Mac, Linux i Android. Sačuvaj video kao MP4 ili zvuk kao MP3 iz linka. Na računaru možeš slati video i direktno iz dodatka za browser.",
        "platform_label": "Izaberi platformu", "mac_btn": "Preuzmi za macOS", "android_btn": "Preuzmi za Android",
        "mac_req": "macOS 13+ · Apple M1 ili noviji · Beta", "linux_btn": "Preuzmi za Linux", "linux_req": "Ubuntu 22.04+ ili sličan · x86_64 · Beta",
        "android_req": "Android 10+ · ARM64 · Beta",
        "support_card": "Kartica / Apple Pay", "win_btn": "Preuzmi za Windows", "win_req": "Windows 10 i 11 (64-bit)", "install_help": "pomoć za instalaciju",
        "note": "Program je namijenjen tvojim vlastitim videima, sadržaju uz dozvolu autora i sadržaju pod slobodnom licencom. "
                "Preuzimanjem prihvataš <a href=\"terms.html\">Uslove korištenja</a>. Sadržaj zaštićen DRM-om se ne preuzima.",
        "try_it": "Probaj: klikni <b>{paste}</b>.",
        "stats": ("podržanih sajtova", "jezika", "reklama i praćenja", "preuzimanja odjednom na računaru"),
        "features": ("Funkcije", "Sve što treba,<br>ništa viška.",
                     "Jednostavan prozor, a ispod njega sve što očekuješ od dobrog programa za preuzimanje."),
        "tiles": {
            "mp4": ("MP4 do najboljeg kvaliteta", "Najbolji, 1080p, 720p ili 480p, a na računaru i 4K i 1440p. Slika i zvuk se sami spajaju u MP4 (H.264/AAC kad ga sajt nudi) koji se pušta na većini uređaja."),
            "audio": ("Samo zvuk: MP3 ili M4A", "Za predavanja, podcaste i muziku. Gotov MP4 se jednim dugmetom pretvara u MP3. Na računaru i fajlove s diska pretvaraš u MP3, MP4 ili format za auto."),
            "copy": ("Kopiraj link i gotovo", "Program sam primijeti kopiran link i doda ga u red. Na računaru dugu listu linkova uvezeš iz TXT fajla."),
            "playlists": ("Plejliste, više odjednom", "Cijele plejliste ili samo videi koje izabereš, do 4 preuzimanja istovremeno na računaru (na Androidu redom), automatski novi pokušaj kad pukne veza."),
            "clips": ("Isječak, titlovi, omot", "Samo dio videa, titlovi na jeziku programa ili engleskom u MP4 i sličica kao omot fajla. Nema titla? Program ga napravi iz govora, "
                      "na tvom računaru, i za bosanski, hrvatski i srpski."),
            "theme": ("Svijetla i tamna tema", "Ili kao sistem. Napredak na traci zadataka i obavještenje na kraju."),
            "platforms": ('Radi skoro svuda', 'Windows 10 i 11, macOS (Apple čip), Linux i Android, uz dodatak za Chrome, Edge i Firefox. Mac, Linux i Android su u probnoj fazi.'),
            "safe": ("Uvijek ažuran i siguran", "Program sam provjerava nove verzije, ažurira dio koji čita sajtove bez ponovne "
                     "instalacije. Na Windowsu, Macu i Linuxu instalira samo ažuriranja koja smo mi digitalno potpisali."),
        },
        "chips": ("5 jezika", "Bez naloga", "Bez reklama", "Bez praćenja", "Potpisana ažuriranja"),
        "shot_alt": "Prozor programa Video Download sa četiri preuzimanja",
        "extension": ("Dodatak za browser", "Preuzmi ono što se pušta.",
                      "Pusti video, klikni ikonu i gotovo. Ili desni klik na bilo koji link ili video. Program se sam pokrene ako nije otvoren.",
                      ("Firefox: jedan klik, potpisala Mozilla, sam se ažurira",
                       "Edge: jedan klik iz Edge Add-ons; Chrome: učitava se jednom iz foldera programa",
                       "Prenos uživo i video zaštićen DRM-om se ne preuzimaju"),
                      "Kako se instalira dodatak →"),
        "popup": ("aplikacija radi", "Preuzmi video koji se pušta", "Preuzmi kao MP3 (samo zvuk)", "Pronađeni video tokovi",
                  "Dodatak Video Download"),
        "how": ("Kako radi", "Prvi fajl za par minuta.", "Instaliraj jednom, pa samo kopiraj linkove.",
                (("Instaliraj", "Ne traži administratora i ne dodaje ništa drugo na računar."),
                 ("Dodaj link", "Kopiraj link, klikni „Zalijepi“ ili koristi dodatak."),
                 ("Preuzmi", "MP4 ili MP3, pa „Preuzmi“. Fajl čeka u folderu Video&nbsp;Download."))),
        "install": ("Instalacija", "Prvo pokretanje, korak po korak.",
                    "Program još nema plaćeni certifikat, pa sistem jednom pita. Ažuriranja iz programa ne pitaju.",
                    "Sistem",
                    "<b>Windows može prikazati „Windows je zaštitio vaš računar“.</b> Provjeri da je fajl sa ovog sajta, pa klikni "
                    "<b>Više informacija</b> i <b>Ipak pokreni</b>."),
        "dialog": ("Windows je zaštitio vaš računar", "SmartScreen je spriječio pokretanje neprepoznate aplikacije.",
                   "Više informacija", "Ne pokreći", "Aplikacija: VideoDownload-Setup.exe<br>Izdavač: Nepoznat izdavač",
                   "Ipak pokreni"),
        "news": ("Šta je novo", "Svake sedmice bolje.", "Ista lista kao u programu (Pomoć → Šta je novo)."),
        "support": ("Besplatno, za sve", "Program je besplatan.",
                    "Bez reklama, bez praćenja i bez „premium“ verzije. Ako ti koristi, možeš dobrovoljno podržati razvoj. "
                    "Prilog ništa ne otključava: program je isti za sve.",
                    "♥ Podrži preko PayPal-a", "QR kod za PayPal prilog", "Skeniraj kamerom telefona"),
        "help": ("Pomoć", "Pitanja?",
                 "Ako nešto ne radi: u programu Pomoć → Sačuvaj izvještaj o problemu, pa <a href=\"{issue}\">prijavi problem</a>. "
                 "Prijave su javne: ne upisuj lozinke ni lične podatke."),
        "faq": (("Video se odjednom ne preuzima.", "Sajtovi često mijenjaju način rada. Pomoć → Ažuriraj čitač sajtova (yt-dlp), "
                 "pa pokušaj ponovo. Ako i dalje ne radi, program ponudi noćnu verziju yt-dlp-a s najnovijim popravkama."),
                ("Zašto se prenos uživo ne preuzima?", "Prenos uživo nema kraja, pa bi preuzimanje trajalo beskonačno. Preuzmi ga "
                 "kad se završi i snimak bude objavljen."),
                ("Šta program šalje na internet?", "Samo ono što je potrebno: link koji preuzimaš ide do tog sajta, a provjera "
                 "ažuriranja ide na GitHub i PyPI. SponsorBlock se pita samo ako ga uključiš, i to samo s 4 znaka šifrovanog "
                 "ID-a videa. Nema naloga, statistike ni praćenja."),
                ("Po čemu se razlikuje od sajtova za preuzimanje?", "Sajtovi za preuzimanje sve rade na svom serveru: tvoj link i IP adresa idu njima i reklamnim mrežama, a to plaćaš iskačućim prozorima, lažnim dugmadima i često slabijim kvalitetom. Video Download radi na tvom računaru ili telefonu, bez reklama i naloga, u punom kvalitetu, a tvoji linkovi ne idu nikome osim sajtu s kog preuzimaš."),
                ("Postoji li plaćena ili Pro verzija?", "Ne. Sve je besplatno za sve, bez probnog roka i dnevnog ograničenja: 4K, titlovi na tvom jeziku, titl iz govora, dodatak za browser, lista linkova iz TXT fajla, početak u zadato vrijeme, nastavak prekinutog preuzimanja i pretvaranje fajlova s diska. Prilog ništa ne otključava."),
                ("Da li je siguran?", "Kod je javan na GitHubu, svaki instaler ima SHA-256 zbir, a program instalira samo "
                 "ažuriranja koja smo mi digitalno potpisali, na Windowsu, Macu, Linuxu i Androidu.")),
        "demo_titles": ("Planinarska tura – Prokoško jezero (4K)", "Moj koncert uživo – snimak iz publike",
                        "Predavanje: osnove fotografije", "Podcast #12 – razgovor o putovanjima"),
        "demo": ("Preuzimanje · {p}% · {v} MB/s · još {s} s", ","),
    },
    "de": {
        "promise": ('Kein Konto', 'Kein Tageslimit', 'Alles kostenlos', 'Deine Links landen nicht bei uns'),
        "a11y": ('Demo', 'Animation anhalten', 'Animation abspielen', 'Menü', 'Hinzugefügt: {t}', 'Fertig: {t}', 'Demo des Programmfensters (kein echter Download)'),
        "share": ('Teilen', 'Kopieren', 'Kopiert', 'Erzähl es jemandem, der es braucht.', 'Video Download teilen', 'Mehr…', 'Schließen'),
        "title": "Video Download — MP4/MP3 für Windows; Mac, Linux und Android Beta",
        "description": "Kostenloser Video- und Audio-Downloader für Windows; Mac, Linux und Android sind in der Beta-Phase. MP4, MP3, ohne Werbung oder Tracking, in 5 Sprachen.",
        "nav": ("Funktionen", "Erweiterung", "Installation", "Neuigkeiten", "Hilfe", "♥ Unterstützen"),
        "download_short": "Herunterladen", "new": "Neu", "eyebrow": "<b>Android, macOS und Linux</b> in der Beta",
        "h1": ("Video und Audio.", "Mit einem Klick."),
        "lead": "Eine kostenlose App für Windows, Mac, Linux und Android. Speichere Videos als MP4 oder Audio als MP3 über einen Link. Am Computer kannst du Videos auch direkt aus der Browser-Erweiterung senden.",
        "platform_label": "Plattform wählen", "mac_btn": "Für macOS herunterladen", "android_btn": "Für Android herunterladen",
        "mac_req": "macOS 13+ · Apple M1 oder neuer · Beta", "linux_btn": "Für Linux herunterladen", "linux_req": "Ubuntu 22.04+ oder ähnlich · x86_64 · Beta",
        "android_req": "Android 10+ · ARM64 · Beta",
        "support_card": "Karte / Apple Pay", "win_btn": "Für Windows herunterladen", "win_req": "Windows 10 und 11 (64 Bit)", "install_help": "Hilfe zur Installation",
        "note": "Die App ist für eigene Videos gedacht, für Inhalte, für die du die Erlaubnis des Urhebers hast, und für Inhalte "
                "unter freier Lizenz. Mit dem Herunterladen akzeptierst du die <a href=\"terms.html\">Nutzungsbedingungen</a>. "
                "DRM-geschützte Inhalte werden nicht heruntergeladen.",
        "try_it": "Probier's aus: klicke auf <b>{paste}</b>.",
        "stats": ("unterstützte Seiten", "Sprachen", "Werbung und Tracker", "Downloads gleichzeitig am Computer"),
        "features": ("Funktionen", "Alles, was du brauchst.<br>Nichts, was du nicht brauchst.",
                     "Ein einfaches Fenster – und darunter alles, was du von einem guten Downloader erwartest."),
        "tiles": {
            "mp4": ("MP4 bis zur besten Qualität", "Beste, 1080p, 720p oder 480p, am Computer auch 4K und 1440p. Bild und Ton werden zu einer MP4 zusammengeführt (H.264/AAC, wenn die Seite es anbietet), die auf den meisten Geräten läuft."),
            "audio": ("Nur Ton: MP3 oder M4A", "Für Vorträge, Podcasts und Musik. Eine fertige MP4 wird mit einem Knopf zur MP3. Am Computer wandelst du auch Dateien von der Festplatte in MP3, MP4 oder ein Format fürs Auto um."),
            "copy": ("Link kopieren, fertig", "Die App bemerkt einen kopierten Link und fügt ihn der Liste hinzu. Am Computer holst du eine lange Linkliste aus einer TXT-Datei."),
            "playlists": ("Playlists, mehrere gleichzeitig", "Ganze Playlists oder nur die Videos, die du auswählst, bis zu 4 Downloads gleichzeitig am Computer (auf Android nacheinander), automatisch ein neuer Versuch, wenn die Verbindung abbricht."),
            "clips": ("Ausschnitte, Untertitel, Cover", "Nur ein Teil eines Videos, Untertitel in der Sprache der App oder auf Englisch in der MP4 und das Vorschaubild als Cover der Datei. Keine "
                      "Untertitel? Das Programm erstellt sie aus der Sprache, auf deinem Computer."),
            "theme": ("Helles und dunkles Design", "Oder wie das System. Fortschritt in der Taskleiste und eine Benachrichtigung am Ende."),
            "platforms": ('Läuft fast überall', 'Windows 10 und 11, macOS (Apple-Chip), Linux und Android, dazu die Browser-Erweiterung für Chrome, Edge und Firefox. Mac, Linux und Android sind in der Beta.'),
            "safe": ("Immer aktuell – und sicher", "Die App sucht selbst nach neuen Versionen, aktualisiert den Teil, der Webseiten "
                     "liest, ohne Neuinstallation. Unter Windows, auf dem Mac und unter Linux installiert sie nur Updates, die wir digital "
                     "signiert haben."),
        },
        "chips": ("5 Sprachen", "Kein Konto", "Keine Werbung", "Kein Tracking", "Signierte Updates"),
        "shot_alt": "Das Fenster von Video Download mit vier Downloads",
        "extension": ("Browser-Erweiterung", "Lade herunter, was gerade läuft.",
                      "Video abspielen, auf das Symbol klicken, fertig. Oder Rechtsklick auf einen Link oder ein Video. Läuft die "
                      "App nicht, startet sie von selbst.",
                      ("Firefox: ein Klick, von Mozilla signiert, aktualisiert sich selbst",
                       "Edge: ein Klick über Edge-Add-ons; Chrome: einmal aus dem App-Ordner geladen",
                       "Livestreams und DRM-geschützte Videos werden nicht heruntergeladen"),
                      "So installierst du die Erweiterung →"),
        "popup": ("App läuft", "Laufendes Video herunterladen", "Als MP3 herunterladen (nur Ton)", "Gefundene Videostreams",
                  "Erweiterung Video Download"),
        "how": ("So funktioniert's", "Die erste Datei in wenigen Minuten.", "Einmal installieren, dann nur noch Links kopieren.",
                (("Installieren", "Keine Administratorrechte nötig, installiert nichts anderes auf deinem Computer."),
                 ("Link hinzufügen", "Link kopieren, auf „Einfügen“ klicken oder die Erweiterung nutzen."),
                 ("Herunterladen", "MP4 oder MP3, dann „Herunterladen“. Die Datei wartet im Ordner Video&nbsp;Download."))),
        "install": ("Installation", "Der erste Start, Schritt für Schritt.",
                    "Die App hat noch kein kostenpflichtiges Zertifikat, daher fragt dein System einmal nach. Updates aus der App "
                    "heraus fragen nicht.",
                    "System",
                    "<b>Windows zeigt eventuell „Der Computer wurde durch Windows geschützt“.</b> Prüfe, dass die Datei von dieser "
                    "Seite stammt, und klicke dann auf <b>Weitere Informationen</b> und <b>Trotzdem ausführen</b>."),
        "dialog": ("Der Computer wurde durch Windows geschützt",
                   "Von Microsoft Defender SmartScreen wurde der Start einer unbekannten App verhindert.",
                   "Weitere Informationen", "Nicht ausführen",
                   "App: VideoDownload-Setup.exe<br>Herausgeber: Unbekannter Herausgeber", "Trotzdem ausführen"),
        "news": ("Neuigkeiten", "Jede Woche besser.", "Dieselbe Liste wie in der App (Hilfe → Was ist neu)."),
        "support": ("Kostenlos, für alle", "Die App ist kostenlos.",
                    "Ohne Werbung, ohne Tracking und ohne „Premium“-Version. Wenn sie dir nützt, kannst du ihre Entwicklung "
                    "freiwillig unterstützen. Ein Beitrag schaltet nichts frei: Die App ist für alle gleich.",
                    "♥ Über PayPal unterstützen", "QR-Code für einen PayPal-Beitrag", "Mit der Handykamera scannen"),
        "help": ("Hilfe", "Fragen?",
                 "Wenn etwas nicht klappt: in der App Hilfe → Problembericht speichern, dann <a href=\"{issue}\">das Problem "
                 "melden</a>. Meldungen sind öffentlich: keine Passwörter oder persönlichen Daten angeben."),
        "faq": (("Ein Video lässt sich plötzlich nicht mehr herunterladen.", "Webseiten ändern sich oft. Hilfe → Seiten-Reader "
                 "aktualisieren (yt-dlp), dann erneut versuchen. Klappt es weiterhin nicht, bietet die App die Nightly-Version "
                 "von yt-dlp mit den neuesten Korrekturen an."),
                ("Warum werden Livestreams nicht heruntergeladen?", "Ein Livestream hat kein Ende, der Download würde also nie "
                 "fertig. Lade ihn herunter, wenn er vorbei ist und die Aufzeichnung veröffentlicht wurde."),
                ("Was sendet die App ins Internet?", "Nur das Nötige: Der Link, den du herunterlädst, geht an diese Webseite, und "
                 "die Update-Prüfung an GitHub und PyPI. SponsorBlock wird nur gefragt, wenn du es einschaltest, und nur mit "
                 "4 Zeichen einer verschlüsselten Video-ID. Keine Konten, Statistiken oder Tracking."),
                ("Was ist der Unterschied zu Download-Webseiten?", "Download-Webseiten erledigen alles auf ihrem Server: Dein Link und deine IP-Adresse gehen an sie und an Werbenetzwerke, bezahlt wird mit Pop-ups, falschen Knöpfen und oft schlechterer Qualität. Video Download läuft auf deinem eigenen Computer oder Handy, ohne Werbung und Konto, in voller Qualität, und deine Links gehen nur an die Seite, von der du lädst."),
                ("Gibt es eine kostenpflichtige oder Pro-Version?", "Nein. Alles ist für alle kostenlos, ohne Testzeitraum und ohne Tageslimit: 4K, Untertitel in deiner Sprache, aus der Sprache erstellte Untertitel, die Browser-Erweiterung, eine Linkliste aus einer TXT-Datei, ein Start zu einer festen Uhrzeit, das Fortsetzen abgebrochener Downloads und das Umwandeln von Dateien auf der Festplatte. Ein Beitrag schaltet nichts frei."),
                ("Ist die App sicher?", "Der Code ist öffentlich auf GitHub, jeder Installer hat eine SHA-256-Prüfsumme, und die "
                 "App installiert unter Windows, auf dem Mac, unter Linux und unter Android nur Updates, die wir digital signiert haben.")),
        "demo_titles": ("Bergwanderung – Prokoško-See (4K)", "Mein Live-Konzert – aus dem Publikum gefilmt",
                        "Vortrag: Grundlagen der Fotografie", "Podcast #12 – ein Gespräch übers Reisen"),
        "demo": ("Herunterladen · {p}% · {v} MB/s · noch {s} s", ","),
    },
    "es": {
        "promise": ('Sin cuenta', 'Sin límite diario', 'Todo gratis', 'Tus enlaces no nos llegan'),
        "a11y": ('Demostración', 'Pausar animación', 'Reanudar animación', 'Menú', 'Añadido: {t}', 'Terminado: {t}', 'Demostración de la ventana del programa (no es una descarga real)'),
        "share": ('Compartir', 'Copiar', 'Copiado', 'Cuéntaselo a quien le sirva.', 'Compartir Video Download', 'Más…', 'Cerrar'),
        "title": "Video Download — MP4/MP3 para Windows; Mac, Linux y Android beta",
        "description": "Descarga vídeo MP4 y audio MP3 en Windows, Mac, Linux y Android (Mac, Linux y Android en beta). Gratis, sin anuncios ni rastreo, en 5 idiomas.",
        "nav": ("Funciones", "Extensión", "Instalación", "Novedades", "Ayuda", "♥ Apoyar"),
        "download_short": "Descargar", "new": "Nuevo", "eyebrow": "<b>Android, macOS y Linux</b> en beta",
        "h1": ("Vídeo y audio.", "Con un clic."),
        "lead": "Una aplicación gratuita para Windows, Mac, Linux y Android. Guarda vídeo como MP4 o audio como MP3 desde un enlace. En el ordenador también puedes enviar vídeos directamente desde la extensión del navegador.",
        "platform_label": "Elige tu plataforma", "mac_btn": "Descargar para macOS", "android_btn": "Descargar para Android",
        "mac_req": "macOS 13+ · Apple M1 o posterior · Beta", "linux_btn": "Descargar para Linux", "linux_req": "Ubuntu 22.04+ o similar · x86_64 · Beta",
        "android_req": "Android 10+ · ARM64 · Beta",
        "support_card": "Tarjeta / Apple Pay", "win_btn": "Descargar para Windows", "win_req": "Windows 10 y 11 (64 bits)", "install_help": "ayuda para instalar",
        "note": "La aplicación está pensada para tus propios vídeos, contenido para el que tienes permiso del autor y contenido con "
                "licencia libre. Al descargar aceptas las <a href=\"terms.html\">Condiciones de uso</a>. El contenido protegido con "
                "DRM no se descarga.",
        "try_it": "Pruébalo: pulsa <b>{paste}</b>.",
        "stats": ("sitios compatibles", "idiomas", "anuncios y rastreadores", "descargas a la vez en el ordenador"),
        "features": ("Funciones", "Todo lo que necesitas,<br>nada que sobre.",
                     "Una ventana sencilla y, por debajo, todo lo que esperas de un buen descargador."),
        "tiles": {
            "mp4": ("MP4 hasta la mejor calidad", "La mejor, 1080p, 720p o 480p, y en el ordenador también 4K y 1440p. Imagen y sonido se unen en un MP4 (H.264/AAC si el sitio lo ofrece) que se reproduce en la mayoría de los dispositivos."),
            "audio": ("Solo audio: MP3 o M4A", "Para clases, pódcasts y música. Un MP4 terminado se convierte en MP3 con un botón. En el ordenador también conviertes archivos del disco a MP3, MP4 o un formato para el coche."),
            "copy": ("Copia un enlace y listo", "La aplicación detecta un enlace copiado y lo añade a la cola. En el ordenador, una lista larga de enlaces entra desde un archivo TXT."),
            "playlists": ("Listas, varias a la vez", "Listas de reproducción completas o solo los vídeos que elijas, hasta 4 descargas a la vez en el ordenador (en Android, una tras otra) y reintento automático si se corta la conexión."),
            "clips": ("Fragmentos, subtítulos, portada", "Solo una parte del vídeo, subtítulos en el idioma de la aplicación o en inglés dentro del MP4 y la miniatura como portada del archivo. ¿Sin "
                      "subtítulos? El programa los crea a partir del habla, en tu ordenador."),
            "theme": ("Tema claro y oscuro", "O igual que el sistema. Progreso en la barra de tareas y un aviso al final."),
            "platforms": ('Funciona casi en todas partes', 'Windows 10 y 11, macOS (chip de Apple), Linux y Android, además de la extensión para Chrome, Edge y Firefox. Mac, Linux y Android están en beta.'),
            "safe": ("Siempre al día y seguro", "La aplicación busca nuevas versiones por sí sola, actualiza la parte que lee los "
                     "sitios web sin reinstalar. En Windows, en Mac y en Linux instala solo actualizaciones firmadas digitalmente por "
                     "nosotros."),
        },
        "chips": ("5 idiomas", "Sin cuenta", "Sin anuncios", "Sin rastreo", "Actualizaciones firmadas"),
        "shot_alt": "La ventana de Video Download con cuatro descargas",
        "extension": ("Extensión para el navegador", "Descarga lo que se está reproduciendo.",
                      "Reproduce un vídeo, pulsa el icono y listo. O clic derecho en cualquier enlace o vídeo. La aplicación se "
                      "abre sola si no está abierta.",
                      ("Firefox: un clic, firmada por Mozilla, se actualiza sola",
                       "Edge: un clic desde Complementos de Edge; Chrome: se carga una vez desde la carpeta de la aplicación",
                       "Las emisiones en directo y el vídeo con DRM no se descargan"),
                      "Cómo instalar la extensión →"),
        "popup": ("aplicación abierta", "Descargar el vídeo en reproducción", "Descargar como MP3 (solo audio)",
                  "Flujos de vídeo detectados", "Extensión Video Download"),
        "how": ("Cómo funciona", "Tu primer archivo en pocos minutos.", "Instala una vez y luego solo copia enlaces.",
                (("Instalar", "No necesita administrador y no añade nada más a tu ordenador."),
                 ("Añadir un enlace", "Copia un enlace, pulsa «Pegar» o usa la extensión."),
                 ("Descargar", "MP4 o MP3 y luego «Descargar». El archivo te espera en la carpeta Video&nbsp;Download."))),
        "install": ("Instalación", "Primer inicio, paso a paso.",
                    "La aplicación aún no tiene un certificado de pago, así que tu sistema pregunta una vez. Las actualizaciones "
                    "desde la aplicación no preguntan.",
                    "Sistema",
                    "<b>Windows puede mostrar «Windows protegió su PC».</b> Comprueba que el archivo viene de este sitio y pulsa "
                    "<b>Más información</b> y luego <b>Ejecutar de todas formas</b>."),
        "dialog": ("Windows protegió su PC", "Microsoft Defender SmartScreen impidió el inicio de una aplicación no reconocida.",
                   "Más información", "No ejecutar", "Aplicación: VideoDownload-Setup.exe<br>Editor: Editor desconocido",
                   "Ejecutar de todas formas"),
        "news": ("Novedades", "Mejor cada semana.", "La misma lista que en la aplicación (Ayuda → Novedades)."),
        "support": ("Gratis, para todos", "La aplicación es gratuita.",
                    "Sin anuncios, sin rastreo y sin versión «premium». Si te resulta útil, puedes apoyar su desarrollo de forma "
                    "voluntaria. Una contribución no desbloquea nada: la aplicación es igual para todos.",
                    "♥ Apoyar con PayPal", "Código QR para una contribución por PayPal", "Escanéalo con la cámara del móvil"),
        "help": ("Ayuda", "¿Preguntas?",
                 "Si algo no funciona: en la aplicación usa Ayuda → Guardar un informe del problema y luego "
                 "<a href=\"{issue}\">informa del problema</a>. Los informes son públicos: no incluyas contraseñas ni datos personales."),
        "faq": (("De repente un vídeo no se descarga.", "Los sitios web cambian a menudo. Ayuda → Actualizar el lector de sitios "
                 "(yt-dlp) y vuelve a intentarlo. Si sigue sin funcionar, la aplicación ofrece la versión nightly de yt-dlp con "
                 "los arreglos más recientes."),
                ("¿Por qué no se descargan las emisiones en directo?", "Una emisión en directo no tiene fin, así que la descarga "
                 "nunca terminaría. Descárgala cuando acabe y se publique la grabación."),
                ("¿Qué envía la aplicación a internet?", "Solo lo necesario: el enlace que descargas va a ese sitio web y la "
                 "búsqueda de actualizaciones, a GitHub y PyPI. A SponsorBlock solo se consulta si lo activas, y solo con 4 "
                 "caracteres de un ID de vídeo cifrado. Sin cuentas, estadísticas ni rastreo."),
                ("¿En qué se diferencia de las webs de descarga?", "Las webs de descarga lo hacen todo en su servidor: tu enlace y tu IP van a ellas y a redes publicitarias, y lo pagas con ventanas emergentes, botones falsos y a menudo menos calidad. Video Download funciona en tu propio ordenador o móvil, sin anuncios ni cuentas, con calidad completa, y tus enlaces solo van al sitio del que descargas."),
                ("¿Hay una versión de pago o Pro?", "No. Todo es gratis para todos, sin periodo de prueba ni límite diario: 4K, subtítulos en tu idioma, subtítulos a partir del habla, la extensión del navegador, una lista de enlaces desde un archivo TXT, el inicio a una hora fijada, la reanudación de una descarga detenida y la conversión de archivos del disco. Una contribución no desbloquea nada."),
                ("¿Es segura?", "El código es público en GitHub, cada instalador tiene una suma SHA-256 y la aplicación solo "
                 "instala actualizaciones firmadas digitalmente por nosotros, en Windows, Mac, Linux y Android.")),
        "demo_titles": ("Ruta de montaña – lago Prokoško (4K)", "Mi concierto en directo – grabado desde el público",
                        "Clase: fundamentos de fotografía", "Pódcast #12 – una charla sobre viajes"),
        "demo": ("Descargando · {p}% · {v} MB/s · quedan {s} s", ","),
    },
    "fr": {
        "promise": ('Sans compte', 'Sans limite quotidienne', 'Tout est gratuit', 'Vos liens ne nous parviennent pas'),
        "a11y": ('Démonstration', "Mettre l'animation en pause", "Relancer l'animation", 'Menu', 'Ajouté : {t}', 'Terminé : {t}', 'Démonstration de la fenêtre du programme (pas un vrai téléchargement)'),
        "share": ('Partager', 'Copier', 'Copié', "Parlez-en à quelqu'un qui en a besoin.", 'Partager Video Download', 'Plus…', 'Fermer'),
        "title": "Video Download — MP4/MP3 pour Windows ; Mac, Linux et Android bêta",
        "description": "Téléchargez des vidéos MP4 et de l'audio MP3 sur Windows, Mac, Linux et Android (Mac, Linux et Android en bêta). Gratuit, sans publicité ni suivi, en 5 langues.",
        "nav": ("Fonctions", "Extension", "Installation", "Nouveautés", "Aide", "♥ Soutenir"),
        "download_short": "Télécharger", "new": "Nouveau", "eyebrow": "<b>Android, macOS et Linux</b> en bêta",
        "h1": ("La vidéo et le son.", "En un clic."),
        "lead": "Une application gratuite pour Windows, Mac, Linux et Android. Enregistrez une vidéo en MP4 ou de l’audio en MP3 depuis un lien. Sur ordinateur, vous pouvez aussi envoyer des vidéos directement depuis l’extension du navigateur.",
        "platform_label": "Choisir votre plateforme", "mac_btn": "Télécharger pour macOS", "android_btn": "Télécharger pour Android",
        "mac_req": "macOS 13+ · Apple M1 ou plus récent · Bêta", "linux_btn": "Télécharger pour Linux", "linux_req": "Ubuntu 22.04+ ou similaire · x86_64 · Bêta",
        "android_req": "Android 10+ · ARM64 · Bêta",
        "support_card": "Carte / Apple Pay", "win_btn": "Télécharger pour Windows", "win_req": "Windows 10 et 11 (64 bits)", "install_help": "aide à l'installation",
        "note": "L'application est destinée à vos propres vidéos, aux contenus pour lesquels vous avez l'autorisation de l'auteur "
                "et aux contenus sous licence libre. En téléchargeant, vous acceptez les <a href=\"terms.html\">Conditions "
                "d'utilisation</a>. Les contenus protégés par DRM ne sont pas téléchargés.",
        "try_it": "Essayez : cliquez sur <b>{paste}</b>.",
        "stats": ("sites pris en charge", "langues", "publicités et traqueurs", "téléchargements simultanés sur ordinateur"),
        "features": ("Fonctions", "Tout ce qu'il faut,<br>rien de superflu.",
                     "Une fenêtre simple, et en dessous tout ce qu'on attend d'un bon téléchargeur."),
        "tiles": {
            "mp4": ("MP4 jusqu'à la meilleure qualité", "Meilleure, 1080p, 720p ou 480p, et sur ordinateur aussi 4K et 1440p. L'image et le son sont réunis dans un MP4 (H.264/AAC si le site le propose) lisible sur la plupart des appareils."),
            "audio": ("Son uniquement : MP3 ou M4A", "Pour les cours, les podcasts et la musique. Un MP4 terminé devient un MP3 d'un seul bouton. Sur ordinateur, vous convertissez aussi des fichiers du disque en MP3, MP4 ou dans un format pour la voiture."),
            "copy": ("Copiez un lien, c'est tout", "L'application repère un lien copié et l'ajoute à la file. Sur ordinateur, une longue liste de liens s'importe depuis un fichier TXT."),
            "playlists": ("Playlists, plusieurs à la fois", "Des playlists entières ou seulement les vidéos choisies, jusqu'à 4 téléchargements simultanés sur ordinateur (l’un après l’autre sur Android), nouvelle tentative automatique si la connexion coupe."),
            "clips": ("Extraits, sous-titres, pochette", "Seulement une partie d'une vidéo, les sous-titres dans la langue de l'application ou en anglais dans le MP4 et la miniature comme pochette du fichier. "
                      "Pas de sous-titres ? Le programme les crée à partir de la parole, sur votre ordinateur."),
            "theme": ("Thème clair et sombre", "Ou comme le système. La progression dans la barre des tâches et une notification à la fin."),
            "platforms": ('Fonctionne presque partout', "Windows 10 et 11, macOS (puce Apple), Linux et Android, plus l'extension pour Chrome, Edge et Firefox. Mac, Linux et Android sont en bêta."),
            "safe": ("Toujours à jour, et sûr", "L'application cherche elle-même les nouvelles versions, met à jour la partie qui "
                     "lit les sites sans réinstallation. Sous Windows, sur Mac et sous Linux, elle n'installe que des mises à jour signées "
                     "numériquement par nous."),
        },
        "chips": ("5 langues", "Sans compte", "Sans publicité", "Sans pistage", "Mises à jour signées"),
        "shot_alt": "La fenêtre de Video Download avec quatre téléchargements",
        "extension": ("Extension pour le navigateur", "Téléchargez ce qui est en lecture.",
                      "Lancez une vidéo, cliquez sur l'icône, c'est fait. Ou clic droit sur n'importe quel lien ou vidéo. "
                      "L'application démarre toute seule si elle n'est pas ouverte.",
                      ("Firefox : un clic, signée par Mozilla, se met à jour toute seule",
                       "Edge : un clic depuis les modules Edge ; Chrome : chargée une fois depuis le dossier de l'application",
                       "Les directs et les vidéos protégées par DRM ne sont pas téléchargés"),
                      "Comment installer l'extension →"),
        "popup": ("application ouverte", "Télécharger la vidéo en cours", "Télécharger en MP3 (son uniquement)",
                  "Flux vidéo détectés", "Extension Video Download"),
        "how": ("Comment ça marche", "Votre premier fichier en quelques minutes.", "Installez une fois, puis copiez simplement des liens.",
                (("Installer", "Pas besoin d'administrateur, rien d'autre n'est ajouté à votre ordinateur."),
                 ("Ajouter un lien", "Copiez un lien, cliquez sur « Coller » ou utilisez l'extension."),
                 ("Télécharger", "MP4 ou MP3, puis « Télécharger ». Le fichier vous attend dans le dossier Video&nbsp;Download."))),
        "install": ("Installation", "Premier lancement, pas à pas.",
                    "L'application n'a pas encore de certificat payant, votre système demande donc une fois. Les mises à jour "
                    "depuis l'application ne demandent rien.",
                    "Système",
                    "<b>Windows peut afficher « Windows a protégé votre ordinateur ».</b> Vérifiez que le fichier provient de ce "
                    "site, puis cliquez sur <b>Informations complémentaires</b> et <b>Exécuter quand même</b>."),
        "dialog": ("Windows a protégé votre ordinateur",
                   "Microsoft Defender SmartScreen a empêché le démarrage d'une application non reconnue.",
                   "Informations complémentaires", "Ne pas exécuter",
                   "Application : VideoDownload-Setup.exe<br>Éditeur : Éditeur inconnu", "Exécuter quand même"),
        "news": ("Nouveautés", "Meilleur chaque semaine.", "La même liste que dans l'application (Aide → Nouveautés)."),
        "support": ("Gratuit, pour tous", "L'application est gratuite.",
                    "Sans publicité, sans pistage et sans version « premium ». Si elle vous est utile, vous pouvez soutenir son "
                    "développement librement. Une contribution ne débloque rien : l'application est la même pour tous.",
                    "♥ Soutenir via PayPal", "Code QR pour une contribution PayPal", "Scannez avec l'appareil photo du téléphone"),
        "help": ("Aide", "Des questions ?",
                 "Si quelque chose ne marche pas : dans l'application, Aide → Enregistrer un rapport de problème, puis "
                 "<a href=\"{issue}\">signalez le problème</a>. Les signalements sont publics : n'y mettez ni mots de passe ni "
                 "données personnelles."),
        "faq": (("Une vidéo ne se télécharge soudain plus.", "Les sites changent souvent. Aide → Mettre à jour le lecteur de sites "
                 "(yt-dlp), puis réessayez. Si ça ne marche toujours pas, l'application propose la version nightly de yt-dlp "
                 "avec les derniers correctifs."),
                ("Pourquoi les directs ne sont-ils pas téléchargés ?", "Un direct n'a pas de fin, le téléchargement ne se "
                 "terminerait donc jamais. Téléchargez-le une fois terminé, quand l'enregistrement est publié."),
                ("Qu'envoie l'application sur Internet ?", "Seulement le nécessaire : le lien que vous téléchargez va vers ce "
                 "site, et la recherche de mises à jour vers GitHub et PyPI. SponsorBlock n'est interrogé que si vous "
                 "l'activez, et seulement avec 4 caractères d'un ID vidéo chiffré. Ni compte, ni statistiques, ni pistage."),
                ("Quelle différence avec les sites de téléchargement ?", "Les sites de téléchargement font tout sur leur serveur : votre lien et votre adresse IP vont chez eux et chez des régies publicitaires, et vous le payez en pop-ups, faux boutons et souvent une qualité moindre. Video Download fonctionne sur votre propre ordinateur ou téléphone, sans pub ni compte, en qualité maximale, et vos liens ne vont qu'au site depuis lequel vous téléchargez."),
                ("Existe-t-il une version payante ou Pro ?", "Non. Tout est gratuit pour tout le monde, sans période d'essai ni limite quotidienne : 4K, sous-titres dans votre langue, sous-titres à partir de la parole, l'extension de navigateur, une liste de liens depuis un fichier TXT, le démarrage à une heure choisie, la reprise d'un téléchargement interrompu et la conversion de fichiers du disque. Une contribution ne débloque rien."),
                ("Est-ce sûr ?", "Le code est public sur GitHub, chaque programme d'installation a une somme SHA-256 et "
                 "l'application n'installe que des mises à jour signées par nous, sous Windows, sur Mac, sous Linux et sur Android.")),
        "demo_titles": ("Randonnée en montagne – lac de Prokoško (4K)", "Mon concert en direct – filmé depuis le public",
                        "Cours : les bases de la photographie", "Podcast #12 – une discussion sur le voyage"),
        "demo": ("Téléchargement · {p}% · {v} MB/s · encore {s} s", ","),
    },
}


# Discord zajednica (Ahmed 14.10.2026): trajna pozivnica; obična veza i tekstualno dugme, bez tuđeg logotipa i koda.
# Microsoft Store (Ahmed 19.10.2026: sajt nudi i Store i običnu verziju za računar). Samo tekstualno dugme,
# bez Microsoftovog logoa. Skriveno dok je aplikacija u Storeu privatna (link bi drugima javljao da je nema):
# Javno u Storeu od 27.10.2026 (Ahmed: „Publish now"), pa je dugme uključeno.
STORE_LIVE = True
# Uz dugme Storea („Windows 11") instaler jasno kaže da je i za Windows 10 (prijedlog iz pregleda 3.12.2026).
EXE_BUTTON = {
    "en": "Download .exe for Windows 10 and 11",
    "bs": "Preuzmi .exe za Windows 10 i 11",
    "de": ".exe für Windows 10 und 11 herunterladen",
    "es": "Descargar .exe para Windows 10 y 11",
    "fr": "Télécharger le .exe pour Windows 10 et 11",
}
STORE_URL = "https://apps.microsoft.com/detail/9NT46S6L7KGN"
# Faza 5 (Ahmed 29.10.2026): Microsoft Store je glavno dugme za Windows (Microsoft potpisuje paket, nema SmartScreen
# upozorenja); instaler .exe odmah ispod, za Windows 10 i bez Storea, a winget tek kad je paket u katalogu.
STORE_TEXT = {
    "en": "Recommended on Windows 11: Microsoft Store. Microsoft signs the package, so Windows shows no SmartScreen "
          "warning, and updates arrive by themselves.",
    "bs": "Preporučeno za Windows 11: Microsoft Store. Microsoft potpisuje paket, pa Windows ne prikazuje upozorenje "
          "SmartScreen, a ažuriranja stižu sama.",
    "de": "Empfohlen unter Windows 11: Microsoft Store. Microsoft signiert das Paket, daher zeigt Windows keine "
          "SmartScreen-Warnung, und Updates kommen von selbst.",
    "es": "Recomendado en Windows 11: Microsoft Store. Microsoft firma el paquete, así que Windows no muestra el aviso de "
          "SmartScreen y las actualizaciones llegan solas.",
    "fr": "Recommandé sous Windows 11 : Microsoft Store. Microsoft signe le paquet, Windows n'affiche donc pas "
          "d'avertissement SmartScreen et les mises à jour arrivent toutes seules.",
}
# Iznad instalera u kartici Windows: za koga je.
INSTALLER_TEXT = {
    "en": "Windows 10, or without Microsoft Store: the installer (.exe).",
    "bs": "Windows 10 ili bez Microsoft Storea: instaler (.exe).",
    "de": "Windows 10 oder ohne Microsoft Store: das Installationsprogramm (.exe).",
    "es": "Windows 10 o sin Microsoft Store: el instalador (.exe).",
    "fr": "Windows 10 ou sans Microsoft Store : le programme d'installation (.exe).",
}

ACHIEVEMENT_TEXT = {
    "en": ("Achievements", "Small wins along the way.",
           "Celebrate download milestones and the ways you use the app. Your progress stays on your device.",
           "Your collection", "See earned and upcoming achievements, download count and total size.",
           "A moment to celebrate", "A short congratulations appears after an achievement. It never locks a feature.",
           "Screenshots use example progress."),
    "bs": ("Dostignuća", "Mali uspjesi usput.",
           "Obilježi broj preuzimanja i različite načine korištenja programa. Napredak ostaje na tvom uređaju.",
           "Tvoja zbirka", "Vidi osvojena i naredna dostignuća, broj preuzimanja i ukupnu veličinu.",
           "Trenutak za čestitku", "Kratka čestitka se pojavi nakon dostignuća. Nijedna funkcija nije zaključana.",
           "Snimci prikazuju primjer napretka."),
    "de": ("Erfolge", "Kleine Erfolge zwischendurch.",
           "Feiere Download-Meilensteine und wie du die App nutzt. Dein Fortschritt bleibt auf deinem Gerät.",
           "Deine Sammlung", "Sieh erreichte und kommende Erfolge, Download-Anzahl und Gesamtgröße.",
           "Ein Moment zum Feiern", "Nach einem Erfolg erscheint eine kurze Gratulation. Keine Funktion wird gesperrt.",
           "Die Bildschirmfotos zeigen Beispielfortschritt."),
    "es": ("Logros", "Pequeños logros en el camino.",
           "Celebra hitos de descarga y distintas formas de usar la aplicación. Tu progreso queda en tu dispositivo.",
           "Tu colección", "Consulta logros obtenidos y pendientes, descargas y tamaño total.",
           "Un momento para celebrar", "Aparece una breve felicitación al conseguir un logro. Ninguna función se bloquea.",
           "Las capturas muestran un progreso de ejemplo."),
    "fr": ("Succès", "De petites réussites en chemin.",
           "Célébrez les téléchargements et les façons d'utiliser l'application. Votre progression reste sur votre appareil.",
           "Votre collection", "Consultez les succès obtenus et à venir, le nombre de téléchargements et la taille totale.",
           "Un moment à célébrer", "Une courte félicitation apparaît après un succès. Aucune fonction n'est bloquée.",
           "Les captures montrent un exemple de progression."),
}


# Provjera preuzetog fajla (Ahmed 22.11.2026, ideja iz analize VidBee): uz svako dugme za preuzimanje link na
# .sha256 tačne verzije, i jedna rečenica o zvaničnim izvorima (protiv lažnih sajtova s „Video Download" instalerom).
VERIFY_TEXT = {
    "en": ("SHA-256 checksum", "Check that the file is genuine",
           "Official downloads are only on this site, in the Microsoft Store and on "
           "<a href=\"https://github.com/abnps/video-download/releases\">GitHub</a>. Other sites offering "
           "Video Download are not ours."),
    "bs": ("SHA-256 kontrolni zbir", "Provjeri da je fajl izvoran",
           "Zvanična preuzimanja su samo na ovom sajtu, u Microsoft Storeu i na "
           "<a href=\"https://github.com/abnps/video-download/releases\">GitHubu</a>. Drugi sajtovi koji nude "
           "Video Download nisu naši."),
    "de": ("SHA-256-Prüfsumme", "Prüfen, ob die Datei echt ist",
           "Offizielle Downloads gibt es nur auf dieser Website, im Microsoft Store und auf "
           "<a href=\"https://github.com/abnps/video-download/releases\">GitHub</a>. Andere Seiten, die "
           "Video Download anbieten, gehören nicht zu uns."),
    "es": ("Suma SHA-256", "Comprueba que el archivo es auténtico",
           "Las descargas oficiales solo están en este sitio, en Microsoft Store y en "
           "<a href=\"https://github.com/abnps/video-download/releases\">GitHub</a>. Otros sitios que ofrecen "
           "Video Download no son nuestros."),
    "fr": ("Somme SHA-256", "Vérifier que le fichier est authentique",
           "Les téléchargements officiels se trouvent uniquement sur ce site, dans le Microsoft Store et sur "
           "<a href=\"https://github.com/abnps/video-download/releases\">GitHub</a>. Les autres sites qui proposent "
           "Video Download ne sont pas les nôtres."),
}


# Prenosiva Windows verzija (Ahmed 26.11.2026): .zip bez instalacije, npr. za školski/poslovni računar ili USB.
PORTABLE_TEXT = {
    "en": ("No installation: portable version (.zip)",
           "For computers where you can't install programs, or on a USB stick. Settings stay in the program folder."),
    "bs": ("Bez instalacije: prenosiva verzija (.zip)",
           "Za računare na kojima ne smiješ instalirati programe ili za USB. Podešavanja ostaju u folderu programa."),
    "de": ("Ohne Installation: portable Version (.zip)",
           "Für Computer, auf denen du nichts installieren darfst, oder für einen USB-Stick. Einstellungen bleiben im Programmordner."),
    "es": ("Sin instalación: versión portátil (.zip)",
           "Para ordenadores donde no puedes instalar programas o para una memoria USB. Los ajustes quedan en la carpeta del programa."),
    "fr": ("Sans installation : version portable (.zip)",
           "Pour les ordinateurs où tu ne peux pas installer de programmes, ou sur une clé USB. Les réglages restent dans le dossier du programme."),
}


# iPhone i iPad (Codexov pregled 3.12.2026): aplikacije za njih nema; sajt.js pokaže ovu poruku samo na njima.
IOS_TEXT = {
    "en": ("Video Download has no iPhone or iPad version. Send yourself this page and download it on a "
           "computer or an Android phone.", "Send link"),
    "bs": ("Video Download nema verziju za iPhone i iPad. Pošalji sebi ovu stranicu i preuzmi ga na računaru "
           "ili Android telefonu.", "Pošalji link"),
    "de": ("Video Download gibt es nicht für iPhone und iPad. Schick dir diese Seite und lade es am Computer "
           "oder auf einem Android-Handy herunter.", "Link senden"),
    "es": ("Video Download no tiene versión para iPhone ni iPad. Envíate esta página y descárgalo en un "
           "ordenador o en un móvil Android.", "Enviar enlace"),
    "fr": ("Video Download n’existe pas pour iPhone et iPad. Envoie-toi cette page et télécharge-le sur un "
           "ordinateur ou un téléphone Android.", "Envoyer le lien"),
}


# Android izabran gore (prijedlog iz pregleda 3.12.2026): „Kako radi" pokazuje korake za telefon umjesto
# koraka i demoa za računar. Telefon na vrhu je snimak iz HERO_SHOTS.
ANDROID_HERO = {
    "en": ("Install once, then just share links.",
           (("Install the APK", "Download the APK from this site and allow installing from your browser."),
            ("Share a link", "In the video app or your browser tap Share and choose Video Download."),
            ("Choose quality", "Video or MP3: the file goes to the Gallery or Downloads."))),
    "bs": ("Instaliraj jednom, pa samo dijeli linkove.",
           (("Instaliraj APK", "Preuzmi APK sa ovog sajta i dozvoli instalaciju iz browsera."),
            ("Podijeli link", "U aplikaciji s videom ili u browseru dodirni Podijeli i izaberi Video Download."),
            ("Izaberi kvalitet", "Video ili MP3: fajl ide u Galeriju ili u Downloads."))),
    "de": ("Einmal installieren, dann nur noch Links teilen.",
           (("APK installieren", "Lade die APK von dieser Seite und erlaube die Installation aus dem Browser."),
            ("Link teilen", "Tippe in der Video-App oder im Browser auf Teilen und wähle Video Download."),
            ("Qualität wählen", "Video oder MP3: Die Datei kommt in die Galerie oder nach Downloads."))),
    "es": ("Instala una vez y luego solo comparte enlaces.",
           (("Instalar el APK", "Descarga el APK desde este sitio y permite la instalación desde el navegador."),
            ("Compartir un enlace", "En la app del vídeo o en el navegador toca Compartir y elige Video Download."),
            ("Elegir calidad", "Vídeo o MP3: el archivo va a la Galería o a Descargas."))),
    "fr": ("Installe une fois, puis partage simplement les liens.",
           (("Installer l’APK", "Télécharge l’APK depuis ce site et autorise l’installation depuis le navigateur."),
            ("Partager un lien", "Dans l’app vidéo ou le navigateur, touche Partager et choisis Video Download."),
            ("Choisir la qualité", "Vidéo ou MP3 : le fichier va dans la Galerie ou dans Téléchargements."))),
}

# Kartice funkcija vode na postojeće vodiče (site_guides.py), na mjestu gdje je korisnik zainteresovan.
TILE_GUIDES = {
    "audio": ("video-to-mp3", {"en": "How to save as MP3", "bs": "Kako sačuvati MP3",
                                "de": "So speicherst du MP3", "es": "Cómo guardar en MP3",
                                "fr": "Comment enregistrer en MP3"}),
    "playlists": ("playlist", {"en": "How to download a playlist", "bs": "Kako preuzeti listu",
                                "de": "So lädst du eine Playlist herunter", "es": "Cómo descargar una lista",
                                "fr": "Comment télécharger une playlist"}),
}


def tile_guide(key: str, lang: str) -> str:
    if key not in TILE_GUIDES:
        return ""
    slug, label = TILE_GUIDES[key]
    return f'\n          <p class="tile-link"><a href="{slug}.html">{label[lang]} →</a></p>'


# Vrh stranice (Ahmed 6.12.2026): za svaku platformu pravi snimak programa u okviru tog sistema, istim redom kao
# dugmad iznad (redoslijed određuje i smjer klizanja u site.js). Snimci su iz site_platform_shots.py: Windows lokalno,
# Mac i Linux na GitHub mašinama (macOS 15, Ubuntu; site-shots.yml), Android iz prave aplikacije (Robolectric). Odmah
# se učitava samo prvi; ostali su skriveni i učitaju se poslije (site.js), pa prvi prikaz nije teži.
HERO_SHOTS = (("win", "windows"), ("mac", "macos"), ("android", "android"), ("linux", "linux"))
# Snimci od 6.12.2026, sve iz main (1.0.11): Windows lokalno, Linux run 47675396253, Mac run 47677425720 (alat s
# popravkom prvog snimka), Android lokalno (Robolectric; isti do bajta kao snimak od 22.11.2026). Oznaka ispod slike
# („Snimak programa · sistem · datum") uklonjena na Ahmedov zahtjev 6.12.2026; opis slike ostaje u alt tekstu.
# Umjesto nje (Ahmed 6.12.2026): strelice lijevo i desno od slike i tačkice ispod. Biraju platformu kao dugmad iznad
# (tačkice imaju isti data-platform, pa ih site.js veže isto); strelice idu ukrug, snimak klizi u smjeru strelice.
# Bez JavaScripta su skrivene (kao i izbor platforme). Tekst: natpisi za čitače ekrana.
SHOT_NAV = {
    "en": ("Previous platform", "Next platform", "Screenshots by platform"),
    "bs": ("Prethodna platforma", "Sljedeća platforma", "Snimci po platformama"),
    "de": ("Vorherige Plattform", "Nächste Plattform", "Screenshots nach Plattform"),
    "es": ("Plataforma anterior", "Plataforma siguiente", "Capturas por plataforma"),
    "fr": ("Plateforme précédente", "Plateforme suivante", "Captures par plateforme"),
}
_CHEVRON = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{path}"/></svg>')


def hero_shots(lang: str, up: str) -> str:
    alt = site_platforms.TEXT[lang]["alt"]
    previous, following, group = (html.escape(text) for text in SHOT_NAV[lang])
    shots, dots = [], []
    for i, (key, system) in enumerate(HERO_SHOTS):
        name = site_platforms.NAMES[system]
        device = site_platforms._device(up, system, lang, alt.format(name=name), eager=(i == 0))
        shots.append(f'<div class="shot" data-shot="{key}"{"" if i == 0 else " hidden"}>{device}</div>')
        dots.append(f'<button type="button" data-platform="{key}" aria-label="{name}" title="{name}" '
                    f'aria-pressed="{"true" if i == 0 else "false"}"></button>')

    def arrow(step: int, label: str, path: str) -> str:
        return (f'<button type="button" class="shot-arrow" data-shot-step="{step}" data-shot-nav aria-label="{label}" '
                f'hidden>{_CHEVRON.format(path=path)}</button>')

    return (f'<div class="shot-stage">{arrow(-1, previous, "M15 5l-7 7 7 7")}'
            f'<div class="shots" data-shots>{"".join(shots)}</div>{arrow(1, following, "M9 5l7 7-7 7")}</div>'
            f'<div class="shot-dots" role="group" aria-label="{group}" data-shot-nav hidden>{"".join(dots)}</div>')


def ios_note(lang: str) -> str:
    text, button = IOS_TEXT[lang]
    return (f'<p class="ios-note" data-ios-note hidden>{text} '
            f'<button type="button" class="btn" data-send-link>{button}</button></p>')


def portable_line(lang: str, url: str, checksum_url: str = "") -> str:
    # SHA-256 je u vodiču (site_verify, Ahmed 6.12.2026); ovdje samo link na .zip.
    label, tip = PORTABLE_TEXT[lang]
    return f'<p class="meta portable"><a href="{url}" title="{tip}">{label}</a></p>'


def verify_link(lang: str, key: str) -> str:
    # Ispod dugmeta samo potvrda „✓ Zvanični fajl"; vodi na karticu tog fajla u vodiču verify.html (Ahmed 6.12.2026).
    return site_verify.badge(lang, key)



def store_button(cls: str = "btn ghost", attrs: str = "") -> str:
    return (f'<a class="{cls}" href="{STORE_URL}" rel="noopener"{attrs}>Microsoft Store · Windows 11</a>'
            if STORE_LIVE else "")


def winget_line() -> str:
    """Naredba za winget, tek kad je paket prihvaćen (prije toga bi javljala „nije pronađen")."""
    if not site_winget.enabled():
        return ""
    return f'<p class="note"><code>{html.escape(site_winget.COMMANDS["install"])}</code></p>'



DISCORD_URL = "https://discord.gg/xZ7JNKSaKb"
DISCORD_TEXT = {
    "en": ("Questions in your language? Ask the community on Discord.", "Join our Discord"),
    "bs": ("Pitanje na svom jeziku? Pitaj zajednicu na Discordu.", "Pridruži se našem Discordu"),
    "de": ("Fragen in deiner Sprache? Frag die Community auf Discord.", "Tritt unserem Discord bei"),
    "es": ("¿Preguntas en tu idioma? Pregunta a la comunidad en Discord.", "Únete a nuestro Discord"),
    "fr": ("Des questions dans votre langue ? Demandez à la communauté sur Discord.", "Rejoignez notre Discord"),
}


def _icon(name: str) -> str:
    return (f'<div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg></div>')


def app_labels(lang: str) -> dict:
    """Nazivi dugmadi i formata iz samog programa (videodl/i18n.py), da demo odgovara pravom prozoru."""
    from videodl import i18n

    previous = i18n.get_language()
    i18n.set_language(lang)
    try:
        return {"paste": "+ " + i18n.tr("toolbar.paste"), "download": "↓ " + i18n.tr("toolbar.download"),
                "stop": "■ " + i18n.tr("toolbar.stop"),
                "format": i18n.tr("preset.best"), "folder": i18n.tr("folder.label"), "support": i18n.tr("support.link"),
                "done": i18n.tr("row.done"), "menus": tuple(i18n.tr(f"menu.{key}").replace("&", "")
                                                        for key in ("file", "downloads", "help")),
                "open_folder": i18n.tr("corner.open_folder"), "settings": i18n.tr("settings.title"),
                "filters": {key: i18n.tr(f"filter.{key}", count="{count}")
                            for key in ("all", "active", "waiting", "done", "failed")},
                "summary_done": i18n.tr("summary.done", count="{count}"),
                "short": {key: i18n.tr(f"preset.{key}.short") for key in ("best", "1080p", "720p", "mp3")}}
    finally:
        i18n.set_language(previous)


def demo_script(lang: str) -> str:
    h, labels = HOME[lang], app_labels(lang)
    progress, decimal = h["demo"]
    rows = [{"title": title, "len": length, "mb": mb, "speed": speed, "c1": c1, "c2": c2,
             "fmt": labels["short"][preset], "audio": audio}
            for title, (length, mb, speed, c1, c2, preset, audio) in zip(h["demo_titles"], DEMO_ROWS)]
    data = {"progress": progress, "done": labels["done"] + " · {m} MB", "decimal": decimal,
            "finished": [rows[2], rows[3]], "demos": rows, "added": h["a11y"][4], "ended": h["a11y"][5]}
    data["filters"] = labels["filters"]
    data["summary_done"] = labels["summary_done"]
    # </ u JSON-u ne smije zatvoriti <script>
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


PAUSE_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path class="i-pause" fill="currentColor" '
              'd="M7 5h3.5v14H7zm6.5 0H17v14h-3.5z"/><path class="i-play" fill="currentColor" d="M8 5v14l11-7z"/></svg>')


def asset(name: str) -> str:
    """„site.css?v=…": nova verzija sajta uvijek dobija svoj stil i skriptu, a ne staru kopiju iz keša browsera
    (GitHub Pages ih čuva 10 minuta; mješavina novog HTML-a i starog CSS-a pravi greške kao ogromnu strelicu)."""
    data = (Path(__file__).resolve().parent.parent / "site" / "assets" / name).read_bytes()
    data = data.replace(b"\r\n", b"\n")  # isti otisak na Windowsu (CRLF) i na GitHubu (LF)
    return f"{name}?v={hashlib.sha256(data).hexdigest()[:10]}"


def menu_button(lang: str) -> str:
    """☰ za telefone i uske prozore: otvara #mobile-nav (isti linkovi kao gornji meni)."""
    label = html.escape(HOME[lang]["a11y"][3])
    return (f'<button class="menu-btn" type="button" aria-controls="mobile-nav" aria-expanded="false" '
            f'aria-label="{label}" title="{label}"><span></span><span></span><span></span></button>')


SHARE_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
              'stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/>'
              '<path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>')


# Ikone mreža: pojednostavljeni znakovi (bijelo na boji mreže), bez tuđih slika i skripti.
SHARE_APPS = (
    ("WhatsApp", "#25D366", '<path fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" '
     'd="M12 3.5a8.5 8.5 0 0 0-7.3 12.8L3.5 20.5l4.3-1.2A8.5 8.5 0 1 0 12 3.5z"/><path fill="currentColor" '
     'd="M9.2 7.8c.3 0 .5 0 .7.5l.7 1.6c.1.3 0 .5-.1.7l-.5.6c-.2.2-.2.4 0 .7.6 1 1.4 1.8 2.4 2.4.3.2.5.1.7 0l.6-.6c.2-.2.4-.2.7-.1l1.6.8c.4.2.4.4.3.8-.2.9-1.1 1.6-2 1.6-3.3-.3-6.2-3.2-6.5-6.5 0-.9.6-1.8 1.4-2.1z"/>'),
    ("Viber", "#7360F2", '<path fill="currentColor" d="M8 4.5c.5 0 .9.3 1.1.8l1 2.6c.2.4 0 .9-.3 1.2l-.9.8a9 9 0 0 0 '
     '5.2 5.2l.8-.9c.3-.3.8-.5 1.2-.3l2.6 1c.5.2.8.6.8 1.1v1.5c0 1.2-1 2.2-2.2 2A13.5 13.5 0 0 1 4.5 8.3C4.3 7.1 5.3 6 6.5 6z"/>'),
    ("Telegram", "#229ED9", '<path fill="currentColor" d="M20.6 4.2 3.4 10.8c-1 .4-1 1 0 1.3l4.3 1.4 1.7 5c.2.6.5.8 1 .3l2.4-2.3 '
     '4.6 3.4c.8.5 1.4.2 1.6-.8l2.9-13.7c.3-1.2-.4-1.7-1.3-1.2zM9.5 13.3l7.7-5-6 5.6-.3 3.4z"/>'),
    ("Facebook", "#1877F2", '<path fill="currentColor" d="M13.5 21v-7.5H16l.4-3H13.5V8.7c0-.9.3-1.4 1.5-1.4h1.5V4.6'
     'A20 20 0 0 0 14.3 4.5c-2.2 0-3.8 1.3-3.8 3.8v2.2H8v3h2.5V21z"/>'),
    ("X", "#111111", '<path fill="currentColor" d="M17.8 3.5h3l-6.6 7.5 7.8 9.5h-6.1l-4.8-5.9-5.4 5.9h-3l7-7.9L2.3 3.5'
     'h6.2l4.3 5.4zm-1 15.3h1.7L7.3 5.1H5.5z"/>'),
    ("E-mail", "#6B7280", '<rect x="3.5" y="5.5" width="17" height="13" rx="2" fill="none" stroke="currentColor" '
     'stroke-width="2"/><path d="m4 7 8 6 8-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'),
)


def share_html(lang: str, url: str, up: str = "") -> str:
    """Dugme „Podijeli" i prozor za dijeljenje kao u aplikacijama: pregled, okrugla dugmad mreža, kopiranje adrese
    i „Više…" (dijeljenje sistema). Obični linkovi, bez tuđih skripti: mreža dobija link tek kad posjetilac klikne."""
    from urllib.parse import quote

    label, copy, copied, hint, title, more, close = HOME[lang]["share"]
    page_title = HOME[lang]["title"]
    u, text, t = quote(url, safe=""), quote(f"{page_title} {url}", safe=""), quote(page_title, safe="")
    hrefs = {"WhatsApp": f"https://wa.me/?text={text}", "Viber": f"viber://forward?text={text}",
             "Telegram": f"https://t.me/share/url?url={u}&text={t}",
             "Facebook": f"https://www.facebook.com/sharer/sharer.php?u={u}",
             "X": f"https://x.com/intent/post?url={u}&text={t}", "E-mail": f"mailto:?subject={t}&body={text}"}
    apps = "\n".join(
        f'            <a class="sheet-app" style="--c:{color}" href="{html.escape(hrefs[name])}" target="_blank" '
        f'rel="noopener noreferrer"><i><svg viewBox="0 0 24 24" aria-hidden="true">{icon}</svg></i><span>{name}</span></a>'
        for name, color, icon in SHARE_APPS)
    esc = html.escape
    return f"""            <div class="share" data-url="{esc(url)}" data-title="{esc(page_title)}" data-copied="{esc(copied)}">
              <button class="btn ghost share-btn" type="button" aria-haspopup="dialog" title="{esc(hint)}">{SHARE_ICON} {label}</button>
              <dialog class="share-sheet" aria-label="{esc(title)}">
                <div class="sheet-head"><h3>{title}</h3><button class="sheet-close" type="button" aria-label="{esc(close)}">✕</button></div>
                <div class="sheet-preview"><img src="{up}assets/icon.png" alt=""><div><b>Video Download</b><span>{esc(url)}</span></div></div>
                <div class="sheet-grid">
{apps}
            <button class="sheet-app sheet-more" type="button" style="--c:#8A94A6" hidden><i>{SHARE_ICON}</i><span>{more}</span></button>
                </div>
                <div class="sheet-copy"><input type="text" readonly value="{esc(url)}" aria-label="URL"><button type="button" data-copy data-label="{esc(copy)}">{copy}</button></div>
              </dialog>
            </div>"""


def render(lang: str, *, up: str, switcher: str, alternates: str, footer: str, news: str, version_line: str, version_short: str,
           installer_url: str, mac_url: str, issue_url: str, mac_text: tuple, meta: str = "",
           android_url: str = "", android_text: tuple = ("", "", "", ()), android_guide_label: str = "",
           linux_url: str = "", linux_text: tuple = ("", "", "", ()),
           obtainium: tuple = (), page_url: str = "", news_more: str = "", guides_link: str = "",
           checksums: dict | None = None, portable_url: str = "") -> str:
    h, labels = HOME[lang], app_labels(lang)
    esc = html.escape
    verify = {key: verify_link(lang, key) if url else "" for key, url in (checksums or {}).items()}
    for key in ("win", "mac", "android", "linux"):
        verify.setdefault(key, "")
    portable_html = (portable_line(lang, portable_url, (checksums or {}).get("win_portable", ""))
                     if portable_url and (checksums or {}).get("win_portable") else "")
    # Statičan red ostaje vidljiv bez JavaScripta; skripta ga zamijeni animiranim redovima.
    preview_rows = "".join(
        f'<div class="row done-row{ " audio-row" if _audio else ""}"><div class="thumb" style="--t1:{color1};--t2:{color2}"><i>{length}</i></div>'
        f'<div class="row-main"><div class="t">{esc(title)}</div><div class="row-detail">'
        f'<span class="format-pill">{esc(labels["short"][preset])}</span>'
        f'<span class="s done">{esc(labels["done"])} · {str(mb).replace(".", h["demo"][1])} MB</span></div></div>'
        f'<div class="row-actions"><span class="row-play">▶</span><span class="ico ok">✓</span>'
        f'<span class="row-convert">MP3</span><span class="row-remove">×</span></div></div>'
        for title, (length, mb, _speed, color1, color2, preset, _audio)
        in zip(h["demo_titles"][2:], DEMO_ROWS[2:]))
    demo_filters = "".join(
        f'<span class="demo-filter{ " selected" if key == "all" else ""}" data-filter="{key}" '
        f'data-template="{esc(template)}">{esc(template.replace("{count}", "2" if key in ("all", "done") else "0"))}</span>'
        for key, template in labels["filters"].items())
    nav = "\n".join(f'      <a{" class=\"heart\"" if anchor == "support" else ""} href="#{anchor}">{label}</a>'
                    for anchor, label in zip(ANCHORS, h["nav"]))
    badge, mac_lead, mac_button, mac_note, mac_steps = mac_text
    tiles = h["tiles"]
    small = [("audio", ".05s"), ("copy", ".1s"), ("playlists", ""), ("clips", ".05s"), ("theme", ".1s")]
    small_html = "\n".join(
        f'        <div class="tile" data-reveal{f" style=\"--d:{d}\"" if d else ""}>\n          {_icon(k)}\n'
        f'          <h3>{tiles[k][0]}</h3>\n          <p>{tiles[k][1]}</p>{tile_guide(k, lang)}\n        </div>'
        for k, d in small)
    chips = "".join(f"<span>{c}</span>" for c in h["chips"])
    promise = "".join(f"<li>{item}</li>" for item in h["promise"])
    ext_kicker, ext_h2, ext_sub, ext_list, ext_link = h["extension"]
    running, playing, mp3, streams, ext_aria = h["popup"]
    how_kicker, how_h2, how_sub, steps = h["how"]
    android_sub, android_steps = ANDROID_HERO[lang]
    android_steps_html = "\n".join(
        f'        <div class="step"><div class="n">{i}</div><h3>{html.escape(title)}</h3><p>{html.escape(text)}</p></div>'
        for i, (title, text) in enumerate(android_steps, 1))
    steps_html = "\n".join(f'        <div class="step"><div class="n">{i}</div><h3>{title}</h3><p>{text}</p></div>'
                           for i, (title, text) in enumerate(steps, 1))
    in_kicker, in_h2, in_sub, in_label, in_win = h["install"]
    d_title, d_body, d_more, d_dont, d_app, d_run = h["dialog"]
    d_app = d_app.replace("VideoDownload-Setup.exe", installer_url.rsplit("/", 1)[-1])
    # Store prvi (glavno dugme i link malog dugmeta u zaglavlju), instaler odmah iza.
    store_hero = ("\n          " + store_button("btn", ' data-platform-download="win"')) if STORE_LIVE else ""
    exe_class = "btn ghost" if STORE_LIVE else "btn"
    exe_label = EXE_BUTTON[lang] if STORE_LIVE else h["win_btn"]
    store_panel = (f'        <p>{esc(STORE_TEXT[lang])}</p>\n'
                   f'        <p>{store_button("btn")}</p>\n'
                   f'        <p style="margin-top:22px">{esc(INSTALLER_TEXT[lang])}</p>\n') if STORE_LIVE else ""
    (ach_kicker, ach_heading, ach_lead, ach_list_title, ach_list_body,
     ach_toast_title, ach_toast_body, ach_example) = ACHIEVEMENT_TEXT[lang]
    news_kicker, news_h2, news_sub = h["news"]
    s_kicker, s_h2, s_text, s_btn, s_qr, s_scan = h["support"]
    help_kicker, help_h2, help_sub = h["help"]
    faq = "\n".join(f"        <details><summary>{q}</summary><p>{a}</p></details>" for q, a in h["faq"])
    mac_items = "\n".join(f"          <li>{step}</li>" for step in mac_steps)
    android_lead, android_button, android_note, android_steps = android_text
    linux_lead, linux_button, linux_note, linux_steps = linux_text
    linux_items = "\n".join(f"          <li>{step}</li>" for step in linux_steps)
    android_items = "\n".join(f"          <li>{step}</li>" for step in android_steps)
    # Obtainium (Ahmed 5.10.2026): prati GitHub izdanja i sam ažurira; obična veza, bez tuđeg koda na sajtu.
    obtainium_html = (f'        <p>{obtainium[1]} <a href="{esc(obtainium[0])}">{obtainium[2]} →</a></p>\n'
                      if obtainium else "")
    download_icon = (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
                     f'stroke-linejoin="round">{ICONS["download"]}</svg>')
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(h["title"])}</title>
<meta name="description" content="{esc(h["description"])}">
{meta}
<link rel="icon" href="{up}assets/icon.png">
<link rel="apple-touch-icon" href="{up}assets/icon.png">
<meta name="theme-color" content="#f7f9fc" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0b0e14" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="{up}assets/{asset("site.css")}">
<script>document.documentElement.classList.add("js")</script>
{alternates}
</head>
<body id="top">

<header>
  <div class="wrap bar">
    <a class="brand" href="index.html">{BRAND_ICON}Video Download</a>
    <nav>
{nav}
    </nav>
    {switcher}
    <a class="btn btn-mini" href="{installer_url}" data-download-short>{h["download_short"]}</a>
    {menu_button(lang)}
  </div>
  <nav class="mobile-nav" id="mobile-nav" aria-label="{esc(h["a11y"][3])}" hidden>
{nav}
    <div class="menu-lang">{switcher}</div>
  </nav>
</header>

<main>
  <div class="hero">
    <div class="bloom" aria-hidden="true"><span></span><span></span><span></span><span></span></div>
    <div class="wrap hero-grid">
      <!-- Ahmed 6.12.2026: tekst i dugme, pa snimak izabrane platforme, pa ostalo. Na širokom ekranu snimak stoji desno
           (site.css), na uskom odmah ispod dugmeta, istim redom kao ovdje. -->
      <div class="hero-copy" data-reveal>
        <div class="eyebrow"><span class="badge">{h["new"]}</span> {h["eyebrow"]}</div>
        <h1>{h["h1"][0]}<br><span class="grad">{h["h1"][1]}</span></h1>
        <p class="lead">{h["lead"]}</p>
        <div class="platform-choice" role="group" aria-label="{esc(h["platform_label"])}" hidden>
          <button type="button" data-platform="win" aria-pressed="true">Windows</button>
          <button type="button" data-platform="mac" aria-pressed="false">macOS</button>
          <button type="button" data-platform="android" aria-pressed="false">Android</button>
          <button type="button" data-platform="linux" aria-pressed="false">Linux</button>
        </div>
        <div class="cta" data-hero-cta>{store_hero}
          <a class="{exe_class}" href="{installer_url}" data-platform-download="win">
            {download_icon}
            {exe_label}
          </a>
          <a class="btn" href="{mac_url}" data-platform-download="mac" data-mac>{download_icon}{h["mac_btn"]}</a>
          <a class="btn" href="{android_url}" data-platform-download="android" data-android>{download_icon}{h["android_btn"]}</a>
          <a class="btn" href="{linux_url}" data-platform-download="linux" data-linux>{download_icon}{h["linux_btn"]}</a>
        </div>
        {ios_note(lang)}
      </div>

      <div class="hero-shots" data-reveal style="--d:.15s">
        {hero_shots(lang, up)}
      </div>

      <div class="hero-more" data-reveal style="--d:.05s">
        <ul class="promise">{promise}</ul>
        <div class="meta"><span data-platform-requirements="win">{version_line} · {h["win_req"]}</span>
          <span data-platform-requirements="mac" hidden>{esc(version_short)} · {h["mac_req"]}</span>
          <span data-platform-requirements="android" hidden>{esc(version_short)} · {h["android_req"]}</span>
          <span data-platform-requirements="linux" hidden>{esc(version_short)} · {h["linux_req"]}</span>
          · <a href="#install" data-install-help>{h["install_help"]}</a></div>
        <p class="note">{h["note"]}</p>
      </div>
    </div>

    <div class="wrap stats" data-reveal>
      <div class="stat"><b data-count="1800" data-suffix="+">1800+</b><span>{h["stats"][0]}</span></div>
      <div class="stat"><b data-count="5">5</b><span>{h["stats"][1]}</span></div>
      <div class="stat"><b data-count="0">0</b><span>{h["stats"][2]}</span></div>
      <div class="stat"><b data-count="4">4</b><span>{h["stats"][3]}</span></div>
    </div>
  </div>

  <section id="features">
    <div class="wrap">
      <div class="kicker" data-reveal>{h["features"][0]}</div>
      <h2 data-reveal>{h["features"][1]}</h2>
      <p class="sub" data-reveal>{h["features"][2]}</p>
      <div class="bento">
        <div class="tile wide tall shot" data-reveal>
          {_icon("mp4")}
          <h3>{tiles["mp4"][0]}</h3>
          <p>{tiles["mp4"][1]}</p>
          <picture>
            <source srcset="{up}assets/screenshot-dark-{lang}.png" media="(prefers-color-scheme: dark)">
            <img src="{up}assets/screenshot-light-{lang}.png" alt="{esc(h["shot_alt"])}" width="860" height="470" loading="lazy">
          </picture>
        </div>
{small_html}
        <div class="tile full" data-reveal>
          {_icon("safe")}
          <h3>{tiles["safe"][0]}</h3>
          <p>{tiles["safe"][1]}</p>
          <div class="chips">{chips}</div>
        </div>
      </div>
{site_platforms.render(lang, h, up)}
      <div class="achievement-feature">
        <div class="kicker" data-reveal>{esc(ach_kicker)}</div>
        <h2 data-reveal>{esc(ach_heading)}</h2>
        <p class="sub" data-reveal>{esc(ach_lead)}</p>
        <div class="achievement-grid">
          <article class="achievement-card" data-reveal>
            <h3>{esc(ach_list_title)}</h3>
            <p>{esc(ach_list_body)}</p>
            <img src="{up}assets/achievement-list-{lang}.png" alt="{esc(ach_list_title)}" width="520" height="470" loading="lazy">
          </article>
          <article class="achievement-card" data-reveal style="--d:.1s">
            <h3>{esc(ach_toast_title)}</h3>
            <p>{esc(ach_toast_body)}</p>
            <img src="{up}assets/achievement-toast-{lang}.png" alt="{esc(ach_toast_title)}" width="440" height="140" loading="lazy">
          </article>
        </div>
        <p class="achievement-example">{esc(ach_example)}</p>
      </div>
    </div>
  </section>

  <section id="extension">
    <div class="wrap split">
      <div data-reveal>
        <div class="kicker">{ext_kicker}</div>
        <h2>{ext_h2}</h2>
        <p class="sub">{ext_sub}</p>
        <ul class="list">
{chr(10).join(f"          <li>{item}</li>" for item in ext_list)}
        </ul>
        <p><a href="extension.html">{ext_link}</a></p>
      </div>
      <div class="browser" data-reveal style="--d:.1s">
        <div class="top"><i></i><i></i><i></i><span class="url">example-video-site.test/watch</span><button class="ext" type="button" aria-label="{esc(ext_aria)}"></button></div>
        <div class="page">
          <div class="video"></div>
          <div class="popup" aria-hidden="true">
            <b>Video Download</b> · {running}
            <span class="pb">⬇ {playing}</span>
            <span class="pb alt">♪ {mp3}</span>
            <small>{streams}: 1</small>
          </div>
        </div>
      </div>
    </div>
  </section>

  <section id="how">
    <div class="wrap center">
      <div class="kicker" data-reveal>{how_kicker}</div>
      <h2 data-reveal>{how_h2}</h2>
      <p class="sub" data-reveal data-how="desktop">{how_sub}</p>
      <p class="sub" data-how="android" hidden>{html.escape(android_sub)}</p>
      <div class="steps" data-how="desktop">
{steps_html}
      </div>
      <!-- Živi demo (bio na vrhu do 6.12.2026, Ahmed: ne uklanjati, premjestiti niže): koraci iznad, ovdje proba. -->
      <div class="stage" data-how="desktop" data-reveal>
        <!-- Ahmed 27.9.2026: bez vidljive oznake i dugmeta iznad demoa; pauza ostaje za tastaturu (vidi se tek na Tab). -->
        <button class="anim-toggle" type="button" aria-pressed="false" data-pause="{esc(h["a11y"][1])}"
                data-play="{esc(h["a11y"][2])}">{PAUSE_ICON}<span>{h["a11y"][1]}</span></button>
        <div class="app" role="region" aria-label="{esc(h["a11y"][6])}">
          <div class="app-title" aria-hidden="true"><img src="{up}assets/icon.png" alt="" loading="lazy">Video Download<span class="dots">– ▢ ✕</span></div>
          <div class="app-menu" aria-hidden="true"><span>{esc(labels["menus"][0])}</span><span>{esc(labels["menus"][1])}</span><span>{esc(labels["menus"][2])}</span><span class="app-menu-folder">{esc(labels["open_folder"])}</span></div>
          <div class="app-tools">
            <button class="paste" type="button">{esc(labels["paste"])}</button>
            <div class="fmt" aria-hidden="true">{esc(labels["format"])}<span>⌄</span></div>
            <div class="go" aria-hidden="true" data-download="{esc(labels["download"])}" data-stop="{esc(labels["stop"])}">{esc(labels["download"])}</div>
            <div class="demo-settings" aria-hidden="true" title="{esc(labels["settings"])}">⚙</div>
          </div>
          <div class="app-filters" aria-hidden="true">{demo_filters}</div>
          <div class="rows" aria-hidden="true">{preview_rows}</div>
          <p class="sr" role="status" aria-live="polite" data-announce></p>
          <div class="app-foot" aria-hidden="true"><span></span><span data-summary>{esc(labels["summary_done"].replace("{count}", "2"))}</span><span>{esc(labels["folder"])} <b>Video Download</b></span><span class="heart">{esc(labels["support"])}</span></div>
        </div>
        <p class="stage-note">{h["try_it"].format(paste=esc(labels["paste"]))}</p>
      </div>
      <div class="steps" data-how="android" hidden>
{android_steps_html}
      </div>
    </div>
  </section>

  <section id="install">
    <div class="wrap">
      <div class="kicker" data-reveal>{in_kicker}</div>
      <h2 data-reveal>{in_h2}</h2>
      <p class="sub" data-reveal>{in_sub}</p>
      <div class="tabs" aria-label="{esc(in_label)}">
        <a href="#panel-win" id="tab-win" aria-controls="panel-win">Windows</a>
        <a href="#panel-mac" id="tab-mac" aria-controls="panel-mac">macOS <span class="badge">{badge}</span></a>
        <a href="#panel-android" id="tab-android" aria-controls="panel-android">Android <span class="badge">{badge}</span></a>
        <a href="#panel-linux" id="tab-linux" aria-controls="panel-linux">Linux <span class="badge">{badge}</span></a>
      </div>
      <div class="panel" id="panel-win" role="tabpanel" aria-labelledby="tab-win">
{store_panel}        <p>{in_win}</p>
        <div class="dialogs" aria-hidden="true">
          <div class="dlg"><div class="h">{d_title}</div><div>{d_body}</div><div style="margin-top:8px"><span class="hl" style="text-decoration:underline">{d_more}</span></div><div class="btns"><span>{d_dont}</span></div></div>
          <div class="arrow">→</div>
          <div class="dlg"><div class="h">{d_title}</div><div>{d_app}</div><div class="btns"><span class="hl">{d_run}</span><span>{d_dont}</span></div></div>
        </div>
        <p style="margin-top:22px"><a class="{exe_class}" href="{installer_url}">{exe_label}</a></p>
        {verify["win"]}
        {portable_html}
        {winget_line()}
      </div>
      <div class="panel" id="panel-mac" role="tabpanel" aria-labelledby="tab-mac">
        <p><span class="badge">{badge}</span> {mac_lead.format(issue=issue_url)}</p>
        <p>{mac_note}</p>
        <ol>
{mac_items}
        </ol>
        <p style="margin-top:22px"><a class="btn" href="{mac_url}">{mac_button}</a></p>
        {verify["mac"]}
      </div>
      <div class="panel" id="panel-android" role="tabpanel" aria-labelledby="tab-android">
        <p><span class="badge">{badge}</span> {android_lead.format(issue=issue_url)}</p>
        <p style="margin-top:22px"><a class="btn" href="{android_url}">{android_button}</a></p>
        {verify["android"]}
        <p>{android_note}</p>
        <ol>
{android_items}
        </ol>
{obtainium_html}        <p><a href="android-guide.html">{esc(android_guide_label)} →</a></p>
      </div>
      <div class="panel" id="panel-linux" role="tabpanel" aria-labelledby="tab-linux">
        <p><span class="badge">{badge}</span> {linux_lead.format(issue=issue_url)}</p>
        <p>{linux_note}</p>
        <ol>
{linux_items}
        </ol>
        <p style="margin-top:22px"><a class="btn" href="{linux_url}">{linux_button}</a></p>
        {verify["linux"]}
      </div>
      <p class="note official">{VERIFY_TEXT[lang][2]}</p>
    </div>
  </section>

  <section id="news">
    <div class="wrap">
      <div class="kicker" data-reveal>{news_kicker}</div>
      <h2 data-reveal>{news_h2}</h2>
      <p class="sub" data-reveal>{news_sub}</p>
      <div class="news">
{news}
      </div>
      <p class="more" data-reveal><a href="changelog.html">{news_more}</a></p>
    </div>
  </section>

  <section id="support">
    <div class="wrap">
      <div class="support-card" data-reveal>
        <div>
          <div class="kicker" style="color:var(--pink)">{s_kicker}</div>
          <h2>{s_h2}</h2>
          <p class="sub" style="margin-bottom:26px">{s_text}</p>
          <div class="support-actions">
            <a class="btn" href="https://www.paypal.com/ncp/payment/PY6SBUFD6V7JQ">{s_btn}</a>
            <a class="btn ghost" href="https://buy.stripe.com/14A4gA9GnfcSgjVdAV8Vi00">{h["support_card"]}</a>
            <a class="btn ghost" href="https://ko-fi.com/abnps">Ko-fi</a>
{share_html(lang, page_url, up)}
          </div>
        </div>
        <div class="qr"><img src="{up}assets/support-qr.png" alt="{esc(s_qr)}" width="500" height="561" loading="lazy">{s_scan}</div>
      </div>
    </div>
  </section>

  <section id="help">
    <div class="wrap">
      <div class="center">
        <div class="kicker" data-reveal>{help_kicker}</div>
        <h2 data-reveal>{help_h2}</h2>
        <p class="sub" data-reveal>{help_sub.format(issue=issue_url)}</p>
        <p class="sub" data-reveal>{DISCORD_TEXT[lang][0]}</p>
        <p data-reveal><a class="btn" href="{DISCORD_URL}" rel="noopener">{DISCORD_TEXT[lang][1]}</a></p>
      </div>
      <div class="faq" data-reveal>
{faq}
      </div>
      <p class="more" data-reveal><a href="guides.html">{guides_link}</a></p>
    </div>
  </section>
</main>

{footer}

<script>window.VD_TEXT = {demo_script(lang)};</script>
<script src="{up}assets/{asset("site.js")}" defer></script>
</body>
</html>
"""
