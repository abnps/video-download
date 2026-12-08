"""Zvanični sajt (site/, engleski glavni, ostali jezici u site/<jezik>/): usklađen s aplikacijom, bez zabranjenih
izraza i pokvarenih linkova."""

import html
import posixpath
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build_site  # noqa: E402
import site_guides  # noqa: E402
import site_home  # noqa: E402
import site_home  # noqa: E402

from videodl import __version__, changelog  # noqa: E402

PAGES = ("index.html", "guides.html", "android-guide.html", "verify.html", *(f"{slug}.html" for slug in site_guides.GUIDES), "changelog.html",
         "terms.html", "privacy.html", "licenses.html", "extension.html", "impressum.html")
# Od 1.0.0 sajt ima i stranicu „Video Download 1.0" (site_release uključuje se sam).
import site_release  # noqa: E402
if site_release.enabled():
    PAGES = (*PAGES, site_release.PAGE)


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = build_site.build()
        # 404 ima apsolutne putanje (/video-download/…) i ne pripada nijednom jeziku; ima svoj test.
        cls.not_found = cls.pages.pop("404.html")

    def test_every_language_has_every_page(self):
        expected = {build_site.TEXTS[lang]["dir"] + page for lang in build_site.LANGUAGES for page in PAGES}
        expected.add("sitemap.xml")
        self.assertEqual(set(self.pages), expected)
        self.assertEqual(build_site.LANGUAGES[0], "en")  # engleski je glavni jezik (korijen sajta)

    def test_site_is_up_to_date(self):
        # Poslije izmjene changeloga, pravnih tekstova ili verzije: python tools/build_site.py
        for name, text in self.pages.items():
            with self.subTest(page=name):
                self.assertEqual((build_site.SITE / name).read_text(encoding="utf-8"), text,
                                 f"site/{name} nije ažuran — pokreni python tools/build_site.py")

    def test_platform_downloads_work_without_javascript_in_every_language(self):
        for lang in build_site.LANGUAGES:
            page = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            for platform, url, label in (
                ("win", build_site.INSTALLER_URL, "win_btn"),
                ("mac", build_site.MAC_DMG_URL, "mac_btn"),
                ("android", build_site.ANDROID_APK_URL, "android_btn"),
                ("linux", build_site.LINUX_APPIMAGE_URL, "linux_btn"),
            ):
                with self.subTest(lang=lang, platform=platform):
                    link = re.search(rf'<a\b[^>]*href="{re.escape(url)}"[^>]*data-platform-download="{platform}"'
                                     rf'[^>]*>(.*?)</a>', page, re.S)
                    self.assertIsNotNone(link)
                    self.assertIn(f'href="{url}"', link.group())
                    self.assertNotRegex(link.group().split(">", 1)[0], r'\bhidden\b')
                    # Uz Store dugme instaler piše „.exe za Windows 10 i 11" (EXE_BUTTON, 3.12.2026).
                    expected = (site_home.EXE_BUTTON[lang] if platform == "win" and site_home.STORE_LIVE
                                else site_home.HOME[lang][label])
                    self.assertIn(expected, link.group(1))
            self.assertIn(html.escape(site_home.HOME[lang]["platform_label"]), page)
            self.assertIn(site_home.HOME[lang]["mac_req"], page)
            self.assertIn(site_home.HOME[lang]["android_req"], page)
            self.assertIn(site_home.HOME[lang]["linux_req"], page)
            for platform in ("mac", "android", "linux"):
                meta = re.search(rf'<span data-platform-requirements="{platform}"[^>]*>(.*?)</span>', page)
                self.assertNotIn(" MB", meta.group(1))  # veličina Windows instalera ne pripada APK-u ni DMG-u

    def test_microsoft_store_is_the_main_windows_button_and_installer_comes_right_after(self):
        # Faza 5 (Ahmed 29.10.2026): Store bez SmartScreen upozorenja prvi; .exe za Windows 10 odmah ispod.
        for lang in build_site.LANGUAGES:
            page = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                windows = re.findall(r'<a class="([^"]+)" href="([^"]+)"[^>]*data-platform-download="win"', page)
                self.assertEqual([(cls, href) for cls, href in windows],
                                 [("btn", site_home.STORE_URL), ("btn ghost", build_site.INSTALLER_URL)])
                panel = page[page.index('id="panel-win"'):page.index('id="panel-mac"')]
                self.assertLess(panel.index(site_home.STORE_URL), panel.index(build_site.INSTALLER_URL))
                self.assertIn(html.escape(site_home.STORE_TEXT[lang]), panel)
                self.assertIn(html.escape(site_home.INSTALLER_TEXT[lang]), panel)
                self.assertNotIn("winget install", page)  # tek kad je paket u katalogu (site_winget.LIVE)

    def test_front_pages_show_current_version_news_and_smartscreen_help(self):
        for lang, label, more_info, run_anyway in (("en", "Version", "More info", "Run anyway"),
                                                   ("bs", "Verzija", "Više informacija", "Ipak pokreni"),
                                                   ("de", "Version", "Weitere Informationen", "Trotzdem ausführen"),
                                                   ("es", "Versión", "Más información", "Ejecutar de todas formas"),
                                                   ("fr", "Version", "Informations complémentaires", "Exécuter quand même")):
            index = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                self.assertIn(f"<html lang=\"{lang}\">", index)
                self.assertIn(f"{label} {build_site.RELEASE_VERSION} ·", index)  # javno izdanje (README, korak 6b)
                for version, _date, items in changelog.entries(lang)[:build_site.NEWS_COUNT]:
                    self.assertIn(f"<h3>{version} <span>", index)
                    self.assertIn(f"<li>{html.escape(items[0])}</li>", index)
                self.assertIn(build_site.INSTALLER_URL, index)
                self.assertIn(more_info, index)
                self.assertIn(run_anyway, index)
                self.assertIn(f"screenshot-light-{lang}.png", index)
                # Mac (beta): stalni link na .dmg, jasna oznaka i uputstvo za prvo pokretanje
                self.assertIn(build_site.MAC_DMG_URL, index)
                self.assertIn(f'<span class="badge">{build_site.MAC_TEXT[lang][0]}</span>', index)
                # Android (beta): stalni link na APK iz posljednjeg izdanja, kartica i koraci za prvu instalaciju
                self.assertIn(build_site.ANDROID_APK_URL, index)
                self.assertIn('id="panel-android"', index)
                self.assertIn("data-android", index)
                for step in build_site.ANDROID_TEXT[lang][3]:
                    self.assertIn(step, index)
                for step in build_site.MAC_TEXT[lang][4]:
                    self.assertIn(step, index)
                # Linux (beta): stalni link na AppImage, kartica i koraci za prvo pokretanje
                self.assertIn(build_site.LINUX_APPIMAGE_URL, index)
                self.assertIn('id="panel-linux"', index)
                for step in build_site.LINUX_TEXT[lang][3]:
                    self.assertIn(step, index)
                # Redizajn: namjena i uslovi ostaju vidljivi, demo nosi nazive iz programa, animacije iz site.js
                self.assertIn('<p class="note">', index)
                self.assertIn('href="terms.html"', index)
                self.assertIn("window.VD_TEXT", index)
                self.assertIn(build_site.site_home.app_labels(lang)["paste"], index)
                self.assertIn("assets/site.js", index)
                # prekidač jezika i hreflang vode na sve jezike
                for other in build_site.LANGUAGES:
                    self.assertIn(f'hreflang="{other}"', index)
                    self.assertIn(f">{other.upper()}</a>", index)

    def test_no_forbidden_words_on_promo_pages(self):
        self.assertEqual(build_site.forbidden_words(self.pages), [])
        self.assertTrue(build_site.forbidden_words({"index.html": "<p>Preuzmi sa YouTube-a</p>"}))
        self.assertTrue(build_site.forbidden_words({"bs/extension.html": "<p>bypass protection</p>"}))
        self.assertTrue(build_site.forbidden_words({"de/index.html": "<p>Schutz umgehen</p>"}))
        self.assertTrue(build_site.forbidden_words({"fr/index.html": "<p>contourner la protection</p>"}))
        self.assertFalse(build_site.forbidden_words({"index.html": "<p>the site reader yt-dlp</p>"}))

    def test_android_apk_is_available_before_installation_steps(self):
        for lang in build_site.LANGUAGES:
            page = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            panel = page.split('id="panel-android"', 1)[1].split('</ol>', 1)[0]
            with self.subTest(language=lang):
                self.assertLess(panel.index(build_site.ANDROID_APK_URL), panel.index('<ol>'))

    def test_extension_page_offers_stores_for_firefox_and_edge_and_manual_steps_only_for_chrome(self):
        # Ahmed 27.10.2026: Firefox i Edge iz prodavnice (jedan klik), ručna instalacija samo za Chrome, u 3 koraka.
        for lang in build_site.LANGUAGES:
            page = self.pages[build_site.TEXTS[lang]["dir"] + "extension.html"]
            with self.subTest(language=lang):
                self.assertIn(f'<a class="btn" href="{build_site.FIREFOX_AMO}"', page)
                self.assertIn(f'<a class="btn" href="{build_site.EDGE_ADDON}"', page)
                self.assertIn("chrome://extensions", page)
                self.assertNotIn("edge://extensions", page)
                chrome = page.split("<h2 style=\"margin-top:0\">Chrome", 1)[1].split("</ol>", 1)[0]
                self.assertEqual(chrome.count("<li>"), 3)

    def test_visitor_paths_from_the_review(self):
        """Prijedlog iz pregleda 3.12.2026: Mac u vodičima, dodatak u dva koraka, Android na vrhu, vodiči u funkcijama."""
        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            with self.subTest(language=lang):
                guide = self.pages[prefix + "video-to-mp3.html"]
                self.assertIn('href="index.html#panel-mac">Mac</a>', guide)
                self.assertNotIn('href="index.html#install">Mac</a>', guide)
                extension = self.pages[prefix + "extension.html"]
                for url in (build_site.FIREFOX_AMO, build_site.EDGE_ADDON):
                    box = extension.split(f'href="{url}"', 1)[0].rsplit('<div class="box">', 1)[1]
                    self.assertIn('href="index.html"', box)  # korak 1 (program) dolazi prije dugmeta dodatka
                    self.assertIn(build_site.STORE_STEPS[lang][0], box)
                home = self.pages[prefix + "index.html"]
                self.assertIn('data-shot="android" hidden><figure class="device device-android"', home)
                self.assertEqual(home.count('class="steps" data-how='), 2)
                self.assertIn('href="video-to-mp3.html"', home)
                self.assertIn('href="playlist.html"', home)

    def test_hero_shows_a_real_shot_for_each_platform(self):
        """Ahmed 6.12.2026: na vrhu pravi snimak programa za izabranu platformu, istim redom kao dugmad. Mac je snimak
        s macOS-a u Mac okviru (semafor lijevo), nikad Windows snimak; odmah se učitava samo prvi; demo je niže."""
        names = site_home.site_platforms.NAMES
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                hero = home.split('<div class="hero-shots"', 1)[1].split('<div class="hero-more"', 1)[0]
                self.assertEqual(re.findall(r'data-shot="(\w+)"', hero), ["win", "mac", "android", "linux"])
                buttons = home.split('class="platform-choice"', 1)[1].split("</div>", 1)[0]
                self.assertEqual(re.findall(r'data-platform="(\w+)"', buttons), ["win", "mac", "android", "linux"])
                shots = dict(part.split('"', 1) for part in hero.split('<div class="shot" data-shot="')[1:])
                chrome = {"win": ("device-windows", 'class="caption-btns"'), "mac": ("device-macos", 'class="lights"'),
                          "android": ("device-android", 'class="phone-bar"'), "linux": ("device-linux", 'class="gnome-x"')}
                for key, system in site_home.HERO_SHOTS:
                    shot = shots[key]
                    first = key == "win"
                    self.assertEqual(shot.startswith(" hidden>"), not first)
                    self.assertEqual(shot.count('loading="eager"'), 1 if first else 0)
                    for part in chrome[key]:
                        self.assertIn(part, shot)
                    images = re.findall(r'assets/(platform-[a-z]+-(?:light|dark)-[a-z]+\.webp)', shot)
                    self.assertEqual(images, [f"platform-{system}-dark-{lang}.webp", f"platform-{system}-light-{lang}.webp"])
                    for image in images:
                        self.assertTrue((build_site.SITE / "assets" / image).is_file(), image)
                    self.assertIn(f'alt="{html.escape(site_home.site_platforms.TEXT[lang]["alt"].format(name=names[system]))}"', shot)
                self.assertNotIn("shot-note", hero)  # Ahmed 6.12.2026: bez oznake „Snimak programa · … · datum"
                # Umjesto nje strelice lijevo i desno od slike i tačkice ispod, istim redom kao dugmad; bez skripte skrivene.
                dots = hero.split('class="shot-dots"', 1)[1]
                self.assertEqual(re.findall(r'data-platform="(\w+)"', dots), ["win", "mac", "android", "linux"])
                self.assertIn("data-shot-nav hidden>", hero.split('class="shot-dots"', 1)[1].split(">", 1)[0] + ">")
                previous, following, _ = (html.escape(text) for text in site_home.SHOT_NAV[lang])
                stage = hero.split('<div class="shot-stage">', 1)[1]
                self.assertTrue(stage.startswith(f'<button type="button" class="shot-arrow" data-shot-step="-1" '
                                                 f'data-shot-nav aria-label="{previous}" hidden>'))
                self.assertIn(f'data-shot-step="1" data-shot-nav aria-label="{following}" hidden>', stage)
                self.assertEqual(hero.count('class="shot-arrow"'), 2)
                self.assertNotIn("platform-windows", shots["mac"])
                self.assertNotIn('class="app"', hero)
                demo = home.split('<section id="how">', 1)[1].split("</section>", 1)[0]
                self.assertIn('<div class="stage" data-how="desktop" data-reveal>', demo)
                self.assertIn('class="paste"', demo)

    def test_live_progress_bars_sit_on_the_bars_in_the_shots(self):
        """Ahmed 6.12.2026: traka napretka na snimku se kreće kao u programu. Sajt je crta preko snimka na izmjerenom
        mjestu (site_platforms.BARS); ako novi snimak pomjeri traku, test to javi prije objave."""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("nema Pillow")
        platforms = site_home.site_platforms
        tracks = {("desktop", "light"): (0xE6, 0xEB, 0xF5), ("desktop", "dark"): (0x23, 0x2B, 0x3A),
                  ("android", "light"): (0xE3, 0xEC, 0xF8), ("android", "dark"): (0x33, 0x40, 0x4F)}

        def near(a, b, tolerance):
            return max(abs(x - y) for x, y in zip(a, b)) <= tolerance

        for system, bars in platforms.BARS.items():
            for theme in ("light", "dark"):
                track = tracks[("android" if system == "android" else "desktop", theme)]
                for lang in build_site.LANGUAGES:
                    path = build_site.SITE / "assets" / f"platform-{system}-{theme}-{lang}.webp"
                    image = Image.open(path).convert("RGB")
                    self.assertEqual(image.size, platforms.SHOT_PX[system], path.name)
                    px = image.load()
                    for _kind, left, top, right, bottom, fill in bars:
                        mid, centre = (top + bottom) // 2, (left + right) // 2
                        with self.subTest(image=path.name, bar=top):
                            self.assertTrue(near(px[fill + 3, mid], track, 12))   # podloga odmah iza popunjenog dijela
                            self.assertTrue(near(px[right - 3, mid], track, 12))  # i do kraja trake
                            self.assertFalse(near(px[fill - 3, mid], track, 30))  # popunjeni dio
                            self.assertFalse(near(px[left + 2, mid], track, 30))
                            self.assertFalse(near(px[left - 3, mid], px[left + 2, mid], 30))  # traka počinje tu
                            self.assertFalse(near(px[right + 4, mid], track, 6))  # i tu završava
                            self.assertFalse(near(px[centre, top - 4], track, 6))  # iznad i ispod je kartica
                            self.assertFalse(near(px[centre, bottom + 4], track, 6))
        for lang in build_site.LANGUAGES:
            hero = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"].split('<div class="hero-shots"', 1)[1]
            hero = hero.split('<div class="hero-more"', 1)[0]
            for key, system in site_home.HERO_SHOTS:
                shot = hero.split(f'data-shot="{key}"', 1)[1].split("</figure>", 1)[0]
                self.assertEqual(shot.count('class="live-bar '), len(platforms.BARS[system]), (lang, system))
        css = (build_site.SITE / "assets" / "site.css").read_text(encoding="utf-8")
        self.assertIn("@media (prefers-reduced-motion: reduce) { .live-bar { display: none; } }", css)
        # Dok snimak ne stigne (site.js ponovo pokušava), prozor je prazan: bez traka i bez znaka slomljene slike.
        self.assertIn(".screen.waiting img, .screen.waiting .live-bar { opacity: 0; }", css)
        # Traka se puni do kraja („od 0 do 100%") pa zazeleni; kašnjenje iz Pythona računa s istim dijelom kruga.
        self.assertIn(f"{round(platforms.GROW * 100)}%, to {{ width: 100%; }}", css)
        self.assertIn("background-color: #43a047", css)
        for system, bars in platforms.BARS.items():
            self.assertEqual(len(platforms.CYCLE_S[system]), len(bars), system)

    def test_checksums_live_in_the_guide_and_buttons_show_only_a_check_mark(self):
        """Ahmed 6.12.2026: SHA-256 u vodič verify.html; ispod dugmadi samo „✓ Zvanični fajl" koji vodi na karticu
        tog fajla. ABNP 6.12.2026: kartica ima isti naziv i link kao dugme, cijeli SHA-256 i „Kopiraj SHA-256"."""
        import site_verify

        files = build_site.RELEASE_FILES
        self.assertIn(site_verify.PAGE, build_site.sitemap_xml())
        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            t = site_verify.TEXT[lang]
            with self.subTest(language=lang):
                home = self.pages[prefix + "index.html"]
                self.assertNotIn(".sha256", home)  # nijedan link na kontrolni zbir na početnoj
                self.assertEqual(home.count('class="official"'), 4)  # Windows, Mac, Android, Linux
                for key in ("win", "mac", "android", "linux"):
                    self.assertEqual(home.count(site_verify.badge(lang, key)), 1)
                guide = self.pages[prefix + site_verify.PAGE]
                for key, entry in files.items():
                    card = guide.split(f'id="{site_verify.anchor(key)}"', 1)[1].split("</section>", 1)[0]
                    self.assertIn(f'href="{entry["url"]}"><code>{entry["name"]}</code>', card)
                    self.assertIn(f'<code>{entry["sha256"]}</code>', card)
                    self.assertIn(site_verify.copy_button(entry["sha256"], t["copy_sum"], t["copied"]), card)
                    self.assertIn(f'href="{entry["url"]}.sha256"', card)
                for _system, command in site_verify.COMMANDS:
                    self.assertIn(site_verify.copy_button(command, t["copy"], t["copied"]), guide)
                    self.assertNotIn("*", command)  # bez džokera: korisnik pokaže tačno svoj fajl
                # Uputa spominje i kopiju koju browser preimenuje („… (1).exe").
                self.assertIn(html.escape(site_verify.copy_name(files["win"]["name"])), guide)
                self.assertIn("(1).exe", site_verify.copy_name(files["win"]["name"]))

    def test_legal_pages_carry_the_same_text_as_the_app(self):
        self.assertIn("vlastitih videa", self.pages["bs/terms.html"])
        self.assertIn("TERMS OF USE".title().split()[0], self.pages["terms.html"])
        self.assertEqual(set(build_site.LANGUAGES), {"en", "bs", "de", "es", "fr"})  # isti jezici kao u programu
        for prefix in (build_site.TEXTS[lang]["dir"] for lang in build_site.LANGUAGES):
            self.assertIn("GitHub Pages", self.pages[prefix + "privacy.html"])
            self.assertIn("GPL-3.0", self.pages[prefix + "licenses.html"])

    def test_contact_email_on_every_page_and_no_personal_email(self):
        for name, text in self.pages.items():
            if not name.endswith(".html"):
                continue
            with self.subTest(page=name):
                self.assertIn(f'href="mailto:{build_site.CONTACT_EMAIL}"', text)
                # Jedina e-adresa na sajtu je javni kontakt projekta; lični e-mail nikad (ime je samo u Impressumu).
                emails = set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text))
                self.assertLessEqual(emails, {build_site.CONTACT_EMAIL})
        for lang in build_site.LANGUAGES:
            self.assertIn(build_site.CONTACT_EMAIL, self.pages[build_site.TEXTS[lang]["dir"] + "privacy.html"])

    def test_style_and_script_carry_their_current_version(self):
        # Novi HTML nikad sa starim CSS-om iz keša (tako je strelica „Na vrh" bila preko cijelog ekrana).
        for name, text in self.pages.items():
            for asset in ("site.css", "site.js"):
                if f"assets/{asset}" in text:
                    with self.subTest(page=name, asset=asset):
                        self.assertIn(f"assets/{site_home.asset(asset)}\"", text)
                        self.assertNotIn(f"assets/{asset}\"", text)

    def test_back_to_top_button_on_every_page(self):
        # „Na vrh" radi i bez JavaScripta (#top), s opisom za čitač ekrana na jeziku stranice.
        for name, text in self.pages.items():
            if "<footer>" not in text:
                continue
            lang = next((l for l in build_site.LANGUAGES if build_site.TEXTS[l]["dir"] and name.startswith(build_site.TEXTS[l]["dir"])), "en")
            with self.subTest(page=name):
                self.assertEqual(text.count('class="to-top"'), 1)
                self.assertIn(f'href="#top" aria-label="{build_site.TO_TOP[lang]}"', text)

    def test_no_third_party_code_and_motion_can_be_turned_off(self):
        # Privatnost: bez tuđih skripti, fontova i stilova; pristupačnost: animacije se gase na zahtjev sistema.
        css = (build_site.SITE / "assets" / "site.css").read_text(encoding="utf-8")
        js = (build_site.SITE / "assets" / "site.js").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("prefers-reduced-motion", js)
        self.assertNotRegex(css + js, r"https?://|@import|fetch\(|XMLHttpRequest|localStorage|document\.cookie")
        for name, text in self.pages.items():
            with self.subTest(page=name):
                self.assertNotRegex(text, r'<script[^>]+src="https?:|<link[^>]+href="https?:[^"]*"[^>]*stylesheet'
                                          r'|<link[^>]+stylesheet[^>]+href="https?:')

    def test_guides_use_the_apps_own_labels_and_are_linked(self):
        # Vodiči (SEO): nazivi menija i dugmadi iz programa, bez nepopunjenih mjesta, povezani s početne i iz podnožja.
        from videodl import i18n

        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            hub = self.pages[prefix + "guides.html"]
            previous = i18n.get_language()
            i18n.set_language(lang)
            try:
                downloads, section = i18n.tr("menu.downloads").replace("&", ""), i18n.tr("row.section").rstrip("…")
            finally:
                i18n.set_language(previous)
            for slug in site_guides.GUIDES:
                page = self.pages[f"{prefix}{slug}.html"]
                with self.subTest(lang=lang, guide=slug):
                    self.assertIn(f'href="{slug}.html"', hub)
                    self.assertIn(f"<h1>{html.escape(site_guides.TEXT[lang][slug][0])}</h1>", page)
                    self.assertNotRegex(re.sub(r"<script.*?</script>", "", page, flags=re.S), r"\{\w+\}")
                    self.assertIn(build_site.INSTALLER_URL, page)
            self.assertIn(f"<b>{html.escape(section)}</b>", self.pages[f"{prefix}video-clip.html"])
            self.assertIn(f"<b>{html.escape(downloads)}</b>", self.pages[f"{prefix}subtitles.html"])
            self.assertIn(build_site.ISSUE_URL, self.pages[f"{prefix}not-downloading.html"])
            self.assertIn('href="guides.html"', self.pages[prefix + "index.html"])
            self.assertIn('href="guides.html"', self.pages[prefix + "privacy.html"])  # podnožje svih stranica

    def test_changelog_page_lists_every_version_and_home_links_to_it(self):
        # Vlastita stranica sa svim verzijama (Google je može naći), a početna nosi obećanje o privatnosti.
        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            page, index = self.pages[prefix + "changelog.html"], self.pages[prefix + "index.html"]
            with self.subTest(lang=lang):
                for version, _date, items in changelog.entries(lang):
                    self.assertIn(f'<h2 id="v{version.replace(".", "-")}">{version} <small>', page)
                    for item in items:
                        self.assertIn(f"<li>{html.escape(item)}</li>", page)
                self.assertIn('href="changelog.html"', index)
                self.assertIn('<ul class="promise">', index)
                for item in site_home.HOME[lang]["promise"]:
                    self.assertIn(f"<li>{item}</li>", index)

    def test_demo_is_accessible_pausable_and_phones_get_a_menu(self):
        # Pregled 26.9.2026: demo nije „slika", ima oznaku i pauzu; čitač ekrana ne sluša procente;
        # na telefonu meni ☰ (na početnoj i na podstranicama).
        for name, text in self.pages.items():
            if not name.endswith(".html") or name.startswith("google"):
                continue
            with self.subTest(page=name):
                self.assertIn('class="menu-btn"', text)
                self.assertIn('aria-controls="mobile-nav"', text)
                self.assertIn('id="mobile-nav"', text)
        for lang in build_site.LANGUAGES:
            index = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                self.assertNotIn('role="img"', index)
                self.assertIn('class="anim-toggle"', index)
                self.assertIn('aria-pressed="false"', index)
                self.assertIn('class="rows" aria-hidden="true"', index)
                self.assertIn('role="status"', index)
                self.assertNotIn('class="stage-label"', index)  # Ahmed: bez oznake i dugmeta iznad demoa
        css = (build_site.SITE / "assets" / "site.css").read_text(encoding="utf-8")
        self.assertIn(".paused", css)

    def test_menu_anchors_point_to_existing_sections(self):
        for name, text in self.pages.items():
            index = self.pages[posixpath.join(posixpath.dirname(name), "index.html").lstrip("/")]
            ids = set(re.findall(r'id="([a-z-]+)"', index))
            for anchor in re.findall(r'href="(?:index\.html)?#([a-z-]+)"', text):
                with self.subTest(page=name, anchor=anchor):
                    self.assertIn(anchor, ids)

    def test_search_engines_get_sitemap_canonical_urls_and_app_description(self):
        import json

        sitemap = self.pages["sitemap.xml"]
        self.assertEqual(sitemap.count("<url>"), len(build_site.LANGUAGES) * len(PAGES))
        self.assertIn('hreflang="x-default"', sitemap)
        for name, text in self.pages.items():
            if not name.endswith(".html"):
                continue
            with self.subTest(page=name):
                canonical = re.search(r'<link rel="canonical" href="([^"]+)">', text).group(1)
                self.assertTrue(canonical.startswith(build_site.PUBLIC_URL))
                self.assertIn(f"<loc>{canonical}</loc>", sitemap)  # svaka stranica je u mapi sajta
                self.assertIn('property="og:image"', text)
                for href in re.findall(r'hreflang="[^"]+" href="([^"]+)"', text):
                    self.assertTrue(href.startswith("https://"))  # Google traži pune adrese
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', home, re.S).group(1))
            self.assertEqual(data["@type"], "SoftwareApplication")
            self.assertEqual(data["softwareVersion"], build_site.RELEASE_VERSION)
            self.assertEqual(data["offers"]["price"], "0")

    def test_share_button_uses_plain_links_only(self):
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                self.assertIn('class="share"', home)
                self.assertIn("https://wa.me/?text=", home)
                self.assertIn("data-copy", home)
                self.assertIn('<dialog class="share-sheet"', home)  # prozor kao u aplikacijama, ne padajući meni
                self.assertEqual(home.count('class="sheet-app"'), 6)  # WhatsApp, Viber, Telegram, Facebook, X, E-mail
                self.assertNotIn("<iframe", home)  # nikakvi „widgeti" društvenih mreža

    def test_install_instructions_remain_visible_without_javascript(self):
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(lang=lang):
                for platform in ("win", "mac", "android"):
                    self.assertRegex(home, rf'<div class="panel" id="panel-{platform}"[^>]*>')
                    self.assertIn(f'href="#panel-{platform}"', home)
                self.assertNotIn('<svgviewBox=', home)
        js = (build_site.SITE / "assets" / "site.js").read_text(encoding="utf-8")
        self.assertIn('if (!canObserve) showAll()', js)
        self.assertNotIn('showAll(); return;', js)

    def test_not_found_page_links_every_language_with_absolute_paths(self):
        page = self.not_found
        self.assertEqual((build_site.SITE / "404.html").read_text(encoding="utf-8"), page)
        self.assertIn('name="robots" content="noindex"', page)
        for target in re.findall(r'(?:href|src)="([^"]+)"', page):
            with self.subTest(target=target):
                self.assertTrue(target.startswith("/video-download/"), target)
                path = target.removeprefix("/video-download/").split("?")[0] or "index.html"
                self.assertTrue((build_site.SITE / (path + "index.html" if path.endswith("/") else path)).is_file())
        for lang in build_site.LANGUAGES:
            self.assertIn(f'<div lang="{lang}"', page)

    def test_local_links_and_images_exist(self):
        for name, text in self.pages.items():
            folder = posixpath.dirname(name)
            # „?v=…" je samo oznaka verzije za keš browsera; fajl je isti.
            for target in re.findall(r'(?:href|src|srcset)="([^"#:?]+)(?:\?[^"#]*)?(?:#[^"]*)?"', text):
                path = posixpath.normpath(posixpath.join(folder, target))
                with self.subTest(page=name, target=target):
                    self.assertTrue((build_site.SITE / path).is_file(), path)

    def test_text_conversion(self):
        title, body = build_site.text_to_html("﻿NASLOV\n\nUvod.\n\n1. Prvo\n- a\n  nastavak\n- b\n\nVidi https://x.test/a.")
        self.assertEqual(title, "NASLOV")
        self.assertIn("<h2>1. Prvo</h2>", body)
        self.assertIn("<li>a nastavak</li>", body)
        self.assertIn('<a href="https://x.test/a">https://x.test/a</a>.', body)


