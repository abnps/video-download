"""„Code signing policy" za sajt (uslov SignPath Foundation za besplatan potpis, Ahmed 26.11.2026).

SignPath traži stranicu s izrazom „Code signing policy" na početnoj i na stranicama za preuzimanje, s rečenicom
„Free code signing provided by SignPath.io, certificate by SignPath Foundation", ulogama u timu i politikom
privatnosti. Stranica i link u podnožju se NE prave dok ACTIVE nije True: prije odobrenja ta rečenica ne bi bila
tačna. Kad SignPath odobri projekt i prvo potpisano izdanje izađe, postavi ACTIVE = True (i provjeri tekst).
"""

import html

ACTIVE = False  # True tek kad SignPath Foundation odobri projekt (vidi 00_plan/signpath_prijava.md)

PAGE = "code-signing.html"
REPO = "https://github.com/abnps/video-download"
TEAM = "https://github.com/orgs/abnps/people"
ATTRIBUTION = ('Free code signing provided by <a href="https://signpath.io">SignPath.io</a>, certificate by '
               '<a href="https://signpath.org">SignPath Foundation</a>.')

# Naslov ostaje „Code signing policy" na svakom jeziku (SignPath traži baš taj izraz); ispod je prevod.
TEXT = {
    "en": {
        "lead": "How the Windows files of Video Download are signed.",
        "what": ("What is signed", "VideoDownload.exe, the browser bridge videodl-host.exe, the installer and the "
                 "portable version. They are built automatically on GitHub from the public source code; every "
                 "release is approved by hand before signing. Bundled tools from other open source projects "
                 "(FFmpeg, Node.js) keep their own authors' files and are not signed by us."),
        "team": ("Team", "Committers and reviewers: the members of the abnps organization on GitHub. "
                 "Approvers: the owners of the abnps organization."),
        "privacy": ("Privacy", "The program sends nothing about you or your downloads to us. It only connects to "
                    "the sites whose links you add, to GitHub to check for updates, to PyPI to update the part that "
                    "reads websites, and to Hugging Face only when you turn on subtitles from speech. Details: "),
        "privacy_link": "Privacy policy",
    },
    "bs": {
        "lead": "Kako su potpisani Windows fajlovi programa Video Download.",
        "what": ("Šta se potpisuje", "VideoDownload.exe, veza s browserom videodl-host.exe, instaler i prenosiva "
                 "verzija. Prave se automatski na GitHubu iz javnog izvornog koda; svako izdanje se prije potpisa "
                 "ručno odobrava. Alati iz drugih projekata otvorenog koda u paketu (FFmpeg, Node.js) ostaju fajlovi "
                 "njihovih autora i ne potpisujemo ih mi."),
        "team": ("Tim", "Autori i recenzenti: članovi organizacije abnps na GitHubu. Odobravaju: vlasnici "
                 "organizacije abnps."),
        "privacy": ("Privatnost", "Program nama ne šalje ništa o tebi ni o tvojim preuzimanjima. Povezuje se samo sa "
                    "sajtovima čije linkove dodaš, s GitHubom zbog provjere ažuriranja, s PyPI-jem zbog ažuriranja "
                    "dijela koji čita sajtove i s Hugging Faceom samo kad uključiš titl iz govora. Detalji: "),
        "privacy_link": "Politika privatnosti",
    },
    "de": {
        "lead": "Wie die Windows-Dateien von Video Download signiert werden.",
        "what": ("Was signiert wird", "VideoDownload.exe, die Browser-Verbindung videodl-host.exe, der Installer und "
                 "die portable Version. Sie werden automatisch auf GitHub aus dem öffentlichen Quellcode gebaut; "
                 "jede Version wird vor dem Signieren von Hand freigegeben. Mitgelieferte Werkzeuge anderer "
                 "Open-Source-Projekte (FFmpeg, Node.js) bleiben Dateien ihrer Autoren und werden nicht von uns signiert."),
        "team": ("Team", "Autoren und Prüfer: die Mitglieder der Organisation abnps auf GitHub. Freigabe: die "
                 "Eigentümer der Organisation abnps."),
        "privacy": ("Datenschutz", "Das Programm sendet uns nichts über dich oder deine Downloads. Es verbindet sich "
                    "nur mit den Seiten, deren Links du hinzufügst, mit GitHub für Updates, mit PyPI für den Teil, der "
                    "Websites liest, und mit Hugging Face nur, wenn du Untertitel aus der Sprache einschaltest. Details: "),
        "privacy_link": "Datenschutzerklärung",
    },
    "es": {
        "lead": "Cómo se firman los archivos de Windows de Video Download.",
        "what": ("Qué se firma", "VideoDownload.exe, el puente con el navegador videodl-host.exe, el instalador y la "
                 "versión portátil. Se compilan automáticamente en GitHub a partir del código fuente público; cada "
                 "versión se aprueba a mano antes de firmarla. Las herramientas de otros proyectos de código abierto "
                 "incluidas (FFmpeg, Node.js) siguen siendo archivos de sus autores y no las firmamos nosotros."),
        "team": ("Equipo", "Autores y revisores: los miembros de la organización abnps en GitHub. Aprobación: los "
                 "propietarios de la organización abnps."),
        "privacy": ("Privacidad", "El programa no nos envía nada sobre ti ni sobre tus descargas. Solo se conecta a los "
                    "sitios cuyos enlaces añades, a GitHub para buscar actualizaciones, a PyPI para actualizar la parte "
                    "que lee los sitios web y a Hugging Face solo si activas los subtítulos a partir del habla. Detalles: "),
        "privacy_link": "Política de privacidad",
    },
    "fr": {
        "lead": "Comment les fichiers Windows de Video Download sont signés.",
        "what": ("Ce qui est signé", "VideoDownload.exe, la passerelle navigateur videodl-host.exe, l’installateur et "
                 "la version portable. Ils sont compilés automatiquement sur GitHub à partir du code source public ; "
                 "chaque version est approuvée à la main avant la signature. Les outils d’autres projets open source "
                 "inclus (FFmpeg, Node.js) restent les fichiers de leurs auteurs et ne sont pas signés par nous."),
        "team": ("Équipe", "Auteurs et relecteurs : les membres de l’organisation abnps sur GitHub. Approbation : les "
                 "propriétaires de l’organisation abnps."),
        "privacy": ("Confidentialité", "Le programme ne nous envoie rien sur toi ni sur tes téléchargements. Il se "
                    "connecte seulement aux sites dont tu ajoutes les liens, à GitHub pour les mises à jour, à PyPI pour "
                    "mettre à jour la partie qui lit les sites web et à Hugging Face seulement si tu actives les "
                    "sous-titres à partir de la parole. Détails : "),
        "privacy_link": "Politique de confidentialité",
    },
}


def enabled() -> bool:
    return ACTIVE


def footer_link(lang: str) -> str:
    return f'<a href="{PAGE}">Code signing policy</a>' if enabled() else ""


def body(lang: str) -> tuple[str, str, str]:
    """(naslov, opis, HTML) za build_site._page."""
    t = TEXT[lang]
    esc = html.escape
    what_title, what = t["what"]
    team_title, team = t["team"]
    privacy_title, privacy = t["privacy"]
    content = f"""<h1>Code signing policy</h1>
<p class="lead">{esc(t["lead"])}</p>
<p><b>{ATTRIBUTION}</b></p>
<h2>{esc(what_title)}</h2>
<p>{esc(what)} <a href="{REPO}">{REPO}</a></p>
<h2>{esc(team_title)}</h2>
<p>{esc(team)} <a href="{TEAM}">{TEAM}</a></p>
<h2>{esc(privacy_title)}</h2>
<p>{esc(privacy)}<a href="privacy.html">{esc(t["privacy_link"])}</a></p>"""
    return "Code signing policy", t["lead"], content
