"""Widgeti glavnog prozora: prazan ekran za lijepljenje linka i red preuzimanja."""

import os
import re
import sys
import unicodedata
import zlib

from PySide6.QtCore import (
    QEasingCurve, QElapsedTimer, QPoint, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal,
)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from . import theme
from .i18n import (
    MESSAGE_BURN_FAILED, MESSAGE_DRM, MESSAGE_EXISTS, MESSAGE_LIVE, MESSAGE_NO_OUTPUT, MESSAGE_NO_SUBS, MESSAGE_NOT_MEDIA,
    MESSAGE_PAUSE, MESSAGE_RETRY, MESSAGE_SPEECH, MESSAGE_SPEECH_FAILED,
    decimal, tr,
)
from .icons import icon
from .jobs import ItemStatus, QueueItem
from .presets import format_section, get_preset


# Boje trake napretka po fazi (Ahmedov izbor, varijanta 4).
PROGRESS_COLORS = {"video": "#1e88e5", "audio": "#8e24aa", "work": "#8e24aa", "done": "#43a047"}


def format_duration(seconds: float | None) -> str:
    if not seconds:
        return ""
    minutes, secs = divmod(int(round(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def estimated_size(item) -> int | None:
    """Procjena za izabrani format (sizes.py); za isječak srazmjerno njegovoj dužini."""
    size = item.size_estimates.get(item.preset_key) if item.size_estimates else None
    if not size:
        return None
    if item.section:
        if not item.duration:
            return None
        start, end = item.section
        return int(size * max(0.0, min(end, item.duration) - start) / item.duration) or None
    return size


def format_size(size: int | None) -> str:
    if not size:
        return ""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return decimal(f"{value:.0f} {unit}" if unit in ("B", "KB") else f"{value:.1f} {unit}")
        value /= 1024
    raise AssertionError("nedostižno")


# Najčešće greške yt-dlp-a (engleski, tehnički) → razumljiva poruka na jeziku programa. Redoslijed je bitan:
# „potvrdi da nisi robot" i „samo punoljetni" su i one „sign in", pa idu prije opšte prijave.
_FRIENDLY_ERRORS = (
    ("cookies", re.compile(r"failed to decrypt with dpapi|could not copy .{0,40}cookie database|cookies? database"
                           r"|could not find .{0,30}cookies|failed to load cookies|app.bound encryption", re.I)),
    ("bot", re.compile(r"confirm you.?re not a bot|not a robot", re.I)),
    ("age", re.compile(r"confirm your age|age[- ]restricted|inappropriate for some users", re.I)),
    ("private", re.compile(r"private video|video is private", re.I)),
    ("geo", re.compile(r"available in your country|geo[- ]?restrict|blocked in your country", re.I)),
    ("login", re.compile(r"login required|log in to|log in for|sign in to|registered users|members[- ]only|requires authentication", re.I)),
    ("unavailable", re.compile(r"video unavailable|has been removed|no longer available|video does not exist|HTTP Error 404", re.I)),
    ("forbidden", re.compile(r"HTTP Error 403", re.I)),
    ("rate", re.compile(r"HTTP Error 429|too many requests", re.I)),
    ("format", re.compile(r"requested format is not available", re.I)),
    ("disk", re.compile(r"no space left on device|\[Errno 28\]|not enough space on the disk", re.I)),
    ("permission", re.compile(r"permission denied|\[Errno 13\]|access is denied", re.I)),
    ("unsupported", re.compile(r"unsupported url", re.I)),
    ("network", re.compile(r"unable to download webpage|getaddrinfo failed|name or service not known|timed out"
                           r"|connection (?:reset|refused|aborted)|network is unreachable|remotedisconnected"
                           r"|failed to resolve|temporary failure in name resolution", re.I)),
)


def friendly_error(message: str) -> str | None:
    """Razumljiva poruka za poznatu grešku yt-dlp-a; None ako je greška nepoznata (tada ostaje original)."""
    for key, pattern in _FRIENDLY_ERRORS:
        if pattern.search(message or ""):
            return tr(f"error.friendly.{key}", help=tr("menu.help").replace("&", ""),
                      update=tr("menu.update_ytdlp"))
    return None


def display_message(message: str, friendly: bool = True) -> str:
    """Poruka stavke za prikaz: posebne vrijednosti se prevode, poznate greške yt-dlp-a postaju razumljive
    (friendly=False vraća original, npr. za oblačić i izvještaj o problemu)."""
    if message == MESSAGE_DRM:
        return tr("error.drm")
    if message == MESSAGE_LIVE:
        return tr("error.live")
    if message == MESSAGE_NOT_MEDIA:
        return tr("error.not_media")
    if message == MESSAGE_NO_SUBS:
        return tr("row.no_subs")
    if message == MESSAGE_BURN_FAILED:
        return tr("row.burn_failed")
    if message == MESSAGE_SPEECH:
        return tr("row.speech")
    if message == MESSAGE_SPEECH_FAILED:
        return tr("row.speech_failed")
    if message == MESSAGE_NO_OUTPUT:
        return tr("error.no_output")
    if message == MESSAGE_RETRY:
        return tr("row.retrying")
    if message == MESSAGE_PAUSE:
        return tr("row.paused")
    if message == MESSAGE_EXISTS:
        return tr("row.exists")
    return (friendly and friendly_error(message)) or message


def set_state(widget: QWidget, state: str) -> None:
    # QSS [state="..."] se ponovo primjenjuje tek poslije unpolish/polish.
    widget.setProperty("state", state)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class AnimatedProgress(QWidget):
    """Traka napretka kartice: klizi do novog procenta, preko nje prelazi sjaj, boja pokazuje fazu
    (video plavo, zvuk ljubičasto), dok ffmpeg radi klizi lijevo-desno, a na kraju zazeleni i pulsira.
    Tajmer za animaciju radi samo dok je traka vidljiva i nešto se dešava."""

    BAR = 6  # debljina trake; widget je malo viši zbog pulsa na kraju
    SHINE_MS = 1600
    SLIDE_MS = 1200
    PULSE_MS = 700
    DONE_HOLD_MS = 1100  # koliko zelena traka ostaje vidljiva poslije završetka

    FLOW_MS = 4000  # koliko traje jedan prolaz boja sajta (plava → ljubičasta → roza) kroz traku

    def __init__(self, parent: QWidget | None = None, bar: int | None = None):
        super().__init__(parent)
        if bar is not None:
            self.BAR = bar  # deblja traka u kartici „Sada preuzima"
        self.setFixedHeight(self.BAR + 2)
        self.phase = "video"
        self.indeterminate = False
        self.target = 0.0
        self._value = 0.0
        self._done_at: int | None = None
        self._clock = QElapsedTimer()
        self._clock.start()
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(600)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._slide.valueChanged.connect(self._on_slide)
        self._tick = QTimer(self)
        self._tick.setInterval(33)  # ~30 slika u sekundi
        self._tick.timeout.connect(self._on_tick)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    @property
    def value(self) -> float:
        return self._value

    def set_fraction(self, fraction: float | None, phase: str = "video") -> None:
        self._hide_timer.stop()
        self._done_at = None
        if fraction is None:
            self._slide.stop()
            self.indeterminate = True
            self.phase = "work"
        else:
            fraction = max(0.0, min(1.0, float(fraction)))
            self._slide.stop()
            if self.indeterminate or fraction < self._value:
                self._value = fraction  # poslije klizanja ili novi pokušaj: bez animacije unazad
            self.indeterminate = False
            self.phase = phase
            self.target = fraction
            self._slide.setStartValue(self._value)
            self._slide.setEndValue(fraction)
            self._slide.start()
        self.show()
        self._ensure_ticking()
        self.update()

    def reset(self) -> None:
        self._slide.stop()
        self._hide_timer.stop()
        self._done_at = None
        self._value = self.target = 0.0
        self.indeterminate = False
        self.phase = "video"
        self.update()

    def finish(self) -> None:
        """Gotovo: traka se puni do kraja, zazeleni, kratko pulsira i nestane."""
        if not self.isVisible():
            # Prozor skriven (npr. u sistemskoj traci): bez animacije, ali traka ne smije ostati na gotovom redu.
            self.reset()
            self.hide()
            return
        self._slide.stop()
        self._value = self.target = 1.0
        self.indeterminate = False
        self.phase = "done"
        self._done_at = self._clock.elapsed()
        self._ensure_ticking()
        self._hide_timer.start(self.DONE_HOLD_MS)
        self.update()

    def is_animating(self) -> bool:
        return self._tick.isActive()

    def _ensure_ticking(self) -> None:
        if self.isVisible() and not self._tick.isActive():
            self._tick.start()

    def _on_slide(self, value) -> None:
        self._value = float(value)
        self.update()

    def _on_tick(self) -> None:
        if not self.isVisible():
            self._tick.stop()
            return
        if (self.phase == "done" and self._done_at is not None
                and self._clock.elapsed() - self._done_at > self.PULSE_MS):
            self._tick.stop()  # puls je gotov; zelena traka stoji do skrivanja
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._ensure_ticking()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._tick.stop()
        self._hide_timer.stop()
        if self.phase == "done":
            self.reset()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        width, now = self.width(), self._clock.elapsed()
        thickness = float(self.BAR)
        if self.phase == "done" and self._done_at is not None:
            # Puls: traka se na trenutak podeblja pa vrati.
            t = min(1.0, (now - self._done_at) / self.PULSE_MS)
            thickness += 2.0 * (1.0 - abs(2.0 * t - 1.0))
        top = (self.height() - thickness) / 2
        radius = thickness / 2
        track = QPainterPath()
        track.addRoundedRect(QRectF(0, top, width, thickness), radius, radius)
        painter.fillPath(track, QColor(theme.c("progress_track")))
        color = QColor(PROGRESS_COLORS.get(self.phase, PROGRESS_COLORS["video"]))

        if self.indeterminate:
            segment = width * 0.3
            t = (now % self.SLIDE_MS) / self.SLIDE_MS
            eased = QEasingCurve(QEasingCurve.Type.InOutQuad).valueForProgress(t)
            left = -segment + eased * (width + segment)
            piece = QPainterPath()
            piece.addRoundedRect(QRectF(left, top, segment, thickness), radius, radius)
            painter.setClipPath(track)
            painter.fillPath(piece, color)
            return

        filled = width * self._value
        if filled <= 0:
            return
        bar = QPainterPath()
        bar.addRoundedRect(QRectF(0, top, max(filled, thickness), thickness), radius, radius)
        if self.phase in ("video", "audio"):
            # Boje sajta koje polako teku kroz traku (izgled „Sada i sljedeće", 1.0.9).
            keys = ("accent", "accent2", "accent3") if self.phase == "video" else ("accent2", "accent3", "accent2")
            span = max(width, 120.0)
            shift = ((now % self.FLOW_MS) / self.FLOW_MS) * span * 2
            flow = QLinearGradient(-shift, 0, -shift + span, 0)
            flow.setSpread(QLinearGradient.Spread.ReflectSpread)
            flow.setColorAt(0.0, QColor(theme.c(keys[0])))
            flow.setColorAt(0.5, QColor(theme.c(keys[1])))
            flow.setColorAt(1.0, QColor(theme.c(keys[2])))
            painter.fillPath(bar, flow)
        else:
            painter.fillPath(bar, color)
        if self.phase != "done":
            # Sjaj koji prelazi preko popunjenog dijela: vidi se da preuzimanje radi i kad je sporo.
            shine = 60.0
            x = -shine + ((now % self.SHINE_MS) / self.SHINE_MS) * (filled + shine)
            gradient = QLinearGradient(x, 0, x + shine, 0)
            gradient.setColorAt(0.0, QColor(255, 255, 255, 0))
            gradient.setColorAt(0.5, QColor(255, 255, 255, 150))
            gradient.setColorAt(1.0, QColor(255, 255, 255, 0))
            painter.setClipPath(bar)
            painter.fillRect(QRectF(x, top, shine, thickness), gradient)


class ElidedLabel(QLabel):
    """Jednoredni tekst koji se skraćuje sa „…" umjesto da širi prozor."""

    def __init__(self, text: str = "", parent: QWidget | None = None,
                 mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight):
        super().__init__(text, parent)
        self._mode = mode  # putanje: ElideMiddle, da se vide i disk i zadnji folder
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), self._mode, rect.width())
        painter.drawText(rect, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), text)


