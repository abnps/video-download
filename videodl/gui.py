"""Glavni prozor: traka (Zalijepi / format / Preuzmi), red preuzimanja sa sličicama, meni."""

import collections
import contextlib
import dataclasses
import datetime
import functools
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QEvent, QLocale, QObject, QPoint, QRect, QSettings, QSize, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import (
    QAction, QActionGroup, QColor, QDesktopServices, QFont, QIcon, QImage, QKeySequence, QPainter, QPalette, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox,
    QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QSystemTrayIcon, QToolButton, QVBoxLayout, QWidget,
)

from . import __version__
from .bridge import BridgeServer
from .browser import COOKIE_BROWSER_NAMES, COOKIE_BROWSERS, BrowserRequest
from .download import PROCESSING, DownloadResult, Progress, RateBudget, download, remove_partials
from .i18n import LANGUAGES, MESSAGE_BURN_FAILED, MESSAGE_EXISTS, decimal, MESSAGE_NOT_MEDIA, MESSAGE_PAUSE, MESSAGE_RETRY, get_language, pick_language, set_language, tr
from .icons import icon
from .jobs import DownloadQueue, ItemStatus, QueueItem
from .native_host import call_app, data_dir, find_running_app
from .native_messaging import (
    TemporaryLocationError, install_native_host, portable_may_register, uninstall_native_host,
)
from .runtime import bundled_tool, extension_dir, find_tool, mark_running
from .presets import (
    DEFAULT_NAME_TEMPLATE, DEFAULT_PRESET_KEY, NAME_TEMPLATES, PRESETS, format_section, get_preset, parse_section, safe_folder_name,
    direct_output_name, playlist_number, section_label, subtitle_languages, title_identity,
)
from .probe import ProbeResult, probe
from .playlist_dialog import choose_entries
from .convert_dialog import ConvertDialog, pick_media_files
from .proxy import DEFAULT_MODE as DEFAULT_PROXY_MODE, PROXY_MODES, check_connection, normalize as normalize_proxy, ydl_proxy
from . import achievements, convert, diagnostics, release_signing, runtime, scheduler, store, support, theme, winshell
from . import speech, updater, ytdlp_update
from .widgets import (
    FILTERS, DropZone, FilterBar, QueueRow, display_message, filter_matches, format_size, search_matches, set_state,
)
from .now_panel import COMPACT_BELOW, BloomBackground, NowPanel, PageStack
from .desktop import keep_awake, play_file, power_off, reveal, reveal_all
from .start_later import ask_start_time, describe, next_start, parse_time
from .when_done import ShutdownCountdown
from .dialogs import (  # noqa: F401 - i dalje dostupno kao videodl.gui.*
    AUDIO_EXTENSIONS, DISCORD_URL, HISTORY_KINDS, SITE_URL, BrowserHelpDialog, HistoryDialog, LegalDialog,
    AchievementDialog, AchievementsListDialog, SupportDialog, WhatsNewDialog, milestone_line, browser_exe, filter_history,
)
from .ytdl import JS_RUNTIMES, error_message, is_network_error, is_obviously_not_media
from .gui_clipboard import ClipboardMixin
from .gui_pause import PauseMixin
from .gui_support import SupportMixin
from .gui_updates import UpdatesMixin
from .gui_util import (  # noqa: F401 - pomoćne funkcije su i dalje dostupne kao videodl.gui.*
    DEFAULT_PARALLEL, IF_EXISTS_CHOICES, MAX_LINK_FILE_BYTES, PARALLEL_CHOICES, RATE_CHOICES, LinkList, adult_thumbnail,
    default_output_dir, extract_urls, fetch_thumbnail, format_eta, format_progress, format_speed, link_list_text,
    missing_tools, parse_link_list,
)


# Pucanje veze: koliko puta aplikacija sama ponavlja i koliko čeka između pokušaja.
MAX_AUTO_RETRIES = 3
AUTO_RETRY_DELAY_MS = 5000
# Red se čuva sam kratko poslije svake izmjene (više brzih izmjena = jedan upis), ne samo pri zatvaranju.
QUEUE_SAVE_DELAY_MS = 500
CLOSE_WAIT_SECONDS = 10  # zajednički rok za gašenje svih poslova pri zatvaranju
SCHEDULE_CHECK_MS = 10_000  # zakazani početak: sat se gleda svakih 10 s (i odmah poslije buđenja računara)
THUMBNAIL_CACHE_MAX = 300  # posljednjih N sličica ostaje u memoriji; starije se ponovo učitaju kad zatrebaju


_needs_adult_ok = scheduler.needs_adult_ok  # i dalje dostupno kao gui._needs_adult_ok


def apply_theme(app: QApplication) -> None:
    """Paleta za trenutnu temu (theme.set_colors); dijalozi i meniji je preuzimaju."""
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 9))
    palette = QPalette()
    k = theme.c
    # Base (polja za unos, liste, meniji) je boja kartice: u tamnoj temi se inače stapaju s pozadinom prozora,
    # jer Fusion okvire crta tamnije od pozadine (pregled 9.11.2026).
    for role, color in ((QPalette.ColorRole.Window, k("bg")), (QPalette.ColorRole.Base, k("card")),
                        (QPalette.ColorRole.AlternateBase, k("alt_base")), (QPalette.ColorRole.Text, k("text")),
                        (QPalette.ColorRole.WindowText, k("text")), (QPalette.ColorRole.Button, k("button")),
                        (QPalette.ColorRole.ButtonText, k("text")), (QPalette.ColorRole.Highlight, "#1e88e5"),
                        (QPalette.ColorRole.HighlightedText, "#ffffff"), (QPalette.ColorRole.ToolTipBase, k("bg")),
                        (QPalette.ColorRole.ToolTipText, k("text")), (QPalette.ColorRole.Link, k("link")),
                        (QPalette.ColorRole.PlaceholderText, k("hint")),
                        # Okviri (kvadratići, radio dugmad): bez ovih Fusion uzima boje Windowsa, pa svijetla tema na
                        # tamnom Windowsu nije imala vidljive kvadratiće (Ahmed 19.10.2026).
                        (QPalette.ColorRole.Light, k("light")), (QPalette.ColorRole.Midlight, k("midlight")),
                        (QPalette.ColorRole.Mid, k("mid")), (QPalette.ColorRole.Dark, k("dark")),
                        (QPalette.ColorRole.Shadow, k("shadow"))):
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(k("hint")))
    app.setPalette(palette)


def system_prefers_dark() -> bool:
    app = QApplication.instance()
    if app is None:
        return False
    return app.styleHints().colorScheme() == Qt.ColorScheme.Dark


from .workers import (  # noqa: F401 - pozadinski poslovi; i dalje dostupni kao videodl.gui.*
    ConvertJob, DownloadJob, ProbeJob, ProxyCheckJob, ThumbnailLoader, UpdateCheckJob, UpdateDownloadJob, YtdlpUpdateJob,
    update_error_text,
)