class ReleasePageTest(unittest.TestCase):
    """Stranica „Video Download 1.0": skrivena do verzije 1.0.0, a tada na svih 5 jezika, u sitemapu i povezana."""

    def test_hidden_before_1_0(self):
        import site_release

        self.assertFalse(site_release.enabled("0.9.8"))
        self.assertTrue(site_release.enabled("1.0.0"))
        if not site_release.enabled():
            self.assertFalse(any(name.endswith(site_release.PAGE) for name in build_site.build()))

    def test_page_in_every_language_when_1_0_is_out(self):
        from unittest import mock

        import site_release

        with mock.patch.object(site_release, "VERSION", "1.0.0"):
            pages = build_site.build()
            sitemap = build_site.sitemap_xml()
        self.assertEqual(build_site.forbidden_words(pages), [])
        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            with self.subTest(lang=lang):
                page = pages[prefix + site_release.PAGE]
                self.assertIn(html.escape(site_release.TEXT[lang]["lead"]), page)
                self.assertIn(build_site.INSTALLER_URL, page)
                self.assertIn(f'href="{site_release.PAGE}"', pages[prefix + "changelog.html"])
                self.assertIn(build_site.page_url(lang, site_release.PAGE), sitemap)
                self.assertEqual(len(site_release.TEXT[lang]["sections"]), len(site_release.TEXT["en"]["sections"]))