# Parovi boja privremene sličice (prigušeni, čitljivi uz bijelo trajanje u obje teme).
PLACEHOLDER_COLORS = (("#3d7a5a", "#2b5a82"), ("#8a3b6b", "#4b3f8f"), ("#8a6a3b", "#8a3b4f"),
                      ("#3b5f8a", "#5b3f8f"), ("#2f7a78", "#3b5f8a"), ("#6b4f8f", "#8a3b6b"))


class Thumbnail(QWidget):
    WIDTH, HEIGHT = 96, 54

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self._pixmap: QPixmap | None = None
        self._duration = ""
        self._colors = PLACEHOLDER_COLORS[0]

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        self.update()

    def has_pixmap(self) -> bool:
        return self._pixmap is not None

    def set_seed(self, text: str) -> None:
        """Boje privremene sličice zavise od naslova: isti video uvijek iste, susjedni redovi različite."""
        self._colors = PLACEHOLDER_COLORS[zlib.crc32((text or "").encode("utf-8")) % len(PLACEHOLDER_COLORS)]
        self.update()

    def set_duration(self, text: str) -> None:
        self._duration = text
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        frame = QPainterPath()
        frame.addRoundedRect(QRectF(self.rect()), 3, 3)
        painter.setClipPath(frame)

        if self._pixmap is not None:
            scaled = self._pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                         Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap((self.width() - scaled.width()) // 2, (self.height() - scaled.height()) // 2, scaled)
        else:
            # Dok prava sličica ne stigne (ili je sajt nema): blagi dvobojni prelaz s kosim prugama, kao na sajtu.
            gradient = QLinearGradient(0, 0, self.width(), self.height())
            gradient.setColorAt(0, QColor(self._colors[0]))
            gradient.setColorAt(1, QColor(self._colors[1]))
            painter.fillRect(self.rect(), gradient)
            painter.setPen(QPen(QColor(255, 255, 255, 22), 6))
            for x in range(-self.height(), self.width() + self.height(), 16):
                painter.drawLine(x, self.height(), x + self.height(), 0)
            cx, cy = self.width() / 2, self.height() / 2
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 70))
            painter.drawEllipse(QRectF(cx - 14, cy - 14, 28, 28))
            play = QPainterPath()
            play.moveTo(cx - 4, cy - 7)
            play.lineTo(cx + 7, cy)
            play.lineTo(cx - 4, cy + 7)
            play.closeSubpath()
            painter.fillPath(play, QColor(255, 255, 255, 230))

        if self._duration:
            font = QFont(self.font())
            font.setPointSizeF(max(font.pointSizeF() - 1.5, 7))
            font.setBold(True)
            painter.setFont(font)
            width = painter.fontMetrics().horizontalAdvance(self._duration) + 8
            badge = QRectF(self.width() - width - 3, self.height() - 16, width, 13)
            painter.fillRect(badge, QColor(0, 0, 0, 190))
            painter.setPen(QColor("white"))
            painter.drawText(badge, int(Qt.AlignmentFlag.AlignCenter), self._duration)


