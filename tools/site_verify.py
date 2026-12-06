"""Vodič „Provjera preuzetog fajla" (SHA-256) na sajtu, 5 jezika (Ahmed 6.12.2026).

Ispod dugmeta za preuzimanje stoji samo oznaka „✓ Zvanični fajl"; ona vodi ovamo, na karticu tog fajla. Kartice
i dugmad čitaju isti spisak izdanja (tools/release_files.json, ABNP 6.12.2026): tačan naziv, link i SHA-256.
Uputstvo provjerava baš izabrani fajl (i kopiju „… (1).exe"), bez pogađanja imena i bez džokera.
"""

import html
from pathlib import PurePosixPath

PAGE = "verify.html"

# (oznaka ispod dugmeta, opis na prelazu mišem)
BADGE = {
    "en": ("✓ Official file", "Comes from our official release. How to check the file"),
    "bs": ("✓ Zvanični fajl", "Dolazi iz našeg zvaničnog izdanja. Kako provjeriti fajl"),
    "de": ("✓ Offizielle Datei", "Stammt aus unserer offiziellen Veröffentlichung. So prüfst du die Datei"),
    "es": ("✓ Archivo oficial", "Procede de nuestra publicación oficial. Cómo comprobar el archivo"),
    "fr": ("✓ Fichier officiel", "Provient de notre publication officielle. Comment vérifier le fichier"),
}

