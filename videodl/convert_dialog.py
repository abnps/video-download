"""Pretvaranje fajlova s diska (spisak iz istraživanja 7.12.2026, D9): video ili zvuk u kompatibilni MP4, MP3,
video za auto ili MP3 za auto. Original ostaje netaknut; novi fajl dolazi pored njega."""

import os
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QRadioButton, QVBoxLayout,
)

from . import convert
from .desktop import reveal
from .i18n import tr
from .workers import DiskConvertJob

STOP_WAIT_SECONDS = 5.0


def pick_media_files(parent, folder: str) -> list[str]:
    """Prozor za izbor fajlova; prazna lista kad korisnik odustane."""
    patterns = " ".join(convert.MEDIA_PATTERNS)
    files, _ = QFileDialog.getOpenFileNames(parent, tr("convert.pick_title"), folder,
                                            f"{tr('dialog.media_filter')} ({patterns});;{tr('dialog.all_files')} (*)")
    return files


class ConvertDialog(QDialog):
    target_changed = Signal(str)

    def __init__(self, files: list[str], target: str, convert_fn=convert.convert_file, parent=None,
                 reveal_fn=reveal):
        super().__init__(parent)
        self.setWindowTitle(tr("convert.title"))
        self.resize(620, 520)
        self._files = list(files)
        self._convert_fn = convert_fn
        self._reveal = reveal_fn
        self._results: dict[int, str] = {}
        self.job: DiskConvertJob | None = None
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("convert.files", count=len(self._files))))
        self.list = QListWidget()
        for path in self._files:
            self.list.addItem(QListWidgetItem(os.path.basename(path)))
        layout.addWidget(self.list, 1)
        layout.addWidget(QLabel(f"<b>{tr('convert.into')}</b>"))
        self.targets = QButtonGroup(self)
        self.radios: dict[str, QRadioButton] = {}
        for key in convert.TARGETS:
            radio = QRadioButton(tr(f"convert.target.{key}"))
            self.radios[key] = radio
            self.targets.addButton(radio)
            layout.addWidget(radio)
        self.radios.get(target, self.radios[convert.TARGETS[0]]).setChecked(True)
        self.targets.buttonToggled.connect(self._on_target)
        self.description = QLabel()
        self.description.setObjectName("settingDescription")
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        note = QLabel(tr("convert.note"))
        note.setObjectName("settingDescription")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.start_button = QPushButton(tr("convert.start"))
        self.start_button.setDefault(True)
        self.start_button.clicked.connect(self.start)
        self.stop_button = QPushButton(tr("convert.stop"))
        self.stop_button.clicked.connect(lambda: self.stop())
        self.open_button = QPushButton(tr("convert.open_folder"))
        self.open_button.clicked.connect(self._open_folder)
        self.close_button = QPushButton(tr("convert.close"))
        self.close_button.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addWidget(self.open_button)
        buttons.addStretch(1)
        for button in (self.start_button, self.stop_button, self.close_button):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self._show_target()
        self._update_buttons()

    # ---------- izbor ----------

    def target(self) -> str:
        return next(key for key, radio in self.radios.items() if radio.isChecked())

    def _on_target(self, _button, checked: bool) -> None:
        if checked:
            self._show_target()
            self.target_changed.emit(self.target())

    def _show_target(self) -> None:
        self.description.setText(tr(f"convert.desc.{self.target()}"))

    # ---------- rad ----------

    def busy(self) -> bool:
        return self.job is not None

    def start(self) -> None:
        if self.busy():
            return
        self._results.clear()
        for row in range(self.list.count()):
            self._set_row(row, tr("convert.waiting"))
        self.summary.clear()
        self.job = DiskConvertJob(self._files, self.target(), self._convert_fn)
        self.job.file_started.connect(lambda row: self._set_row(row, tr("convert.running")))
        self.job.progress.connect(self._on_progress)
        self.job.file_finished.connect(self._on_file_finished)
        self.job.finished.connect(self._on_finished)
        self._update_buttons()
        self.job.start()

    def stop(self, wait_seconds: float = STOP_WAIT_SECONDS) -> None:
        """Prekida pretvaranje i čeka da se ffmpeg ugasi (on sam briše nedovršen fajl)."""
        job = self.job
        if job is None:
            return
        job.cancel()
        deadline = time.monotonic() + wait_seconds
        while job.is_alive() and time.monotonic() < deadline:
            job.join(0.05)
            QApplication.processEvents()
        QApplication.processEvents()  # zadnji signali niti (npr. „zaustavljeno") stižu prije zatvaranja

    def _on_progress(self, row: int, fraction) -> None:
        if fraction is not None:
            self._set_row(row, f"{tr('convert.running')} {round(fraction * 100)} %")

    def _on_file_finished(self, row: int, path, error: str) -> None:
        if path:
            self._results[row] = path
            self._set_row(row, tr("convert.done", name=os.path.basename(path)))
        elif error:
            self._set_row(row, tr("convert.failed", error=error))
        else:
            self._set_row(row, tr("convert.stopped"))

    def _on_finished(self) -> None:
        job, self.job = self.job, None
        if job is not None:
            for row in range(self.list.count()):
                if row not in self._results and self.list.item(row).data(Qt.ItemDataRole.UserRole) == "waiting":
                    self._set_row(row, tr("convert.stopped"))
            job.deleteLater()
        self.summary.setText(tr("convert.summary", done=len(self._results), count=len(self._files)))
        self._update_buttons()

    def _set_row(self, row: int, state: str) -> None:
        item = self.list.item(row)
        item.setText(f"{os.path.basename(self._files[row])}  ·  {state}")
        item.setData(Qt.ItemDataRole.UserRole, "waiting" if state == tr("convert.waiting") else "")

    def _update_buttons(self) -> None:
        running = self.busy()
        self.start_button.setVisible(not running)
        self.stop_button.setVisible(running)
        for radio in self.radios.values():
            radio.setEnabled(not running)
        self.open_button.setEnabled(bool(self._results) or bool(self._files))

    def _open_folder(self) -> None:
        if self._results:
            self._reveal(self._results[max(self._results)])
        elif self._files:
            self._reveal(self._files[0])

    def closeEvent(self, event) -> None:
        self.stop()
        super().closeEvent(event)

    def reject(self) -> None:  # Esc zatvara isto kao „Zatvori": prvo se zaustavi pretvaranje
        self.stop()
        super().reject()

    def results(self) -> list[str]:
        return [self._results[row] for row in sorted(self._results)]
