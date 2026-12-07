"""Meni Preuzimanja → „Pokreni preuzimanje u…" (spisak iz istraživanja 7.12.2026, D10): sve što čeka u redu kreće
u zadato vrijeme, npr. noću. Uz „Kad se sve preuzme → Ugasi računar" računar se poslije sam ugasi.
Važi samo dok je program otvoren (kao i gašenje), da ništa ne krene samo nekog drugog dana."""

import datetime

from PySide6.QtCore import QTime
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTimeEdit, QVBoxLayout

from .i18n import tr

DEFAULT_TIME = (2, 0)  # najčešće noću, kad niko ne koristi internet


def next_start(now: datetime.datetime, hour: int, minute: int) -> datetime.datetime:
    """Prvi put kad sat pokaže hour:minute: danas ako još nije prošlo, inače sutra."""
    start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return start if start > now else start + datetime.timedelta(days=1)


def describe(start: datetime.datetime, now: datetime.datetime) -> str:
    """„Kreće danas u 23:00." ili „Kreće sutra u 02:00." (sat bez sekundi)."""
    key = "schedule.today" if start.date() == now.date() else "schedule.tomorrow"
    return tr(key, time=start.strftime("%H:%M"))


def parse_time(text: str | None) -> tuple[int, int]:
    """„HH:MM" iz podešavanja; bilo šta drugo daje DEFAULT_TIME."""
    try:
        hour, minute = (int(part) for part in (text or "").split(":"))
    except ValueError:
        return DEFAULT_TIME
    return (hour, minute) if 0 <= hour < 24 and 0 <= minute < 60 else DEFAULT_TIME


class StartTimeDialog(QDialog):
    def __init__(self, default: tuple[int, int], now=datetime.datetime.now, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("schedule.title"))
        self._now = now
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("schedule.label")))
        self.time = QTimeEdit(QTime(*default))
        self.time.setDisplayFormat("HH:mm")
        self.time.timeChanged.connect(self._update)
        layout.addWidget(self.time)
        self.when = QLabel()
        layout.addWidget(self.when)
        note = QLabel(tr("schedule.note"))
        note.setObjectName("settingDescription")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.ok_button = QPushButton(tr("schedule.ok"))
        self.ok_button.setDefault(True)
        self.ok_button.clicked.connect(self.accept)
        cancel = QPushButton(tr("schedule.cancel"))
        cancel.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.ok_button)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        self._update()

    def chosen(self) -> tuple[int, int]:
        value = self.time.time()
        return value.hour(), value.minute()

    def _update(self, *_args) -> None:
        now = self._now()
        self.when.setText(describe(next_start(now, *self.chosen()), now))


def ask_start_time(parent, default: tuple[int, int]) -> tuple[int, int] | None:
    """Izabrano vrijeme (sat, minut) ili None kad korisnik odustane."""
    dialog = StartTimeDialog(default, parent=parent)
    try:
        return dialog.chosen() if dialog.exec() == QDialog.DialogCode.Accepted else None
    finally:
        dialog.deleteLater()