# Tekstovi s <b> su naši (ne dolaze od korisnika), pa idu bez escape-a; {example} je ime kopije „… (1)".
TEXT = {
    "en": {
        "title": "Check a downloaded file",
        "subtitle": "Make sure your download is exactly the file we published (SHA-256)",
        "lead": "Every file we publish has a SHA-256 checksum: a fingerprint of 64 characters. If the fingerprint of "
                "your file matches the one below, the file is exactly ours: not damaged and not changed by anyone.",
        "files": "Files of version {version}",
        "copy_sum": "Copy SHA-256", "copy": "Copy", "copied": "Copied ✓", "github": ".sha256 on GitHub",
        "how": "How to check the file you downloaded",
        "exact": "Check the file you actually downloaded, even if the browser renamed it (for example "
                 "“{example}” when you download it twice). The commands below use exactly the file you point them "
                 "to, so there is no need to guess the name.",
        "windows": "<b>Windows:</b> right-click the downloaded file and choose <b>Copy as path</b>, or select it and "
                   "press <b>Ctrl+Shift+C</b> (on Windows 10, hold Shift while you right-click). Open <b>Terminal</b> "
                   "from the Start menu, type the command below with a space at the end (or copy it), paste the path "
                   "with <b>Ctrl+V</b> and press <b>Enter</b>.",
        "mac": "<b>Mac:</b> open <b>Terminal</b>, type the command below with a space at the end (or copy it), then "
               "drag the downloaded file from Finder into the Terminal window and press <b>Return</b>.",
        "linux": "<b>Linux:</b> open a terminal, type the command below with a space at the end (or copy it), then "
                 "drag the downloaded file into the terminal window and press <b>Enter</b>.",
        "android": "<b>Android:</b> check the APK on a computer in the same way.",
        "compare": "The result must match the SHA-256 of that file above, all 64 characters (upper or lower case "
                   "does not matter). If it doesn't, delete the file and download it again from this page.",
        "updates": "Updates from inside the app do this on their own: they check our digital signature and the "
                   "SHA-256 before installing.",
    },
    "bs": {
        "title": "Provjera preuzetog fajla",
        "subtitle": "Provjeri da je preuzeti fajl baš onaj koji smo objavili (SHA-256)",
        "lead": "Svaki fajl koji objavimo ima SHA-256 kontrolni zbir: otisak od 64 znaka. Ako se otisak tvog fajla "
                "poklapa s onim ispod, fajl je baš naš: nije oštećen i niko ga nije mijenjao.",
        "files": "Fajlovi verzije {version}",
        "copy_sum": "Kopiraj SHA-256", "copy": "Kopiraj", "copied": "Kopirano ✓", "github": ".sha256 na GitHubu",
        "how": "Kako provjeriti preuzeti fajl",
        "exact": "Provjeri baš preuzeti fajl, i kad ga je browser preimenovao (npr. „{example}“ kad isti fajl "
                 "preuzmeš dvaput). Naredbe ispod uzimaju tačno fajl koji im pokažeš, pa ime ne treba pogađati.",
        "windows": "<b>Windows:</b> desni klik na preuzeti fajl → <b>Kopiraj kao putanju</b> (Copy as path), ili ga "
                   "označi i pritisni <b>Ctrl+Shift+C</b> (na Windowsu 10 drži Shift dok klikneš desnim). U Start "
                   "meniju otvori <b>Terminal</b>, upiši naredbu ispod s razmakom na kraju (ili je kopiraj), zalijepi "
                   "putanju s <b>Ctrl+V</b> i pritisni <b>Enter</b>.",
        "mac": "<b>Mac:</b> otvori <b>Terminal</b>, upiši naredbu ispod s razmakom na kraju (ili je kopiraj), pa "
               "prevuci preuzeti fajl iz Findera u prozor Terminala i pritisni <b>Return</b>.",
        "linux": "<b>Linux:</b> otvori terminal, upiši naredbu ispod s razmakom na kraju (ili je kopiraj), pa prevuci "
                 "preuzeti fajl u prozor terminala i pritisni <b>Enter</b>.",
        "android": "<b>Android:</b> APK provjeri na računaru na isti način.",
        "compare": "Rezultat mora biti isti kao SHA-256 tog fajla iznad, svih 64 znaka (velika i mala slova nisu "
                   "bitna). Ako nije, obriši fajl i preuzmi ga ponovo s ove stranice.",
        "updates": "Ažuriranja iz samog programa to rade sama: prije instalacije provjere naš digitalni potpis i "
                   "SHA-256.",
    },
    "de": {
        "title": "Heruntergeladene Datei prüfen",
        "subtitle": "Prüfe, ob dein Download genau die von uns veröffentlichte Datei ist (SHA-256)",
        "lead": "Jede Datei, die wir veröffentlichen, hat eine SHA-256-Prüfsumme: einen Fingerabdruck aus 64 Zeichen. "
                "Stimmt der Fingerabdruck deiner Datei mit dem unten überein, ist die Datei genau unsere: weder "
                "beschädigt noch von jemandem verändert.",
        "files": "Dateien der Version {version}",
        "copy_sum": "SHA-256 kopieren", "copy": "Kopieren", "copied": "Kopiert ✓", "github": ".sha256 auf GitHub",
        "how": "So prüfst du die heruntergeladene Datei",
        "exact": "Prüfe genau die heruntergeladene Datei, auch wenn der Browser sie umbenannt hat (z. B. „{example}“, "
                 "wenn du sie zweimal lädst). Die Befehle unten nehmen genau die Datei, auf die du zeigst, du musst "
                 "den Namen also nicht raten.",
        "windows": "<b>Windows:</b> Rechtsklick auf die heruntergeladene Datei → <b>Als Pfad kopieren</b>, oder "
                   "markiere sie und drücke <b>Strg+Umschalt+C</b> (unter Windows 10 beim Rechtsklick die "
                   "Umschalttaste halten). Öffne im Startmenü das <b>Terminal</b>, tippe den Befehl unten mit einem "
                   "Leerzeichen am Ende (oder kopiere ihn), füge den Pfad mit <b>Strg+V</b> ein und drücke "
                   "<b>Enter</b>.",
        "mac": "<b>Mac:</b> Öffne das <b>Terminal</b>, tippe den Befehl unten mit einem Leerzeichen am Ende (oder "
               "kopiere ihn), ziehe dann die heruntergeladene Datei aus dem Finder ins Terminal-Fenster und drücke "
               "<b>Return</b>.",
        "linux": "<b>Linux:</b> Öffne ein Terminal, tippe den Befehl unten mit einem Leerzeichen am Ende (oder kopiere "
                 "ihn), ziehe dann die heruntergeladene Datei ins Terminal-Fenster und drücke <b>Enter</b>.",
        "android": "<b>Android:</b> Prüfe die APK auf dieselbe Weise an einem Computer.",
        "compare": "Das Ergebnis muss mit der SHA-256 dieser Datei oben übereinstimmen, alle 64 Zeichen "
                   "(Groß-/Kleinschreibung spielt keine Rolle). Wenn nicht, lösche die Datei und lade sie von dieser "
                   "Seite neu herunter.",
        "updates": "Updates aus dem Programm heraus erledigen das selbst: Sie prüfen vor der Installation unsere "
                   "digitale Signatur und die SHA-256.",
    },
    "es": {
        "title": "Comprobar un archivo descargado",
        "subtitle": "Asegúrate de que lo descargado es exactamente el archivo que publicamos (SHA-256)",
        "lead": "Cada archivo que publicamos tiene una suma SHA-256: una huella de 64 caracteres. Si la huella de tu "
                "archivo coincide con la de abajo, el archivo es exactamente el nuestro: no está dañado ni lo ha "
                "cambiado nadie.",
        "files": "Archivos de la versión {version}",
        "copy_sum": "Copiar SHA-256", "copy": "Copiar", "copied": "Copiado ✓", "github": ".sha256 en GitHub",
        "how": "Cómo comprobar el archivo descargado",
        "exact": "Comprueba justo el archivo que descargaste, aunque el navegador le haya cambiado el nombre (por "
                 "ejemplo «{example}» si lo descargas dos veces). Los comandos de abajo usan exactamente el archivo "
                 "que les indiques, así que no hace falta adivinar el nombre.",
        "windows": "<b>Windows:</b> clic derecho en el archivo descargado → <b>Copiar como ruta de acceso</b>, o "
                   "selecciónalo y pulsa <b>Ctrl+Mayús+C</b> (en Windows 10, mantén Mayús al hacer clic derecho). En "
                   "el menú Inicio abre <b>Terminal</b>, escribe el comando de abajo con un espacio al final (o "
                   "cópialo), pega la ruta con <b>Ctrl+V</b> y pulsa <b>Intro</b>.",
        "mac": "<b>Mac:</b> abre <b>Terminal</b>, escribe el comando de abajo con un espacio al final (o cópialo), "
               "arrastra el archivo descargado desde el Finder a la ventana de Terminal y pulsa <b>Retorno</b>.",
        "linux": "<b>Linux:</b> abre una terminal, escribe el comando de abajo con un espacio al final (o cópialo), "
                 "arrastra el archivo descargado a la ventana de la terminal y pulsa <b>Intro</b>.",
        "android": "<b>Android:</b> comprueba el APK en un ordenador de la misma forma.",
        "compare": "El resultado debe coincidir con la SHA-256 de ese archivo de arriba, los 64 caracteres (no "
                   "importan las mayúsculas). Si no coincide, borra el archivo y descárgalo de nuevo desde esta "
                   "página.",
        "updates": "Las actualizaciones desde el propio programa lo hacen solas: comprueban nuestra firma digital y "
                   "la SHA-256 antes de instalar.",
    },
    "fr": {
        "title": "Vérifier un fichier téléchargé",
        "subtitle": "Vérifiez que votre téléchargement est exactement le fichier que nous avons publié (SHA-256)",
        "lead": "Chaque fichier que nous publions a une somme SHA-256 : une empreinte de 64 caractères. Si l’empreinte "
                "de votre fichier correspond à celle ci-dessous, le fichier est exactement le nôtre : ni endommagé, "
                "ni modifié par quelqu’un.",
        "files": "Fichiers de la version {version}",
        "copy_sum": "Copier le SHA-256", "copy": "Copier", "copied": "Copié ✓", "github": ".sha256 sur GitHub",
        "how": "Comment vérifier le fichier téléchargé",
        "exact": "Vérifiez précisément le fichier téléchargé, même si le navigateur l’a renommé (par exemple "
                 "« {example} » si vous le téléchargez deux fois). Les commandes ci-dessous prennent exactement le "
                 "fichier que vous leur indiquez : inutile de deviner son nom.",
        "windows": "<b>Windows :</b> clic droit sur le fichier téléchargé → <b>Copier en tant que chemin d’accès</b>, "
                   "ou sélectionnez-le et appuyez sur <b>Ctrl+Maj+C</b> (sous Windows 10, maintenez Maj pendant le "
                   "clic droit). Dans le menu Démarrer, ouvrez <b>Terminal</b>, tapez la commande ci-dessous avec un "
                   "espace à la fin (ou copiez-la), collez le chemin avec <b>Ctrl+V</b> et appuyez sur "
                   "<b>Entrée</b>.",
        "mac": "<b>Mac :</b> ouvrez <b>Terminal</b>, tapez la commande ci-dessous avec un espace à la fin (ou "
               "copiez-la), puis faites glisser le fichier téléchargé depuis le Finder dans la fenêtre de Terminal et "
               "appuyez sur <b>Retour</b>.",
        "linux": "<b>Linux :</b> ouvrez un terminal, tapez la commande ci-dessous avec un espace à la fin (ou "
                 "copiez-la), puis faites glisser le fichier téléchargé dans la fenêtre du terminal et appuyez sur "
                 "<b>Entrée</b>.",
        "android": "<b>Android :</b> vérifiez l’APK sur un ordinateur de la même façon.",
        "compare": "Le résultat doit être identique au SHA-256 de ce fichier ci-dessus, les 64 caractères (majuscules "
                   "et minuscules sans importance). Sinon, supprimez le fichier et téléchargez-le à nouveau depuis "
                   "cette page.",
        "updates": "Les mises à jour depuis le programme le font toutes seules : elles vérifient notre signature "
                   "numérique et la SHA-256 avant l’installation.",
    },
}