class WingetGuideTest(unittest.TestCase):
    """Vodič za winget: skriven dok Microsoft ne prihvati paket, a tada na 5 jezika, u vodičima i u sitemapu."""

    def test_hidden_until_package_is_accepted(self):
        import site_winget

        if not site_winget.LIVE:
            self.assertFalse(any(name.endswith(site_winget.PAGE) for name in build_site.build()))

    def test_guide_in_every_language_when_live(self):
        from unittest import mock

        import site_winget

        with mock.patch.object(site_winget, "LIVE", True):
            pages = build_site.build()
            sitemap = build_site.sitemap_xml()
        self.assertEqual(build_site.forbidden_words(pages), [])
        for lang in build_site.LANGUAGES:
            prefix = build_site.TEXTS[lang]["dir"]
            with self.subTest(lang=lang):
                page = pages[prefix + site_winget.PAGE]
                for command in site_winget.COMMANDS.values():
                    self.assertIn(f"<code>{command}</code>", page)
                self.assertIn(build_site.INSTALLER_URL, page)
                self.assertIn(f'href="{site_winget.PAGE}"', pages[prefix + "guides.html"])
                self.assertIn(build_site.page_url(lang, site_winget.PAGE), sitemap)


class StoreVersionTest(unittest.TestCase):
    """Uz dugme svake prodavnice stoji verzija dodatka iz te prodavnice (Codexov pregled 6.12.2026)."""

    def test_extension_page_shows_the_version_of_each_store(self):
        import json

        import store_versions

        versions = store_versions.load()
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))["version"]
        as_tuple = lambda v: tuple(int(part) for part in v.split("."))  # noqa: E731
        for store, version in versions.items():
            self.assertRegex(version, store_versions.VERSION)
            self.assertLessEqual(as_tuple(version), as_tuple(manifest), store)  # prodavnica ne može biti ispred koda
        for lang in build_site.LANGUAGES:
            page = ROOT / "site" / ("" if lang == "en" else lang) / "extension.html"
            shown = re.findall(r"<p class=\"meta\" data-store-version>([^<]+)</p>", page.read_text(encoding="utf-8"))
            expected = [html.escape(build_site.STORE_VERSION[lang].format(version=versions[s])) for s in ("firefox", "edge")]
            self.assertEqual(shown, expected, lang)

    def test_versions_are_read_from_the_store_pages(self):
        import io
        import json

        import store_versions

        answers = {"addons.mozilla.org": {"current_version": {"version": "1.0.4"}},
                   "microsoftedge.microsoft.com": {"version": "1.0.5"}}

        def opener(request, timeout):
            host = request.full_url.split("/")[2]
            return io.BytesIO(json.dumps(answers[host]).encode())

        self.assertEqual(store_versions.fetch(opener=opener), {"firefox": "1.0.4", "edge": "1.0.5"})
        answers["microsoftedge.microsoft.com"] = {"version": "<script>"}
        with self.assertRaises(ValueError):
            store_versions.fetch(opener=opener)