class MainWindow(PauseMixin, SupportMixin, ClipboardMixin, UpdatesMixin, QMainWindow):
    # Stižu iz niti lokalnog mosta; Qt ih isporučuje u glavnoj niti.
    browser_request = Signal(object)  # BrowserRequest
    focus_requested = Signal()

    def __init__(self, settings: QSettings | None = None, probe_fn=probe, download_fn=download,
                 thumbnail_fetch=fetch_thumbnail, update_fetch=None, check_updates_on_start: bool = False,
                 data_dir_path: Path | None = None, convert_fn=None, pick_playlist=None, power_off_fn=None):
        super().__init__()
        self.browser_request.connect(self._on_browser_request)
        self.focus_requested.connect(self._bring_to_front)
        self._settings = settings if settings is not None else QSettings("VideoDownload", "VideoDownload")
        self._probe_fn = probe_fn
        self._download_fn = download_fn
        self._pick_playlist = pick_playlist or choose_entries  # izbor videa iz plejliste (testovi daju svoj)
        self._power_off = power_off_fn or power_off  # „Kad se sve preuzme → Ugasi računar" (testovi daju svoj)
        self._convert_fn = convert_fn or convert.convert_to_mp3
        self._convert_jobs: dict[int, ConvertJob] = {}
        # Fajl → Pretvori fajlove s diska (D9). Testovi zamijene izbor fajlova i samo pretvaranje.
        self._pick_media_files = pick_media_files
        self._disk_convert_fn = convert.convert_file
        self._convert_dialog: ConvertDialog | None = None
        self._convert_target = convert.TARGETS[0]
        # Preuzimanja → „Pokreni preuzimanje u…" (D10). Važi do zatvaranja programa, kao i gašenje računara.
        self._ask_start_time = ask_start_time  # testovi daju svoj izbor vremena, sat i „drži budnim"
        self._keep_awake = keep_awake
        self._now = datetime.datetime.now
        self._scheduled_at: datetime.datetime | None = None
        self._scheduled_batch = False  # grupa koju je pokrenulo zakazivanje (računar budan dok ne završi)
        self._awake = False
        self._schedule_timer = QTimer(self)
        self._schedule_timer.setInterval(SCHEDULE_CHECK_MS)
        self._schedule_timer.timeout.connect(self._check_schedule)
        self._support = support.SupportState()
        self._support_dialog = None
        self._queue = DownloadQueue()
        self._rows: dict[int, QueueRow] = {}
        self._sizes: dict[int, int] = {}
        self._heights: dict[int, int] = {}  # stvarna visina gotovog videa, za oznaku „1080p"
        self._running = False  # „Preuzmi" je pokrenut: red se obrađuje dok ima stavki koje čekaju
        # „Preuzmi" kliknut dok se link još čita: red kreće čim čitanje završi (inače bi klik propao).
        self._start_when_read = False
        self._ask_adult = self._ask_adult_dialog  # testovi ga zamjenjuju odgovorom bez prozora
        self._manual: list[int] = []  # pojedinačno pokrenute stavke (dugme u redu, browser)
        self._remove_when_done: set[int] = set()
        self._closing = False  # zatvaranje potvrđeno: ništa novo više ne kreće
        # stavka -> monotoni rok: novi pokušaj poslije pucanja veze ne smije krenuti prije njega
        self._retry_at: dict[int, float] = {}
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(QUEUE_SAVE_DELAY_MS)
        self._save_timer.timeout.connect(self._save_queue)
        self._download_jobs: dict[int, DownloadJob] = {}  # stavka -> posao u toku
        self._probe_jobs: dict[int, ProbeJob] = {}
        self._next_probe_id = 1
        self._output_dir = default_output_dir()
        self._thumbnails = ThumbnailLoader(thumbnail_fetch)
        self._thumbnails.loaded.connect(self._on_thumbnail)
        self._thumbnail_cache: collections.OrderedDict[str, QPixmap] = collections.OrderedDict()
        self._thumbnail_waiters: dict[str, list[int]] = {}

        set_language(self._settings.value("language", "", type=str) or pick_language(QLocale.system().name()))
        self.setWindowTitle(f"Video Download {__version__}")
        # Najmanju visinu računa _sync_min_height po onome što se trenutno vidi (kartice, trake, lista), pa se
        # prozor ne može smanjiti toliko da se kartice preklope, a sam poraste kad zatreba (npr. kartica pauze).
        self.setMinimumSize(640, 380)
        self.resize(900, 640)  # puna kartica „Sada preuzima" i nekoliko redova liste ispod
        self.setAcceptDrops(True)
        self._theme = theme.DEFAULT_THEME
        self._follows_system = False
        self._parallel = DEFAULT_PARALLEL
        self._subtitles = False
        self._thumbnail_cover = False
        self._whole_playlist = False
        self._precise_cut = True
        self._subtitles_burn = False  # titl upisan u sliku umjesto fajla pored videa (burn.py)
        self._subtitles_speech = False  # video bez titla: titl iz govora (speech.py), model se preuzima naknadno
        self._speech_reviews: list[tuple[int, str]] = []  # (stavka, titl iz govora) čekaju pregled prije upisa
        self._speech_reviewing = False
        self._number_playlist = False
        self._channel_folder = False  # jedan video u podfolder s imenom kanala (Postavke)
        self._split_chapters = False
        self._cookie_browser = ""  # „", firefox, edge, chrome, brave (Postavke → Prijava na sajtove)
        self._cookie_txt = ""  # putanja do korisnikovog cookies.txt (samo putanja, nikad sadržaj)
        self._cookie_warned = False  # poruka „kolačići se ne mogu pročitati, preuzimam bez prijave" jednom po pokretanju
        self._rate_limit = 0
        self._rate_budget = None
        self._name_template = DEFAULT_NAME_TEMPLATE
        self._if_exists = "skip"  # već preuzet fajl: „skip" (Već postoji) ili „replace" (preuzmi ponovo i zamijeni)
        self._proxy_mode = DEFAULT_PROXY_MODE  # Postavke → Veza i prijava → Proxy (proxy.py)
        self._proxy_address = ""  # ručna adresa, uvijek ispravna (normalize) ili prazna
        self._proxy_check = None  # „Provjeri vezu" u toku (ProxyCheckJob)
        self._proxy_check_fn = check_connection  # testovi daju svoj
        self._probing: set[str] = set()  # linkovi koji se upravo čitaju
        # Grupa preuzimanja od pokretanja dok sve ne stane: napredak u traci zadataka i obavještenje.
        self._batch: dict[int, float] = {}  # stavka -> udio 0..1
        self._batch_stopped = False
        self._notify_done = True
        self._open_when_done = False  # meni Preuzimanja → „Kad se sve preuzme → Otvori folder"
        self._taskbar = winshell.TaskbarProgress(self)
        self._tray: QSystemTrayIcon | None = None
        self._notifier = self._show_notification
        self._errors: list[str] = []  # posljednje greške za izvještaj o problemu
        self._data_dir = Path(data_dir_path) if data_dir_path else data_dir()
        self._watch_clipboard = False
        # Tekst koji je clipboard već imao pri paljenju ne treba hvatati.
        self._last_clipboard = QApplication.clipboard().text() if QApplication.instance() else ""
        self._update_fetch = update_fetch
        self._update_check_job = None
        self._ytdlp_job = None
        self._ytdlp_nightly = False  # posljednja provjera je tražila noćnu verziju
        self._init_pause_state()  # zaštita od blokade, kartica pauze, pregled (gui_pause.py)
        self._build_menu()
        self._build_ui()
        self._load_settings()
        self.retranslate_ui()
        self._restore_queue()
        if check_updates_on_start:
            QTimer.singleShot(4000, lambda: self.check_for_updates(manual=False))
            # yt-dlp se mijenja češće od aplikacije; tiha provjera najviše jednom dnevno.
            QTimer.singleShot(9000, lambda: self.update_ytdlp(manual=False))
            # Prvo pokretanje u novom mjesecu: „Tvoj oktobar u Video Downloadu" (jednom po mjesecu).
            QTimer.singleShot(2500, self._maybe_show_recap)

    # ---------- izgled ----------

    def _build_menu(self) -> None:
        menu = self.menuBar()
        self.file_menu = menu.addMenu("")
        self.paste_action = self.file_menu.addAction("", self._paste_from_clipboard)
        self.paste_action.setShortcut(QKeySequence.StandardKey.Paste)
        self.watch_clipboard_action = self.file_menu.addAction("")
        self.watch_clipboard_action.setCheckable(True)
        # triggered bez argumenta bi pozvao set_watch_clipboard() bez stanja i srušio se
        self.watch_clipboard_action.triggered.connect(lambda checked: self.set_watch_clipboard(checked))
        self.enter_links_action = self.file_menu.addAction("", self._enter_links)
        self.enter_links_action.setShortcut(QKeySequence("Ctrl+L"))
        self.import_links_action = self.file_menu.addAction("", self._import_links)
        self.export_links_action = self.file_menu.addAction("", self._export_links)
        self.file_menu.addSeparator()
        self.convert_files_action = self.file_menu.addAction("", self._convert_files)
        self.file_menu.addSeparator()
        self.choose_folder_action = self.file_menu.addAction("", self._choose_folder)
        self.open_folder_action = self.file_menu.addAction("", self._open_folder)
        self.settings_action = self.file_menu.addAction("", self.show_settings)
        self.settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self.file_menu.addSeparator()
        self.exit_action = self.file_menu.addAction("", self.close)
        self.exit_action.setShortcut(QKeySequence("Ctrl+Q"))

        self.downloads_menu = menu.addMenu("")
        self.start_action = self.downloads_menu.addAction("", self._start_all)
        self.start_action.setShortcut(QKeySequence("F5"))
        self.stop_action = self.downloads_menu.addAction("", self._stop_all)
        self.schedule_action = self.downloads_menu.addAction("", self._toggle_schedule)
        self.downloads_menu.addSeparator()
        self.retry_failed_action = self.downloads_menu.addAction("", self._retry_failed)
        self.clear_action = self.downloads_menu.addAction("", self._clear_finished)
        self.remove_all_action = self.downloads_menu.addAction("", self._remove_all)
        self.history_action = self.downloads_menu.addAction("", self._show_history)
        self.downloads_menu.addSeparator()
        self.subtitles_action = self.downloads_menu.addAction("")
        self.subtitles_action.setCheckable(True)
        self.subtitles_action.triggered.connect(lambda checked: self._set_option("_subtitles", checked))
        self.thumbnail_action = self.downloads_menu.addAction("")
        self.thumbnail_action.setCheckable(True)
        self.thumbnail_action.triggered.connect(lambda checked: self._set_option("_thumbnail_cover", checked))
        self.whole_playlist_action = self.downloads_menu.addAction("")
        self.whole_playlist_action.setCheckable(True)
        self.whole_playlist_action.triggered.connect(lambda checked: self._set_option("_whole_playlist", checked))
        self.rate_menu = self.downloads_menu.addMenu("")
        self.rate_actions = QActionGroup(self)
        self.rate_actions.setExclusive(True)
        for value in RATE_CHOICES:
            action = self.rate_menu.addAction("")
            action.setCheckable(True)
            action.setData(value)
            action.triggered.connect(lambda _checked, rate=value: self._set_option("_rate_limit", rate))
            self.rate_actions.addAction(action)
        self.name_menu = self.downloads_menu.addMenu("")
        self.name_actions = QActionGroup(self)
        self.name_actions.setExclusive(True)
        for key in NAME_TEMPLATES:
            action = self.name_menu.addAction("")
            action.setCheckable(True)
            action.setData(key)
            action.triggered.connect(lambda _checked, value=key: self._set_option("_name_template", value))
            self.name_actions.addAction(action)
        self.downloads_menu.addSeparator()
        # addAction(tekst, funkcija) bi funkciju zvao bez stanja kvačice (TypeError, postavka se ne mijenja).
        self.notify_action = self.downloads_menu.addAction("")
        self.notify_action.setCheckable(True)
        self.notify_action.triggered.connect(lambda checked: self._set_option("_notify_done", checked))
        self.when_done_menu = self.downloads_menu.addMenu("")
        self.open_when_done_action = self.when_done_menu.addAction("")
        self.open_when_done_action.setCheckable(True)
        self.open_when_done_action.triggered.connect(lambda checked: self._set_option("_open_when_done", checked))
        # Gašenje se ne pamti: važi samo do kraja ovog pokretanja, da se računar ne ugasi sam nekog drugog dana.
        self.shutdown_when_done_action = self.when_done_menu.addAction("")
        self.shutdown_when_done_action.setCheckable(True)
        self.parallel_menu = self.downloads_menu.addMenu("")
        self.parallel_actions = QActionGroup(self)
        self.parallel_actions.setExclusive(True)
        for count in PARALLEL_CHOICES:
            action = self.parallel_menu.addAction(str(count))
            action.setCheckable(True)
            action.setData(count)
            action.triggered.connect(lambda _checked, value=count: self.set_parallel(value))
            self.parallel_actions.addAction(action)

        self.help_menu = menu.addMenu("")
        self.check_updates_action = self.help_menu.addAction("", lambda: self.check_for_updates(manual=True))
        self.whats_new_action = self.help_menu.addAction("", self._show_whats_new)
        self.update_ytdlp_action = self.help_menu.addAction("", lambda: self.update_ytdlp(manual=True))
        self.theme_menu = self.help_menu.addMenu("")
        self.theme_actions = QActionGroup(self)
        self.theme_actions.setExclusive(True)
        for name in theme.THEMES:
            action = self.theme_menu.addAction("")
            action.setCheckable(True)
            action.setData(name)
            action.triggered.connect(lambda _checked, value=name: self.set_theme(value))
            self.theme_actions.addAction(action)
        self.language_menu = self.help_menu.addMenu("")
        self.language_actions = QActionGroup(self)
        for code, name in LANGUAGES.items():
            action = QAction(name, self, checkable=True)
            action.setData(code)
            action.triggered.connect(lambda _checked=False, code=code: self.change_language(code))
            self.language_actions.addAction(action)
            self.language_menu.addAction(action)
        self.help_menu.addSeparator()
        self.browser_help_action = self.help_menu.addAction("", self._show_browser_help)
        self.report_action = self.help_menu.addAction("", self._save_report)
        self.feedback_action = self.help_menu.addAction("", self._send_feedback)
        self.discord_action = self.help_menu.addAction("", lambda: QDesktopServices.openUrl(QUrl(DISCORD_URL)))
        self.legal_action = self.help_menu.addAction("", self._show_legal)
        self.support_action = self.help_menu.addAction("", lambda: self.show_support_dialog(automatic=False))
        self.achievements_action = self.help_menu.addAction("", self.show_achievements_list)
        self.about_action = self.help_menu.addAction("", self._show_about)

        # Referenca se čuva: PySide ne preuzima vlasništvo, pa bi Python obrisao label.
        self.corner_link = QLabel()
        self.corner_link.setObjectName("cornerLink")
        self.corner_link.linkActivated.connect(lambda _href: self._open_folder())
        menu.setCornerWidget(self.corner_link, Qt.Corner.TopRightCorner)

    def retranslate_ui(self) -> None:
        """Svi stalni tekstovi prozora; poziva se pri pokretanju i pri promjeni jezika."""
        self.file_menu.setTitle(tr("menu.file"))
        self.paste_action.setText(tr("menu.paste"))
        self.watch_clipboard_action.setText(tr("menu.watch_clipboard"))
        self.watch_clipboard_box.setText(tr("toolbar.watch_clipboard"))
        self.watch_clipboard_box.setToolTip(tr("toolbar.watch_clipboard_tip"))
        self.watch_clipboard_box.setChecked(self._watch_clipboard)
        self.clipboard_notice_label.setText(tr("clipboard.notice"))
        self.clipboard_notice_ok.setText(tr("clipboard.notice_ok"))
        self.clipboard_notice_off.setText(tr("clipboard.notice_off"))
        self.watch_clipboard_action.setChecked(self._watch_clipboard)
        self.enter_links_action.setText(tr("menu.enter_links"))
        self.import_links_action.setText(tr("menu.import_links"))
        self.export_links_action.setText(tr("menu.export_links"))
        self.convert_files_action.setText(tr("menu.convert_files"))
        self.choose_folder_action.setText(tr("menu.choose_folder"))
        self.open_folder_action.setText(tr("menu.open_folder"))
        self.exit_action.setText(tr("menu.exit"))
        self.downloads_menu.setTitle(tr("menu.downloads"))
        self.start_action.setText(tr("menu.start_all"))
        self._show_schedule()
        self.stop_action.setText(tr("menu.stop"))
        self.retry_failed_action.setText(tr("menu.retry_failed"))
        self.clear_action.setText(tr("menu.clear_finished"))
        self.remove_all_action.setText(tr("menu.remove_all"))
        self.history_action.setText(tr("menu.history"))
        self.subtitles_action.setText(tr("menu.subtitles"))
        self.thumbnail_action.setText(tr("menu.thumbnail"))
        self.whole_playlist_action.setText(tr("menu.whole_playlist"))
        self.rate_menu.setTitle(tr("menu.rate_limit"))
        for action in self.rate_actions.actions():
            value = action.data()
            action.setText(tr("rate.value", value=value) if value else tr("rate.none"))
        self._sync_option_actions()
        self.notify_action.setText(tr("menu.notify_done"))
        self.when_done_menu.setTitle(tr("menu.when_done"))
        self.open_when_done_action.setText(tr("menu.when_done_open"))
        self.shutdown_when_done_action.setText(tr("menu.when_done_shutdown"))
        self.name_menu.setTitle(tr("menu.file_name"))
        for action in self.name_actions.actions():
            action.setText(tr(f"name.{action.data()}"))
        self.parallel_menu.setTitle(tr("menu.parallel"))
        for action in self.parallel_actions.actions():
            action.setChecked(action.data() == self._parallel)
        self.help_menu.setTitle(tr("menu.help"))
        self.check_updates_action.setText(tr("menu.check_updates"))
        self.whats_new_action.setText(tr("menu.whats_new"))
        self.update_ytdlp_action.setText(tr("menu.update_ytdlp"))
        self.theme_menu.setTitle(tr("menu.theme"))
        for action in self.theme_actions.actions():
            action.setText(tr(f"theme.{action.data()}"))
            action.setChecked(action.data() == self._theme)
        self.language_menu.setTitle(tr("menu.language"))
        for action in self.language_actions.actions():
            action.setChecked(action.data() == get_language())
        self.browser_help_action.setText(tr("menu.browser_help"))
        self.report_action.setText(tr("menu.report"))
        self.feedback_action.setText(tr("menu.feedback"))
        self.discord_action.setText(tr("menu.discord"))
        self.legal_action.setText(tr("menu.legal"))
        self.support_action.setText(tr("menu.support"))
        self.achievements_action.setText(tr("menu.achievements"))
        self.support_link.setText(f'<a href="support" style="color:{theme.c('support_link')};text-decoration:none">{tr("support.link")}</a>')
        self.support_banner_label.setText(tr("support.banner"))
        self.support_banner_button.setText(tr("support.button"))
        self.support_banner_later.setText(tr("support.later"))
        self.about_action.setText(tr("menu.about"))
        self.corner_link.setText(f'<a href="open" style="color:{theme.c("link")}">{tr("corner.open_folder")}</a>')
        # Meni inače još jedan raspored koristi širinu prethodnog prevoda i odsiječe duži tekst.
        self.menuBar().setCornerWidget(self.corner_link, Qt.Corner.TopRightCorner)
        self.settings_action.setText(tr("menu.settings"))
        self.settings_button.setIcon(icon("settings", theme.c("icon")))
        self.settings_button.setToolTip(tr("settings.title"))

        self.paste_button.setText(tr("toolbar.paste"))
        self.paste_button.setIcon(icon("plus", theme.c("accent")))  # ovdje, da prati promjenu teme
        self.paste_button.setToolTip(tr("toolbar.paste_tip"))
        current = self.preset_combo.currentData()
        self.preset_combo.blockSignals(True)
        for index in range(self.preset_combo.count()):
            self.preset_combo.setItemText(index, get_preset(self.preset_combo.itemData(index)).label)
        self.preset_combo.setCurrentIndex(max(self.preset_combo.findData(current), 0))
        self.preset_combo.blockSignals(False)
        missing = missing_tools()
        self.warning_label.setText(tr("warning.missing", items="; ".join(tr(key) for key in missing)))
        self.warning_label.setVisible(bool(missing))
        self.drop_zone.retranslate()
        self.filter_bar.retranslate()
        self.now_panel.retranslate()
        self.queue_hint.setText(tr("queue.next_empty"))
        self._update_folder_label()
        for item in self._queue.items():
            self._refresh_row(item)
        self._update_controls()

    def change_language(self, code: str) -> None:
        set_language(code)
        self._settings.setValue("language", get_language())
        self.retranslate_ui()

    def _build_ui(self) -> None:
        # Izgled „Sada i sljedeće" (1.0.9): pozadina kao na sajtu, kartice sa zaobljenim uglovima.
        central = BloomBackground()
        central.setObjectName("central")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 10, 12, 4)
        layout.setSpacing(8)

        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        bar = QHBoxLayout(toolbar)
        bar.setContentsMargins(14, 10, 14, 10)
        bar.setSpacing(8)
        self.paste_button = QPushButton()
        self.paste_button.setObjectName("pasteButton")
        self.paste_button.setIconSize(QSize(14, 14))
        self.paste_button.clicked.connect(self._paste_from_clipboard)
        bar.addWidget(self.paste_button)
        # Isto što i Fajl → Hvataj kopirane linkove, ali uvijek pri ruci (Ahmed 29.10.2026).
        self.watch_clipboard_box = QCheckBox()
        self.watch_clipboard_box.setObjectName("watchClipboard")
        self.watch_clipboard_box.toggled.connect(
            lambda on: self.set_watch_clipboard(on) if on != self._watch_clipboard else None)
        bar.addWidget(self.watch_clipboard_box)
        self.preset_combo = QComboBox()
        self.preset_combo.setObjectName("presetCombo")
        for preset in PRESETS:
            self.preset_combo.addItem("", preset.key)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        bar.addWidget(self.preset_combo, 1)
        self.download_button = QPushButton()
        self.download_button.setObjectName("downloadButton")
        self.download_button.setIconSize(QSize(14, 14))
        self.download_button.clicked.connect(self._toggle_running)
        bar.addWidget(self.download_button)
        # Zupčanik: sve postavke na jednom mjestu (meniji ostaju za one koji su navikli).
        self.settings_button = QToolButton()
        self.settings_button.setObjectName("rowAction")
        self.settings_button.setIconSize(QSize(20, 20))
        self.settings_button.setFixedSize(34, 34)
        self.settings_button.clicked.connect(self.show_settings)
        bar.addWidget(self.settings_button)
        layout.addWidget(toolbar)

        self.warning_label = QLabel()
        self.warning_label.setObjectName("warning")
        self.warning_label.setWordWrap(True)
        layout.addWidget(self.warning_label)

        # Jednom: program prati kopirane linkove — korisnik zna zašto reaguje i može to odmah isključiti.
        self.clipboard_notice = QFrame()
        self.clipboard_notice.setObjectName("supportBanner")
        notice = QHBoxLayout(self.clipboard_notice)
        notice.setContentsMargins(14, 8, 10, 8)
        self.clipboard_notice_label = QLabel()
        self.clipboard_notice_label.setWordWrap(True)
        notice.addWidget(self.clipboard_notice_label, 1)
        self.clipboard_notice_ok = QPushButton()
        self.clipboard_notice_ok.clicked.connect(lambda: self._close_clipboard_notice(keep=True))
        notice.addWidget(self.clipboard_notice_ok)
        self.clipboard_notice_off = QPushButton()
        self.clipboard_notice_off.clicked.connect(lambda: self._close_clipboard_notice(keep=False))
        notice.addWidget(self.clipboard_notice_off)
        self.clipboard_notice.hide()
        layout.addWidget(self.clipboard_notice)

        # Podsjetnik za dobrovoljni prilog: ništa ne blokira, „Kasnije" ga sakrije.
        self.support_banner = QFrame()
        self.support_banner.setObjectName("supportBanner")
        banner = QHBoxLayout(self.support_banner)
        banner.setContentsMargins(14, 8, 10, 8)
        self.support_banner_label = QLabel()
        self.support_banner_label.setWordWrap(True)
        banner.addWidget(self.support_banner_label, 1)
        self.support_banner_button = QPushButton()
        self.support_banner_button.setObjectName("supportButton")
        self.support_banner_button.clicked.connect(self._open_support)
        banner.addWidget(self.support_banner_button)
        self.support_banner_later = QPushButton()
        self.support_banner_later.clicked.connect(self._support_banner_later)
        banner.addWidget(self.support_banner_later)
        self.support_banner.hide()
        layout.addWidget(self.support_banner)
        self._build_pause_card(layout)
        self.now_panel = NowPanel()  # „Sada preuzima": video koji se upravo preuzima
        self.now_panel.stop_clicked.connect(self._on_row_action)
        layout.addWidget(self.now_panel)

        self.filter_bar = FilterBar()
        self.filter_bar.changed.connect(lambda _key: self._update_controls())
        self.filter_bar.search_changed.connect(lambda _text: self._update_controls())
        self.filter_bar.hide()
        layout.addWidget(self.filter_bar)

        self.stack = PageStack()  # najmanja visina po stranici koja se vidi
        self.drop_zone = DropZone()
        self.drop_zone.paste_requested.connect(self._paste_from_clipboard)
        self.stack.addWidget(self.drop_zone)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rows = QWidget()
        rows.setObjectName("rows")
        self.rows_layout = QVBoxLayout(rows)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        # Pretraga bez pogotka: kratka poruka umjesto prazne liste.
        self.no_match = QLabel()
        self.no_match.setObjectName("queueHint")
        self.no_match.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.no_match.setWordWrap(True)
        self.no_match.hide()
        self.rows_layout.addWidget(self.no_match)
        self.rows_layout.addStretch(1)
        self.scroll.setWidget(rows)
        self.scroll.setMinimumHeight(96)  # bar jedan red liste ostaje vidljiv
        self.stack.addWidget(self.scroll)
        # Jedini video je gore u kartici „Sada preuzima": umjesto prazne liste kratak poziv da se doda još.
        self.queue_hint = QLabel()
        self.queue_hint.setObjectName("queueHint")
        self.queue_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Jedan red, bez prelamanja: tekst koji se prelama mijenja najmanju visinu prozora sa širinom.
        self.queue_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.queue_hint.setMinimumHeight(96)
        self.stack.addWidget(self.queue_hint)
        list_card = QFrame()  # „Sljedeće": red u kartici
        list_card.setObjectName("listCard")
        card_box = QVBoxLayout(list_card)
        card_box.setContentsMargins(1, 1, 1, 1)
        card_box.addWidget(self.stack)
        layout.addWidget(list_card, 1)
        central.installEventFilter(self)  # promjena rasporeda → najmanja visina prozora (_sync_min_height)
        self.setCentralWidget(central)

        self.shield_label = QLabel()  # stanje zaštite od blokade (pacing.py)
        self.shield_label.setObjectName("shieldLabel")
        self.statusBar().addWidget(self.shield_label)
        self.status_label = QLabel()
        self.statusBar().addWidget(self.status_label, 1)
        self.today_label = QLabel()  # danas preuzeto (recap.py, samo lokalno)
        self.statusBar().addPermanentWidget(self.today_label)
        self.summary_label = QLabel()
        self.statusBar().addPermanentWidget(self.summary_label)
        self.folder_label = QLabel()
        self.folder_label.linkActivated.connect(lambda _href: self._choose_folder())
        self.statusBar().addPermanentWidget(self.folder_label)
        self.support_link = QLabel()
        self.support_link.setObjectName("supportLink")
        self.support_link.linkActivated.connect(lambda _href: self._open_support())
        self.statusBar().addPermanentWidget(self.support_link)
        self.statusBar().setSizeGripEnabled(False)

    # ---------- podešavanja ----------

    def _load_settings(self) -> None:
        self.set_output_dir(self._settings.value("output_dir", default_output_dir(), type=str) or default_output_dir(),
                            save=False)
        self.set_watch_clipboard(self._settings.value("watch_clipboard", True, type=bool), save=False)
        if self._watch_clipboard and not self._settings.value("clipboard_notice_seen", False, type=bool):
            self.clipboard_notice.show()
        self._support = support.SupportState(
            downloads=self._settings.value("support/downloads", 0, type=int),
            banner_next=self._settings.value("support/banner_next", support.BANNER_EVERY, type=int),
            last_dialog=self._settings.value("support/last_dialog", 0.0, type=float),
            snooze_until=self._settings.value("support/snooze_until", 0.0, type=float),
            last_note=self._settings.value("support/last_note", 0.0, type=float),
            recent=support.SupportState.recent_from_json(self._settings.value("support/recent", "", type=str)))
        # Ko je preuzimao i prije dostignuća, ne dobija naknadnu čestitku za broj koji je već prešao.
        self._support.milestone_shown = self._settings.value(
            "support/milestone_shown", support.passed_milestone(self._support.downloads), type=int)
        self._achievement_dialog = None
        self._achievements = achievements.AchievementState.from_json(
            self._settings.value("achievements/state", "", type=str))
        self._load_pause_settings()
        self._settings.remove("parental")  # uklonjena roditeljska zaštita (Ahmed 29.10.2026): ni otisak PIN-a ne ostaje
        self._subtitles = self._settings.value("subtitles", False, type=bool)
        self._thumbnail_cover = self._settings.value("thumbnail_cover", False, type=bool)
        # Poglavlja su uključena odmah (ništa ne šalju); SponsorBlock pita vanjski servis, pa tek na zahtjev.
        self._chapters = self._settings.value("chapters", True, type=bool)
        self._sponsorblock = self._settings.value("sponsorblock", False, type=bool)
        self._whole_playlist = self._settings.value("whole_playlist", False, type=bool)
        self._precise_cut = self._settings.value("precise_cut", True, type=bool)
        self._subtitles_burn = self._settings.value("subtitles_burn", False, type=bool)
        self._subtitles_speech = self._settings.value("subtitles_speech", False, type=bool)
        self._number_playlist = self._settings.value("number_playlist", False, type=bool)
        self._channel_folder = self._settings.value("channel_folder", False, type=bool)
        self._split_chapters = self._settings.value("split_chapters", False, type=bool)
        browser = self._settings.value("cookie_browser", "", type=str)
        self._cookie_browser = browser if browser in COOKIE_BROWSERS else ""
        self._cookie_txt = self._settings.value("cookie_txt", "", type=str)
        self._notify_done = self._settings.value("notify_done", True, type=bool)
        self._open_when_done = self._settings.value("open_when_done", False, type=bool)
        if_exists = self._settings.value("if_exists", "skip", type=str)
        self._if_exists = if_exists if if_exists in IF_EXISTS_CHOICES else "skip"
        mode = self._settings.value("proxy_mode", DEFAULT_PROXY_MODE, type=str)
        self._proxy_mode = mode if mode in PROXY_MODES else DEFAULT_PROXY_MODE
        self._proxy_address = normalize_proxy(self._settings.value("proxy_address", "", type=str)) or ""
        target = self._settings.value("convert_target", convert.TARGETS[0], type=str)
        self._convert_target = target if target in convert.TARGETS else convert.TARGETS[0]
        name_template = self._settings.value("name_template", DEFAULT_NAME_TEMPLATE, type=str)
        self._name_template = name_template if name_template in NAME_TEMPLATES else DEFAULT_NAME_TEMPLATE
        name = self._settings.value("theme", theme.DEFAULT_THEME, type=str)
        self.set_theme(name if name in theme.THEMES else theme.DEFAULT_THEME, save=False)
        rate = self._settings.value("rate_limit", 0, type=int)
        self._rate_limit = rate if rate in RATE_CHOICES else 0
        parallel = self._settings.value("parallel", DEFAULT_PARALLEL, type=int)
        self._parallel = parallel if parallel in PARALLEL_CHOICES else DEFAULT_PARALLEL
        preset_key = self._settings.value("preset_key", DEFAULT_PRESET_KEY, type=str)
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(max(self.preset_combo.findData(preset_key), 0))
        self.preset_combo.blockSignals(False)

    def _save_settings(self) -> None:
        self._settings.setValue("output_dir", self._output_dir)
        self._settings.setValue("preset_key", self.preset_combo.currentData())
        self._settings.setValue("parallel", self._parallel)
        self._settings.setValue("subtitles", self._subtitles)
        self._settings.setValue("support/downloads", self._support.downloads)
        self._settings.setValue("support/banner_next", self._support.banner_next)
        self._settings.setValue("support/last_dialog", self._support.last_dialog)
        self._settings.setValue("support/snooze_until", self._support.snooze_until)
        self._settings.setValue("support/milestone_shown", self._support.milestone_shown)
        self._settings.setValue("support/last_note", self._support.last_note)
        self._settings.setValue("support/recent", self._support.recent_json())
        self._save_pause_settings()
        self._settings.setValue("achievements/state", self._achievements.to_json())
        self._settings.setValue("thumbnail_cover", self._thumbnail_cover)
        self._settings.setValue("chapters", self._chapters)
        self._settings.setValue("sponsorblock", self._sponsorblock)
        self._settings.setValue("whole_playlist", self._whole_playlist)
        self._settings.setValue("precise_cut", self._precise_cut)
        self._settings.setValue("subtitles_burn", self._subtitles_burn)
        self._settings.setValue("subtitles_speech", self._subtitles_speech)
        self._settings.setValue("number_playlist", self._number_playlist)
        self._settings.setValue("channel_folder", self._channel_folder)
        self._settings.setValue("split_chapters", self._split_chapters)
        self._settings.setValue("cookie_browser", self._cookie_browser)
        self._settings.setValue("cookie_txt", self._cookie_txt)
        self._settings.setValue("notify_done", self._notify_done)
        self._settings.setValue("open_when_done", self._open_when_done)
        self._settings.setValue("if_exists", self._if_exists)
        self._settings.setValue("convert_target", self._convert_target)
        self._settings.setValue("proxy_mode", self._proxy_mode)
        self._settings.setValue("proxy_address", self._proxy_address)
        self._settings.setValue("name_template", self._name_template)
        self._settings.setValue("rate_limit", self._rate_limit)
        self._settings.setValue("theme", self._theme)
        self._settings.setValue("watch_clipboard", self._watch_clipboard)

    def _restore_queue(self) -> None:
        """Stavke koje su čekale pri zatvaranju (ili padu) vraćaju se u red, bez kolačića."""
        rows = store.load_queue(store.queue_path(self._data_dir))
        restored = 0
        for row in rows:
            if is_obviously_not_media(row["url"]):
                continue  # npr. kartica za .exe iz starije verzije: nema šta da se preuzme
            preset_key = row.get("preset_key")
            if preset_key not in {preset.key for preset in PRESETS}:
                preset_key = DEFAULT_PRESET_KEY  # nepoznat format (oštećen ili stariji fajl): podrazumijevani
            item = self._queue.add(row["url"], row.get("title") or row["url"], preset_key,
                                   row.get("output_dir") or self._output_dir, row.get("subfolder"),
                                   http_headers=row.get("http_headers") or {},
                                   filename_title=row.get("filename_title"), thumbnail=row.get("thumbnail"),
                                   duration=row.get("duration"), adult=bool(row.get("adult")),
                                   video_id=row.get("video_id"), size_estimates=row.get("size_estimates"))
            item.custom_format = bool(row.get("custom_format"))
            item.number = row.get("number")
            item.channel_folder = bool(row.get("channel_folder"))
            item.partials = tuple(row.get("partials") or ())  # prekinuto pri zatvaranju: nastavlja od toga
            section = row.get("section")
            if isinstance(section, (list, tuple)) and len(section) == 2:
                item.section = (float(section[0]), float(section[1]))
            self._append_row(item)
            restored += 1
        if restored:
            self._set_status(tr("status.queue_restored", count=restored))
            self._show_resume_card(restored)  # „Nastavi kasnije" ili zatvaranje usred reda: jednim klikom dalje
        self._update_controls()

    def _save_queue(self) -> None:
        self._report_save(store.save_queue(self._queue.items(), store.queue_path(self._data_dir)))

    def _report_save(self, ok: bool) -> None:
        """Neuspio upis reda ili istorije (pun disk, zabranjen folder) se ne prešućuje."""
        if not ok:
            message = tr("status.save_failed", folder=str(self._data_dir))
            self._set_status(message)
            self._note_error(message)

    def _download_options(self, item: QueueItem) -> dict:
        options = {}
        if item.section:
            options["section"] = item.section
            if not self._precise_cut:
                options["precise_cut"] = False
        if item.number:
            options["number"] = item.number
        if self._split_chapters:
            options["split_chapters"] = True
        options.update(self._cookie_source())
        options.update(self._proxy_option())
        if self._subtitles:
            options["subtitles"] = True
            options["subtitle_langs"] = subtitle_languages(get_language())
            if self._subtitles_burn:
                options["burn_subtitles"] = True
            if self._subtitles_speech and speech.model_ready():
                options["speech_subtitles"] = True  # samo kad video nema titl (download.py)
                if item.speech_pending:
                    options["speech_pending"] = True  # prošli pokušaj je prekinut usred titla iz govora
        if self._thumbnail_cover:
            options["thumbnail"] = True
        if self._chapters:
            options["chapters"] = True
        if self._sponsorblock:
            options["sponsorblock"] = True
        if self._if_exists == "replace":
            options["overwrite"] = True
        if item.force_id_name:
            options["name_template"] = DEFAULT_NAME_TEMPLATE  # naslov [id]: ne može se sudariti s drugim videom
        elif self._name_template != DEFAULT_NAME_TEMPLATE:
            options["name_template"] = self._name_template
        if self._rate_limit:
            # Jedan zajednički budžet: dijeli se na preuzimanja koja stvarno rade (jedno dobija sve).
            total = self._rate_limit * 1024 * 1024
            if self._rate_budget is None or self._rate_budget.total != total:
                self._rate_budget = RateBudget(total)
            options["ratelimit"] = self._rate_budget
        return options

    def _cookie_source(self) -> dict:
        """Kolačići iz Postavki (browser ili cookies.txt) za čitanje linka i preuzimanje; prazno = bez prijave."""
        if self._cookie_browser:
            return {"cookie_browser": self._cookie_browser}
        return {"cookie_txt": self._cookie_txt} if self._cookie_txt else {}

    def _note_cookie_fallback(self) -> None:
        """Kolačići iz Postavki se nisu mogli pročitati, pa je link pročitan i preuzet bez prijave (javni video
        prolazi). Korisnik to vidi jednom po pokretanju, sa savjetom šta da uradi za video iza prijave."""
        if self._cookie_warned:
            return
        self._cookie_warned = True
        source = COOKIE_BROWSER_NAMES.get(self._cookie_browser) or "cookies.txt"
        self._set_status(tr("cookies.fallback", browser=source))

    def set_cookie_source(self, browser: str = "", cookie_txt: str = "") -> None:
        self._cookie_warned = False  # novi izvor: ako ni on ne radi, poruka se pokaže ponovo
        self._cookie_browser = browser if browser in COOKIE_BROWSERS else ""
        self._cookie_txt = "" if self._cookie_browser else cookie_txt
        self._save_settings()

    def set_proxy(self, mode: str, address: str | None = None) -> bool:
        """Postavke → Proxy. Ručna adresa se pamti samo kad je ispravna; False = adresa nije prihvaćena."""
        if mode not in PROXY_MODES:
            return False
        accepted = True
        if address is not None:
            normalized = normalize_proxy(address)
            accepted = bool(normalized) or not address.strip()
            if accepted:
                self._proxy_address = normalized or ""
        self._proxy_mode = mode
        self._save_settings()
        return accepted

    def check_proxy(self, on_result) -> None:
        """„Provjeri vezu": `on_result(sekunde ili None, greška)` stiže u glavnoj niti."""
        job = ProxyCheckJob(ydl_proxy(self._proxy_mode, self._proxy_address), self._proxy_check_fn)
        self._proxy_check = job

        def done(seconds, error: str) -> None:
            if self._proxy_check is job:
                self._proxy_check = None
            job.deleteLater()
            with contextlib.suppress(RuntimeError):  # Postavke su možda već zatvorene
                on_result(seconds, error)

        job.finished.connect(done)
        job.start()

    def _proxy_option(self) -> dict:
        """{"proxy": …} za yt-dlp, ili prazno za sistemski proxy (isto kao ranije)."""
        value = ydl_proxy(self._proxy_mode, self._proxy_address)
        return {"proxy": value} if value else {}

    def _set_option(self, name: str, value) -> None:
        setattr(self, name, value)
        self._sync_option_actions()
        self._save_settings()

    def _sync_option_actions(self) -> None:
        self.subtitles_action.setChecked(self._subtitles)
        self.thumbnail_action.setChecked(self._thumbnail_cover)
        self.whole_playlist_action.setChecked(self._whole_playlist)
        self.notify_action.setChecked(self._notify_done)
        self.open_when_done_action.setChecked(self._open_when_done)
        for action in self.name_actions.actions():
            action.setChecked(action.data() == self._name_template)
        for action in self.rate_actions.actions():
            action.setChecked(action.data() == self._rate_limit)

    def set_item_section(self, item_id: int, section: tuple[float, float] | None) -> None:
        item = self._queue.get(item_id)
        if item is None or item.status == ItemStatus.ACTIVE or item_id in self._convert_jobs:
            return
        if item.section == section:
            return
        item.section = section
        # Novi raspon je novi posao; raniji video i MP3 ostaju u folderu i istoriji.
        item.status = ItemStatus.WAITING
        item.filepath = None
        item.message = ""
        item.convert_state, item.convert_path, item.convert_message = "", None, ""
        item.adult_ok = False
        item.auto_retries = 0
        self._retry_at.pop(item_id, None)
        self._sizes.pop(item_id, None)
        self._refresh_row(item)
        self._save_queue()

    def _ask_section(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if item is None:
            return
        text, ok = QInputDialog.getText(self, tr("section.title"), tr("section.prompt"),
                                        text=format_section(item.section))
        if not ok:
            return
        section = parse_section(text)
        if section is None:
            QMessageBox.warning(self, tr("section.title"), tr("section.invalid"))
            return
        self.set_item_section(item_id, section)

    def set_theme(self, name: str, save: bool = True) -> None:
        """Svijetla, tamna ili kao Windows; mijenja se odmah, bez ponovnog pokretanja."""
        self._theme = name if name in theme.THEMES else theme.DEFAULT_THEME
        dark = system_prefers_dark() if self._theme == "system" else self._theme == "dark"
        theme.set_colors(dark)
        app = QApplication.instance()
        if app is not None:
            apply_theme(app)
            # Samo „Kao Windows" prati promjenu teme u Windowsu dok program radi.
            follow = self._theme == "system"
            if follow != self._follows_system:
                signal = app.styleHints().colorSchemeChanged
                if follow:
                    signal.connect(self._on_system_scheme)
                else:
                    signal.disconnect(self._on_system_scheme)
                self._follows_system = follow
        self.setStyleSheet(theme.stylesheet())
        winshell.set_dark_title_bar(self, dark)
        for action in self.theme_actions.actions():
            action.setChecked(action.data() == self._theme)
        if hasattr(self, "drop_zone"):
            self.retranslate_ui()  # linkovi u tekstu nose svoju boju
            for item in self._queue.items():
                self._refresh_row(item)
            self.drop_zone.update()
        if save:
            self._save_settings()

    def _on_system_scheme(self, _scheme=None) -> None:
        if self._theme == "system":
            self.set_theme("system", save=False)

    def set_parallel(self, count: int) -> None:
        """Koliko preuzimanja ide istovremeno; veći broj ne znači uvijek brže (dijeli se veza)."""
        self._parallel = count if count in PARALLEL_CHOICES else DEFAULT_PARALLEL
        for action in self.parallel_actions.actions():
            action.setChecked(action.data() == self._parallel)
        self._save_settings()
        if self._running:
            self._start_next()

    @property
    def output_dir(self) -> str:
        return self._output_dir

    def set_output_dir(self, folder: str, save: bool = True) -> None:
        self._output_dir = os.path.normpath(folder)
        self._update_folder_label()
        self.drop_zone.set_folder(self._output_dir)
        if save:
            self._save_settings()

    def _update_folder_label(self) -> None:
        name = Path(self._output_dir).name or self._output_dir
        self.folder_label.setText(f'{tr("folder.label")} <a href="change" style="color:{theme.c("link")}">{name}</a>')
        self.folder_label.setToolTip(tr("folder.tip", path=self._output_dir))

    @Slot()
    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("dialog.choose_folder"), self._output_dir)
        if folder:
            self.set_output_dir(folder)

    @Slot(int)
    def _on_preset_changed(self, _index: int) -> None:
        self._save_settings()
        # Kao kod „izaberi format pa Preuzmi": izbor važi i za sve što još čeka.
        for item_id in self._queue.apply_preset_to_waiting(self.preset_combo.currentData()):
            self._refresh_row(self._queue.get(item_id))

    # ---------- dodavanje linkova ----------

    @Slot()
    def _paste_from_clipboard(self) -> None:
        self.add_links_from_text(QApplication.clipboard().text(), tr("status.clipboard_empty"))

    @Slot()
    def _enter_links(self) -> None:
        text, ok = QInputDialog.getMultiLineText(self, tr("dialog.enter_links_title"), tr("dialog.enter_links_label"))
        if ok:
            self.add_links_from_text(text, tr("status.no_links_entered"))

    @Slot()
    def _import_links(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("menu.import_links").rstrip("…"), self._output_dir,
                                              tr("dialog.txt_filter"))
        if path:
            self.import_links_file(path)

    def import_links_file(self, path: str) -> None:
        """Linkovi iz TXT fajla idu u listu kao da su zalijepljeni; nevažeći i dupli redovi se pokažu u prozoru."""
        try:
            if os.path.getsize(path) > MAX_LINK_FILE_BYTES:
                self._set_status(tr("status.import_too_big"))
                return
            text = Path(path).read_bytes().decode("utf-8-sig", errors="replace")
        except OSError as exc:
            self._set_status(tr("status.import_failed", message=exc.strerror or str(exc)))
            return
        links = parse_link_list(text, [item.url for item in self._queue.items()] + list(self._probing))
        if links.urls:
            self._start_probe(list(links.urls))
        else:
            self._set_status(tr("status.import_none"))
        if links.invalid or links.duplicates:
            self._show_import_report(links)

    def _show_import_report(self, links: LinkList) -> None:
        def short(text: str) -> str:
            return text if len(text) <= 80 else text[:79] + "…"

        lines = sorted([(number, tr("import.invalid_line", line=number, text=short(text)))
                        for number, text in links.invalid]
                       + [(number, tr("import.duplicate_line", line=number, url=short(url)))
                          for number, url in links.duplicates])
        shown = [line for _number, line in lines[:20]]
        if len(lines) > 20:
            shown.append(tr("import.more", count=len(lines) - 20))
        box = QMessageBox(QMessageBox.Icon.Information, tr("import.report_title"),
                          tr("import.report", added=len(links.urls), skipped=len(lines)), parent=self)
        box.setInformativeText("\n".join(shown))
        box.setStyleSheet("QLabel#qt_msgbox_informativelabel { min-width: 420px; }")  # red s linkom stane u jedan red
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._import_report = box  # testovi čitaju tekst; prozor ne blokira listu dok se linkovi čitaju
        box.open()

    @Slot()
    def _convert_files(self) -> None:
        """Fajl → Pretvori fajlove s diska: izbor fajlova, pa prozor s izborom cilja i napretkom."""
        if self._convert_dialog is not None and self._convert_dialog.busy():
            self._convert_dialog.show()
            self._convert_dialog.raise_()
            self._convert_dialog.activateWindow()
            return
        files = self._pick_media_files(self, self._output_dir)
        if not files:
            return
        if self._convert_dialog is not None:
            self._convert_dialog.deleteLater()
        dialog = ConvertDialog(files, self._convert_target, self._disk_convert_fn, self)
        dialog.target_changed.connect(self._set_convert_target)
        self._convert_dialog = dialog
        dialog.show()

    def _set_convert_target(self, target: str) -> None:
        self._convert_target = target
        self._settings.setValue("convert_target", target)

    def _disk_converting(self) -> bool:
        return self._convert_dialog is not None and self._convert_dialog.busy()

    def _export_links(self) -> None:
        if not self._queue.items():
            self._set_status(tr("status.export_empty"))
            return
        path, _ = QFileDialog.getSaveFileName(self, tr("menu.export_links").rstrip("…"),
                                              os.path.join(self._output_dir, tr("export.file_name")),
                                              tr("dialog.txt_filter"))
        if path:
            self.export_links_file(path)

    def export_links_file(self, path: str) -> None:
        """Svi linkovi iz liste (svaki jednom), za uvoz kasnije ili na drugom računaru."""
        text = link_list_text(item.url for item in self._queue.items())
        try:
            Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            self._set_status(tr("status.export_failed", message=exc.strerror or str(exc)))
            return
        self._set_status(tr("status.export_done", count=text.count("\n"), file=Path(path).name))

    def add_links_from_text(self, text: str, empty_message: str | None = None) -> None:
        urls = extract_urls(text)
        if not urls:
            self._set_status(empty_message or tr("status.no_link"))
            return
        self._start_probe(urls)

    def dragEnterEvent(self, event) -> None:
        mime = event.mimeData()
        if mime.hasUrls() or mime.hasText():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        mime = event.mimeData()
        text = "\n".join(url.toString() for url in mime.urls()) if mime.hasUrls() else mime.text()
        self.add_links_from_text(text, tr("status.drop_not_link"))
        event.acceptProposedAction()

    def _start_probe(self, urls: list[str], access: dict | None = None, auto_start: bool = False,
                     preset: str | None = None) -> None:
        # Isti link koji se upravo čita ne treba čitati dvaput (npr. hvatanje clipboarda pa „Zalijepi").
        urls = [url for url in urls if url not in self._probing]
        if not urls:
            return
        self._probing.update(urls)
        job = ProbeJob(self._next_probe_id, urls, self._output_dir, self._probe_fn, access, auto_start, preset,
                       {"whole_playlist": self._whole_playlist, "no_pacing": not self._pacer.enabled,
                        **self._cookie_source(), **self._proxy_option()})
        self._next_probe_id += 1
        job.probed.connect(self._on_probed)
        job.failed.connect(self._on_probe_failed)
        job.finished.connect(self._on_probe_finished)
        self._probe_jobs[job.job_id] = job
        self._set_status(tr("status.loading_one") if len(urls) == 1 else tr("status.loading_many", count=len(urls)))
        self._update_controls()  # dugme postaje „Zaustavi" i dok traje čitanje linkova
        job.start()

    @Slot(object)
    def _on_browser_request(self, request: BrowserRequest) -> None:
        # Klik u browseru znači „preuzmi ovo sada", bez čekanja na dugme Preuzmi.
        access = {"http_headers": request.headers, "cookies": request.cookies}
        if request.media_url is None:
            self._start_probe([request.page_url], access, auto_start=True, preset=request.preset)
            return
        item = self._queue.add(request.media_url, request.page_title,
                               request.preset or self.preset_combo.currentData(),
                               self._output_dir, filename_title=request.page_title, **access)
        item.custom_format = bool(request.preset)  # izbor iz dodatka ne mijenja glavni format
        item.from_browser = True
        self._append_row(item)
        self._set_status(tr("status.from_browser", title=request.page_title))
        self._manual.append(item.id)
        self._start_next()

    @Slot()
    def _bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    @Slot(object, str, object, bool, object)
    def _on_probed(self, result: ProbeResult, output_dir: str, access: dict, auto_start: bool,
                   preset: str | None = None) -> None:
        if result.cookie_warning:
            QTimer.singleShot(0, self._note_cookie_fallback)  # poslije poruke „Dodano: …", da se vidi
        if not result.entries:
            self._set_status(tr("status.playlist_empty", title=result.title))
            return
        chosen = range(len(result.entries))
        if result.is_playlist and len(result.entries) > 1 and not auto_start:
            # Izbor videa, kao na Androidu; iz dodatka za browser plejlista kreće odmah, cijela.
            chosen = self._pick_playlist(self, result)
            if not chosen:
                self._set_status(tr("status.playlist_skipped", title=result.title))
                return
        subfolder = result.title if result.is_playlist else None
        preset_key = preset or self.preset_combo.currentData()
        added = []
        numbered = result.is_playlist and self._number_playlist
        for index, entry in ((row + 1, result.entries[row]) for row in sorted(chosen)):
            # Folder po kanalu (Postavke): jedan video ide u podfolder kanala; plejlista već ima svoj folder.
            by_channel = subfolder is None and self._channel_folder and bool(entry.channel)
            item = self._queue.add(entry.url, entry.title, preset_key, output_dir,
                                   entry.channel if by_channel else subfolder,
                                   thumbnail=entry.thumbnail, duration=entry.duration, adult=entry.adult,
                                   video_id=entry.video_id, size_estimates=dict(entry.sizes), **access)
            if numbered:
                item.number = playlist_number(index, len(result.entries))
            item.custom_format = bool(preset)  # format tražen iz dodatka ostaje na toj stavci
            item.channel_folder = by_channel
            item.from_browser = auto_start  # auto_start dolazi samo iz dodatka za browser
            self._append_row(item)
            added.append(item)
        if auto_start and self._confirm_adult(added):  # iz browsera: kreće odmah, 18+ tek uz potvrdu
            self._manual.extend(item.id for item in added if item.adult_ok or not item.adult)
        if result.is_playlist:
            self._set_status(tr("status.playlist_added", title=result.title, count=len(added)))
        elif auto_start:
            self._set_status(tr("status.from_browser", title=result.title))
        else:
            self._set_status(tr("status.added", title=result.title))
        if self._start_when_read:
            self._start_when_read = False
            self._running = True
        self._start_next()

    @Slot(str, str, str, object, object)
    def _on_probe_failed(self, url: str, message: str, output_dir: str, access: dict,
                         preset: str | None = None) -> None:
        if message == MESSAGE_NOT_MEDIA:
            # Link na .exe, dokument ili običnu stranicu (kopiran, zalijepljen ili iz browsera):
            # nema šta da se preuzme, pa ni kartice; samo napomena u statusnoj traci.
            self._set_status(tr("status.not_media", url=url))
            return
        if self._pause_on_probe_block(url, message, output_dir, access, preset):
            return  # sajt traži pauzu: link čeka i sam se preuzima poslije nje (gui_pause.py)
        # Neuspio link ostaje vidljiv kao crveni red; „Pokušaj ponovo" ga daje yt-dlp-u direktno.
        item = self._queue.add(url, url, preset or self.preset_combo.currentData(), output_dir, **access)
        item.custom_format = bool(preset)
        item.status = ItemStatus.FAILED
        item.message = message
        self._append_row(item)
        self._refresh_row(item)
        self._note_error(message)
        self._set_status(tr("status.link_failed", message=display_message(message)))

    @Slot(int)
    def _on_probe_finished(self, job_id: int) -> None:
        job = self._probe_jobs.pop(job_id, None)
        if job is not None:
            self._probing.difference_update(job.urls)
            job.deleteLater()
        if not self._probe_jobs:
            self._start_when_read = False  # nijedan link nije stigao (npr. greška): ništa ne kreće kasnije samo
        self._update_controls()

    # ---------- red preuzimanja ----------

    def _output_key(self, item: QueueItem) -> tuple:
        """Isti ključ = isti izlazni fajl (pravila su u scheduler.output_key)."""
        return scheduler.output_key(item, self._name_template)

    def _same_output_running(self, item: QueueItem) -> bool:
        """Posao koji bi pisao ISTI fajl već radi (isti link dvaput, ili dva videa istog naslova uz šablon bez ID-a):
        drugi čeka, da dva procesa ne pišu isti fajl."""
        key = self._output_key(item)
        for item_id in self._download_jobs:
            other = self._queue.get(item_id)
            if other is not None and other.id != item.id and self._output_key(other) == key:
                return True
        return False

    def _retry_pending(self, item: QueueItem) -> bool:
        """Stavka čeka novi pokušaj poslije pucanja veze, a rok od AUTO_RETRY_DELAY_MS još nije prošao."""
        return time.monotonic() < self._retry_at.get(item.id, 0.0)

    def _start_next(self) -> None:
        """Pokreće stavke dok ih u toku ne bude onoliko koliko je izabrano (Preuzimanja → Istovremeno)."""
        if self._closing:
            return  # program se zatvara: gase se samo postojeći poslovi, novi ne kreću
        started = []
        while len(self._download_jobs) < self._parallel:
            # Izbor je u scheduler.pick_next (bez Qt-a, s vlastitim testovima); prozor samo pokreće izabrano.
            active = [job_item for job_item in map(self._queue.get, self._download_jobs) if job_item is not None]
            item, self._manual = scheduler.pick_next(self._manual, self._queue.items(), self._queue.get, active,
                                                     self._name_template, self._running, self._retry_pending,
                                                     self._pace_held)
            if item is None:
                if not self._download_jobs and not self._pace_waiting():
                    self._running = False  # red ne staje dok stavke čekaju samo pauzu zaštite od blokade
                break
            self._note_paced_start(item)
            item.status = ItemStatus.ACTIVE
            item.message = ""
            if not self._batch:
                self._batch_stopped = False
            self._batch[item.id] = 0.0
            self._refresh_row(item)
            job = DownloadJob(item, self._download_fn, self._download_options(item))
            job.progress.connect(self._on_download_progress)
            job.finished.connect(self._on_download_finished)
            self._download_jobs[item.id] = job
            started.append(job)
        self._update_controls()
        self._update_taskbar()
        self._schedule_pace()
        for job in started:
            job.start()

    @Slot(int, object)
    def _on_download_progress(self, item_id: int, progress: Progress) -> None:
        item = self._queue.get(item_id)
        row = self._rows.get(item_id)
        if item is None or row is None or item.status != ItemStatus.ACTIVE:
            return
        if progress.files and not set(progress.files) <= set(item.partials):
            item.partials = tuple(dict.fromkeys((*item.partials, *progress.files)))  # i za zatvaranje usred posla
        audio = progress.label == "progress.audio" or get_preset(item.preset_key).is_audio
        row.show_progress(format_progress(progress), progress.fraction, "audio" if audio else "video")
        self.now_panel.update_progress(item_id, progress)
        if progress.fraction is not None and item_id in self._batch:
            self._batch[item_id] = progress.fraction
            self._update_taskbar()

    @Slot(int, object)
    def _on_download_finished(self, item_id: int, result: DownloadResult) -> None:
        job = self._download_jobs.pop(item_id, None)
        if job is not None:
            job.deleteLater()
        item = self._queue.get(item_id)
        if item is not None:
            self._track_partials(item, result)
        if item_id in self._batch:
            self._batch[item_id] = 1.0
        if result.cookie_warning:
            QTimer.singleShot(0, self._note_cookie_fallback)
        if item is not None and self._pause_on_block(item, result):
            return  # sajt traži pauzu: stavka čeka i sama nastavlja (gui_pause.py)
        if item is not None and self._auto_retry(item, result):
            return
        if item is not None and self._retry_with_id_name(item, result):
            return
        if item is not None:
            item.adult_ok = False  # preuzimanje je gotovo: sljedeće (npr. „Pokušaj ponovo") opet traži potvrdu 18+
            was_pending = item.speech_pending
            # Titl iz govora prekinut usred rada ostaje „na čekanju" dok neki pokušaj ne završi.
            item.speech_pending = result.speech_pending or (was_pending and result.status != ItemStatus.DONE)
            item.status = result.status
            item.filepath = result.filepath
            item.extra_files = result.extra_files
            # Video je postojao, ali je titl iz govora tek sada napravljen: poruka o titlu, ne „Već preuzeto".
            item.message = MESSAGE_EXISTS if result.already_existed and not was_pending else result.message
            if result.status == ItemStatus.FAILED:
                self._note_error(result.message or "")
            if result.filepath and os.path.isfile(result.filepath):
                self._sizes[item_id] = os.path.getsize(result.filepath)
            if result.height:
                self._heights[item_id] = result.height
            if result.status == ItemStatus.DONE and result.filepath:
                self._report_save(store.append_history(item, store.history_path(self._data_dir),
                                                       self._sizes.get(item_id)))
                if not result.already_existed:
                    self._support.count_download(time.time())
                    self._record_achievements(item, result)
                    self._record_recap(item)
            if item_id in self._remove_when_done:
                self._remove_when_done.discard(item_id)
                self._remove_item(item_id)
            else:
                self._refresh_row(item)
                if result.speech_subtitle and self._subtitles_burn and result.status == ItemStatus.DONE:
                    # Titl iz govora se upisuje u sliku tek kad ga korisnik pregleda (može imati grešaka).
                    self._speech_reviews.append((item_id, result.speech_subtitle))
                    QTimer.singleShot(0, self._next_speech_review)
            if result.status != ItemStatus.CANCELLED:
                self._note_paced_finish(item)  # razmak ili predah prije sljedećeg sa istog sajta
        self._save_queue()
        self._start_next()
        self._check_batch_done()
        self._maybe_remind_support()

    @staticmethod
    def _track_partials(item: QueueItem, result: DownloadResult) -> None:
        """Prekinuto ili pukla veza: dijelovi se pamte (nastavak od mjesta prekida). Gotovo ili druga greška: ostaci
        ranijih pokušaja (npr. u drugom formatu) se brišu; sam gotov fajl nikad."""
        item.partials = tuple(dict.fromkeys((*item.partials, *result.partials)))
        if result.status == ItemStatus.DONE or (result.status == ItemStatus.FAILED and not result.partials):
            remove_partials(item.partials, keep=result.filepath)
            item.partials = ()

    def _next_speech_review(self) -> None:
        """Jedan po jedan pregled titla iz govora; preuzimanja za to vrijeme rade dalje."""
        if self._speech_reviewing or not self._speech_reviews:
            return
        item_id, subtitle = self._speech_reviews.pop(0)
        item = self._queue.get(item_id)
        if item is None or not item.filepath or not os.path.isfile(item.filepath):
            QTimer.singleShot(0, self._next_speech_review)
            return
        from .speech_dialogs import review_and_burn

        self._speech_reviewing = True
        try:
            outcome = review_and_burn(self, item.filepath, subtitle, item.duration)
        finally:
            self._speech_reviewing = False
        item = self._queue.get(item_id)
        if item is not None:
            if outcome == "failed":
                item.message = MESSAGE_BURN_FAILED
            if item.filepath and os.path.isfile(item.filepath):
                self._sizes[item_id] = os.path.getsize(item.filepath)
            self._refresh_row(item)
            self._save_queue()
        QTimer.singleShot(0, self._next_speech_review)

    def _batch_fraction(self) -> float:
        waiting = 0
        if self._running:
            waiting = sum(1 for item in self._queue.items()
                          if item.status == ItemStatus.WAITING and item.id not in self._batch)
        total = len(self._batch) + waiting
        return sum(self._batch.values()) / total if total else 0.0

    def _update_taskbar(self) -> None:
        if self._batch and (self._download_jobs or self._running):
            self._taskbar.set(self._batch_fraction())

    def _check_batch_done(self) -> None:
        """Kad ništa više ne radi (ni ponovni pokušaj ne čeka): traka zadataka se čisti, stiže obavještenje."""
        if not self._batch or self._download_jobs or self._running:
            return
        items = [self._queue.get(item_id) for item_id in self._batch]
        if any(item is not None and item.status == ItemStatus.WAITING and item.message in (MESSAGE_RETRY, MESSAGE_PAUSE)
               for item in items):
            return
        done = [item for item in items if item is not None and item.status == ItemStatus.DONE]
        failed = sum(1 for item in items if item is not None and item.status == ItemStatus.FAILED)
        stopped = self._batch_stopped
        playlists = {}  # podfolder liste -> [uspjelo, ukupno]; stavke iste liste dijele podfolder s njenim imenom
        for item in items:
            if item is not None and item.subfolder and not item.channel_folder:
                counts = playlists.setdefault(item.subfolder, [0, 0])
                counts[0] += item.status == ItemStatus.DONE
                counts[1] += 1
        if not stopped:
            for ok, total in playlists.values():
                self._achievements.record_playlist(ok, total)
            self._note_batch_success(done, items)  # „Gotovo: 50/50 videa" (gui_pause.py)
            self._note_batch_partial(items)  # „Sačuvano 18 od 20" i „Ponovi neuspjele (2)" (gui_pause.py)
        self._batch.clear()
        self._taskbar.clear()
        if self._scheduled_batch:  # noćno preuzimanje je gotovo: računar opet smije zaspati
            self._scheduled_batch = False
            self._set_awake(self._scheduled_at is not None)
        if not stopped and (done or failed):
            self._when_done(done)
        if stopped or not self._notify_done or not (done or failed):
            return
        if self.isActiveWindow() and not self.isMinimized():
            return  # korisnik gleda u prozor: kartice već sve pokazuju
        if len(done) == 1 and not failed:
            title, body = tr("notify.done_one"), done[0].title
        else:
            title = tr("notify.done_many")
            body = tr("notify.summary", done=len(done), failed=failed) if failed else \
                tr("notify.summary_ok", done=len(done))
        QApplication.alert(self)  # dugme u traci zadataka zatreperi
        self._notifier(title, body)

    def _when_done(self, done: list) -> None:
        """Meni Preuzimanja → „Kad se sve preuzme": otvori folder (zadnji fajl označen) i/ili ugasi računar."""
        if self._open_when_done and done:
            if done[-1].filepath and os.path.exists(done[-1].filepath):
                reveal(done[-1].filepath)
            else:
                self._open_folder()
        if self.shutdown_when_done_action.isChecked():
            self.shutdown_when_done_action.setChecked(False)  # jednom: sljedeća preuzimanja ne gase računar
            countdown = ShutdownCountdown(self._power_off, self)
            countdown.finished.connect(
                lambda _result: countdown.fired or self._set_status(tr("status.shutdown_cancelled")))
            self._shutdown_countdown = countdown
            self._bring_to_front()
            countdown.start()

    # ---------- zakazani početak ----------

    def _toggle_schedule(self) -> None:
        if self._scheduled_at is not None:
            self.cancel_schedule()
            return
        chosen = self._ask_start_time(self, parse_time(self._settings.value("schedule_time", "", type=str)))
        if chosen:
            self.schedule_start(*chosen)

    def schedule_start(self, hour: int, minute: int) -> None:
        """Sve što čeka (i što se do tada doda) kreće u hour:minute; danas ili, ako je prošlo, sutra."""
        now = self._now()
        self._scheduled_at = next_start(now, hour, minute)
        self._settings.setValue("schedule_time", f"{hour:02d}:{minute:02d}")
        self._schedule_timer.start()
        self._set_awake(True)
        self._show_schedule()
        self._set_status(describe(self._scheduled_at, now))

    def cancel_schedule(self) -> None:
        if self._scheduled_at is None:
            return
        self._scheduled_at = None
        self._schedule_timer.stop()
        self._set_awake(self._scheduled_batch)
        self._show_schedule()
        self._set_status(tr("status.schedule_cancelled"))

    def _check_schedule(self) -> None:
        if self._scheduled_at is None or self._now() < self._scheduled_at:
            return
        self._scheduled_at = None
        self._schedule_timer.stop()
        self._show_schedule()
        if self._closing:
            return
        self._start_all()
        self._scheduled_batch = self._running or self._start_when_read
        if self._scheduled_batch:
            self._set_status(tr("status.schedule_started"))
        else:
            self._set_awake(False)  # nije bilo ničega za preuzimanje (poruka o tome ostaje)

    def _show_schedule(self) -> None:
        at = self._scheduled_at
        self.schedule_action.setText(tr("menu.schedule_cancel", time=at.strftime("%H:%M")) if at
                                     else tr("menu.schedule"))

    def _set_awake(self, enabled: bool) -> None:
        if enabled == self._awake:
            return
        self._awake = enabled
        with contextlib.suppress(Exception):  # bez toga zakazivanje i dalje radi dok je računar budan
            self._keep_awake(enabled)

    def _show_notification(self, title: str, body: str) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if self._tray is None:
            self._tray = QSystemTrayIcon(self.windowIcon() or QApplication.windowIcon(), self)
            self._tray.setToolTip("Video Download")
            self._tray.messageClicked.connect(self._bring_to_front)
            self._tray.activated.connect(lambda _reason: self._bring_to_front())
        self._tray.show()
        self._tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, 8000)
        # Ikonica u sistemskoj traci treba samo za obavještenje; poslije se sklanja.
        QTimer.singleShot(15000, lambda: self._tray is not None and self._tray.hide())

    @Slot()
    def _toggle_running(self) -> None:
        if self._download_jobs or self._running or self._probe_jobs or self._convert_jobs:
            self._stop_all()
        else:
            self._start_all()

    @Slot()
    def _start_all(self) -> None:
        if self._queue.next_waiting() is None:
            if self._probe_jobs:
                self._start_when_read = True
                self._set_status(tr("status.start_after_read"))
                return
            self._set_status(tr("status.nothing_to_download"))
            return
        self._running = True
        self._set_status("")
        self._confirm_adult([item for item in self._queue.items() if item.status == ItemStatus.WAITING])
        self._start_next()

    def _cancel_active(self, item_id: int | None = None) -> bool:
        """Prekida jedno preuzimanje (ili sva). True kad je posao napušten jer još nije počeo."""
        jobs = [self._download_jobs[item_id]] if item_id in self._download_jobs else \
            (list(self._download_jobs.values()) if item_id is None else [])
        abandoned = False
        for job in jobs:
            job.cancel()
            if job.started:
                continue  # preuzimanje je počelo: nit sama prekida i briše svoje fajlove
            # Još se čitaju informacije o videu; na to se ne može uticati, pa se posao napušta.
            for signal in (job.progress, job.finished):
                with contextlib.suppress(RuntimeError):
                    signal.disconnect()
            self._download_jobs.pop(job.item_id, None)
            self._on_download_finished(job.item_id, DownloadResult(ItemStatus.CANCELLED))
            abandoned = True
        return abandoned

    def _cancel_probes(self) -> None:
        for job in list(self._probe_jobs.values()):
            job.cancel()
            # Zakašnjeli odgovor otkazanog čitanja ne smije stići do prozora (ni do novog pokušaja),
            # a njegovi linkovi odmah smiju ponovo u red.
            for signal in (job.probed, job.failed, job.finished):
                with contextlib.suppress(RuntimeError, TypeError):
                    signal.disconnect()
            self._probing.difference_update(job.urls)
        self._probe_jobs.clear()

    def _auto_retry(self, item: QueueItem, result: DownloadResult) -> bool:
        """Veza pukne usred preuzimanja češće nego što se misli; stavka se sama vraća u red."""
        if result.status != ItemStatus.FAILED or not is_network_error(result.message or ""):
            return False
        if item.auto_retries >= MAX_AUTO_RETRIES or item.id in self._remove_when_done:
            return False
        item.auto_retries += 1
        item.status = ItemStatus.WAITING
        item.message = MESSAGE_RETRY
        # Rok važi za SVE puteve pokretanja: i kad se oslobodi mjesto završetkom drugog posla.
        self._retry_at[item.id] = time.monotonic() + AUTO_RETRY_DELAY_MS / 1000
        self._refresh_row(item)
        self._set_status(tr("row.retrying"))
        QTimer.singleShot(AUTO_RETRY_DELAY_MS, lambda: self._retry_after_drop(item.id))
        self._update_controls()
        return True

    def _retry_with_id_name(self, item: QueueItem, result: DownloadResult) -> bool:
        """„Već preuzeto", a istorija kaže da taj fajl pripada DRUGOM linku (šablon imena bez ID-a,
        dva videa istog naslova): isti posao se ponovi s ID-om u imenu umjesto lažnog „već preuzeto"."""
        if not result.already_existed or not result.filepath or item.force_id_name:
            return False
        if self._name_template == DEFAULT_NAME_TEMPLATE or item.filename_title:
            return False  # ID (ili otisak toka) je već u imenu: postojeći fajl je stvarno taj video
        owner = next((entry.url for entry in store.load_history(store.history_path(self._data_dir))
                      if entry.filepath == result.filepath), None)
        if owner == item.url:
            return False
        # Vlasnik je drugi link ILI nepoznat (istorija obrisana ili prestara): ne tvrditi „već preuzeto" za
        # možda tuđi fajl — preuzeti s ID-om u imenu. Najgore je duplikat, nikad pogrešno „već preuzeto".
        item.force_id_name = True
        item.status = ItemStatus.WAITING
        item.message = ""
        self._refresh_row(item)
        self._manual.insert(0, item.id)
        self._start_next()
        return True

    def _retry_after_drop(self, item_id: int) -> None:
        self._retry_at.pop(item_id, None)  # rok je prošao (tajmer može kasniti ili žuriti par ms)
        if self._closing:
            return
        item = self._queue.get(item_id)
        if item is None or item.status != ItemStatus.WAITING or item.message != MESSAGE_RETRY:
            return  # u međuvremenu obrisano, ručno pokrenuto ili zaustavljeno
        self._manual.append(item_id)
        self._start_next()

    @Slot()
    def _stop_all(self) -> None:
        self._running = False
        self._start_when_read = False
        for item in self._queue.items():
            item.adult_ok = False  # svaki novi početak 18+ sadržaja ponovo traži potvrdu
        self._manual.clear()
        self._retry_at.clear()
        for item in self._queue.items():
            if item.status == ItemStatus.WAITING and item.message == MESSAGE_RETRY:
                item.message = ""
                item.auto_retries = MAX_AUTO_RETRIES  # zaustavljeno ručno: bez daljeg ponavljanja
                self._refresh_row(item)
        self._cancel_probes()
        self._stop_pauses()
        self._batch_stopped = True  # ručno zaustavljeno: bez obavještenja „sve je gotovo"
        for job in list(self._convert_jobs.values()):
            job.cancel()  # i pretvaranje u MP3: „Zaustavi" znači zaustavi SVE što radi
        if self._download_jobs:
            self._set_status(tr("status.stopping"))
            self._cancel_active()
        self._check_batch_done()
        self._update_controls()

    @Slot(int)
    def _on_row_action(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if item is None:
            return
        if item.status == ItemStatus.ACTIVE:
            self._cancel_active(item_id)
            return
        if item.status == ItemStatus.DONE:
            converted = item.convert_path if item.convert_path and os.path.isfile(item.convert_path) else None
            if item.filepath and item.extra_files:
                # Video (i MP3), titlovi i folder poglavlja označeni zajedno (Codexov pregled 6.12.2026).
                reveal_all([converted or item.filepath, item.filepath, *item.extra_files])
            else:
                reveal(converted or item.filepath or _item_folder(item))
            return
        if not self._confirm_adult([item]):
            return
        if item.status in (ItemStatus.FAILED, ItemStatus.CANCELLED):
            self._queue.retry(item_id)
            self._refresh_row(item)
        self._retry_at.pop(item_id, None)  # korisnik je sam kliknuo: kreće odmah
        if self._running:
            self._queue.move_to_front(item_id)
        else:
            self._manual.append(item_id)
        self._start_next()

    @Slot(int)
    def _on_row_convert(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if item is None or item_id in self._convert_jobs or not convert.is_convertible(item.filepath):
            return
        item.convert_state, item.convert_message = "running", ""
        self._refresh_row(item)
        job = ConvertJob(item_id, item.filepath, item.duration, self._convert_fn)
        job.progress.connect(self._on_convert_progress)
        job.finished.connect(self._on_convert_finished)
        self._convert_jobs[item_id] = job
        self._update_controls()  # dok traje konverzija, glavno dugme nudi „Zaustavi"
        job.start()

    @Slot(int, object)
    def _on_convert_progress(self, item_id: int, fraction) -> None:
        row = self._rows.get(item_id)
        if row is not None:
            percent = f" {round(fraction * 100)} %" if fraction is not None else ""
            row.show_progress(tr("row.converting") + percent, fraction, "audio")

    @Slot(int, object, str)
    def _on_convert_finished(self, item_id: int, path, error: str) -> None:
        job = self._convert_jobs.pop(item_id, None)
        if job is not None:
            job.deleteLater()
        item = self._queue.get(item_id)
        if item is None:
            return
        if not path and job is not None and job.cancelled:
            item.convert_state, item.convert_message = "", ""  # ručno zaustavljeno: nije greška, MP3 se može ponoviti
        elif path:
            item.convert_state, item.convert_path = "done", path
            mp3 = dataclasses.replace(item, filepath=path)
            self._report_save(store.append_history(mp3, store.history_path(self._data_dir), os.path.getsize(path)))
        else:
            item.convert_state, item.convert_message = "failed", error
            self._note_error(error)
        row = self._rows.get(item_id)
        if row is not None:
            row.progress.hide()
        self._refresh_row(item)
        self._update_controls()  # glavno dugme više ne nudi „Zaustavi" kad je ovo bio zadnji posao

    @Slot(int)
    def _on_row_play(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if item is None or not item.filepath or not os.path.isfile(item.filepath):
            self._set_status(tr("status.file_missing"))
            return
        play_file(item.filepath)

    @Slot(int)
    def _on_row_remove(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if item is None:
            return
        job = self._convert_jobs.pop(item_id, None)
        if job is not None:
            job.cancel()
        if item.status == ItemStatus.ACTIVE:
            self._remove_when_done.add(item_id)
            self._cancel_active(item_id)
            return
        self._remove_item(item_id)

    @Slot(int, QPoint)
    def _on_row_format(self, item_id: int, position: QPoint) -> None:
        item = self._queue.get(item_id)
        if item is None or item.status == ItemStatus.ACTIVE:
            return
        menu = QMenu(self)
        group = QActionGroup(menu)
        for preset in PRESETS:
            action = QAction(preset.label, menu, checkable=True)
            action.setChecked(preset.key == item.preset_key)
            action.setData(preset.key)
            group.addAction(action)
            menu.addAction(action)
        menu.addSeparator()
        section_action = menu.addAction(tr("row.section"))
        remove_section = menu.addAction(tr("row.section_remove")) if item.section else None
        chosen = menu.exec(position)
        if chosen is None:
            return
        if chosen is section_action:
            self._ask_section(item_id)
        elif chosen is remove_section:
            self.set_item_section(item_id, None)
        else:
            self.set_item_preset(item_id, chosen.data())

    def set_item_preset(self, item_id: int, preset_key: str) -> None:
        if self._queue.set_preset(item_id, preset_key):
            self._sizes.pop(item_id, None)
            self._refresh_row(self._queue.get(item_id))

    @Slot()
    def _retry_failed(self) -> None:
        self._retry_items([item.id for item in self._queue.items()])

    def _retry_items(self, item_ids) -> None:
        """Ponovo u red samo navedene stavke koje nisu uspjele ili su zaustavljene (ostale se ne diraju)."""
        retried = []
        for item_id in item_ids:
            item = self._queue.get(item_id)
            if item is not None and self._queue.retry(item_id):
                self._refresh_row(item)
                self._manual.append(item_id)
                retried.append(item)
        self._confirm_adult(retried)
        self._start_next()

    @Slot()
    def _clear_finished(self) -> None:
        # Red čije se pretvaranje u MP3 još radi ostaje: inače rezultat ne bi stigao u istoriju.
        for item_id in self._queue.clear_finished(keep=set(self._convert_jobs)):
            self._drop_row(item_id)
        self._update_controls()

    @Slot()
    def _remove_all(self) -> None:
        # Red koji se preuzima ili pretvara u MP3 ostaje dok ne završi: inače bi posao radio bez reda,
        # a MP3 ne bi stigao u istoriju. Pojedinačno „×" na redu to namjerno prekida.
        busy = set(self._convert_jobs)
        for item in self._queue.items():
            if item.status != ItemStatus.ACTIVE and item.id not in busy:
                self._remove_item(item.id)

    # ---------- redovi ----------

    def _append_row(self, item: QueueItem) -> None:
        row = QueueRow(item)
        row.action_clicked.connect(self._on_row_action)
        row.play_clicked.connect(self._on_row_play)
        row.convert_clicked.connect(self._on_row_convert)
        row.remove_clicked.connect(self._on_row_remove)
        row.format_clicked.connect(self._on_row_format)
        self._rows[item.id] = row
        self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
        if item.thumbnail:
            self._load_thumbnail(item.id, item.thumbnail)
        self._update_controls()
        self._schedule_save()

    def _refresh_row(self, item: QueueItem | None) -> None:
        if item is None:
            return
        row = self._rows.get(item.id)
        if row is not None:
            row.update_item(item, self._sizes.get(item.id), self._heights.get(item.id))
        self._update_controls()
        self._schedule_save()

    def _schedule_save(self) -> None:
        """Red se sam sačuva kratko poslije izmjene (dodavanje, brisanje, format, stanje), da pad programa
        ili nestanak struje ne izgubi nove linkove niti vrati obrisane."""
        if not self._closing:
            self._save_timer.start()

    def _remove_item(self, item_id: int) -> None:
        item = self._queue.get(item_id)
        if self._queue.remove(item_id):
            if item is not None and item.partials:
                remove_partials(item.partials, keep=item.filepath)  # uklonjeno: sačuvani dijelovi više ne trebaju
            self._drop_row(item_id)
        self._update_controls()

    def _drop_row(self, item_id: int) -> None:
        self._retry_at.pop(item_id, None)
        self._schedule_save()
        self._sizes.pop(item_id, None)
        self._heights.pop(item_id, None)
        row = self._rows.pop(item_id, None)
        if row is not None:
            self.rows_layout.removeWidget(row)
            row.deleteLater()

    def _load_thumbnail(self, item_id: int, url: str) -> None:
        cached = self._thumbnail_cache.get(url)
        if cached is not None:
            self._thumbnail_cache.move_to_end(url)
            self._set_row_thumbnail(item_id, cached)
            return
        waiters = self._thumbnail_waiters.setdefault(url, [])
        waiters.append(item_id)
        if len(waiters) == 1:
            self._thumbnails.request(url)

    @Slot(str, QImage)
    def _on_thumbnail(self, url: str, image: QImage) -> None:
        pixmap = QPixmap.fromImage(image.scaled(192, 108, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                Qt.TransformationMode.SmoothTransformation))
        self._thumbnail_cache[url] = pixmap
        while len(self._thumbnail_cache) > THUMBNAIL_CACHE_MAX:  # duga lista ne drži sve sličice u memoriji
            self._thumbnail_cache.popitem(last=False)
        for item_id in self._thumbnail_waiters.pop(url, []):
            self._set_row_thumbnail(item_id, pixmap)

    def _set_row_thumbnail(self, item_id: int, pixmap: QPixmap) -> None:
        row, item = self._rows.get(item_id), self._queue.get(item_id)
        if row is not None:
            row.thumbnail.set_pixmap(adult_thumbnail(pixmap) if item is not None and item.adult else pixmap)
            self.now_panel.set_pixmap(item_id, row.thumbnail._pixmap)

    def _confirm_adult(self, items) -> bool:
        """Sadržaj 18+ kreće tek uz potvrdu, pri svakom preuzimanju. True = sve iz `items` smije krenuti."""
        pending = [item for item in items if _needs_adult_ok(item)]
        if not pending:
            return True
        if self._ask_adult(pending):
            for item in pending:
                item.adult_ok = True
            return True
        self._set_status(tr("adult.skipped"))
        return False

    def _ask_adult_dialog(self, items) -> bool:
        box = QMessageBox(QMessageBox.Icon.Warning, tr("adult.title"),
                          tr("adult.one", title=items[0].title) if len(items) == 1 else tr("adult.many", count=len(items)),
                          parent=self)
        confirm = box.addButton(tr("adult.confirm"), QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton(tr("adult.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)  # Enter ne potvrđuje slučajno
        box.exec()
        return box.clickedButton() is confirm

    @Slot()
    def _open_folder(self) -> None:
        os.makedirs(self._output_dir, exist_ok=True)
        reveal(self._output_dir)

    # ---------- stanje ----------

    def _update_controls(self) -> None:
        items = self._queue.items()
        waiting = sum(item.status == ItemStatus.WAITING for item in items)
        done = sum(item.status == ItemStatus.DONE for item in items)
        failed = sum(item.status in (ItemStatus.FAILED, ItemStatus.CANCELLED) for item in items)
        # Čitanje linkova i pretvaranje u MP3 su takođe posao u toku: dugme mora nuditi „Zaustavi".
        busy = bool(self._download_jobs) or self._running or bool(self._probe_jobs) or bool(self._convert_jobs)

        self.stack.setCurrentIndex(1 if items else 0)
        # Kartice za filter: broj po stanju (samo stavke koje odgovaraju pretrazi), a ostali redovi se sakriju.
        query = self.filter_bar.search_text
        found = [item for item in items if search_matches(item, query)]
        counts = {key: sum(filter_matches(key, item.status) for item in found) for key in FILTERS}
        self.filter_bar.set_counts(counts)
        self.filter_bar.setVisible(bool(items))
        shown = 0
        for item in items:
            row = self._rows.get(item.id)
            if row is not None:
                visible = item in found and filter_matches(self.filter_bar.current, item.status)
                row.setVisible(visible)
                shown += visible
        searching = bool(query.strip()) and shown == 0
        self.no_match.setText(tr("filter.no_match", text=query.strip()) if searching else "")
        self.no_match.setVisible(searching)
        if busy:
            self.download_button.setText(tr("toolbar.stop"))
            self.download_button.setIcon(icon("stop"))
            self.download_button.setEnabled(True)
            set_state(self.download_button, "stop")
        else:
            self.download_button.setText(tr("toolbar.download"))
            self.download_button.setIcon(icon("download"))
            self.download_button.setEnabled(waiting > 0)
            set_state(self.download_button, "start")
        self.start_action.setEnabled(not busy and waiting > 0)
        self.stop_action.setEnabled(busy)
        self.retry_failed_action.setEnabled(failed > 0)
        self.clear_action.setEnabled(done > 0)
        self.remove_all_action.setEnabled(any(item.status != ItemStatus.ACTIVE for item in items))

        parts = []
        if self._download_jobs:
            parts.append(tr("summary.active", count=len(self._download_jobs)))
        if waiting:
            parts.append(tr("summary.waiting", count=waiting))
        if done:
            parts.append(tr("summary.done", count=done))
        if failed:
            parts.append(tr("summary.failed", count=failed))
        self.summary_label.setText(" · ".join(parts))
        self._update_now_panel(items, waiting)

    def _update_now_panel(self, items, waiting: int) -> None:
        """Kartica „Sada preuzima" (prvi aktivni video u redu) i statusna traka: zaštita od blokade, danas."""
        active = next((item for item in items if item.status == ItemStatus.ACTIVE), None)
        if active is None:
            self.now_panel.clear()
        else:
            row = self._rows.get(active.id)
            pixmap = row.thumbnail._pixmap if row is not None else None
            self.now_panel.show_item(active, pixmap, waiting)
            if row is not None and self.filter_bar.current in ("all", "active"):
                row.setVisible(False)  # isti video je gore u kartici; lista ispod je „Sljedeće"
                if all(other.isHidden() for other in self._rows.values()):
                    self.stack.setCurrentIndex(2)  # ništa drugo za prikaz: poziv umjesto prazne liste
        on = self._pacer.enabled
        self.shield_label.setText(("🛡 " if on else "⚠ ") + tr("status.pacing_on" if on else "status.pacing_off"))
        set_state(self.shield_label, "" if on else "off")
        count, size = self._recap.today(datetime.date.today())
        self.today_label.setText(tr("status.today", count=count, size=format_size(size)) if count else "")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "now_panel"):
            self.now_panel.set_compact(self.height() < COMPACT_BELOW)  # nizak prozor: sažeta kartica
            self._sync_min_height()

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.LayoutRequest and watched is self.centralWidget():
            QTimer.singleShot(0, self._sync_min_height)  # pošto raspored obradi promjenu (traka, kartica…)
        return super().eventFilter(watched, event)

    def _sync_min_height(self) -> None:
        """Najmanja visina prozora = ono što raspored zaista traži pri ovoj širini. Qt je sam računa bez prelamanja
        teksta, pa traka s tekstom u dva reda ostane bez mjesta i raspored zgnječi najveću karticu."""
        central = self.centralWidget()
        if central is None or not self.isVisible() or self._closing:
            return
        layout = central.layout()
        need = layout.minimumSize().height()
        if layout.hasHeightForWidth():
            need = max(need, layout.minimumHeightForWidth(central.width()))
        chrome = self.height() - central.height()  # meni i statusna traka
        height = max(380, need + chrome)
        if height != self.minimumHeight():
            self.setMinimumHeight(height)

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)


    # ---------- zatvaranje ----------

    def _stop_all_jobs(self, wait_seconds: float) -> None:
        """Jedan postupak za sve vrste poslova: prvo SVI dobiju znak za prekid (pa se gase istovremeno),
        zatim se čeka zajednički rok, a ne svaki posao posebno. Posao sam briše svoje privremene
        fajlove tek kad mu se proces ugasi; ranije završeni fajlovi se nikad ne diraju."""
        self._cancel_probes()
        jobs = list(self._download_jobs.values()) + list(self._convert_jobs.values())
        if self._disk_converting():
            jobs.append(self._convert_dialog.job)
        for job in jobs:
            job.cancel()
        deadline = time.monotonic() + wait_seconds
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for job in jobs:
                while time.monotonic() < deadline:
                    job.join(0.05)
                    if not job.is_alive():
                        break
                    QApplication.processEvents()  # prozor se iscrtava dok čeka, ne „zamrzne se"
        finally:
            QApplication.restoreOverrideCursor()

    def closeEvent(self, event) -> None:
        if self._download_jobs or self._convert_jobs or self._disk_converting():  # i nedovršeno pretvaranje
            answer = QMessageBox.question(
                self, tr("close.title"), tr("close.text"))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        # Od ovog trenutka ništa novo ne kreće: ni automatski red, ni „pokreni odmah" (browser, dugme u redu),
        # ni zakazani ponovni pokušaj. Gase se samo poslovi koji već rade.
        self._closing = True
        self._running = False
        self._start_when_read = False
        self._manual.clear()
        self._retry_at.clear()
        self._save_timer.stop()
        self._schedule_timer.stop()
        self._scheduled_at = None
        self._set_awake(False)
        self._stop_all_jobs(CLOSE_WAIT_SECONDS)
        self._save_settings()
        self._save_queue()
        self._taskbar.clear()
        if self._tray is not None:
            self._tray.hide()
        if self._follows_system:
            with contextlib.suppress(RuntimeError):
                QApplication.instance().styleHints().colorSchemeChanged.disconnect(self._on_system_scheme)
            self._follows_system = False
        # Prozor se gasi: signal clipboarda više ne smije stizati.
        self._unhook_clipboard()
        event.accept()


def _item_folder(item: QueueItem) -> str:
    folder = Path(item.output_dir)
    if item.subfolder:
        folder /= safe_folder_name(item.subfolder)
    return str(folder)


def _settings() -> QSettings:
    # VIDEODL_DATA_DIR odvaja podešavanja (npr. za testove) od korisnikovih u registry-ju.
    if os.environ.get("VIDEODL_DATA_DIR"):
        return QSettings(str(data_dir() / "settings.ini"), QSettings.Format.IniFormat)
    return QSettings("VideoDownload", "VideoDownload")


def _tool_version(path: str | None) -> str | None:
    """Prvi red `-version`: iz izvještaja se vidi koji je build ušao u paket."""
    if not path:
        return None
    try:
        result = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=20,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        return None
    return (result.stdout.splitlines() or [""])[0][:120] or None


def _signing_works() -> bool:
    """Provjera potpisa radi i u spakovanom programu (bez nje ažuriranje odbija svaki instaler)."""
    try:
        from Cryptodome.PublicKey import ECC

        key = ECC.generate(curve="ed25519")
        data = b'{"version":"0"}'
        release_signing.verify_manifest(data, release_signing.sign(data, key).hex(),
                                        (release_signing.public_key_hex(key),))
        return all(len(bytes.fromhex(public)) == 32 for public in release_signing.PUBLIC_KEYS)
    except Exception:  # noqa: BLE001 - self-test samo javlja da ne radi
        return False


def _speech_works() -> bool:
    """Titl iz govora: biblioteke (faster-whisper, CTranslate2, ONNX Runtime) i silero VAD model su u paketu."""
    try:
        from . import speech

        speech._import_engine()
        from faster_whisper.vad import get_vad_model

        get_vad_model()
        import ctranslate2

        return ctranslate2.get_cuda_device_count() >= 0
    except Exception:  # noqa: BLE001 - self-test samo javlja da ne radi
        return False


def _window_works() -> bool:
    """Pravi Qt prozor (platforma, stil, ikone, slike) se može napraviti i prikazati: paket nije previše očišćen."""
    try:
        app = QApplication.instance() or QApplication([])
        window = QWidget()
        window.setWindowIcon(icon("plus"))  # crtana ikona (QPainter)
        window.show()
        app.processEvents()
        window.close()
        return QImage(4, 4, QImage.Format.Format_ARGB32).isNull() is False
    except Exception:
        return False


def self_test(report_path: str) -> int:
    """Provjera paketa bez prozora: uvozi, alati i yt-dlp dodaci. Rezultat ide u JSON fajl."""
    import importlib.util
    import json

    ytdlp_update.ensure_ready()  # pozadinska aktivacija preuzetog yt-dlp-a mora završiti prije uvoza
    import yt_dlp

    checks = {
        "version": __version__,
        "yt_dlp": yt_dlp.version.__version__,
        "yt_dlp_store": str(ytdlp_update.store_dir()),
        "ffmpeg": find_tool("ffmpeg"),
        "ffmpeg_build": _tool_version(find_tool("ffmpeg")),
        "ffprobe": find_tool("ffprobe"),
        "node": find_tool("node"),
        "yt_dlp_ejs": importlib.util.find_spec("yt_dlp_ejs") is not None,
        "curl_cffi": importlib.util.find_spec("curl_cffi") is not None,
        "speech": _speech_works(),
        "extension_manifest": (extension_dir() / "manifest.json").is_file(),
        "languages": sorted(LANGUAGES),
        "update_signing": _signing_works(),
        "window": _window_works(),
    }
    ok = all(checks[key] for key in ("ffmpeg", "ffprobe", "node", "yt_dlp_ejs", "curl_cffi", "speech",
                                     "extension_manifest", "update_signing", "window"))
    checks["ok"] = ok
    Path(report_path).write_text(json.dumps(checks, indent=2), encoding="utf-8")
    return 0 if ok else 1


def main() -> int:
    args = sys.argv[1:]
    if args[:1] == ["--self-test"] and len(args) == 2:
        return self_test(args[1])
    if args[:1] == ["--uninstall-browser"]:
        # Deinstaler: ukloni registraciju za Chrome/Edge (HKCU) i generisane fajlove hosta.
        uninstall_native_host()
        return 0

    # Druga instanca samo podigne prozor prve (npr. dvoklik na pokreni.bat dok aplikacija radi).
    running = find_running_app()
    if running is not None:
        with contextlib.suppress(OSError):
            call_app(running, "POST", "/focus")
        return 0

    mark_running()
    from .browser import remove_stale_cookie_files

    remove_stale_cookie_files()  # zaostali kolačići od naglog prekida ranijeg pokretanja
    app = QApplication(sys.argv)
    app.setApplicationName("Video Download")
    app.setWindowIcon(QIcon(str(extension_dir() / "icons" / "icon128.png")))
    if runtime.IS_LINUX:
        app.setDesktopFileName(runtime.LINUX_DESKTOP_ID)  # ikona i ime na traci zadataka (Wayland)
    apply_theme(app)
    window = MainWindow(settings=_settings(), check_updates_on_start=updater.is_installed_app())

    problems = []
    bridge = BridgeServer(window.browser_request.emit, window.focus_requested.emit)
    try:
        bridge.start()
    except OSError as exc:
        problems.append(tr("startup.bridge", error=exc))
    try:
        # Prenosiva verzija ne preuzima vezu s browserom od instaliranog Video Downloada.
        portable = runtime.portable_dir()
        if portable is None or portable_may_register(portable):
            install_native_host()
    except TemporaryLocationError:
        # Mac: pokrenut iz .dmg-a ili iz Downloads — veza s pretraživačem bi nestala kad se program zatvori.
        problems.append(tr("mac.move_to_applications"))
        QTimer.singleShot(0, lambda: QMessageBox.information(window, "Video Download", tr("mac.move_to_applications")))
    except OSError as exc:
        problems.append(tr("startup.register", error=exc))
    appimage = runtime.linux_appimage()
    if appimage is not None:
        with contextlib.suppress(OSError):
            runtime.user_extension_dir()  # nova verzija dodatka za Chrome poslije ažuriranja
        with contextlib.suppress(OSError):
            runtime.install_linux_menu_entry(appimage, extension_dir() / "icons" / "icon128.png")
    if problems:
        window._set_status(tr("startup.warning", problems="; ".join(problems)))

    window.show()
    try:
        return app.exec()
    finally:
        bridge.stop()
