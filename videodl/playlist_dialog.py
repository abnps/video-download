"""Plejlista: izbor videa prije dodavanja u listu, kao na Androidu (spisak iz istraživanja 7.12.2026, C6).
Svi videi su unaprijed označeni, pa je „Dodaj" isto što i ranije; korisnik skine oznaku s onih koje ne želi."""

import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from .i18n import tr
from .probe import ProbeResult
from .widgets import format_duration


class PlaylistDialog(QDialog):
    def __init__(self, result: ProbeResult, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("playlist.title"))
        self.resize(600, 520)
        layout = QVBoxLayout(self)
        heading = QLabel(f"<b>{html.escape(result.title)}</b>")
        heading.setTextFormat(Qt.TextFormat.RichText)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        self.count_label = QLabel()
        self.toggle_button = QPushButton()
        self.toggle_button.clicked.connect(self._toggle_all)
        top = QHBoxLayout()
        top.addWidget(self.count_label, 1)
        top.addWidget(self.toggle_button)
        layout.addLayout(top)
        self.list = QListWidget()
        for number, entry in enumerate(result.entries, 1):
            duration = format_duration(entry.duration)
            item = QListWidgetItem(f"{number}. {entry.title}" + (f"  ·  {duration}" if duration else ""))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.list.addItem(item)
        self.list.itemChanged.connect(self._update)
        layout.addWidget(self.list, 1)
        self.add_button = QPushButton()
        self.add_button.setDefault(True)
        self.add_button.clicked.connect(self.accept)
        cancel_button = QPushButton(tr("playlist.cancel"))
        cancel_button.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.add_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)
        self._update()

    def chosen(self) -> list[int]:
        """Redni brojevi (od 0) označenih videa, redom kao u plejlisti."""
        return [row for row in range(self.list.count())
                if self.list.item(row).checkState() == Qt.CheckState.Checked]

    def _toggle_all(self) -> None:
        state = Qt.CheckState.Unchecked if len(self.chosen()) == self.list.count() else Qt.CheckState.Checked
        self.list.blockSignals(True)
        for row in range(self.list.count()):
            self.list.item(row).setCheckState(state)
        self.list.blockSignals(False)
        self._update()

    def _update(self, *_args) -> None:
        count, total = len(self.chosen()), self.list.count()
        self.count_label.setText(tr("playlist.selected", count=count, total=total))
        self.toggle_button.setText(tr("playlist.select_none" if count == total else "playlist.select_all"))
        self.add_button.setText(tr("playlist.add", count=count))
        self.add_button.setEnabled(count > 0)


def choose_entries(parent, result: ProbeResult) -> list[int] | None:
    """Izabrani videi (redni brojevi od 0), ili None kad korisnik odustane."""
    dialog = PlaylistDialog(result, parent)
    try:
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.chosen()
    finally:
        dialog.deleteLater()