class ReleaseFilesTest(unittest.TestCase):
    """ABNP 6.12.2026: dugmad, vodič i provjera javnog sajta čitaju jedan spisak izdanja (tačan fajl, ne /latest/)."""

    @classmethod
    def setUpClass(cls):
        import release_files

        cls.rf = release_files
        cls.data = release_files.load()
        cls.pages = build_site.build()

    def release(self, **changes):
        """Odgovor GitHub API-ja za izdanje iz spiska (+ stalne kopije bez broja, koje spisak ne smije uzeti)."""
        assets = [{"name": entry["name"], "digest": f"sha256:{entry['sha256']}", "size": entry["size"]}
                  for entry in self.data["files"].values()]
        assets += [{"name": "VideoDownload-Setup.exe", "digest": "sha256:" + "0" * 64},
                   {"name": "VideoDownload-android.apk", "digest": "sha256:" + "1" * 64}]
        return {"tag_name": self.data["tag"], "draft": False, "prerelease": False, "assets": assets, **changes}

    def opener(self, responses):
        import io
        import json

        def open_url(request, timeout=None):
            url = request.full_url
            if url not in responses:
                raise OSError(f"404 {url}")
            body = responses[url]
            return io.BytesIO(json.dumps(body).encode() if isinstance(body, dict) else body.encode())
        return open_url

    def github(self, release=None, sums=None):
        responses = {f"{self.rf.API}/releases/tags/{self.data['tag']}": release or self.release()}
        for entry in self.data["files"].values():
            responses[entry["url"] + ".sha256"] = (sums or {}).get(entry["platform"], f"{entry['sha256']}  {entry['name']}\n")
        return self.opener(responses)

    def test_list_is_complete_and_never_ahead_of_the_app(self):
        # Poslije podizanja verzije spisak ostaje na prethodnom javnom izdanju dok novo ne bude javno (README 6b).
        as_tuple = lambda v: tuple(int(part) for part in v.split("."))  # noqa: E731
        self.assertLessEqual(as_tuple(self.data["version"]), as_tuple(__version__))
        self.assertEqual(list(self.data["files"]), [key for key, _ in self.rf.PLATFORMS])
        for key, entry in self.data["files"].items():
            with self.subTest(platform=key):
                self.assertEqual(entry["url"], self.rf.download_url(self.data["tag"], entry["name"]))
                self.assertNotIn("/latest/", entry["url"])

    def test_version_and_size_next_to_the_buttons_come_from_the_list(self):
        megabytes = round(self.data["files"]["win"]["size"] / 1024 / 1024)
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            with self.subTest(language=lang):
                self.assertIn(f"<!-- version -->{build_site.TEXTS[lang]['version']} {self.data['version']} · "
                              f"{megabytes} MB<!-- /version -->", home)
                self.assertIn(f'"softwareVersion": "{self.data["version"]}"', home)

    def test_every_download_link_on_the_site_is_a_file_from_the_list(self):
        allowed = {entry["url"] for entry in self.data["files"].values()}
        allowed |= {url + ".sha256" for url in allowed}
        for name, text in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn("/releases/latest/download/", text)
                for url in re.findall(r'href="(https://github\.com/abnps/video-download/releases/download/[^"]+)"', text):
                    self.assertIn(url, allowed)
        for lang in build_site.LANGUAGES:
            home = self.pages[build_site.TEXTS[lang]["dir"] + "index.html"]
            for entry in self.data["files"].values():
                self.assertIn(f'href="{entry["url"]}"', home)
            self.assertIn(f"chmod +x {self.data['files']['linux']['name']}", home)
            self.assertIn(self.data["files"]["win"]["name"] + "<br>", home)  # ime u SmartScreen prozoru

    def test_list_is_made_from_the_public_release_digest(self):
        made = self.rf.from_release(self.release())
        self.assertEqual(made, {"tag": self.data["tag"], "files": list(self.data["files"].values())})
        # Samo Android (publish_android.py --android-update): novi APK u istom izdanju, stari ostaje → uzme se novi.
        android = self.data["files"]["android"]
        newer = android["name"].replace(self.data["version"], "9.9.9")
        update = self.release()
        update["assets"].append({"name": newer, "digest": "sha256:" + "a" * 64, "size": 1})
        picked = {entry["platform"]: entry for entry in self.rf.from_release(update)["files"]}["android"]
        self.assertEqual((picked["name"], picked["sha256"]), (newer, "a" * 64))
        for broken in (self.release(draft=True), self.release(prerelease=True),
                       self.release(assets=[asset for asset in self.release()["assets"] if not asset["name"].endswith(".dmg")]),
                       self.release(assets=[{**asset, "digest": None} for asset in self.release()["assets"]])):
            with self.assertRaises(ValueError):
                self.rf.from_release(broken)
        wrong = {"tag": self.data["tag"], "files": [{**entry, "url": entry["url"].replace("/download/", "/latest/download/")}
                                                     for entry in self.data["files"].values()]}
        self.assertTrue(self.rf.validate(wrong))

    def test_check_compares_the_list_with_github(self):
        self.assertEqual(self.rf.check(self.data, opener=self.github()), [])
        other = self.release()
        other["assets"][0] = {**other["assets"][0], "digest": "sha256:" + "f" * 64}
        self.assertTrue(self.rf.check(self.data, opener=self.github(release=other)))
        self.assertTrue(self.rf.check(self.data, opener=self.github(sums={"mac": "f" * 64 + "  x.dmg"})))
        self.assertTrue(self.rf.check(self.data, opener=self.github(release=self.release(draft=True))))
        self.assertTrue(self.rf.check(self.data, opener=self.opener({})))  # GitHub nedostupan: nije „usklađeno"

    def test_live_check_reads_the_public_pages_and_retries(self):
        import check_live_site

        base = "https://primjer.test/"
        site = {base + name: self.pages[name] for name in check_live_site.pages()}
        stale = {url: text.replace(self.data["files"]["mac"]["url"], "https://github.com/abnps/video-download/"
                                   "releases/latest/download/VideoDownload-macOS-arm64.dmg") for url, text in site.items()}

        def opener(pages_by_round):
            calls = {"round": 0}

            def open_url(request, timeout=None):
                import io
                url = request.full_url.split("?provjera=", 1)[0]
                self.assertIn("?provjera=", request.full_url)  # svaki put nova adresa: odgovor ne dolazi iz keša
                current = pages_by_round[min(calls["round"], len(pages_by_round) - 1)]
                return io.BytesIO(current[url].encode())
            return open_url, calls

        files = self.data["files"]
        open_url, _ = opener([site])
        self.assertEqual(check_live_site.check(base, files, opener=open_url, attempts=1), [])
        open_url, _ = opener([stale])
        problems = check_live_site.check(base, files, opener=open_url, attempts=2, sleep=lambda _: None)
        self.assertTrue(any("/latest/" in problem for problem in problems))
        self.assertTrue(any("nema dugmeta za mac" in problem for problem in problems))
        # Pages kasni: prvi pokušaj vidi staru stranicu, drugi novu → usklađeno.
        rounds = [stale, site]
        open_url, calls = opener(rounds)
        waits = []

        def sleep(seconds):
            waits.append(seconds)
            calls["round"] += 1
        self.assertEqual(check_live_site.check(base, files, opener=open_url, attempts=3, delay=5, sleep=sleep), [])
        self.assertEqual(waits, [5])
        guide = self.pages["verify.html"].replace(files["linux"]["sha256"], "0" * 64)
        self.assertTrue(check_live_site.problems_in("verify.html", guide, files))


if __name__ == "__main__":
    unittest.main()