class DropZone(QWidget):
    """Prazan ekran: isprekidan okvir sa strelicom i poziv da se link prevuče ili zalijepi."""

    paste_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("dropZone")
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)

        self.box = _DashedBox()
        layout.addWidget(self.box, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(10)
        self.title = title = QLabel()
        title.setObjectName("dropTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        self.paste_link = QLabel()
        self.paste_link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.paste_link.linkActivated.connect(lambda _href: self.paste_requested.emit())
        layout.addWidget(self.paste_link)
        # Drugi put do preuzimanja: dodatak u browseru (novi korisnik ga često ne zna).
        self.extension_hint = QLabel()
        self.extension_hint.setObjectName("dropHint")
        self.extension_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.extension_hint)
        self.folder_hint = QLabel()
        self.folder_hint.setObjectName("dropHint")
        self.folder_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(14)
        layout.addWidget(self.folder_hint)

        self._folder = ""
        self.retranslate()

    def retranslate(self) -> None:
        self.title.setText(tr("drop.title"))
        self.paste_link.setText(f'<a href="paste" style="color:{theme.c("link")}">{tr("drop.paste")}</a>')
        self.extension_hint.setText(tr("drop.extension"))
        self.folder_hint.setText(tr("drop.folder", folder=self._folder))

    def set_folder(self, folder: str) -> None:
        self._folder = folder
        self.folder_hint.setText(tr("drop.folder", folder=folder))


class _DashedBox(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(84, 84)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(theme.c("dash")), 3, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([3, 2.2])
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.drawRoundedRect(QRectF(3, 3, 78, 78), 12, 12)
        arrow = QPen(QColor(theme.c("arrow")), 5)
        arrow.setCapStyle(Qt.PenCapStyle.RoundCap)
        arrow.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(arrow)
        painter.drawLine(42, 22, 42, 58)
        painter.drawPolyline([QPoint(29, 46), QPoint(42, 59), QPoint(55, 46)])


class QueueRow(QFrame):
    action_clicked = Signal(int)
    play_clicked = Signal(int)
    convert_clicked = Signal(int)
    remove_clicked = Signal(int)
    format_clicked = Signal(int, QPoint)

    def __init__(self, item: QueueItem, parent: QWidget | None = None):
        super().__init__(parent)
        self.item_id = item.id
        self.setObjectName("queueRow")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 10, 9)
        layout.setSpacing(12)

        self.thumbnail = Thumbnail()
        layout.addWidget(self.thumbnail)

        text = QVBoxLayout()
        text.setSpacing(3)
        self.title_label = ElidedLabel(item.title)
        self.title_label.setObjectName("rowTitle")
        self.title_label.setToolTip(f"{item.title}\n{item.url}")
        text.addWidget(self.title_label)

        detail = QHBoxLayout()
        detail.setSpacing(8)
        # Format prije završetka: ista „pilula" kao kod gotovog fajla (poliranje 5.10.2026), klik mijenja format.
        self.format_link = QLabel()
        self.format_link.setObjectName("pill")
        self.format_link.linkActivated.connect(self._on_format_link)
        detail.addWidget(self.format_link)
        # Oznake gotovog fajla kao „pilule" (stvarna rezolucija i veličina), kao kod sličnih programa.
        self.ext_pill = QLabel()
        self.ext_pill.setObjectName("pill")
        self.ext_pill.setToolTip(tr("row.format_tip"))
        self.ext_pill.linkActivated.connect(self._on_format_link)
        self.ext_pill.hide()
        detail.addWidget(self.ext_pill)
        self.height_pill = QLabel()
        self.height_pill.setObjectName("pill")
        self.height_pill.hide()
        detail.addWidget(self.height_pill)
        self.size_pill = QLabel()
        self.size_pill.setObjectName("pill")
        self.size_pill.hide()
        detail.addWidget(self.size_pill)
        self.status_label = ElidedLabel()
        self.status_label.setObjectName("rowStatus")
        detail.addWidget(self.status_label, 1)
        text.addLayout(detail)

        self.progress = AnimatedProgress()
        self.progress.setObjectName("rowProgress")
        self.progress.hide()
        text.addWidget(self.progress)
        layout.addLayout(text, 1)

        self.play_button = QToolButton()
        self.play_button.setObjectName("rowAction")
        self.play_button.setIconSize(QSize(20, 20))
        self.play_button.setFixedSize(34, 34)
        self.play_button.clicked.connect(lambda: self.play_clicked.emit(self.item_id))
        self.play_button.hide()
        layout.addWidget(self.play_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.action_button = QToolButton()
        self.action_button.setObjectName("rowAction")
        self.action_button.setIconSize(QSize(20, 20))
        self.action_button.setFixedSize(34, 34)
        self.action_button.clicked.connect(lambda: self.action_clicked.emit(self.item_id))
        layout.addWidget(self.action_button, 0, Qt.AlignmentFlag.AlignVCenter)

        # Samo na gotovom MP4: pretvori u MP3 (pored dugmeta za folder).
        self.convert_button = QToolButton()
        self.convert_button.setObjectName("rowConvert")
        self.convert_button.setFixedSize(44, 34)
        self.convert_button.clicked.connect(lambda: self.convert_clicked.emit(self.item_id))
        # Mjesto ostaje i kad je dugme sakriveno, da „Pusti" i folder stoje u istoj koloni u svim redovima.
        policy = self.convert_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.convert_button.setSizePolicy(policy)
        self.convert_button.hide()
        layout.addWidget(self.convert_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.remove_button = QToolButton()
        self.remove_button.setObjectName("rowRemove")
        self.remove_button.setIconSize(QSize(14, 14))
        self.remove_button.setFixedSize(34, 34)  # kao ostala dugmad u redu: lakše se pogodi, u istoj liniji
        self.remove_button.clicked.connect(lambda: self.remove_clicked.emit(self.item_id))
        layout.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.thumbnail.set_duration(format_duration(item.duration))
        self.thumbnail.set_seed(item.title or item.url)
        self.update_item(item)

    def _on_format_link(self, _href: str) -> None:
        label = self.ext_pill if self.ext_pill.isVisible() else self.format_link
        self.format_clicked.emit(self.item_id, label.mapToGlobal(label.rect().bottomLeft()))

    def update_item(self, item: QueueItem, size: int | None = None, height: int | None = None) -> None:
        preset = get_preset(item.preset_key).short_label
        finished = item.status == ItemStatus.DONE and bool(item.filepath)
        if finished:
            # Gotov fajl: format je ono što je stvarno nastalo (ekstenzija), a ne izbor prije preuzimanja.
            preset = (os.path.splitext(item.filepath)[1].lstrip(".").upper() or preset)
        if item.section:
            preset = f"{preset} · {format_section(item.section)}"
        active = item.status == ItemStatus.ACTIVE
        if active:
            self.format_link.setText(f'<span style="color:{theme.c("muted")}">{preset}</span>')
        else:
            self.format_link.setText(f'<a href="format" style="color:{theme.c("link")};text-decoration:none">{preset}</a>')
        # Gotov fajl: format kao „pilula" (posebna oznaka; ista oznaka koja mijenja stil dok je red vidljiv
        # zadrži staru veličinu), i dalje klik za promjenu formata.
        self.ext_pill.setText(f'<a href="format" style="color:{theme.c("link")};text-decoration:none">{preset}</a>')
        self.ext_pill.setVisible(finished)
        self.format_link.setVisible(not finished)
        self.height_pill.setText(f"{height}p" if height else "")
        self.height_pill.setVisible(finished and bool(height))
        self.size_pill.setText(format_size(size) if size else "")
        self.size_pill.setVisible(finished and bool(size))

        self.format_link.setToolTip(tr("row.format_tip"))
        self.play_button.setIcon(icon("play", theme.c("icon")))
        self.remove_button.setIcon(icon("close", theme.c("icon_soft")))
        if item.status == ItemStatus.WAITING:
            text = tr("row.paused") if item.message == MESSAGE_PAUSE else tr("row.waiting")
            estimate = estimated_size(item)
            if estimate:
                text += " · " + tr("row.size_estimate", size=format_size(estimate))
            self._set_status(text, "muted")
            self._set_action("download-solid", theme.c("icon"), tr("row.download_tip"))
        elif active:
            self._set_status(tr("row.starting"), "muted")
            self._set_action("stop", theme.c("icon"), tr("row.stop_tip"))
            if self.progress.isHidden() or self.progress.phase == "done":
                self.progress.reset()
                self.progress.set_fraction(None)  # priprema: traka klizi dok ne stigne prvi procenat
        elif item.status == ItemStatus.DONE:
            text = tr("row.exists") if item.message == MESSAGE_EXISTS else tr("row.done")
            if size and not item.filepath:
                text += f" · {format_size(size)}"
            if item.message == MESSAGE_NO_SUBS:
                text += f" · {tr('row.no_subs')}"
            elif item.message == MESSAGE_BURN_FAILED:
                text += f" · {tr('row.burn_failed')}"
            elif item.message == MESSAGE_SPEECH:
                text += f" · {tr('row.speech')}"
            elif item.message == MESSAGE_SPEECH_FAILED:
                text += f" · {tr('row.speech_failed')}"
            state = "done"
            if item.convert_state == "running":
                text, state = tr("row.converting"), "muted"
            elif item.convert_state == "done":
                text += f" · {tr('row.converted')}"
            elif item.convert_state == "failed":
                text, state = tr("row.convert_failed", error=item.convert_message), "failed"
            self._set_status(text, state)
            # Na Windowsu „Prikaži u folderu" označi i titlove i folder poglavlja (desktop.reveal_all).
            many = bool(item.extra_files) and sys.platform == "win32"
            self._set_action("folder", theme.c("icon"), tr("row.reveal_all_tip" if many else "row.reveal_tip"))
        elif item.status == ItemStatus.FAILED:
            self._set_status(tr("row.failed", message=display_message(item.message)), "failed")
            self._set_action("retry", theme.c("icon"), tr("row.retry_tip"))
        else:
            # Preuzeti dijelovi su sačuvani: „Pokušaj ponovo" nastavlja od mjesta prekida.
            self._set_status(tr("row.cancelled_kept" if item.partials else "row.cancelled"), "muted")
            self._set_action("retry", theme.c("icon"), tr("row.retry_tip"))

        converting = item.status == ItemStatus.DONE and item.convert_state == "running"
        if active:
            self.progress.show()
        elif item.status == ItemStatus.DONE and not converting and not self.progress.isHidden():
            self.progress.finish()  # zazeleni, pulsira i sama nestane
        elif not converting:
            self.progress.hide()
        can_play = item.status == ItemStatus.DONE and bool(item.filepath) and os.path.isfile(item.filepath)
        self.play_button.setVisible(can_play)
        self.convert_button.setText(tr("row.convert"))
        self.convert_button.setToolTip(tr("row.convert_tip"))
        self.convert_button.setVisible(can_play and item.filepath.lower().endswith(".mp4")
                                       and item.convert_state not in ("running", "done"))
        self.play_button.setToolTip(tr("row.play_audio") if get_preset(item.preset_key).is_audio else tr("row.play_video"))
        self.remove_button.setToolTip(tr("row.cancel_remove_tip") if active else tr("row.remove_tip"))
        waiting_estimate = item.status == ItemStatus.WAITING and estimated_size(item)
        self.status_label.setToolTip("\n".join(p for p in (item.filepath, item.convert_path) if p)
                                     or (tr("row.size_estimate_tip") if waiting_estimate else "")
                                     or display_message(item.message, friendly=False))  # original greške

    def show_progress(self, text: str, fraction: float | None, phase: str = "video") -> None:
        """`phase`: "video" ili "audio" (boja trake); bez procenta traka klizi (npr. ffmpeg radi)."""
        self._set_status(text, "muted")
        self.progress.set_fraction(fraction, phase)

    def _set_status(self, text: str, state: str) -> None:
        self.status_label.setText(text)
        set_state(self.status_label, state)
        self.status_label.update()

    def _set_action(self, kind: str, color: str, tooltip: str) -> None:
        self.action_button.setIcon(icon(kind, color))
        self.action_button.setToolTip(tooltip)
        self.action_button.setProperty("kind", kind)


FILTERS = ("all", "active", "waiting", "done", "failed")


def fold_text(text: str) -> str:
    """Za pretragu: bez velikih slova i kvačica („Džamija" = „dzamija"); đ nema rastav u Unicodeu, pa ručno."""
    folded = unicodedata.normalize("NFKD", (text or "").casefold().replace("đ", "d"))
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def search_matches(item, text: str) -> bool:
    """Sve riječi iz pretrage moraju biti u naslovu, linku ili imenu fajla (kao u Istoriji)."""
    words = fold_text(text).split()
    if not words:
        return True
    haystack = fold_text(f"{item.title} {item.url} {os.path.basename(item.filepath or '')}")
    return all(word in haystack for word in words)


def filter_matches(key: str, status: ItemStatus) -> bool:
    """Kartica za filter iznad liste: kojoj kartici pripada stanje stavke (prekinuto ide uz neuspjelo)."""
    return {"all": True, "active": status == ItemStatus.ACTIVE, "waiting": status == ItemStatus.WAITING,
            "done": status == ItemStatus.DONE,
            "failed": status in (ItemStatus.FAILED, ItemStatus.CANCELLED)}[key]


class FilterBar(QWidget):
    """Kartice „Sve · U toku · Na čekanju · Završeno · Neuspjelo" s brojem stavki (kao kod sličnih programa).
    Prazne kartice su isključene, osim izabrane i „Sve"."""

    changed = Signal(str)
    search_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(4)
        self.buttons: dict[str, QToolButton] = {}
        self.current = "all"
        self._counts = {key: 0 for key in FILTERS}
        for key in FILTERS:
            button = QToolButton()
            button.setObjectName("filterTab")
            button.setCheckable(True)
            button.setAutoRaise(True)
            button.clicked.connect(lambda _checked=False, k=key: self.select(k))
            layout.addWidget(button)
            self.buttons[key] = button
        layout.addStretch(1)
        # Pretraga po naslovu, linku ili imenu fajla (ideja iz analize VidBee/XT, Ahmed 22.11.2026).
        self.search = QLineEdit()
        self.search.setObjectName("listSearch")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(240)
        self.search.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search)
        self.buttons["all"].setChecked(True)
        self.retranslate()

    @property
    def search_text(self) -> str:
        return self.search.text()

    def select(self, key: str) -> None:
        self.current = key
        for name, button in self.buttons.items():
            button.setChecked(name == key)
        self._apply_enabled()
        self.changed.emit(key)

    def set_counts(self, counts: dict[str, int]) -> None:
        self._counts = {key: counts.get(key, 0) for key in FILTERS}
        self.retranslate()

    def _apply_enabled(self) -> None:
        for key, button in self.buttons.items():
            button.setEnabled(key in ("all", self.current) or self._counts[key] > 0)

    def retranslate(self) -> None:
        for key, button in self.buttons.items():
            button.setText(tr(f"filter.{key}", count=self._counts[key]))
        self.search.setPlaceholderText(tr("filter.search"))
        self.search.setToolTip(tr("filter.search_tip"))
        self._apply_enabled()