# Redoslijed i nazivi sistema na karticama (ključevi iz release_files.PLATFORMS)
ROWS = (("win", "Windows"), ("win_portable", "Windows (.zip)"), ("mac", "macOS"), ("linux", "Linux"),
        ("android", "Android"))

# Početak naredbe; putanju tačno izabranog fajla korisnik doda sam (zalijepi ili prevuče), bez džokera.
COMMANDS = (("windows", "Get-FileHash -LiteralPath "), ("mac", "shasum -a 256 "), ("linux", "sha256sum "))


def anchor(key: str) -> str:
    """Id kartice fajla (oznaka ispod dugmeta na početnoj vodi baš na nju)."""
    return "file-" + key.replace("_", "-")


def badge(lang: str, key: str = "") -> str:
    """Oznaka ispod dugmeta za preuzimanje; vodi na karticu tog fajla u vodiču (isti folder jezika kao početna)."""
    label, tip = BADGE[lang]
    href = f"{PAGE}#{anchor(key)}" if key else PAGE
    return (f'<p class="meta verify"><a class="official" href="{href}" title="{html.escape(tip)}">'
            f'{html.escape(label)}</a></p>')


def copy_button(text: str, label: str, copied: str) -> str:
    """Dugme „Kopiraj …" (site.js); „Kopirano ✓" se pokaže tek kad je upis u međuspremnik uspio."""
    return (f'<button type="button" class="copy" data-copy-text="{html.escape(text)}" '
            f'data-copied="{html.escape(copied)}">{html.escape(label)}</button>')


