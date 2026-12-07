"""Meni Preuzimanja → „Kad se sve preuzme" → „Ugasi računar": odbrojavanje uz dugme „Ne gasi". Izbor važi samo do
kraja tog pokretanja programa (spisak iz istraživanja 7.12.2026, C8)."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from .i18n import tr

SHUTDOWN_SECONDS = 60


class ShutdownCountdown(QMessageBox):
    def __init__(self, power_off, parent=None, seconds: int = SHUTDOWN_SECONDS):
        super().__init__(QMessageBox.Icon.Warning, tr("shutdown.title"), "", parent=parent)
        self._power_off = power_off
        self.remaining = seconds
        self.fired = False  # računar se gasi (nije otkazano)
        self.addButton(tr("shutdown.cancel"), QMessageBox.ButtonRole.RejectRole)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.finished.connect(lambda _result: self.timer.stop())  # „Ne gasi", Esc ili zatvaranje = otkazano
        self._show_remaining()

    def start(self) -> None:
        self.open()
        self.timer.start()

    def tick(self) -> None:
        self.remaining -= 1
        if self.remaining > 0:
            self._show_remaining()
            return
        self.timer.stop()
        self.fired = True
        self._power_off()
        self.accept()

    def _show_remaining(self) -> None:
        self.setText(tr("shutdown.text", seconds=self.remaining))
