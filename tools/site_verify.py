"""Vodič „Provjera preuzetog fajla" (SHA-256) na sajtu, 5 jezika (Ahmed 6.12.2026).

Ispod dugmeta za preuzimanje stoji samo oznaka „✓ Zvanični fajl"; ona vodi ovamo. Ovdje su objašnjenje, naredbe
za Windows, Mac i Linux i .sha256 tačne verzije za svaki fajl (build_site.checksum_urls).
"""

import html

PAGE = "verify.html"

# (oznaka ispod dugmeta, opis na prelazu mišem)
BADGE = {
    "en": ("✓ Official file", "Comes from our official release. How to check the file"),
    "bs": ("✓ Zvanični fajl", "Dolazi iz našeg zvaničnog izdanja. Kako provjeriti fajl"),
    "de": ("✓ Offizielle Datei", "Stammt aus unserer offiziellen Veröffentlichung. So prüfst du die Datei"),
    "es": ("✓ Archivo oficial", "Procede de nuestra publicación oficial. Cómo comprobar el archivo"),
    "fr": ("✓ Fichier officiel", "Provient de notre publication officielle. Comment vérifier le fichier"),
}

TEXT = {
    "en": {
        "title": "Check a downloaded file",
        "subtitle": "Make sure your download is exactly the file we published (SHA-256)",
        "lead": "Every file we publish has a SHA-256 checksum: a fingerprint of 64 characters. If the fingerprint of "
                "your file matches the one below, the file is exactly ours: not damaged and not changed by anyone.",
        "files": "Files of version {version}", "platform": "System", "file": "File", "sum": "Checksum",
        "how": "How to check",
        "windows": "Windows: in the Start menu open Terminal (or PowerShell) and run:",
        "mac": "Mac: open Terminal and run:",
        "linux": "Linux: open a terminal and run:",
        "android": "Android: check the APK on a computer with one of the commands above.",
        "compare": "Compare the result with the number in the .sha256 file (letter case does not matter).",
        "updates": "Updates from inside the app do this on their own: they check our digital signature and the "
                   "SHA-256 before installing.",
    },
    "bs": {
        "title": "Provjera preuzetog fajla",
        "subtitle": "Provjeri da je preuzeti fajl baš onaj koji smo objavili (SHA-256)",
        "lead": "Svaki fajl koji objavimo ima SHA-256 kontrolni zbir: otisak od 64 znaka. Ako se otisak tvog fajla "
                "poklapa s onim ispod, fajl je baš naš: nije oštećen i niko ga nije mijenjao.",
        "files": "Fajlovi verzije {version}", "platform": "Sistem", "file": "Fajl", "sum": "Kontrolni zbir",
        "how": "Kako provjeriti",
        "windows": "Windows: u Start meniju otvori Terminal (ili PowerShell) i pokreni:",
        "mac": "Mac: otvori Terminal i pokreni:",
        "linux": "Linux: otvori terminal i pokreni:",
        "android": "Android: APK provjeri na računaru jednom od naredbi iznad.",
        "compare": "Uporedi rezultat s brojem u .sha256 fajlu (velika i mala slova nisu bitna).",
        "updates": "Ažuriranja iz samog programa to rade sama: prije instalacije provjere naš digitalni potpis i "
                   "SHA-256.",
    },
    "de": {
        "title": "Heruntergeladene Datei prüfen",
        "subtitle": "Prüfe, ob dein Download genau die von uns veröffentlichte Datei ist (SHA-256)",
        "lead": "Jede Datei, die wir veröffentlichen, hat eine SHA-256-Prüfsumme: einen Fingerabdruck aus 64 Zeichen. "
                "Stimmt der Fingerabdruck deiner Datei mit dem unten überein, ist die Datei genau unsere: weder "
                "beschädigt noch von jemandem verändert.",
        "files": "Dateien der Version {version}", "platform": "System", "file": "Datei", "sum": "Prüfsumme",
        "how": "So prüfst du",
        "windows": "Windows: Öffne im Startmenü das Terminal (oder PowerShell) und führe aus:",
        "mac": "Mac: Öffne das Terminal und führe aus:",
        "linux": "Linux: Öffne ein Terminal und führe aus:",
        "android": "Android: Prüfe die APK an einem Computer mit einem der Befehle oben.",
        "compare": "Vergleiche das Ergebnis mit der Zahl in der .sha256-Datei (Groß-/Kleinschreibung spielt keine Rolle).",
        "updates": "Updates aus dem Programm heraus erledigen das selbst: Sie prüfen vor der Installation unsere "
                   "digitale Signatur und die SHA-256.",
    },
    "es": {
        "title": "Comprobar un archivo descargado",
        "subtitle": "Asegúrate de que lo descargado es exactamente el archivo que publicamos (SHA-256)",
        "lead": "Cada archivo que publicamos tiene una suma SHA-256: una huella de 64 caracteres. Si la huella de tu "
                "archivo coincide con la de abajo, el archivo es exactamente el nuestro: no está dañado ni lo ha "
                "cambiado nadie.",
        "files": "Archivos de la versión {version}", "platform": "Sistema", "file": "Archivo", "sum": "Suma",
        "how": "Cómo comprobarlo",
        "windows": "Windows: en el menú Inicio abre Terminal (o PowerShell) y ejecuta:",
        "mac": "Mac: abre Terminal y ejecuta:",
        "linux": "Linux: abre una terminal y ejecuta:",
        "android": "Android: comprueba el APK en un ordenador con uno de los comandos de arriba.",
        "compare": "Compara el resultado con el número del archivo .sha256 (no importan las mayúsculas).",
        "updates": "Las actualizaciones desde el propio programa lo hacen solas: comprueban nuestra firma digital y "
                   "la SHA-256 antes de instalar.",
    },
    "fr": {
        "title": "Vérifier un fichier téléchargé",
        "subtitle": "Vérifiez que votre téléchargement est exactement le fichier que nous avons publié (SHA-256)",
        "lead": "Chaque fichier que nous publions a une somme SHA-256 : une empreinte de 64 caractères. Si l’empreinte "
                "de votre fichier correspond à celle ci-dessous, le fichier est exactement le nôtre : ni endommagé, "
                "ni modifié par quelqu’un.",
        "files": "Fichiers de la version {version}", "platform": "Système", "file": "Fichier", "sum": "Somme",
        "how": "Comment vérifier",
        "windows": "Windows : dans le menu Démarrer, ouvrez Terminal (ou PowerShell) et exécutez :",
        "mac": "Mac : ouvrez Terminal et exécutez :",
        "linux": "Linux : ouvrez un terminal et exécutez :",
        "android": "Android : vérifiez l’APK sur un ordinateur avec l’une des commandes ci-dessus.",
        "compare": "Comparez le résultat avec le nombre du fichier .sha256 (majuscules et minuscules sans importance).",
        "updates": "Les mises à jour depuis le programme le font toutes seules : elles vérifient notre signature "
                   "numérique et la SHA-256 avant l’installation.",
    },
}