def copy_name(name: str) -> str:
    """Ime koje browser da istom fajlu preuzetom drugi put, npr. „VideoDownload-Setup-1.0.11 (1).exe"."""
    path = PurePosixPath(name)
    return f"{path.stem} (1){path.suffix}"


def _card(key: str, label: str, entry: dict, t: dict) -> str:
    esc = html.escape
    return f"""<section class="file" id="{anchor(key)}">
<h3>{esc(label)}</h3>
<p class="file-name"><a href="{esc(entry['url'])}"><code>{esc(entry['name'])}</code></a></p>
<p class="file-sum"><span>SHA-256</span> <code>{esc(entry['sha256'])}</code></p>
<p class="file-actions">{copy_button(entry['sha256'], t['copy_sum'], t['copied'])} <a href="{esc(entry['url'])}.sha256">{esc(t['github'])}</a></p>
</section>"""


def _command(command: str, t: dict) -> str:
    return (f'<p class="cmd"><code>{html.escape(command)}</code> '
            f'{copy_button(command, t["copy"], t["copied"])}</p>')


def body(lang: str, version: str, files: dict, official: str) -> tuple[str, str, str]:
    """`files` je spisak izdanja (release_files.load()["files"]); `official` je rečenica o zvaničnim izvorima."""
    t = TEXT[lang]
    esc = html.escape
    cards = "\n".join(_card(key, label, files[key], t) for key, label in ROWS if key in files)
    example = copy_name(files["win"]["name"]) if "win" in files else ""
    steps = "\n".join(f"<p>{t[system]}</p>\n{_command(command, t)}" for system, command in COMMANDS)
    body_html = f"""<h1>{esc(t['title'])}</h1>
<p class="lead">{esc(t['lead'])}</p>
<p>{official}</p>
<h2>{esc(t['files'].format(version=version))}</h2>
<div class="files">
{cards}
</div>
<h2>{esc(t['how'])}</h2>
<p>{esc(t['exact'].format(example=example))}</p>
{steps}
<p>{t['android']}</p>
<p>{esc(t['compare'])}</p>
<p>{esc(t['updates'])}</p>"""
    return t["title"], t["subtitle"], body_html