# Redoslijed i nazivi sistema u tabeli (ključevi iz build_site.checksum_urls)
ROWS = (("win", "Windows"), ("win_portable", "Windows (.zip)"), ("mac", "macOS"), ("linux", "Linux"),
        ("android", "Android"))


def badge(lang: str) -> str:
    """Oznaka ispod dugmeta za preuzimanje; vodi na ovaj vodič (isti folder jezika kao početna)."""
    label, tip = BADGE[lang]
    return (f'<p class="meta verify"><a class="official" href="{PAGE}" title="{html.escape(tip)}">'
            f'{html.escape(label)}</a></p>')


def _code(command: str) -> str:
    return f'<pre class="box"><code>{html.escape(command)}</code></pre>'


def body(lang: str, version: str, checksums: dict, official: str) -> tuple[str, str, str]:
    """`checksums` je build_site.checksum_urls(...); `official` je rečenica o zvaničnim izvorima (site_home)."""
    t = TEXT[lang]
    esc = html.escape
    names = {key: url.rsplit("/", 1)[-1].removesuffix(".sha256") for key, url in checksums.items()}
    rows = "\n".join(
        f'<tr><td>{esc(label)}</td><td><code>{esc(names[key])}</code></td>'
        f'<td><a href="{esc(checksums[key])}">{esc(names[key])}.sha256</a></td></tr>'
        for key, label in ROWS if key in checksums)
    body_html = f"""<h1>{esc(t['title'])}</h1>
<p class="lead">{esc(t['lead'])}</p>
<p>{official}</p>
<h2>{esc(t['files'].format(version=version))}</h2>
<table>
<thead><tr><th>{esc(t['platform'])}</th><th>{esc(t['file'])}</th><th>{esc(t['sum'])}</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<h2>{esc(t['how'])}</h2>
<p>{esc(t['windows'])}</p>
{_code(f'Get-FileHash "$env:USERPROFILE\\Downloads\\{names.get("win", "")}"')}
<p>{esc(t['mac'])}</p>
{_code(f'shasum -a 256 ~/Downloads/{names.get("mac", "")}')}
<p>{esc(t['linux'])}</p>
{_code(f'sha256sum ~/Downloads/{names.get("linux", "")}')}
<p>{esc(t['android'])}</p>
<p>{esc(t['compare'])}</p>
<p>{esc(t['updates'])}</p>"""
    return t["title"], t["subtitle"], body_html
